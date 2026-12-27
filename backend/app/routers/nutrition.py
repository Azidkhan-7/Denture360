"""Nutrition & AI Meal Planner API — Phase 1 (patient-owned, verified food-DB backed).

Authorization & privacy:
- Owner derived strictly from JWT (`get_current_user` -> `get_patient_for_user`).
- Never trusts client-supplied `user_id` or `patient_id`.
- Never logs API keys, raw allergies, medical notes, or patient PII.
- Every meal plan explicitly labels `generation_source` (`gemini` vs `validated_composer`)
  and `review_status` (`ai_draft` vs `needs_clinical_review`) — NEVER claims doctor-approved.
"""

from __future__ import annotations

from datetime import date, datetime, timedelta, timezone
import hashlib
import json
from typing import Any, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from sqlalchemy import desc
from sqlalchemy.orm import Session, joinedload

from app.database import get_db
from app.models import (
    Denture,
    FoodItem,
    MealPlan,
    MealPlanItem,
    NutritionGenerationLog,
    NutritionProfile,
    Patient,
    User,
)
from app.schemas.nutrition import (
    GeneratePlanRequest,
    NutritionProfileUpdate,
    RegeneratePlanRequest,
)
from app.services.audit import record_audit_log
from app.services.food_catalog import get_verified_food_map, list_catalog_foods
from app.services.gemini_nutrition import (
    GeminiUnavailableError,
    NutritionValidationError,
    generate_validated_day_with_gemini,
)
from app.services.nutrition_safety import (
    MEAL_SLOTS,
    PatientSafetyContext,
    TEXTURE_LABELS,
    build_safety_context,
    compose_validated_day,
    compute_age_years,
    get_eligible_foods,
)
from app.services.permissions import client_ip, get_current_user, get_patient_for_user

router = APIRouter(prefix="/nutrition", tags=["Nutrition & Meal Planner"])

_DAILY_GEMINI_PLAN_LIMIT = 15


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def _json_list(raw: Optional[str]) -> list[str]:
    if not raw:
        return []
    try:
        val = json.loads(raw)
        return val if isinstance(val, list) else []
    except (ValueError, TypeError):
        return []


def _json_dict(raw: Optional[str]) -> dict[str, str]:
    if not raw:
        return {}
    try:
        val = json.loads(raw)
        return val if isinstance(val, dict) else {}
    except (ValueError, TypeError):
        return {}


def _get_or_create_profile(db: Session, patient: Patient) -> tuple[NutritionProfile, bool]:
    existing = db.query(NutritionProfile).filter(NutritionProfile.patient_id == patient.id).first()
    if existing:
        return existing, False
    profile = NutritionProfile(patient_id=patient.id, user_id=patient.user_id)
    db.add(profile)
    db.commit()
    db.refresh(profile)
    return profile, True


def _serialize_profile(
    db: Session,
    user: User,
    patient: Patient,
    profile: NutritionProfile,
    ctx: PatientSafetyContext,
    is_new_default: bool = False,
) -> dict[str, Any]:
    dentures = (
        db.query(Denture)
        .filter(Denture.patient_id == patient.id)
        .order_by(desc(Denture.created_at))
        .all()
    )
    onboarding_complete = bool(
        not is_new_default
        and profile.nutrition_consent_given
        and (profile.height_cm is not None or profile.weight_kg is not None or profile.denture_stage)
    )
    return {
        "id": profile.id,
        "patient_id": patient.id,
        "onboarding_complete": onboarding_complete,
        # Reused existing identity / clinical fields (read-only view, not duplicated)
        "existing_patient": {
            "full_name": user.full_name,
            "age_years": compute_age_years(patient.date_of_birth),
            "date_of_birth": patient.date_of_birth.isoformat() if patient.date_of_birth else None,
            "gender": patient.gender,
            "allergies_text": patient.allergies,
            "has_assigned_doctor": bool(patient.assigned_doctor_id),
            "dentures": [
                {
                    "id": d.id,
                    "label": d.label,
                    "denture_type": d.denture_type,
                    "arch": d.arch,
                    "fitting_date": d.fitting_date.isoformat() if d.fitting_date else None,
                    "status": d.status,
                }
                for d in dentures
            ],
        },
        # Editable nutrition profile fields
        "has_implant_supported": profile.has_implant_supported,
        "denture_stage": profile.denture_stage,
        "chewing_comfort": profile.chewing_comfort,
        "food_discomfort": profile.food_discomfort,
        "swallowing_difficulty": profile.swallowing_difficulty,
        "food_tolerance_notes": profile.food_tolerance_notes,
        "clinician_max_texture": profile.clinician_max_texture,
        "dietary_pattern": profile.dietary_pattern,
        "jain_preference": profile.jain_preference,
        "preferred_cuisines": _json_list(profile.preferred_cuisines_json),
        "food_dislikes": _json_list(profile.food_dislikes_json),
        "available_ingredients": _json_list(profile.available_ingredients_json),
        "meal_prep_preference": profile.meal_prep_preference,
        "food_allergies": _json_list(profile.food_allergies_json),
        "intolerances": _json_list(profile.intolerances_json),
        "medical_flags": _json_list(profile.medical_flags_json),
        "clinician_restrictions": profile.clinician_restrictions,
        "nutrition_consent_given": profile.nutrition_consent_given,
        "share_with_caregiver": profile.share_with_caregiver,
        "height_cm": profile.height_cm,
        "weight_kg": profile.weight_kg,
        "activity_level": profile.activity_level,
        "nutritional_goal": profile.nutritional_goal,
        "meals_per_day": profile.meals_per_day,
        "budget_tier": profile.budget_tier,
        "weekly_budget_amount": profile.weekly_budget_amount,
        "cooking_ability": profile.cooking_ability,
        "cooking_equipment": _json_list(profile.cooking_equipment_json),
        "preferred_prep_minutes": profile.preferred_prep_minutes,
        "meal_schedule": _json_dict(profile.meal_schedule_json),
        "local_food_notes": profile.local_food_notes,
        # Computed safety & texture guidance
        "safety_summary": {
            "max_texture": ctx.max_texture,
            "max_texture_label": TEXTURE_LABELS[ctx.max_texture],
            "texture_rationale": ctx.texture_rationale,
            "blocked_allergens": sorted(ctx.blocked_allergens),
            "blocked_intolerances": sorted(ctx.blocked_intolerances),
            "recent_open_discomfort_count": ctx.recent_open_discomfort_count,
            "requires_clinical_review": ctx.requires_clinical_review,
            "safety_flags": ctx.safety_flags,
            "target_calories_kcal": ctx.target_calories_kcal,
            "target_protein_g": ctx.target_protein_g,
            "target_note": ctx.target_note,
        },
        "updated_at": profile.updated_at.isoformat() if profile.updated_at else None,
    }


def _serialize_meal_item(item: MealPlanItem) -> dict[str, Any]:
    return {
        "id": item.id,
        "day_index": item.day_index,
        "meal_date": item.meal_date.isoformat(),
        "meal_slot": item.meal_slot,
        "sort_order": item.sort_order,
        "meal_name": item.meal_name,
        "ingredients": _json_list(item.ingredients_json),
        "instructions": _json_list(item.instructions_json),
        "prep_time_minutes": item.prep_time_minutes,
        "serving_size": item.serving_size,
        "texture_category": item.texture_category,
        "texture_label": TEXTURE_LABELS.get(item.texture_category, item.texture_category),
        "chewing_suitability_explanation": item.chewing_suitability_explanation,
        "nutrition": {
            "calories_kcal": item.calories_kcal,
            "protein_g": item.protein_g,
            "carbs_g": item.carbs_g,
            "fat_g": item.fat_g,
            "fiber_g": item.fiber_g,
            "calcium_mg": item.calcium_mg,
            "iron_mg": item.iron_mg,
            "sodium_mg": item.sodium_mg,
            "potassium_mg": item.potassium_mg,
            "vitamin_c_mg": item.vitamin_c_mg,
            "vitamin_d_mcg": item.vitamin_d_mcg,
        },
        "allergen_warnings": _json_list(item.allergen_warnings_json),
        "suitable_alternatives": _json_list(item.alternatives_json),
        "safety_status": item.safety_status,
        "review_status": item.review_status,
    }


def _serialize_plan(plan: MealPlan) -> dict[str, Any]:
    days_map: dict[int, list[dict[str, Any]]] = {}
    for item in plan.items:
        days_map.setdefault(item.day_index, []).append(_serialize_meal_item(item))

    days = []
    for d_idx in sorted(days_map.keys()):
        meals = sorted(days_map[d_idx], key=lambda m: m["sort_order"])
        day_totals = {
            "calories_kcal": round(sum(m["nutrition"]["calories_kcal"] for m in meals), 1),
            "protein_g": round(sum(m["nutrition"]["protein_g"] for m in meals), 1),
            "carbs_g": round(sum(m["nutrition"]["carbs_g"] for m in meals), 1),
            "fat_g": round(sum(m["nutrition"]["fat_g"] for m in meals), 1),
            "fiber_g": round(sum(m["nutrition"]["fiber_g"] for m in meals), 1),
        }
        days.append({
            "day_index": d_idx,
            "meal_date": meals[0]["meal_date"] if meals else plan.plan_date.isoformat(),
            "totals": day_totals,
            "meals": meals,
        })

    return {
        "id": plan.id,
        "plan_scope": plan.plan_scope,
        "plan_date": plan.plan_date.isoformat(),
        "version_number": plan.version_number,
        "is_active": plan.is_active,
        "parent_plan_id": plan.parent_plan_id,
        "max_texture_applied": plan.max_texture_applied,
        "max_texture_label": TEXTURE_LABELS.get(plan.max_texture_applied, plan.max_texture_applied),
        "texture_rationale": plan.texture_rationale,
        "review_status": plan.review_status,
        "generation_source": plan.generation_source,
        "model_name": plan.model_name,
        "safety_flags": _json_list(plan.safety_flags_json),
        "target_calories_kcal": plan.target_calories_kcal,
        "target_protein_g": plan.target_protein_g,
        "avg_daily_nutrition": {
            "calories_kcal": plan.avg_daily_calories_kcal,
            "protein_g": plan.avg_daily_protein_g,
            "carbs_g": plan.avg_daily_carbs_g,
            "fat_g": plan.avg_daily_fat_g,
            "fiber_g": plan.avg_daily_fiber_g,
        },
        "disclaimer": plan.disclaimer,
        "days": days,
        "created_at": plan.created_at.isoformat(),
    }


def _count_gemini_generations_today(db: Session, user_id: str) -> int:
    start_of_day = _utcnow().replace(hour=0, minute=0, second=0, microsecond=0)
    return (
        db.query(NutritionGenerationLog.id)
        .filter(
            NutritionGenerationLog.user_id == user_id,
            NutritionGenerationLog.source == "gemini",
            NutritionGenerationLog.status == "success",
            NutritionGenerationLog.created_at >= start_of_day,
        )
        .count()
    )


def _request_hash(patient_id: str, scope: str, target_date: date, day_index: Optional[int], profile: NutritionProfile) -> str:
    payload = f"{patient_id}|{scope}|{target_date.isoformat()}|{day_index}|{profile.updated_at}"
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def _create_plan_record(
    db: Session,
    *,
    patient: Patient,
    profile: NutritionProfile,
    ctx: PatientSafetyContext,
    scope: str,
    start_date: date,
    day_meals_by_index: dict[int, list[dict[str, Any]]],
    gen_source: str,
    model_name: Optional[str],
    parent_plan_id: Optional[str] = None,
) -> MealPlan:
    # Deactivate prior active plan(s) of same scope while preserving version history!
    prior_plans = (
        db.query(MealPlan)
        .filter(
            MealPlan.patient_id == patient.id,
            MealPlan.plan_scope == scope,
        )
        .order_by(desc(MealPlan.version_number))
        .all()
    )
    next_version = (prior_plans[0].version_number + 1) if prior_plans else 1
    for p in prior_plans:
        if p.is_active:
            p.is_active = False

    num_days = max(1, len(day_meals_by_index))
    all_meals = [m for meals in day_meals_by_index.values() for m in meals]
    avg_kcal = round(sum(m["calories_kcal"] for m in all_meals) / num_days, 1)
    avg_prot = round(sum(m["protein_g"] for m in all_meals) / num_days, 1)
    avg_carbs = round(sum(m["carbs_g"] for m in all_meals) / num_days, 1)
    avg_fat = round(sum(m["fat_g"] for m in all_meals) / num_days, 1)
    avg_fiber = round(sum(m["fiber_g"] for m in all_meals) / num_days, 1)

    review_status = "needs_clinical_review" if ctx.requires_clinical_review else "ai_draft"
    plan = MealPlan(
        patient_id=patient.id,
        user_id=patient.user_id,
        plan_scope=scope,
        plan_date=start_date,
        version_number=next_version,
        is_active=True,
        parent_plan_id=parent_plan_id,
        max_texture_applied=ctx.max_texture,
        texture_rationale=ctx.texture_rationale,
        review_status=review_status,
        generation_source=gen_source,
        model_name=model_name,
        safety_flags_json=json.dumps(ctx.safety_flags),
        target_calories_kcal=ctx.target_calories_kcal,
        target_protein_g=ctx.target_protein_g,
        avg_daily_calories_kcal=avg_kcal,
        avg_daily_protein_g=avg_prot,
        avg_daily_carbs_g=avg_carbs,
        avg_daily_fat_g=avg_fat,
        avg_daily_fiber_g=avg_fiber,
    )
    db.add(plan)
    db.flush()

    for d_idx in sorted(day_meals_by_index.keys()):
        meal_date = start_date + timedelta(days=d_idx)
        for meal in day_meals_by_index[d_idx]:
            sort_ord = MEAL_SLOTS.index(meal["meal_slot"]) if meal["meal_slot"] in MEAL_SLOTS else 0
            db.add(
                MealPlanItem(
                    meal_plan_id=plan.id,
                    day_index=d_idx,
                    meal_date=meal_date,
                    meal_slot=meal["meal_slot"],
                    sort_order=sort_ord,
                    meal_name=meal["meal_name"],
                    ingredients_json=json.dumps(meal["ingredients"]),
                    instructions_json=json.dumps(meal["instructions"]),
                    prep_time_minutes=meal["prep_time_minutes"],
                    serving_size=meal["serving_size"],
                    texture_category=meal["texture_category"],
                    chewing_suitability_explanation=meal["chewing_suitability_explanation"],
                    calories_kcal=meal["calories_kcal"],
                    protein_g=meal["protein_g"],
                    carbs_g=meal["carbs_g"],
                    fat_g=meal["fat_g"],
                    fiber_g=meal["fiber_g"],
                    calcium_mg=meal["calcium_mg"],
                    iron_mg=meal["iron_mg"],
                    sodium_mg=meal["sodium_mg"],
                    potassium_mg=meal["potassium_mg"],
                    vitamin_c_mg=meal["vitamin_c_mg"],
                    vitamin_d_mcg=meal["vitamin_d_mcg"],
                    allergen_warnings_json=json.dumps(meal["allergen_warnings"]),
                    alternatives_json=json.dumps(meal["suitable_alternatives"]),
                    safety_status=meal["safety_status"],
                    review_status="ai_generated",
                )
            )
    db.commit()
    return (
        db.query(MealPlan)
        .options(joinedload(MealPlan.items))
        .filter(MealPlan.id == plan.id)
        .first()
    )


def _generate_day_safe(
    db: Session,
    *,
    user: User,
    ctx: PatientSafetyContext,
    eligible: list[FoodItem],
    food_map: dict[str, FoodItem],
    day_index: int,
    avoid_meal_names: list[str],
    allow_composer_fallback: bool,
    gemini_allowed: bool,
    version_salt: int = 0,
) -> tuple[list[dict[str, Any]], str, Optional[str], Optional[str]]:
    """Returns (meals, source, model_name, fallback_reason)."""
    if gemini_allowed:
        try:
            meals, model_name = generate_validated_day_with_gemini(
                ctx, eligible, food_map, day_index, avoid_meal_names=avoid_meal_names
            )
            return meals, "gemini", model_name, None
        except NutritionValidationError as exc:
            db.add(
                NutritionGenerationLog(
                    user_id=user.id,
                    generation_type="day",
                    status="validation_failed",
                    source="gemini",
                    error_code=f"violations:{len(exc.violations)}",
                )
            )
            db.commit()
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                detail={
                    "message": "AI meal suggestions failed safety or allergy validation and were rejected.",
                    "violations": exc.violations[:8],
                },
            )
        except GeminiUnavailableError as exc:
            if not allow_composer_fallback:
                raise HTTPException(
                    status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                    detail="AI meal generation is temporarily unavailable. Please retry shortly.",
                )
            fallback_reason = str(exc)
    else:
        if not allow_composer_fallback:
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail=f"Daily AI generation limit ({_DAILY_GEMINI_PLAN_LIMIT}) reached. Try again tomorrow.",
            )
        fallback_reason = "Daily AI generation limit reached."

    meals, errs = compose_validated_day(
        eligible,
        food_map,
        ctx,
        day_index,
        version_salt=version_salt,
        avoid_meal_names=avoid_meal_names,
    )
    if errs or not meals:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail={
                "message": "Unable to build a safe meal plan with the current combined restrictions. Please review your exclusions with a dietitian.",
                "violations": errs[:8],
            },
        )
    return meals, "validated_composer", None, fallback_reason


# ---------------------------------------------------------------------------
# Endpoints
# ---------------------------------------------------------------------------

@router.get("/profile")
def get_nutrition_profile(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    patient = get_patient_for_user(db, current_user)
    profile, is_new = _get_or_create_profile(db, patient)
    ctx = build_safety_context(db, patient, profile)
    return _serialize_profile(db, current_user, patient, profile, ctx, is_new_default=is_new)


@router.put("/profile")
def update_nutrition_profile(
    payload: NutritionProfileUpdate,
    request: Request,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    patient = get_patient_for_user(db, current_user)
    profile, _ = _get_or_create_profile(db, patient)

    scalar_fields = [
        "has_implant_supported", "denture_stage", "chewing_comfort", "food_discomfort",
        "swallowing_difficulty", "food_tolerance_notes", "dietary_pattern", "jain_preference",
        "meal_prep_preference", "clinician_restrictions", "nutrition_consent_given",
        "share_with_caregiver", "height_cm", "weight_kg", "activity_level",
        "nutritional_goal", "meals_per_day", "budget_tier", "weekly_budget_amount",
        "cooking_ability", "preferred_prep_minutes", "local_food_notes",
    ]
    for field in scalar_fields:
        val = getattr(payload, field)
        if val is not None:
            setattr(profile, field, val)

    json_list_fields = {
        "preferred_cuisines": "preferred_cuisines_json",
        "food_dislikes": "food_dislikes_json",
        "available_ingredients": "available_ingredients_json",
        "food_allergies": "food_allergies_json",
        "intolerances": "intolerances_json",
        "medical_flags": "medical_flags_json",
        "cooking_equipment": "cooking_equipment_json",
    }
    for req_field, col_name in json_list_fields.items():
        val = getattr(payload, req_field)
        if val is not None:
            cleaned = [s.strip() for s in val if s and s.strip()]
            setattr(profile, col_name, json.dumps(cleaned))

    if payload.meal_schedule is not None:
        profile.meal_schedule_json = json.dumps(payload.meal_schedule)

    # Record metadata-only audit entry (no raw medical/allergy strings)
    record_audit_log(
        db,
        action="nutrition.profile_updated",
        entity_type="nutrition_profile",
        actor_user_id=current_user.id,
        entity_id=profile.id,
        details={"dietary_pattern": profile.dietary_pattern, "denture_stage": profile.denture_stage},
        ip_address=client_ip(request),
    )
    db.commit()
    db.refresh(profile)
    ctx = build_safety_context(db, patient, profile)
    return _serialize_profile(db, current_user, patient, profile, ctx)


@router.get("/foods")
def browse_verified_foods(
    search: Optional[str] = Query(default=None, max_length=80),
    category: Optional[str] = Query(default=None, max_length=40),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    rows = list_catalog_foods(db, search=search, category=category)
    return [
        {
            "food_key": f.food_key,
            "name": f.name,
            "category": f.category,
            "dietary_tags": _json_list(f.dietary_tags_json),
            "allergens": _json_list(f.allergens_json),
            "intolerances": _json_list(f.intolerances_json),
            "default_texture": f.default_texture,
            "cookable_min_texture": f.cookable_min_texture,
            "typical_serving_g": f.typical_serving_g,
            "household_unit": f.household_unit,
            "cost_tier": f.cost_tier,
            "source_reference": f.source_reference,
            "nutrition_per_100g": (
                {
                    "calories_kcal": f.nutrition.calories_kcal,
                    "protein_g": f.nutrition.protein_g,
                    "carbs_g": f.nutrition.carbs_g,
                    "fat_g": f.nutrition.fat_g,
                    "fiber_g": f.nutrition.fiber_g,
                    "calcium_mg": f.nutrition.calcium_mg,
                    "iron_mg": f.nutrition.iron_mg,
                    "sodium_mg": f.nutrition.sodium_mg,
                    "potassium_mg": f.nutrition.potassium_mg,
                    "vitamin_c_mg": f.nutrition.vitamin_c_mg,
                    "vitamin_d_mcg": f.nutrition.vitamin_d_mcg,
                }
                if f.nutrition
                else None
            ),
        }
        for f in rows
    ]


@router.get("/dashboard")
def get_nutrition_dashboard(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    patient = get_patient_for_user(db, current_user)
    profile, is_new = _get_or_create_profile(db, patient)
    ctx = build_safety_context(db, patient, profile)
    food_map = get_verified_food_map(db)

    active_daily = (
        db.query(MealPlan)
        .options(joinedload(MealPlan.items))
        .filter(
            MealPlan.patient_id == patient.id,
            MealPlan.plan_scope == "daily",
            MealPlan.is_active.is_(True),
        )
        .order_by(desc(MealPlan.created_at))
        .first()
    )
    active_weekly = (
        db.query(MealPlan)
        .options(joinedload(MealPlan.items))
        .filter(
            MealPlan.patient_id == patient.id,
            MealPlan.plan_scope == "weekly",
            MealPlan.is_active.is_(True),
        )
        .order_by(desc(MealPlan.created_at))
        .first()
    )
    version_count = db.query(MealPlan.id).filter(MealPlan.patient_id == patient.id).count()

    from app.config import get_settings
    gemini_configured = bool((get_settings().GEMINI_API_KEY or "").strip())

    return {
        "greeting_name": current_user.full_name.split()[0] if current_user.full_name else "Friend",
        "gemini_configured": gemini_configured,
        "food_catalog_count": len(food_map),
        "daily_ai_used": _count_gemini_generations_today(db, current_user.id),
        "daily_ai_limit": _DAILY_GEMINI_PLAN_LIMIT,
        "total_plan_versions": version_count,
        "profile": _serialize_profile(db, current_user, patient, profile, ctx, is_new_default=is_new),
        "active_daily_plan": _serialize_plan(active_daily) if active_daily else None,
        "active_weekly_plan": _serialize_plan(active_weekly) if active_weekly else None,
    }


@router.post("/plans/generate", status_code=status.HTTP_201_CREATED)
def generate_meal_plan(
    payload: GeneratePlanRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    patient = get_patient_for_user(db, current_user)
    profile, _ = _get_or_create_profile(db, patient)
    ctx = build_safety_context(db, patient, profile)
    food_map = get_verified_food_map(db)

    if not food_map:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Verified food composition catalog is not loaded yet. Please contact the administrator.",
        )

    eligible = get_eligible_foods(db, food_map, ctx)
    if len(eligible) < 5:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="Too few verified foods match your combined dietary restrictions and texture ceiling. Please consult a dietitian.",
        )

    start_date = payload.plan_date or date.today()
    num_days = 7 if payload.plan_scope == "weekly" else 1
    req_hash = _request_hash(patient.id, payload.plan_scope, start_date, None, profile)

    used_today = _count_gemini_generations_today(db, current_user.id)
    gemini_allowed = used_today < _DAILY_GEMINI_PLAN_LIMIT

    day_meals_by_index: dict[int, list[dict[str, Any]]] = {}
    avoid_names: list[str] = []
    sources_used: set[str] = set()
    model_used: Optional[str] = None
    fallback_notice: Optional[str] = None

    for d_idx in range(num_days):
        meals, src, m_name, fb_reason = _generate_day_safe(
            db,
            user=current_user,
            ctx=ctx,
            eligible=eligible,
            food_map=food_map,
            day_index=d_idx,
            avoid_meal_names=avoid_names,
            allow_composer_fallback=payload.use_ai_fallback_composer,
            gemini_allowed=gemini_allowed,
        )
        day_meals_by_index[d_idx] = meals
        avoid_names.extend(m["meal_name"] for m in meals)
        sources_used.add(src)
        if m_name:
            model_used = m_name
        if fb_reason and not fallback_notice:
            fallback_notice = fb_reason
        if src == "validated_composer":
            gemini_allowed = False  # don't hammer unavailable API 7 times

    final_source = "gemini" if sources_used == {"gemini"} else "validated_composer"
    plan = _create_plan_record(
        db,
        patient=patient,
        profile=profile,
        ctx=ctx,
        scope=payload.plan_scope,
        start_date=start_date,
        day_meals_by_index=day_meals_by_index,
        gen_source=final_source,
        model_name=model_used,
    )
    db.add(
        NutritionGenerationLog(
            user_id=current_user.id,
            request_hash=req_hash,
            generation_type=payload.plan_scope,
            status="success",
            source=final_source,
            model_name=model_used,
            error_code="fallback_used" if fallback_notice else None,
        )
    )
    db.commit()

    return {
        "plan": _serialize_plan(plan),
        "fallback_notice": fallback_notice,
    }


@router.get("/plans/today")
def get_today_plan(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    patient = get_patient_for_user(db, current_user)
    plan = (
        db.query(MealPlan)
        .options(joinedload(MealPlan.items))
        .filter(
            MealPlan.patient_id == patient.id,
            MealPlan.plan_scope == "daily",
            MealPlan.is_active.is_(True),
        )
        .order_by(desc(MealPlan.created_at))
        .first()
    )
    return {"plan": _serialize_plan(plan) if plan else None}


@router.get("/plans/weekly")
def get_weekly_plan(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    patient = get_patient_for_user(db, current_user)
    plan = (
        db.query(MealPlan)
        .options(joinedload(MealPlan.items))
        .filter(
            MealPlan.patient_id == patient.id,
            MealPlan.plan_scope == "weekly",
            MealPlan.is_active.is_(True),
        )
        .order_by(desc(MealPlan.created_at))
        .first()
    )
    return {"plan": _serialize_plan(plan) if plan else None}


@router.get("/plans/versions")
def list_plan_versions(
    plan_scope: Optional[str] = Query(default=None),
    limit: int = Query(default=25, ge=1, le=60),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    patient = get_patient_for_user(db, current_user)
    q = db.query(MealPlan).filter(MealPlan.patient_id == patient.id)
    if plan_scope in ("daily", "weekly"):
        q = q.filter(MealPlan.plan_scope == plan_scope)
    rows = q.order_by(desc(MealPlan.created_at)).limit(limit).all()
    return [
        {
            "id": p.id,
            "plan_scope": p.plan_scope,
            "plan_date": p.plan_date.isoformat(),
            "version_number": p.version_number,
            "is_active": p.is_active,
            "review_status": p.review_status,
            "generation_source": p.generation_source,
            "max_texture_applied": p.max_texture_applied,
            "avg_daily_calories_kcal": p.avg_daily_calories_kcal,
            "avg_daily_protein_g": p.avg_daily_protein_g,
            "created_at": p.created_at.isoformat(),
        }
        for p in rows
    ]


@router.get("/plans/{plan_id}")
def get_plan_by_id(
    plan_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    patient = get_patient_for_user(db, current_user)
    plan = (
        db.query(MealPlan)
        .options(joinedload(MealPlan.items))
        .filter(MealPlan.id == plan_id, MealPlan.patient_id == patient.id)
        .first()
    )
    if not plan:
        raise HTTPException(status_code=404, detail="Meal plan not found.")
    return {"plan": _serialize_plan(plan)}


@router.post("/plans/{plan_id}/regenerate", status_code=status.HTTP_201_CREATED)
def regenerate_meal_plan(
    plan_id: str,
    payload: RegeneratePlanRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    patient = get_patient_for_user(db, current_user)
    existing = (
        db.query(MealPlan)
        .options(joinedload(MealPlan.items))
        .filter(MealPlan.id == plan_id, MealPlan.patient_id == patient.id)
        .first()
    )
    if not existing:
        raise HTTPException(status_code=404, detail="Meal plan not found.")

    profile, _ = _get_or_create_profile(db, patient)
    ctx = build_safety_context(db, patient, profile)
    food_map = get_verified_food_map(db)
    if not food_map:
        raise HTTPException(status_code=503, detail="Verified food catalog is not loaded.")
    eligible = get_eligible_foods(db, food_map, ctx)

    scope = payload.plan_scope or existing.plan_scope
    num_days = 7 if scope == "weekly" else 1
    used_today = _count_gemini_generations_today(db, current_user.id)
    gemini_allowed = used_today < _DAILY_GEMINI_PLAN_LIMIT

    day_meals_by_index: dict[int, list[dict[str, Any]]] = {}
    fallback_notice: Optional[str] = None
    model_used: Optional[str] = existing.model_name
    sources_used: set[str] = set()

    if payload.day_index is not None and existing.plan_scope == "weekly":
        # Preserve all other 6 days unchanged, regenerate ONLY requested day_index!
        for item in existing.items:
            if item.day_index != payload.day_index:
                day_meals_by_index.setdefault(item.day_index, []).append({
                    "meal_slot": item.meal_slot,
                    "meal_name": item.meal_name,
                    "ingredients": _json_list(item.ingredients_json),
                    "instructions": _json_list(item.instructions_json),
                    "prep_time_minutes": item.prep_time_minutes,
                    "serving_size": item.serving_size,
                    "texture_category": item.texture_category,
                    "chewing_suitability_explanation": item.chewing_suitability_explanation,
                    "calories_kcal": item.calories_kcal,
                    "protein_g": item.protein_g,
                    "carbs_g": item.carbs_g,
                    "fat_g": item.fat_g,
                    "fiber_g": item.fiber_g,
                    "calcium_mg": item.calcium_mg,
                    "iron_mg": item.iron_mg,
                    "sodium_mg": item.sodium_mg,
                    "potassium_mg": item.potassium_mg,
                    "vitamin_c_mg": item.vitamin_c_mg,
                    "vitamin_d_mcg": item.vitamin_d_mcg,
                    "allergen_warnings": _json_list(item.allergen_warnings_json),
                    "suitable_alternatives": _json_list(item.alternatives_json),
                    "safety_status": item.safety_status,
                })
        avoid = [m["meal_name"] for meals in day_meals_by_index.values() for m in meals]
        # Include the replaced day's prior meal names so regeneration actively picks fresh options
        prior_day_meals = [item.meal_name for item in existing.items if item.day_index == payload.day_index]
        avoid.extend(prior_day_meals)
        new_meals, src, m_name, fb_reason = _generate_day_safe(
            db,
            user=current_user,
            ctx=ctx,
            eligible=eligible,
            food_map=food_map,
            day_index=payload.day_index,
            avoid_meal_names=avoid,
            allow_composer_fallback=payload.use_ai_fallback_composer,
            gemini_allowed=gemini_allowed,
            version_salt=existing.version_number,
        )
        day_meals_by_index[payload.day_index] = new_meals
        sources_used.add(src)
        if m_name:
            model_used = m_name
        fallback_notice = fb_reason
    else:
        avoid = [item.meal_name for item in existing.items]
        for d_idx in range(num_days):
            new_meals, src, m_name, fb_reason = _generate_day_safe(
                db,
                user=current_user,
                ctx=ctx,
                eligible=eligible,
                food_map=food_map,
                day_index=d_idx,
                avoid_meal_names=avoid,
                allow_composer_fallback=payload.use_ai_fallback_composer,
                gemini_allowed=gemini_allowed,
                version_salt=existing.version_number,
            )
            day_meals_by_index[d_idx] = new_meals
            avoid.extend(m["meal_name"] for m in new_meals)
            sources_used.add(src)
            if m_name:
                model_used = m_name
            if fb_reason and not fallback_notice:
                fallback_notice = fb_reason
            if src == "validated_composer":
                gemini_allowed = False

    final_source = "gemini" if sources_used == {"gemini"} else "validated_composer"
    plan = _create_plan_record(
        db,
        patient=patient,
        profile=profile,
        ctx=ctx,
        scope=scope,
        start_date=existing.plan_date,
        day_meals_by_index=day_meals_by_index,
        gen_source=final_source,
        model_name=model_used,
        parent_plan_id=existing.id,
    )
    db.add(
        NutritionGenerationLog(
            user_id=current_user.id,
            generation_type="regenerate",
            status="success",
            source=final_source,
            model_name=model_used,
            error_code="fallback_used" if fallback_notice else None,
        )
    )
    db.commit()
    return {"plan": _serialize_plan(plan), "fallback_notice": fallback_notice}
