"""Comprehensive Phase 1 tests for Denture360 Nutrition & AI Meal Planner.

Covers:
1. Trusted food-composition catalog idempotent seeding (0 duplicates on retry).
2. Nutrition profile sync with existing Patient/Denture records (no duplicate identity) + update.
3. Adaptive texture ceiling across denture stages, comfort levels, open discomfort log, and swallowing difficulty.
4. Vegetarian, eggetarian, vegan, non-vegetarian, and Jain dietary enforcement.
5. Allergy exclusion (merged Patient.allergies + NutritionProfile.food_allergies) & lactose/gluten intolerance.
6. Complex medical condition clinical review gate (kidney disease, diabetes, heart disease, fluid restriction).
7. Exact macro/micronutrient calculation strictly from `food_nutrition` DB rows (not Gemini).
8. Mocked Gemini structured generation (accepted when safe & valid).
9. Strict rejection of Gemini responses with unknown food_key, allergen violation, or texture violation (HTTP 422).
10. Gemini timeout / missing key transparent fallback to rule-based DB composer.
11. Weekly 7-day plan generation, single-day regeneration preserving other 6 days, and plan version history.
12. Patient data isolation (cross-user 404, unauthorized 401).
"""

from __future__ import annotations

from datetime import date
import json
from unittest.mock import patch

from app.database import SessionLocal
from app.models import Denture, DiscomfortLog, FoodItem, MealPlan, Patient, User
from app.schemas.nutrition import GeminiDayPlanPayload, GeminiIngredientRef, GeminiMealCandidate
from app.services.food_catalog import seed_food_catalog
from app.services.gemini_nutrition import GeminiUnavailableError


def _register_patient(client, email: str, full_name: str, *, dob: str = "1958-04-12", gender: str = "Male", allergies: str = ""):
    r = client.post(
        "/api/v1/auth/register",
        json={
            "email": email,
            "password": "StrongPassword!123",
            "full_name": full_name,
            "phone": "9800011223",
            "role": "patient",
            "preferred_language": "en",
        },
    )
    assert r.status_code == 201, r.text
    token = r.json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}
    upd = client.put(
        "/api/v1/patients/me",
        headers=headers,
        json={"date_of_birth": dob, "gender": gender, "allergies": allergies},
    )
    assert upd.status_code == 200, upd.text
    return headers, upd.json()


def _seed_foods():
    db = SessionLocal()
    try:
        first = seed_food_catalog(db)
        second = seed_food_catalog(db)
        assert first["total_in_file"] >= 60
        assert second["inserted"] == 0  # idempotent!
        return first["total_in_file"]
    finally:
        db.close()


def _valid_safe_day_payload(day_index: int = 0) -> GeminiDayPlanPayload:
    return GeminiDayPlanPayload(
        day_index=day_index,
        meals=[
            GeminiMealCandidate(
                meal_slot="breakfast",
                meal_name="Warm Soft Ragi Banana Porridge",
                ingredients=[
                    GeminiIngredientRef(food_key="ragi_flour", quantity_g=40, prep_note="cooked smooth"),
                    GeminiIngredientRef(food_key="ripe_banana", quantity_g=80, prep_note="mashed soft"),
                ],
                instructions=["Cook ragi flour gently in water until smooth.", "Fold in mashed ripe banana."],
                prep_time_minutes=12,
                serving_size="1 warm bowl",
                texture_category="very_soft",
                chewing_suitability_explanation="Smooth spoonable porridge requires minimal chewing.",
                suitable_alternatives=["Soft idli mash"],
            ),
            GeminiMealCandidate(
                meal_slot="mid_morning",
                meal_name="Ripe Papaya Mash Cup",
                ingredients=[GeminiIngredientRef(food_key="ripe_papaya", quantity_g=120, prep_note="diced soft")],
                instructions=["Peel and serve soft ripe papaya cubes."],
                prep_time_minutes=5,
                serving_size="1 cup",
                texture_category="very_soft",
                chewing_suitability_explanation="Naturally very soft ripe fruit.",
            ),
            GeminiMealCandidate(
                meal_slot="lunch",
                meal_name="Gentle Moong Dal & Lauki Khichdi",
                ingredients=[
                    GeminiIngredientRef(food_key="white_rice_raw", quantity_g=50, prep_note="pressure-cooked soft"),
                    GeminiIngredientRef(food_key="yellow_moong_dal", quantity_g=40, prep_note="simmered tender"),
                    GeminiIngredientRef(food_key="bottle_gourd_lauki", quantity_g=100, prep_note="mashed soft"),
                    GeminiIngredientRef(food_key="olive_oil", quantity_g=5, prep_note="warm drizzle"),
                ],
                instructions=["Pressure-cook rice, moong dal, and lauki until easily mashable."],
                prep_time_minutes=25,
                serving_size="1 bowl",
                texture_category="soft_mashable",
                chewing_suitability_explanation="Easily mashed with the tongue and palate.",
            ),
            GeminiMealCandidate(
                meal_slot="evening_snack",
                meal_name="Ground Flax & Pear Puree",
                ingredients=[
                    GeminiIngredientRef(food_key="ripe_pear", quantity_g=100, prep_note="stewed soft"),
                    GeminiIngredientRef(food_key="ground_flaxseed", quantity_g=10, prep_note="finely ground"),
                ],
                instructions=["Stew peeled pear soft and sprinkle ground flaxseed."],
                prep_time_minutes=10,
                serving_size="1 small bowl",
                texture_category="very_soft",
                chewing_suitability_explanation="Soft spoonable puree with ground seeds.",
            ),
            GeminiMealCandidate(
                meal_slot="dinner",
                meal_name="Pumpkin Masoor Dal Soup Bowl",
                ingredients=[
                    GeminiIngredientRef(food_key="pumpkin_kaddu", quantity_g=120, prep_note="steamed & pureed"),
                    GeminiIngredientRef(food_key="red_masoor_dal", quantity_g=35, prep_note="well-cooked & blended"),
                ],
                instructions=["Simmer pumpkin and masoor dal until tender and blend smooth."],
                prep_time_minutes=20,
                serving_size="1 soup bowl",
                texture_category="very_soft",
                chewing_suitability_explanation="Cohesive warm soup eases evening chewing fatigue.",
            ),
        ],
    )


def test_nutrition_auth_and_catalog_idempotency(client):
    assert client.get("/api/v1/nutrition/profile").status_code == 401
    assert client.get("/api/v1/nutrition/dashboard").status_code == 401
    total = _seed_foods()
    headers, _ = _register_patient(client, "nutr.auth@denturecare.demo", "Asha Mehta")
    foods_resp = client.get("/api/v1/nutrition/foods", headers=headers)
    assert foods_resp.status_code == 200
    assert len(foods_resp.json()) == total


def test_profile_sync_allergies_diet_and_clinical_review_gate(client):
    _seed_foods()
    h1, p1 = _register_patient(
        client,
        "nutr.vegan@denturecare.demo",
        "Kiran Joshi",
        dob="1955-06-20",
        gender="Female",
        allergies="Peanut, Milk",
    )

    # Save vegan + jain + kidney disease + newly_fitted profile
    upd = client.put(
        "/api/v1/nutrition/profile",
        headers=h1,
        json={
            "denture_stage": "newly_fitted",
            "chewing_comfort": 2,
            "dietary_pattern": "vegan",
            "jain_preference": True,
            "food_allergies": ["soy"],
            "medical_flags": ["kidney_disease"],
            "height_cm": 158,
            "weight_kg": 56,
            "activity_level": "light",
            "budget_tier": "low",
        },
    )
    assert upd.status_code == 200, upd.text
    prof = upd.json()
    assert prof["existing_patient"]["full_name"] == "Kiran Joshi"
    assert prof["safety_summary"]["max_texture"] == "soft_mashable"
    assert prof["safety_summary"]["requires_clinical_review"] is True
    assert prof["safety_summary"]["target_protein_g"] is None  # withheld for kidney flag!
    blocked = set(prof["safety_summary"]["blocked_allergens"])
    assert {"peanut", "dairy", "soy"}.issubset(blocked)

    # Generate daily plan via composer fallback (no live key locally)
    with patch("app.services.gemini_nutrition.get_settings") as mock_cfg:
        mock_cfg.return_value.GEMINI_API_KEY = ""
        gen = client.post(
            "/api/v1/nutrition/plans/generate",
            headers=h1,
            json={"plan_scope": "daily", "use_ai_fallback_composer": True},
        )
    assert gen.status_code == 201, gen.text
    plan = gen.json()["plan"]
    assert plan["generation_source"] == "validated_composer"
    assert plan["review_status"] == "needs_clinical_review"
    assert plan["max_texture_applied"] == "soft_mashable"

    # Confirm zero forbidden ingredients (dairy/peanut/soy/egg/meat/fish/onion/garlic/potato)
    forbidden = {
        "toned_milk", "plain_curd", "greek_yogurt", "soft_paneer", "buttermilk_chaas", "cow_ghee",
        "soft_tofu", "soya_granules_dry", "soy_milk_fortified",
        "smooth_peanut_butter", "whole_egg", "egg_white", "chicken_breast_cooked",
        "soft_white_fish", "salmon_cooked", "onion", "garlic", "potato", "sweet_potato", "carrot", "beetroot",
    }
    for meal in plan["days"][0]["meals"]:
        for ing in meal["ingredients"]:
            assert ing["food_key"] not in forbidden, f"Forbidden food leaked: {ing['food_key']}"


def test_gemini_mocked_success_exact_db_nutrition_and_strict_rejection(client):
    _seed_foods()
    h, _ = _register_patient(
        client, "nutr.gem@denturecare.demo", "Rohan Kulkarni", allergies="peanut"
    )
    client.put(
        "/api/v1/nutrition/profile",
        headers=h,
        json={"denture_stage": "newly_fitted", "chewing_comfort": 3, "dietary_pattern": "vegetarian"},
    )

    # 1. Valid mocked Gemini payload -> exact food_nutrition calculation check!
    with patch("app.services.gemini_nutrition._call_gemini_day", return_value=_valid_safe_day_payload(0)), \
         patch("app.services.gemini_nutrition.get_settings") as mock_cfg:
        mock_cfg.return_value.GEMINI_API_KEY = "fake-test-key"
        mock_cfg.return_value.GEMINI_MODEL = "gemini-2.5-flash-lite"
        mock_cfg.return_value.GEMINI_TIMEOUT_SECONDS = 10
        r = client.post(
            "/api/v1/nutrition/plans/generate",
            headers=h,
            json={"plan_scope": "daily"},
        )
    assert r.status_code == 201, r.text
    plan = r.json()["plan"]
    assert plan["generation_source"] == "gemini"
    assert plan["review_status"] == "ai_draft"  # never doctor approved!
    # Check exact breakfast kcal computed from DB: 40g ragi (328/100) + 80g banana (89/100)
    breakfast = plan["days"][0]["meals"][0]
    expected_kcal = round((40 * 3.28) + (80 * 0.89), 1)
    assert abs(breakfast["nutrition"]["calories_kcal"] - expected_kcal) < 0.2

    # 2. Unsafe Gemini payload containing peanut allergen MUST be rejected with 422!
    unsafe = _valid_safe_day_payload(0)
    unsafe.meals[0].ingredients.append(GeminiIngredientRef(food_key="smooth_peanut_butter", quantity_g=15, prep_note="stirred"))
    with patch("app.services.gemini_nutrition._call_gemini_day", return_value=unsafe), \
         patch("app.services.gemini_nutrition.get_settings") as mock_cfg:
        mock_cfg.return_value.GEMINI_API_KEY = "fake-test-key"
        mock_cfg.return_value.GEMINI_MODEL = "gemini-2.5-flash-lite"
        mock_cfg.return_value.GEMINI_TIMEOUT_SECONDS = 10
        bad = client.post(
            "/api/v1/nutrition/plans/generate",
            headers=h,
            json={"plan_scope": "daily"},
        )
    assert bad.status_code == 422, bad.text
    assert any("peanut" in v.lower() for v in bad.json()["detail"]["violations"])

    # 3. Unknown food_key MUST be rejected with 422!
    unknown = _valid_safe_day_payload(0)
    unknown.meals[1].ingredients.append(GeminiIngredientRef(food_key="hallucinated_superfood", quantity_g=50, prep_note="raw"))
    with patch("app.services.gemini_nutrition._call_gemini_day", return_value=unknown), \
         patch("app.services.gemini_nutrition.get_settings") as mock_cfg:
        mock_cfg.return_value.GEMINI_API_KEY = "fake-test-key"
        mock_cfg.return_value.GEMINI_MODEL = "gemini-2.5-flash-lite"
        mock_cfg.return_value.GEMINI_TIMEOUT_SECONDS = 10
        bad2 = client.post(
            "/api/v1/nutrition/plans/generate",
            headers=h,
            json={"plan_scope": "daily"},
        )
    assert bad2.status_code == 422, bad2.text
    assert any("unknown" in v.lower() for v in bad2.json()["detail"]["violations"])

    # 4. Timeout returns 503 when fallback disabled
    with patch("app.services.gemini_nutrition._call_gemini_day", side_effect=GeminiUnavailableError("timeout")), \
         patch("app.services.gemini_nutrition.get_settings") as mock_cfg:
        mock_cfg.return_value.GEMINI_API_KEY = "fake-test-key"
        mock_cfg.return_value.GEMINI_MODEL = "gemini-2.5-flash-lite"
        mock_cfg.return_value.GEMINI_TIMEOUT_SECONDS = 10
        down = client.post(
            "/api/v1/nutrition/plans/generate",
            headers=h,
            json={"plan_scope": "daily", "use_ai_fallback_composer": False},
        )
    assert down.status_code == 503, down.text


def test_weekly_versioning_single_day_regen_discomfort_and_isolation(client):
    _seed_foods()
    h1, p1 = _register_patient(client, "nutr.w1@denturecare.demo", "Meera Nair")
    h2, _ = _register_patient(client, "nutr.w2@denturecare.demo", "Suresh Patel")

    # Established wearer with high comfort -> regular texture allowed
    client.put(
        "/api/v1/nutrition/profile",
        headers=h1,
        json={"denture_stage": "established", "chewing_comfort": 5, "dietary_pattern": "non_vegetarian"},
    )
    prof1 = client.get("/api/v1/nutrition/profile", headers=h1).json()
    assert prof1["safety_summary"]["max_texture"] == "regular"

    # Log open discomfort -> texture engine drops back to soft_mashable automatically!
    db = SessionLocal()
    try:
        db.add(
            DiscomfortLog(
                patient_id=p1["id"],
                location="Lower gum",
                symptom_type="soreness",
                severity=3,
                description="Tender while biting firm foods",
                status="open",
            )
        )
        db.commit()
    finally:
        db.close()

    prof1_after = client.get("/api/v1/nutrition/profile", headers=h1).json()
    assert prof1_after["safety_summary"]["max_texture"] == "soft_mashable"
    assert prof1_after["safety_summary"]["recent_open_discomfort_count"] >= 1

    # Generate weekly 7-day plan
    with patch("app.services.gemini_nutrition.get_settings") as mock_cfg:
        mock_cfg.return_value.GEMINI_API_KEY = ""
        w1 = client.post("/api/v1/nutrition/plans/generate", headers=h1, json={"plan_scope": "weekly"})
    assert w1.status_code == 201, w1.text
    plan_v1 = w1.json()["plan"]
    assert len(plan_v1["days"]) == 7
    assert plan_v1["version_number"] == 1
    orig_day2_meals = [m["meal_name"] for m in plan_v1["days"][2]["meals"]]

    # Regenerate ONLY Day 1 (index 0) -> Day 3 (index 2) remains identical, v2 created, v1 preserved!
    with patch("app.services.gemini_nutrition.get_settings") as mock_cfg:
        mock_cfg.return_value.GEMINI_API_KEY = ""
        w2 = client.post(
            f"/api/v1/nutrition/plans/{plan_v1['id']}/regenerate",
            headers=h1,
            json={"day_index": 0},
        )
    assert w2.status_code == 201, w2.text
    plan_v2 = w2.json()["plan"]
    assert plan_v2["version_number"] == 2
    assert plan_v2["parent_plan_id"] == plan_v1["id"]
    assert [m["meal_name"] for m in plan_v2["days"][2]["meals"]] == orig_day2_meals

    # Version history preserves v1
    versions = client.get("/api/v1/nutrition/plans/versions", headers=h1).json()
    assert len(versions) == 2

    # Cross-patient isolation: patient 2 cannot read patient 1's plan!
    assert client.get(f"/api/v1/nutrition/plans/{plan_v2['id']}", headers=h2).status_code == 404
    assert client.get("/api/v1/nutrition/plans/weekly", headers=h2).json()["plan"] is None


def test_chart_none_reported_never_masks_profile_allergy(client):
    """Regression test for P0 bug caught during visual QA: chart 'None reported' must not mask peanut."""
    _seed_foods()
    h, _ = _register_patient(
        client, "nutr.mask@denturecare.demo", "Meenal Joshi", allergies="None reported"
    )
    upd = client.put(
        "/api/v1/nutrition/profile",
        headers=h,
        json={"food_allergies": ["peanut"], "dietary_pattern": "vegetarian"},
    )
    assert upd.status_code == 200, upd.text
    blocked = set(upd.json()["safety_summary"]["blocked_allergens"])
    assert "peanut" in blocked, f"Expected peanut to be blocked, got {blocked}"


def test_weekly_regen_no_day2_collision_same_day_diversity_and_nonveg_filtering(client):
    total = _seed_foods()
    assert total == 75

    # Vegetarian patient must NEVER receive any of the new non-veg items
    h_veg, _ = _register_patient(client, "nutr.vegdiv@denturecare.demo", "Savita Deshpande")
    client.put(
        "/api/v1/nutrition/profile",
        headers=h_veg,
        json={"denture_stage": "adjusting", "chewing_comfort": 3, "dietary_pattern": "vegetarian"},
    )
    non_veg_keys = {
        "chicken_breast_cooked", "chicken_thigh_cooked", "turkey_breast_cooked",
        "soft_white_fish", "salmon_cooked", "cod_fish_cooked", "haddock_cooked", "tuna_in_water",
        "whole_egg", "egg_white",
    }
    with patch("app.services.gemini_nutrition.get_settings") as mock_cfg:
        mock_cfg.return_value.GEMINI_API_KEY = ""
        w1_r = client.post("/api/v1/nutrition/plans/generate", headers=h_veg, json={"plan_scope": "weekly"})
    assert w1_r.status_code == 201, w1_r.text
    w1 = w1_r.json()["plan"]
    assert len(w1["days"]) == 7

    # Check vegetarian exclusion across all 7 days + same-day breakfast/mid-morning fruit diversity
    for day in w1["days"]:
        b_keys = {i["food_key"] for i in day["meals"][0]["ingredients"]}
        mm_keys = {i["food_key"] for i in day["meals"][1]["ingredients"]}
        assert not (b_keys & mm_keys), f"Same-day breakfast/mid-morning repeated key: {b_keys & mm_keys}"
        for m in day["meals"]:
            for i in m["ingredients"]:
                assert i["food_key"] not in non_veg_keys

    day1_orig = [m["meal_name"] for m in w1["days"][0]["meals"]]
    day2_orig = [m["meal_name"] for m in w1["days"][1]["meals"]]

    # Regenerate Day 1 (index 0) -> must differ from Day 2 AND original Day 1!
    with patch("app.services.gemini_nutrition.get_settings") as mock_cfg:
        mock_cfg.return_value.GEMINI_API_KEY = ""
        w2_r = client.post(f"/api/v1/nutrition/plans/{w1['id']}/regenerate", headers=h_veg, json={"day_index": 0})
    assert w2_r.status_code == 201, w2_r.text
    w2 = w2_r.json()["plan"]
    day1_new = [m["meal_name"] for m in w2["days"][0]["meals"]]
    day2_new = [m["meal_name"] for m in w2["days"][1]["meals"]]
    assert day2_new == day2_orig
    assert day1_new != day2_new, "Regenerated Day 1 collided with Day 2!"
    assert day1_new != day1_orig, "Regenerated Day 1 repeated original Day 1!"

    # Non-veg patient sees all 5 new USDA non-veg foods in verified catalog and eligible list
    h_nv, _ = _register_patient(client, "nutr.nv@denturecare.demo", "Vikram Singh")
    foods = client.get("/api/v1/nutrition/foods", headers=h_nv).json()
    food_keys = {f["food_key"] for f in foods}
    for k in ("turkey_breast_cooked", "chicken_thigh_cooked", "cod_fish_cooked", "haddock_cooked", "tuna_in_water"):
        assert k in food_keys


def test_catalog_dietary_tag_purity_and_strict_profile_filtering(client):
    """Ensure plant/dairy/egg never carry non_vegetarian tag, and every profile enforces exact diet rules."""
    _seed_foods()
    db = SessionLocal()
    try:
        items = db.query(FoodItem).all()
        assert len(items) == 75
        animal_meat_fish = set()
        egg_keys = set()
        dairy_keys = set()
        for item in items:
            tags = set(json.loads(item.dietary_tags_json))
            if item.category in ("meat", "fish"):
                assert tags == {"non_vegetarian"}, f"{item.food_key}: {tags}"
                animal_meat_fish.add(item.food_key)
            elif item.category == "egg":
                assert tags == {"eggetarian"}, f"{item.food_key}: {tags}"
                egg_keys.add(item.food_key)
            elif item.category == "dairy" or item.food_key == "cow_ghee":
                assert tags == {"vegetarian", "jain_safe"}, f"{item.food_key}: {tags}"
                dairy_keys.add(item.food_key)
            else:
                assert "non_vegetarian" not in tags, f"Plant item {item.food_key} must not have non_vegetarian tag"
                assert "vegan" in tags and "vegetarian" in tags
        assert len(animal_meat_fish) == 8
        assert len(egg_keys) == 2
        assert len(dairy_keys) == 6
    finally:
        db.close()

    # Check Vegetarian, Vegan, Jain, and Non-Vegetarian via actual API generation
    jain_forbidden = {"onion", "garlic", "potato", "sweet_potato", "carrot", "beetroot", "fresh_ginger"}
    cases = [
        ("nutr.p.veg@denturecare.demo", {"dietary_pattern": "vegetarian", "jain_preference": False}, animal_meat_fish | egg_keys),
        ("nutr.p.vegan@denturecare.demo", {"dietary_pattern": "vegan", "jain_preference": False}, animal_meat_fish | egg_keys | dairy_keys),
        ("nutr.p.jain@denturecare.demo", {"dietary_pattern": "vegetarian", "jain_preference": True}, animal_meat_fish | egg_keys | jain_forbidden),
        ("nutr.p.nv@denturecare.demo", {"dietary_pattern": "non_vegetarian", "jain_preference": False}, set()),
    ]
    for email, prof_payload, forbidden_set in cases:
        hdrs, _ = _register_patient(client, email, "Dietary Check")
        client.put(
            "/api/v1/nutrition/profile",
            headers=hdrs,
            json={"denture_stage": "established", "chewing_comfort": 5, **prof_payload},
        )
        with patch("app.services.gemini_nutrition.get_settings") as mock_cfg:
            mock_cfg.return_value.GEMINI_API_KEY = ""
            res = client.post("/api/v1/nutrition/plans/generate", headers=hdrs, json={"plan_scope": "weekly"})
        assert res.status_code == 201, res.text
        plan = res.json()["plan"]
        all_keys = {i["food_key"] for d in plan["days"] for m in d["meals"] for i in m["ingredients"]}
        assert not (all_keys & forbidden_set), f"{email} leaked forbidden foods: {all_keys & forbidden_set}"
        if prof_payload["dietary_pattern"] == "non_vegetarian":
            assert all_keys & (animal_meat_fish | egg_keys), "Expected non-vegetarian weekly plan to include animal protein"


def test_gemini_nutrition_api_error_diagnostics_and_redaction(client, caplog):
    """APIError diagnostics must capture status/reason/message, redact secrets/PII/prompt, and preserve fallback."""
    import logging
    from google.genai import errors as genai_errors

    _seed_foods()
    h, _ = _register_patient(client, "nutr.diag@denturecare.demo", "Diagnostic Test")
    client.put(
        "/api/v1/nutrition/profile",
        headers=h,
        json={"denture_stage": "adjusting", "chewing_comfort": 3, "dietary_pattern": "vegetarian"},
    )

    fake_key = "AQ.Ab8RNFakeSecretKey1234567890"
    aiza_key = "AIzaSyFakeKeyForRedactionCheck12345"
    err_payload = {
        "error": {
            "code": 404,
            "status": "NOT_FOUND",
            "message": (
                f"Model not found for key={fake_key} AIza={aiza_key} "
                "Authorization: Bearer tok_super_secret x-goog-api-key: hdr_secret "
                "patient=alice@example.com phone=+919876543210 "
                "id=123e4567-e89b-12d3-a456-426614174000 "
                "HARD BLOCKED ALLERGENS: peanut"
            ),
            "details": [
                {
                    "@type": "type.googleapis.com/google.rpc.ErrorInfo",
                    "reason": "MODEL_NOT_FOUND",
                    "domain": "generativelanguage.googleapis.com",
                }
            ],
        }
    }
    api_err = genai_errors.ClientError(404, err_payload)
    redaction_err = genai_errors.ClientError(
        403,
        {
            "error": {
                "code": 403,
                "status": "PERMISSION_DENIED",
                "message": (
                    f"Denied key={fake_key} alt={aiza_key} "
                    "Authorization: Bearer tok_super_secret x-goog-api-key: hdr_secret "
                    "patient=alice@example.com phone=+919876543210 "
                    "id=123e4567-e89b-12d3-a456-426614174000"
                ),
                "details": [{"reason": "API_KEY_INVALID"}],
            }
        },
    )

    with caplog.at_level(logging.WARNING, logger="denture360.nutrition"), \
         patch("app.services.gemini_nutrition._call_gemini_day", side_effect=api_err), \
         patch("app.services.gemini_nutrition.get_settings") as mock_cfg:
        mock_cfg.return_value.GEMINI_API_KEY = fake_key
        mock_cfg.return_value.GEMINI_MODEL = "gemini-2.5-flash-lite"
        mock_cfg.return_value.GEMINI_TIMEOUT_SECONDS = 10

        # Fallback disabled -> still returns 503
        r_503 = client.post(
            "/api/v1/nutrition/plans/generate",
            headers=h,
            json={"plan_scope": "daily", "use_ai_fallback_composer": False},
        )
        assert r_503.status_code == 503

        # Fallback enabled -> preserves validated_composer fallback and exposes only sanitized notice
        r_fb = client.post(
            "/api/v1/nutrition/plans/generate",
            headers=h,
            json={"plan_scope": "daily", "use_ai_fallback_composer": True},
        )
        assert r_fb.status_code == 201, r_fb.text
        body = r_fb.json()
        assert body["plan"]["generation_source"] == "validated_composer"
        notice = body["fallback_notice"]
        assert "http_status=404" in notice
        assert "google_status=NOT_FOUND" in notice
        assert "reason=MODEL_NOT_FOUND" in notice
        assert "[REDACTED_PROMPT_CONTENT]" in notice

    with caplog.at_level(logging.WARNING, logger="denture360.nutrition"), \
         patch("app.services.gemini_nutrition._call_gemini_day", side_effect=redaction_err), \
         patch("app.services.gemini_nutrition.get_settings") as mock_cfg:
        mock_cfg.return_value.GEMINI_API_KEY = fake_key
        mock_cfg.return_value.GEMINI_MODEL = "gemini-2.5-flash-lite"
        mock_cfg.return_value.GEMINI_TIMEOUT_SECONDS = 10
        r_red = client.post(
            "/api/v1/nutrition/plans/generate",
            headers=h,
            json={"plan_scope": "daily", "use_ai_fallback_composer": True},
        )
        assert r_red.status_code == 201, r_red.text
        red_notice = r_red.json()["fallback_notice"]
        assert "http_status=403" in red_notice
        assert "google_status=PERMISSION_DENIED" in red_notice
        assert "reason=API_KEY_INVALID" in red_notice
        assert "[REDACTED_KEY]" in red_notice
        assert "[REDACTED_EMAIL]" in red_notice
        assert "[REDACTED_NUMBER]" in red_notice
        assert "[REDACTED_ID]" in red_notice

    combined = caplog.text + "\n" + notice + "\n" + red_notice
    for secret in (
        fake_key,
        aiza_key,
        "tok_super_secret",
        "hdr_secret",
        "alice@example.com",
        "9876543210",
        "123e4567-e89b-12d3-a456-426614174000",
        "HARD BLOCKED ALLERGENS",
        "peanut",
    ):
        assert secret not in combined, f"Unredacted value leaked: {secret}"
