"""Deterministic Nutrition Safety Engine & Food-DB Calculator.

Core healthcare safety rules:
1. Gemini NEVER decides nutrition numbers — all macros & micronutrients are calculated
   strictly from verified `food_nutrition` rows per 100g.
2. Adaptive texture ceiling is computed conservatively from Denture records,
   NutritionProfile comfort inputs, and recent open DiscomfortLogs.
   The engine NEVER independently upgrades a clinician-set restriction.
3. Complex medical conditions (kidney disease, diabetes, heart disease, fluid
   restriction) or swallowing difficulty ALWAYS require clinical review.
4. Allergies (merged from Patient.allergies + NutritionProfile.food_allergies),
   intolerances, dietary pattern, Jain rules, and dislikes are hard-enforced.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, datetime, timedelta, timezone
import json
import math
import re
from typing import Any, Optional

from sqlalchemy.orm import Session

from app.models import Denture, DiscomfortLog, FoodItem, NutritionProfile, Patient
from app.schemas.nutrition import GeminiDayPlanPayload, GeminiMealCandidate

TEXTURE_RANK: dict[str, int] = {
    "very_soft": 0,
    "soft_mashable": 1,
    "easy_to_chew": 2,
    "regular": 3,
}

TEXTURE_LABELS: dict[str, str] = {
    "very_soft": "Very Soft",
    "soft_mashable": "Soft & Mashable",
    "easy_to_chew": "Easy to Chew",
    "regular": "Regular Texture",
}

ALLERGEN_SYNONYMS: dict[str, tuple[str, ...]] = {
    "dairy": ("dairy", "milk", "lactose", "casein", "whey", "paneer", "curd", "yogurt", "ghee", "butter", "cheese"),
    "lactose": ("lactose", "milk", "dairy"),
    "gluten": ("gluten", "wheat", "celiac", "coeliac", "atta", "semolina", "suji", "rava", "oats", "barley", "rye"),
    "egg": ("egg", "eggs", "albumin"),
    "soy": ("soy", "soya", "tofu", "edamame"),
    "peanut": ("peanut", "peanuts", "groundnut", "groundnuts", "moongphali"),
    "tree_nut": ("tree nut", "tree_nut", "nut", "nuts", "almond", "almonds", "walnut", "cashew", "pistachio", "hazelnut"),
    "fish": ("fish", "salmon", "tilapia", "rohu", "tuna", "seafood"),
    "shellfish": ("shellfish", "prawn", "shrimp", "crab", "lobster"),
    "sesame": ("sesame", "tahini", "til"),
}

COMPLEX_CONDITIONS: dict[str, str] = {
    "kidney_disease": "Chronic kidney disease requires dietitian-guided protein, potassium, sodium, and phosphorus limits.",
    "diabetes": "Diabetes requires clinician-supervised carbohydrate timing and medication coordination.",
    "heart_disease": "Heart disease requires individualized sodium and saturated-fat guidance.",
    "fluid_restriction": "Fluid restrictions must follow your doctor's prescribed daily fluid allowance.",
}

MEAL_SLOTS = ("breakfast", "mid_morning", "lunch", "evening_snack", "dinner")

_SOFTENING_PREP_KEYWORDS = (
    "steam", "boil", "mash", "puree", "purée", "stew", "blend", "soft", "porridge",
    "khichdi", "cook", "pressure", "shred", "flake", "grind", "soaked", "soak", "grate", "soup",
)

_JAIN_BLOCKED_KEYS = {"onion", "garlic", "potato", "sweet_potato", "carrot", "beetroot", "fresh_ginger"}
_VEGAN_BLOCKED_KEYS = {"cow_ghee"}


def _parse_json_list(raw: Optional[str]) -> list[str]:
    if not raw:
        return []
    try:
        parsed = json.loads(raw)
        if isinstance(parsed, list):
            return [str(x).strip() for x in parsed if str(x).strip()]
    except (ValueError, TypeError):
        pass
    return []


def canonicalize_allergens(raw_texts: list[str]) -> set[str]:
    found: set[str] = set()
    for raw in raw_texts:
        if not raw:
            continue
        for chunk in re.split(r"[,;\n]+", str(raw)):
            token = chunk.strip().lower()
            if not token:
                continue
            # Ignore explicit "none" / "none reported" / "nil" / "no known allergies" PER ENTRY ONLY
            # so a chart value like "None reported" can never mask a real allergy added in profile!
            if re.match(r"^(none|none reported|nil|no known.*|n/?a|no allergies.*)$", token):
                continue
            for canon, terms in ALLERGEN_SYNONYMS.items():
                for term in terms:
                    if re.search(rf"\b{re.escape(term)}\b", token):
                        found.add(canon)
                        break
    return found


def compute_age_years(dob: Optional[date]) -> Optional[int]:
    if not dob:
        return None
    today = date.today()
    return today.year - dob.year - ((today.month, today.day) < (dob.month, dob.day))


def estimate_daily_targets(
    patient: Patient,
    profile: NutritionProfile,
) -> tuple[Optional[float], Optional[float], Optional[str]]:
    """Mifflin-St Jeor reference estimate (NEVER false precision when inputs missing)."""
    age = compute_age_years(patient.date_of_birth)
    if age is None or not profile.height_cm or not profile.weight_kg or not patient.gender:
        return (
            None,
            None,
            "Add your height, weight, date of birth, and gender to unlock personalized calorie and protein reference estimates.",
        )
    gender_norm = patient.gender.strip().lower()
    bmr_base = (10.0 * profile.weight_kg) + (6.25 * profile.height_cm) - (5.0 * age)
    if gender_norm.startswith("m"):
        bmr = bmr_base + 5.0
    elif gender_norm.startswith("f"):
        bmr = bmr_base - 161.0
    else:
        bmr = bmr_base - 78.0

    mult_map = {"sedentary": 1.2, "light": 1.375, "moderate": 1.55, "active": 1.725}
    tdee = bmr * mult_map.get(profile.activity_level, 1.375)
    goal = profile.nutritional_goal or "maintain"
    if goal == "gentle_loss":
        kcal = max(1200.0, tdee - 250.0)
    elif goal == "gentle_gain":
        kcal = tdee + 250.0
    else:
        kcal = tdee

    # Older-adult protein awareness (~1.0 g/kg general wellness estimate, higher if protein_support)
    # NOT applied automatically when kidney_disease flag is present!
    flags = {f.lower() for f in _parse_json_list(profile.medical_flags_json)}
    if "kidney_disease" in flags:
        protein_g = None
        note = "Protein target withheld pending dietitian review due to kidney health flag."
    else:
        factor = 1.15 if (goal == "protein_support" or age >= 65) else 0.9
        protein_g = round(profile.weight_kg * factor, 1)
        note = "Estimated using Mifflin-St Jeor reference formula for general planning — not a clinical measurement."

    return round(kcal, 0), protein_g, note


@dataclass
class PatientSafetyContext:
    patient_id: str
    user_id: str
    denture_summary: str
    denture_types: list[str]
    denture_arches: list[str]
    denture_stage: str
    has_implant_supported: bool
    chewing_comfort: int
    food_discomfort: bool
    swallowing_difficulty: bool
    recent_open_discomfort_count: int
    max_texture: str
    texture_rationale: str
    dietary_pattern: str
    jain_preference: bool
    blocked_allergens: set[str]
    blocked_intolerances: set[str]
    dislikes: set[str]
    available_ingredients: list[str]
    preferred_cuisines: list[str]
    medical_flags: list[str]
    clinician_restrictions: Optional[str]
    budget_tier: str
    preferred_prep_minutes: int
    meals_per_day: int
    nutritional_goal: str
    target_calories_kcal: Optional[float]
    target_protein_g: Optional[float]
    target_note: Optional[str]
    requires_clinical_review: bool
    safety_flags: list[dict[str, str]] = field(default_factory=list)


def build_safety_context(
    db: Session,
    patient: Patient,
    profile: NutritionProfile,
) -> PatientSafetyContext:
    dentures = (
        db.query(Denture)
        .filter(Denture.patient_id == patient.id, Denture.status == "active")
        .all()
    )
    denture_types = sorted({d.denture_type for d in dentures})
    denture_arches = sorted({d.arch for d in dentures})
    if profile.has_implant_supported and "implant_supported" not in denture_types:
        denture_types.append("implant_supported")

    if dentures:
        parts = [f"{d.denture_type.upper()} ({d.arch})" for d in dentures]
        denture_summary = ", ".join(parts)
    elif profile.has_implant_supported:
        denture_summary = "Implant-supported denture"
    else:
        denture_summary = "Denture details not yet recorded"

    cutoff = datetime.now(timezone.utc) - timedelta(days=14)
    recent_open_discomfort = (
        db.query(DiscomfortLog)
        .filter(
            DiscomfortLog.patient_id == patient.id,
            DiscomfortLog.status == "open",
            DiscomfortLog.created_at >= cutoff,
        )
        .count()
    )

    safety_flags: list[dict[str, str]] = []
    requires_clinical_review = False

    # Adaptive texture ceiling (NEVER independently upgrades texture!)
    reasons: list[str] = []
    if profile.swallowing_difficulty:
        max_texture = "very_soft"
        reasons.append(
            "Swallowing difficulty was reported. Professional speech-language or dental assessment is required "
            "before following any texture-modified swallowing diet."
        )
        requires_clinical_review = True
        safety_flags.append({
            "code": "swallowing_assessment_needed",
            "severity": "high",
            "message": (
                "Swallowing difficulty reported — please seek professional swallowing and dental evaluation. "
                "Do not rely solely on AI food-texture categories."
            ),
        })
    elif recent_open_discomfort > 0 or profile.food_discomfort or profile.chewing_comfort <= 2:
        max_texture = "soft_mashable"
        if recent_open_discomfort > 0:
            reasons.append(f"{recent_open_discomfort} open discomfort log(s) in the last 14 days.")
            safety_flags.append({
                "code": "active_discomfort_review",
                "severity": "warning",
                "message": "Active denture discomfort reported — prioritizing gentle mashable foods and recommending dental review.",
            })
        if profile.food_discomfort:
            reasons.append("Food-related discomfort reported in profile.")
        if profile.chewing_comfort <= 2:
            reasons.append(f"Chewing comfort rated {profile.chewing_comfort}/5.")
    elif profile.denture_stage == "newly_fitted":
        max_texture = "soft_mashable"
        reasons.append("Newly fitted denture adjustment stage prioritizes soft and mashable options.")
    elif profile.denture_stage == "adjusting":
        max_texture = "easy_to_chew"
        reasons.append("Adjusting denture stage allows soft, mashable, and tender easy-to-chew textures.")
    elif profile.chewing_comfort >= 4:
        max_texture = "regular"
        reasons.append("Established denture wearer with high chewing comfort (4–5/5) and no reported discomfort.")
    else:
        max_texture = "easy_to_chew"
        reasons.append(f"Established denture wearer with moderate chewing comfort ({profile.chewing_comfort}/5).")

    # Never override a clinician-prescribed maximum texture upward
    if profile.clinician_max_texture in TEXTURE_RANK:
        if TEXTURE_RANK[profile.clinician_max_texture] < TEXTURE_RANK[max_texture]:
            max_texture = profile.clinician_max_texture
            reasons.append(f"Capped to clinician-specified maximum texture: {TEXTURE_LABELS[max_texture]}.")

    # Complex medical condition review gate
    med_flags = [f.lower() for f in _parse_json_list(profile.medical_flags_json)]
    for flag_key in med_flags:
        if flag_key in COMPLEX_CONDITIONS:
            requires_clinical_review = True
            safety_flags.append({
                "code": f"clinical_review_{flag_key}",
                "severity": "high",
                "message": COMPLEX_CONDITIONS[flag_key],
            })
    if (profile.clinician_restrictions or "").strip():
        requires_clinical_review = True
        safety_flags.append({
            "code": "clinician_restrictions_present",
            "severity": "warning",
            "message": "Clinician-prescribed dietary restrictions are on file — professional verification is required before adopting AI plans.",
        })

    # Merge Patient.allergies free text with NutritionProfile lists
    allergy_inputs = _parse_json_list(profile.food_allergies_json)
    if patient.allergies:
        allergy_inputs.append(patient.allergies)
    blocked_allergens = canonicalize_allergens(allergy_inputs)
    blocked_intolerances = {x.lower() for x in _parse_json_list(profile.intolerances_json)}
    if "lactose" in blocked_intolerances:
        blocked_intolerances.add("lactose")
    if "gluten" in blocked_intolerances:
        blocked_allergens.add("gluten")
        blocked_intolerances.add("gluten")

    dislikes = {x.strip().lower() for x in _parse_json_list(profile.food_dislikes_json) if x.strip()}
    available = _parse_json_list(profile.available_ingredients_json)
    cuisines = _parse_json_list(profile.preferred_cuisines_json) or ["Indian"]

    target_kcal, target_protein, target_note = estimate_daily_targets(patient, profile)

    return PatientSafetyContext(
        patient_id=patient.id,
        user_id=patient.user_id,
        denture_summary=denture_summary,
        denture_types=denture_types,
        denture_arches=denture_arches,
        denture_stage=profile.denture_stage,
        has_implant_supported=profile.has_implant_supported,
        chewing_comfort=profile.chewing_comfort,
        food_discomfort=profile.food_discomfort,
        swallowing_difficulty=profile.swallowing_difficulty,
        recent_open_discomfort_count=recent_open_discomfort,
        max_texture=max_texture,
        texture_rationale=" ".join(reasons),
        dietary_pattern=profile.dietary_pattern,
        jain_preference=profile.jain_preference,
        blocked_allergens=blocked_allergens,
        blocked_intolerances=blocked_intolerances,
        dislikes=dislikes,
        available_ingredients=available,
        preferred_cuisines=cuisines,
        medical_flags=med_flags,
        clinician_restrictions=(profile.clinician_restrictions or "").strip() or None,
        budget_tier=profile.budget_tier,
        preferred_prep_minutes=profile.preferred_prep_minutes,
        meals_per_day=profile.meals_per_day,
        nutritional_goal=profile.nutritional_goal,
        target_calories_kcal=target_kcal,
        target_protein_g=target_protein,
        target_note=target_note,
        requires_clinical_review=requires_clinical_review,
        safety_flags=safety_flags,
    )


def check_food_allowed(food: FoodItem, ctx: PatientSafetyContext) -> tuple[bool, Optional[str]]:
    """Checks one food catalog entry against diet, Jain, allergen, intolerance, dislike, and texture."""
    diet_tags = set(_parse_json_list(food.dietary_tags_json))
    if ctx.dietary_pattern == "vegan" and "vegan" not in diet_tags:
        return False, f"{food.name} does not match vegan diet."
    if ctx.dietary_pattern == "vegetarian" and "vegetarian" not in diet_tags:
        return False, f"{food.name} does not match vegetarian diet."
    if ctx.dietary_pattern == "eggetarian" and not ({"vegetarian", "eggetarian"} & diet_tags):
        return False, f"{food.name} does not match eggetarian diet."
    if ctx.dietary_pattern == "vegan" and food.food_key in _VEGAN_BLOCKED_KEYS:
        return False, f"{food.name} is excluded for a vegan diet."
    if ctx.jain_preference:
        if "jain_safe" not in diet_tags or food.food_key in _JAIN_BLOCKED_KEYS:
            return False, f"{food.name} is excluded by Jain preference."

    food_allergens = set(_parse_json_list(food.allergens_json))
    conflict_a = food_allergens & ctx.blocked_allergens
    if conflict_a:
        return False, f"{food.name} conflicts with allergy: {', '.join(sorted(conflict_a))}."

    food_intol = set(_parse_json_list(food.intolerances_json))
    conflict_i = food_intol & ctx.blocked_intolerances
    if conflict_i:
        return False, f"{food.name} conflicts with intolerance: {', '.join(sorted(conflict_i))}."

    name_lower = food.name.lower()
    key_lower = food.food_key.lower().replace("_", " ")
    for dislike in ctx.dislikes:
        if dislike and (dislike in name_lower or dislike in key_lower):
            return False, f"{food.name} matches disliked item '{dislike}'."

    # Texture feasibility: minimum cookable texture must be <= max_texture
    if TEXTURE_RANK[food.cookable_min_texture] > TEXTURE_RANK[ctx.max_texture]:
        return (
            False,
            f"{food.name} cannot safely meet {TEXTURE_LABELS[ctx.max_texture]} texture ceiling.",
        )
    return True, None


def get_eligible_foods(db: Session, food_map: dict[str, FoodItem], ctx: PatientSafetyContext) -> list[FoodItem]:
    eligible: list[FoodItem] = []
    for food in food_map.values():
        ok, _ = check_food_allowed(food, ctx)
        if ok:
            eligible.append(food)
    return sorted(eligible, key=lambda f: (f.category, f.name))


def validate_and_calculate_meal(
    meal: GeminiMealCandidate,
    food_map: dict[str, FoodItem],
    ctx: PatientSafetyContext,
) -> tuple[Optional[dict[str, Any]], list[str]]:
    """Validates one meal candidate and computes ALL macros/micros from trusted DB rows."""
    errors: list[str] = []

    if TEXTURE_RANK[meal.texture_category] > TEXTURE_RANK[ctx.max_texture]:
        errors.append(
            f"Meal '{meal.meal_name}' claims texture '{meal.texture_category}' above allowed '{ctx.max_texture}'."
        )

    totals = {
        "calories_kcal": 0.0,
        "protein_g": 0.0,
        "carbs_g": 0.0,
        "fat_g": 0.0,
        "fiber_g": 0.0,
        "calcium_mg": 0.0,
        "iron_mg": 0.0,
        "sodium_mg": 0.0,
        "potassium_mg": 0.0,
        "vitamin_c_mg": 0.0,
        "vitamin_d_mcg": 0.0,
    }
    resolved_ingredients: list[dict[str, Any]] = []
    meal_warnings: set[str] = set()
    instructions_text = " ".join(meal.instructions).lower()

    for ing in meal.ingredients:
        qty = float(ing.quantity_g)
        if not math.isfinite(qty) or qty < 1 or qty > 600:
            errors.append(f"Invalid quantity {ing.quantity_g}g for '{ing.food_key}'.")
            continue
        food = food_map.get(ing.food_key)
        if not food or not food.nutrition:
            errors.append(f"Unknown or unverified food_key '{ing.food_key}'.")
            continue
        allowed, reason = check_food_allowed(food, ctx)
        if not allowed:
            errors.append(reason or f"Food '{ing.food_key}' blocked by safety engine.")
            continue

        # If food's raw default texture exceeds ceiling, require a softening prep method
        if TEXTURE_RANK[food.default_texture] > TEXTURE_RANK[ctx.max_texture]:
            prep_blob = (ing.prep_note + " " + instructions_text).lower()
            if not any(kw in prep_blob for kw in _SOFTENING_PREP_KEYWORDS):
                errors.append(
                    f"{food.name} requires softening preparation (steam/boil/mash/stew/blend) for {TEXTURE_LABELS[ctx.max_texture]}."
                )
                continue

        n = food.nutrition
        scale = qty / 100.0
        for field_name in totals:
            totals[field_name] += getattr(n, field_name) * scale

        for al in _parse_json_list(food.allergens_json):
            meal_warnings.add(f"Contains {al.replace('_', ' ')}")

        resolved_ingredients.append({
            "food_key": food.food_key,
            "name": food.name,
            "quantity_g": round(qty, 1),
            "household_unit": food.household_unit,
            "prep_note": ing.prep_note.strip(),
            "source_reference": food.source_reference,
        })

    if not resolved_ingredients:
        errors.append(f"Meal '{meal.meal_name}' has zero valid ingredients.")

    if errors:
        return None, errors

    if ctx.requires_clinical_review:
        meal_warnings.add("Requires clinician/dietitian review before adopting")

    return {
        "meal_slot": meal.meal_slot,
        "meal_name": meal.meal_name.strip(),
        "ingredients": resolved_ingredients,
        "instructions": [s.strip() for s in meal.instructions if s.strip()],
        "prep_time_minutes": meal.prep_time_minutes,
        "serving_size": meal.serving_size.strip(),
        "texture_category": meal.texture_category,
        "chewing_suitability_explanation": meal.chewing_suitability_explanation.strip(),
        **{k: round(v, 1) for k, v in totals.items()},
        "allergen_warnings": sorted(meal_warnings),
        "suitable_alternatives": meal.suitable_alternatives[:3],
        "safety_status": "flagged" if ctx.requires_clinical_review else "validated",
    }, []


def validate_day_plan_payload(
    payload: GeminiDayPlanPayload,
    food_map: dict[str, FoodItem],
    ctx: PatientSafetyContext,
) -> tuple[Optional[list[dict[str, Any]]], list[str]]:
    seen_slots = {m.meal_slot for m in payload.meals}
    if seen_slots != set(MEAL_SLOTS):
        return None, [f"Day plan must include exactly all 5 slots: {', '.join(MEAL_SLOTS)}."]

    ordered = sorted(payload.meals, key=lambda m: MEAL_SLOTS.index(m.meal_slot))
    validated: list[dict[str, Any]] = []
    all_errors: list[str] = []
    for meal in ordered:
        resolved, errs = validate_and_calculate_meal(meal, food_map, ctx)
        if errs:
            all_errors.extend(errs)
        elif resolved:
            validated.append(resolved)
    if all_errors:
        return None, all_errors
    return validated, []


# ---------------------------------------------------------------------------
# Transparent rule-based Food-DB Composer (used ONLY when Gemini unavailable)
# Never invents nutrition numbers; selects dynamically from eligible DB foods!
# ---------------------------------------------------------------------------

def _pick_food(
    eligible: list[FoodItem],
    categories: tuple[str, ...],
    day_index: int,
    slot_offset: int,
    *,
    preferred_keys: Optional[list[str]] = None,
    budget_tier: str = "medium",
    available_lower: Optional[list[str]] = None,
    exclude_keys: Optional[set[str]] = None,
    avoid_names_lower: Optional[set[str]] = None,
    version_salt: int = 0,
) -> Optional[FoodItem]:
    pool = [f for f in eligible if f.category in categories]
    if not pool:
        return None
    if preferred_keys:
        pref_pool = [f for f in pool if f.food_key in preferred_keys]
        if pref_pool:
            pool = pref_pool
    if available_lower:
        avail_hits = [
            f for f in pool
            if any(tok in f.name.lower() or tok in f.food_key.lower() for tok in available_lower)
        ]
        if avail_hits:
            pool = avail_hits
    elif budget_tier == "low":
        low_pool = [f for f in pool if f.cost_tier == "low"]
        if low_pool:
            pool = low_pool

    # Soft diversity preference: avoid repeating foods already used today whenever alternatives exist
    if exclude_keys:
        unused = [f for f in pool if f.food_key not in exclude_keys]
        if unused:
            pool = unused

    # Deterministic weekly-stride rotation with collision avoidance against adjacent/previous day names
    base_idx = (day_index + slot_offset + version_salt * 7) % len(pool)
    if avoid_names_lower and len(pool) > 1:
        for step in range(len(pool)):
            candidate = pool[(base_idx + step) % len(pool)]
            short_name = candidate.name.split(" (")[0].lower()
            if not any(short_name in av for av in avoid_names_lower):
                return candidate
    return pool[base_idx]


def _soft_prep_word(texture: str) -> str:
    return "pureed & smooth" if texture == "very_soft" else "well-cooked & mashed" if texture == "soft_mashable" else "tender cooked"


def compose_validated_day(
    eligible: list[FoodItem],
    food_map: dict[str, FoodItem],
    ctx: PatientSafetyContext,
    day_index: int,
    *,
    version_salt: int = 0,
    avoid_meal_names: Optional[list[str]] = None,
) -> tuple[list[dict[str, Any]], list[str]]:
    """Dynamically builds 1 day (5 meals) strictly from eligible FoodItem DB rows."""
    tex = ctx.max_texture
    avail_low = [a.lower() for a in ctx.available_ingredients if len(a) >= 3]
    prep_word = _soft_prep_word(tex)
    used_keys_today: set[str] = set()
    avoid_lower = {m.lower() for m in (avoid_meal_names or []) if m}

    def _track(food: Optional[FoodItem]) -> Optional[FoodItem]:
        if food:
            used_keys_today.add(food.food_key)
        return food

    def _ing(food: Optional[FoodItem], scale: float = 1.0, prep: str = "") -> Optional[dict[str, Any]]:
        if not food:
            return None
        return {
            "food_key": food.food_key,
            "name": food.name,
            "quantity_g": max(5.0, min(400.0, round(food.typical_serving_g * scale, 1))),
            "prep_note": prep or prep_word,
        }

    # Slot 1: Breakfast
    b_grain = _track(_pick_food(
        eligible, ("grain",), day_index, 0,
        preferred_keys=["rolled_oats", "ragi_flour", "semolina_suji", "flattened_rice_poha", "broken_wheat_dalia", "rice_idli"],
        budget_tier=ctx.budget_tier, available_lower=avail_low,
        exclude_keys=used_keys_today, avoid_names_lower=avoid_lower, version_salt=version_salt,
    ))
    b_prot = _track(_pick_food(
        eligible, ("dairy", "plant_protein", "egg", "nut_seed"), day_index, 1,
        preferred_keys=["toned_milk", "soy_milk_fortified", "plain_curd", "whole_egg", "smooth_peanut_butter", "soft_tofu"],
        budget_tier=ctx.budget_tier, available_lower=avail_low,
        exclude_keys=used_keys_today, avoid_names_lower=avoid_lower, version_salt=version_salt,
    ))
    b_fruit = _track(_pick_food(
        eligible, ("fruit",), day_index, 2,
        preferred_keys=["ripe_banana", "ripe_papaya", "ripe_pear", "apple_peeled", "chikoo_sapota"],
        budget_tier=ctx.budget_tier, available_lower=avail_low,
        exclude_keys=used_keys_today, avoid_names_lower=avoid_lower, version_salt=version_salt,
    ))
    b_ings = [x for x in [_ing(b_grain, 1.0, f"cook soft until {prep_word}"), _ing(b_prot, 0.8, "blend/mix smooth"), _ing(b_fruit, 0.75, "mashed or stewed soft")] if x]
    if not b_ings:
        return [], ["Insufficient eligible foods to compose breakfast with current restrictions."]
    b_name = f"Warm {b_grain.name.split(' (')[0]} Bowl" if b_grain else "Soft Morning Bowl"
    if b_fruit:
        b_name += f" with Stewed {b_fruit.name.split(' (')[0]}"

    # Slot 2: Mid-Morning Snack
    mm_main = _track(_pick_food(
        eligible, ("fruit", "dairy", "plant_protein"), day_index, 3,
        preferred_keys=["ripe_papaya", "ripe_banana", "buttermilk_chaas", "plain_curd", "soy_milk_fortified", "ripe_mango", "avocado", "ripe_pear"],
        budget_tier=ctx.budget_tier, available_lower=avail_low,
        exclude_keys=used_keys_today, avoid_names_lower=avoid_lower, version_salt=version_salt,
    ))
    mm_seed = _track(_pick_food(
        eligible, ("nut_seed",), day_index, 0,
        preferred_keys=["ground_flaxseed", "soaked_chia_seeds", "smooth_peanut_butter", "smooth_almond_butter"],
        budget_tier=ctx.budget_tier,
        exclude_keys=used_keys_today, version_salt=version_salt,
    ))
    mm_ings = [x for x in [_ing(mm_main, 1.0, "serve soft or blended"), _ing(mm_seed, 0.8, "soaked or finely ground")] if x]
    mm_name = f"{mm_main.name.split(' (')[0]} Soft Cup" if mm_main else "Gentle Mid-Morning Snack"

    # Slot 3: Lunch
    l_grain = _track(_pick_food(
        eligible, ("grain",), day_index, 2,
        preferred_keys=["white_rice_raw", "brown_rice_raw", "broken_wheat_dalia", "whole_wheat_atta", "jowar_flour", "quinoa_raw"],
        budget_tier=ctx.budget_tier, available_lower=avail_low,
        exclude_keys=used_keys_today, avoid_names_lower=avoid_lower, version_salt=version_salt,
    ))
    l_prot = _track(_pick_food(
        eligible, ("legume", "plant_protein", "meat", "fish", "egg", "dairy"), day_index, 1,
        preferred_keys=[
            "yellow_moong_dal", "red_masoor_dal", "toor_dal", "soft_tofu", "soft_paneer",
            "soft_white_fish", "cod_fish_cooked", "haddock_cooked", "tuna_in_water",
            "chicken_breast_cooked", "chicken_thigh_cooked", "turkey_breast_cooked", "whole_egg",
        ],
        budget_tier=ctx.budget_tier, available_lower=avail_low,
        exclude_keys=used_keys_today, avoid_names_lower=avoid_lower, version_salt=version_salt,
    ))
    l_veg = _track(_pick_food(
        eligible, ("vegetable",), day_index, 0,
        preferred_keys=["bottle_gourd_lauki", "spinach_palak", "pumpkin_kaddu", "ridge_gourd_turai", "zucchini", "cauliflower", "carrot"],
        budget_tier=ctx.budget_tier, available_lower=avail_low,
        exclude_keys=used_keys_today, avoid_names_lower=avoid_lower, version_salt=version_salt,
    ))
    l_oil = _pick_food(eligible, ("oil_fat",), day_index, 0, preferred_keys=["olive_oil", "mustard_oil", "cow_ghee"])
    l_spice = _pick_food(eligible, ("condiment",), day_index, 0, preferred_keys=["coriander_cumin_spices"])
    l_ings = [
        x for x in [
            _ing(l_grain, 1.0, "pressure-cooked extra soft"),
            _ing(l_prot, 1.0, "simmered tender and mashable"),
            _ing(l_veg, 1.0, "steamed and mashed softly"),
            _ing(l_oil, 1.0, "mild tempering"),
            _ing(l_spice, 0.8, "gentle seasoning"),
        ] if x
    ]
    l_name = f"Soft {l_prot.name.split(' (')[0] if l_prot else 'Lentil'} & {l_veg.name.split(' (')[0] if l_veg else 'Veg'} with {l_grain.name.split(' (')[0] if l_grain else 'Rice'}"

    # Slot 4: Evening Snack
    es_main = _track(_pick_food(
        eligible, ("dairy", "plant_protein", "legume", "fruit"), day_index, 4,
        preferred_keys=["greek_yogurt", "plain_curd", "besan_chickpea_flour", "cooked_chickpeas", "sweet_potato", "potato", "soy_milk_fortified", "ripe_pear", "buttermilk_chaas"],
        budget_tier=ctx.budget_tier, available_lower=avail_low,
        exclude_keys=used_keys_today, avoid_names_lower=avoid_lower, version_salt=version_salt,
    ))
    es_side = _pick_food(
        eligible, ("condiment", "nut_seed"), day_index, 1,
        preferred_keys=["lemon_juice", "ground_flaxseed", "coriander_cumin_spices"],
        exclude_keys=used_keys_today,
    )
    es_ings = [x for x in [_ing(es_main, 0.9, "steamed, mashed, or whipped soft"), _ing(es_side, 0.7, "stirred gently")] if x]
    if not mm_ings:
        mm_ings = [x for x in [_ing(b_grain, 0.6, f"prepared {prep_word}")] if x]
    if not es_ings:
        es_ings = [x for x in [_ing(b_fruit, 0.8, f"steamed or mashed {prep_word}")] if x]
    es_name = f"Savory Soft {es_main.name.split(' (')[0]}" if es_main else "Gentle Evening Snack"

    # Slot 5: Dinner
    d_grain = _track(_pick_food(
        eligible, ("grain",), day_index, 3,
        preferred_keys=["white_rice_raw", "semolina_suji", "rice_idli", "ragi_flour", "broken_wheat_dalia"],
        budget_tier=ctx.budget_tier, available_lower=avail_low,
        exclude_keys=used_keys_today, avoid_names_lower=avoid_lower, version_salt=version_salt,
    ))
    d_prot = _track(_pick_food(
        eligible, ("legume", "plant_protein", "fish", "egg", "dairy"), day_index, 2,
        preferred_keys=[
            "yellow_moong_dal", "red_masoor_dal", "soft_tofu", "soft_paneer", "egg_white",
            "soft_white_fish", "salmon_cooked", "cod_fish_cooked", "haddock_cooked", "tuna_in_water",
        ],
        budget_tier=ctx.budget_tier, available_lower=avail_low,
        exclude_keys=used_keys_today, avoid_names_lower=avoid_lower, version_salt=version_salt,
    ))
    d_veg = _track(_pick_food(
        eligible, ("vegetable",), day_index, 3,
        preferred_keys=["pumpkin_kaddu", "bottle_gourd_lauki", "tomato", "spinach_palak", "ridge_gourd_turai", "broccoli", "green_peas"],
        budget_tier=ctx.budget_tier, available_lower=avail_low,
        exclude_keys=used_keys_today, avoid_names_lower=avoid_lower, version_salt=version_salt,
    ))
    d_oil = _pick_food(eligible, ("oil_fat",), day_index, 1, preferred_keys=["olive_oil", "mustard_oil", "cow_ghee"])
    d_ings = [
        x for x in [
            _ing(d_grain, 0.9, "simmered into soft khichdi or mash"),
            _ing(d_prot, 0.95, "well-cooked & flaked or mashed"),
            _ing(d_veg, 1.0, "steamed & lightly mashed"),
            _ing(d_oil, 1.0, "stirred in warm"),
        ] if x
    ]
    d_name = f"Warm Evening {d_veg.name.split(' (')[0] if d_veg else 'Garden'} & {d_prot.name.split(' (')[0] if d_prot else 'Dal'} Khichdi"

    candidates = [
        GeminiMealCandidate(
            meal_slot="breakfast",
            meal_name=b_name[:160],
            ingredients=b_ings,
            instructions=[
                "Rinse and cook the base grain slowly with extra water until very tender.",
                "Stir in the protein element and gently mash or stew the fruit until comfortable to chew.",
                "Serve warm (not piping hot) for comfortable denture eating.",
            ],
            prep_time_minutes=min(ctx.preferred_prep_minutes, 15),
            serving_size="1 comfortable bowl (~250–300g)",
            texture_category=tex,
            chewing_suitability_explanation=f"Prepared {prep_word.replace('tender cooked', 'soft and tender')} to stay within your {TEXTURE_LABELS[tex]} comfort guideline.",
            suitable_alternatives=["Soft steamed idli with mild sambar", "Warm ragi porridge with stewed fruit"],
        ),
        GeminiMealCandidate(
            meal_slot="mid_morning",
            meal_name=mm_name[:160],
            ingredients=mm_ings,
            instructions=[
                "Mash, peel, or blend the snack base cleanly without hard seeds or skins.",
                "Fold in soaked or ground seeds gently for smooth nourishment.",
            ],
            prep_time_minutes=5,
            serving_size="1 small cup (~150g)",
            texture_category=tex,
            chewing_suitability_explanation=f"Minimal biting force needed; respects {TEXTURE_LABELS[tex]} guidance and avoids sticky or hard bits.",
            suitable_alternatives=["Smooth mashed banana cup", "Plain lightly-spiced buttermilk (if dairy-safe)"],
        ),
        GeminiMealCandidate(
            meal_slot="lunch",
            meal_name=l_name[:160],
            ingredients=l_ings,
            instructions=[
                "Pressure-cook grain and protein thoroughly until easily mashed with a fork.",
                "Steam the vegetables until soft, fold with mild spices and 1 tsp oil, and mash gently.",
                "Allow to cool slightly before eating and take small, even bites on both sides.",
            ],
            prep_time_minutes=min(ctx.preferred_prep_minutes, 30),
            serving_size="1 balanced plate / bowl (~350g)",
            texture_category=tex,
            chewing_suitability_explanation=f"Pressure-cooked {prep_word} components minimize uneven chewing pressure across the denture.",
            suitable_alternatives=["Soft moong dal khichdi with lauki", "Steamed soft tofu & mashed vegetable bowl"],
        ),
        GeminiMealCandidate(
            meal_slot="evening_snack",
            meal_name=es_name[:160],
            ingredients=es_ings,
            instructions=[
                "Steam or blend the snack base until smooth and fork-tender.",
                "Season lightly with approved herbs or lemon juice for easy enjoyment.",
            ],
            prep_time_minutes=10,
            serving_size="1 light bowl (~120–150g)",
            texture_category=tex,
            chewing_suitability_explanation=f"Gentle {TEXTURE_LABELS[tex]} texture ideal between meals without sticking under dentures.",
            suitable_alternatives=["Stewed pear mash", "Soft mashed sweet potato with mild cumin"],
        ),
        GeminiMealCandidate(
            meal_slot="dinner",
            meal_name=d_name[:160],
            ingredients=d_ings,
            instructions=[
                "Simmer grain, protein, and finely diced vegetables together with extra water until soft.",
                "Mash lightly to a cohesive comforting consistency and finish with warm oil.",
                "Rinse mouth and dentures gently after dinner before bedtime care.",
            ],
            prep_time_minutes=min(ctx.preferred_prep_minutes, 25),
            serving_size="1 light evening bowl (~300g)",
            texture_category=tex,
            chewing_suitability_explanation=f"Light, cohesive {prep_word} evening meal eases chewing fatigue at the end of the day.",
            suitable_alternatives=["Soft pumpkin soup with cooked masoor dal", "Soft scrambled eggs/tofu with rice porridge"],
        ),
    ]

    return validate_day_plan_payload(GeminiDayPlanPayload(day_index=day_index, meals=candidates), food_map, ctx)
