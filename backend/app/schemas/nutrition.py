from __future__ import annotations

from datetime import date
from typing import Literal, Optional

from pydantic import BaseModel, Field, field_validator

DentureStage = Literal["newly_fitted", "adjusting", "established"]
TextureCategory = Literal["very_soft", "soft_mashable", "easy_to_chew", "regular"]
DietaryPattern = Literal["vegetarian", "eggetarian", "non_vegetarian", "vegan"]
ActivityLevel = Literal["sedentary", "light", "moderate", "active"]
BudgetTier = Literal["low", "medium", "high"]
MealSlot = Literal["breakfast", "mid_morning", "lunch", "evening_snack", "dinner"]
PlanScope = Literal["daily", "weekly"]


class NutritionProfileUpdate(BaseModel):
    # Denture & comfort context
    has_implant_supported: Optional[bool] = None
    denture_stage: Optional[DentureStage] = None
    chewing_comfort: Optional[int] = Field(default=None, ge=1, le=5)
    food_discomfort: Optional[bool] = None
    swallowing_difficulty: Optional[bool] = None
    food_tolerance_notes: Optional[str] = Field(default=None, max_length=600)

    # Dietary preferences
    dietary_pattern: Optional[DietaryPattern] = None
    jain_preference: Optional[bool] = None
    preferred_cuisines: Optional[list[str]] = Field(default=None, max_length=10)
    food_dislikes: Optional[list[str]] = Field(default=None, max_length=30)
    available_ingredients: Optional[list[str]] = Field(default=None, max_length=40)
    meal_prep_preference: Optional[str] = Field(default=None, max_length=120)

    # Allergies & restrictions
    food_allergies: Optional[list[str]] = Field(default=None, max_length=25)
    intolerances: Optional[list[str]] = Field(default=None, max_length=15)
    medical_flags: Optional[list[str]] = Field(default=None, max_length=15)
    clinician_restrictions: Optional[str] = Field(default=None, max_length=600)
    nutrition_consent_given: Optional[bool] = None
    share_with_caregiver: Optional[bool] = None

    # Anthropometrics & nutritional goals
    height_cm: Optional[float] = Field(default=None, ge=80, le=240)
    weight_kg: Optional[float] = Field(default=None, ge=25, le=260)
    activity_level: Optional[ActivityLevel] = None
    nutritional_goal: Optional[Literal["maintain", "gentle_loss", "gentle_gain", "protein_support"]] = None
    meals_per_day: Optional[int] = Field(default=None, ge=3, le=6)

    # Budget & lifestyle
    budget_tier: Optional[BudgetTier] = None
    weekly_budget_amount: Optional[float] = Field(default=None, ge=0, le=500000)
    cooking_ability: Optional[str] = Field(default=None, max_length=40)
    cooking_equipment: Optional[list[str]] = Field(default=None, max_length=15)
    preferred_prep_minutes: Optional[int] = Field(default=None, ge=5, le=180)
    meal_schedule: Optional[dict[str, str]] = None
    local_food_notes: Optional[str] = Field(default=None, max_length=240)


class GeneratePlanRequest(BaseModel):
    plan_scope: PlanScope = "daily"
    plan_date: Optional[date] = None
    use_ai_fallback_composer: bool = True


class RegeneratePlanRequest(BaseModel):
    plan_scope: Optional[PlanScope] = None
    day_index: Optional[int] = Field(default=None, ge=0, le=6)
    use_ai_fallback_composer: bool = True


# ---------------------------------------------------------------------------
# Strict structured JSON schemas expected from Gemini (NO macros accepted!)
# ---------------------------------------------------------------------------

class GeminiIngredientRef(BaseModel):
    food_key: str = Field(min_length=2, max_length=64)
    quantity_g: float = Field(gt=0, le=600)
    prep_note: str = Field(default="", max_length=200)

    @field_validator("prep_note", mode="before")
    @classmethod
    def _coerce_prep_note(cls, v):
        return "" if v is None else str(v).strip()[:200]


class GeminiMealCandidate(BaseModel):
    meal_slot: MealSlot
    meal_name: str = Field(min_length=3, max_length=200)
    ingredients: list[GeminiIngredientRef] = Field(min_length=1, max_length=12)
    instructions: list[str] = Field(min_length=1, max_length=12)
    prep_time_minutes: int = Field(ge=2, le=180)
    serving_size: str = Field(min_length=2, max_length=120)
    texture_category: TextureCategory
    chewing_suitability_explanation: str = Field(min_length=8, max_length=500)
    suitable_alternatives: list[str] = Field(default_factory=list, max_length=5)

    @field_validator("serving_size", mode="before")
    @classmethod
    def _coerce_serving_size(cls, v):
        return "" if v is None else str(v).strip()[:120]

    @field_validator("suitable_alternatives", mode="before")
    @classmethod
    def _coerce_alternatives(cls, v):
        if v is None:
            return []
        if isinstance(v, list):
            return [str(x).strip()[:200] for x in v if x is not None and str(x).strip()][:5]
        return v


class GeminiDayPlanPayload(BaseModel):
    day_index: int = Field(ge=0, le=6, default=0)
    meals: list[GeminiMealCandidate] = Field(min_length=5, max_length=5)
