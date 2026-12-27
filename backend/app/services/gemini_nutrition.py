"""Google Gemini integration for Denture360 Nutrition & AI Meal Planner.

Reuses the EXISTING backend Gemini configuration from `app.config.get_settings()`:
- `GEMINI_API_KEY`
- `GEMINI_MODEL`
- `GEMINI_TIMEOUT_SECONDS`

No second API key, no second provider, no frontend exposure, no PII logged.
Gemini composes meal ideas referencing ONLY verified `food_key` entries from
PostgreSQL; every single macro/micronutrient, allergen, diet, Jain, dislike,
and texture check is enforced deterministically by `nutrition_safety.py`.
"""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor, TimeoutError as FuturesTimeoutError
import logging
from typing import Optional

from pydantic import ValidationError

from app.config import get_settings
from app.models import FoodItem
from app.schemas.nutrition import GeminiDayPlanPayload
from app.services.nutrition_safety import (
    MEAL_SLOTS,
    PatientSafetyContext,
    TEXTURE_LABELS,
    validate_day_plan_payload,
)

logger = logging.getLogger("denture360.nutrition")


class GeminiUnavailableError(RuntimeError):
    """Raised when GEMINI_API_KEY is unset, timed out, or API quota/transport failed."""


class NutritionValidationError(RuntimeError):
    """Raised when Gemini output repeatedly fails safety or food-DB validation."""

    def __init__(self, message: str, violations: list[str]):
        super().__init__(message)
        self.violations = violations


def _system_instruction() -> str:
    return (
        "You are a cautious culinary meal-planning assistant inside Denture360 supporting adults "
        "and seniors wearing complete, partial, or implant-supported dentures. "
        "Compose practical, culturally appropriate, gentle home-cooked meals. "
        "STRICT SAFETY RULES: "
        "1. Every ingredient MUST use an exact `food_key` from the provided ALLOWED_FOOD_KEYS list. Never invent food keys. "
        "2. Do NOT output calories, protein, carbs, fat, or nutrition numbers — the backend calculates them from a verified database. "
        "3. Respect the patient's diet, Jain preference, blocked allergens, intolerances, dislikes, and MAX_TEXTURE ceiling strictly. "
        "4. For foods needing softening (steam/boil/mash/stew/blend), state that method clearly in `prep_note` and `instructions`. "
        "5. Never prescribe therapeutic diets, diagnose disease, mention medications, or claim doctor approval. "
        "6. Output strictly valid JSON matching the requested schema with all 5 meal slots: "
        + ", ".join(MEAL_SLOTS)
        + "."
    )


def _format_food_menu(eligible: list[FoodItem]) -> str:
    lines: list[str] = []
    for f in eligible[:70]:
        lines.append(
            f"- {f.food_key}: {f.name} | cat={f.category} | raw={f.default_texture} "
            f"| min_cooked={f.cookable_min_texture} | typ={int(f.typical_serving_g)}g | cost={f.cost_tier}"
        )
    return "\n".join(lines)


def _build_day_prompt(
    ctx: PatientSafetyContext,
    eligible: list[FoodItem],
    day_index: int,
    avoid_meal_names: list[str],
    retry_violations: Optional[list[str]] = None,
) -> str:
    # Minimal non-PII prompt context (NO name, NO email, NO phone, NO medical notes, NO IDs!)
    parts = [
        f"Compose Day {day_index + 1} (day_index={day_index}) with exactly 5 distinct meals ({', '.join(MEAL_SLOTS)}).",
        f"Denture summary: {ctx.denture_summary}; stage={ctx.denture_stage}; chewing_comfort={ctx.chewing_comfort}/5.",
        f"MAX_TEXTURE={ctx.max_texture} ({TEXTURE_LABELS[ctx.max_texture]}).",
        f"Dietary pattern: {ctx.dietary_pattern}; jain_preference={ctx.jain_preference}.",
        f"Preferred cuisines: {', '.join(ctx.preferred_cuisines)}.",
        f"Budget tier: {ctx.budget_tier}; max_prep_minutes={ctx.preferred_prep_minutes}.",
        f"Nutritional goal: {ctx.nutritional_goal}.",
    ]
    if ctx.target_calories_kcal:
        parts.append(f"Approx daily reference energy: ~{int(ctx.target_calories_kcal)} kcal.")
    if ctx.available_ingredients:
        parts.append("Prioritize these available pantry items where suitable: " + ", ".join(ctx.available_ingredients[:15]))
    if ctx.blocked_allergens:
        parts.append("HARD BLOCKED ALLERGENS: " + ", ".join(sorted(ctx.blocked_allergens)))
    if ctx.blocked_intolerances:
        parts.append("HARD BLOCKED INTOLERANCES: " + ", ".join(sorted(ctx.blocked_intolerances)))
    if ctx.dislikes:
        parts.append("AVOID DISLIKED FOODS: " + ", ".join(sorted(ctx.dislikes)))
    if avoid_meal_names:
        parts.append("Do not repeat these earlier meal names this week: " + " | ".join(avoid_meal_names[-12:]))
    if retry_violations:
        parts.append(
            "PREVIOUS RESPONSE REJECTED FOR SAFETY/SCHEMA VIOLATIONS. Fix ALL of these:\n- "
            + "\n- ".join(retry_violations[:8])
        )
    parts.append("ALLOWED_FOOD_KEYS:\n" + _format_food_menu(eligible))
    return "\n".join(parts)


def _safe_validation_summary(exc: Exception) -> str:
    """Returns non-PII error location/type metadata only (never raw model text)."""
    if isinstance(exc, ValidationError):
        parts = []
        for err in exc.errors()[:4]:
            loc = ".".join(str(x) for x in err.get("loc", ()))
            etype = str(err.get("type", "validation_error"))
            parts.append(f"{loc}:{etype}" if loc else etype)
        if parts:
            return "Malformed structured output (" + ", ".join(parts) + ")"
    reason = str(exc).strip()
    if reason in ("Empty Gemini nutrition response.",) or reason.startswith("Truncated Gemini response"):
        return reason
    return f"Malformed structured output: {type(exc).__name__}"


def _call_gemini_day(
    prompt: str,
    model_name: str,
    api_key: str,
    timeout_seconds: int,
) -> GeminiDayPlanPayload:
    from google import genai
    from google.genai import types

    def _invoke():
        client = genai.Client(api_key=api_key)
        config = types.GenerateContentConfig(
            system_instruction=_system_instruction(),
            response_mime_type="application/json",
            response_schema=GeminiDayPlanPayload,
            temperature=0.7,
            max_output_tokens=6144,
        )
        response = client.models.generate_content(
            model=model_name,
            contents=prompt,
            config=config,
        )
        candidates = getattr(response, "candidates", None) or []
        finish_reason = None
        if candidates:
            fr = getattr(candidates[0], "finish_reason", None)
            finish_reason = str(fr) if fr is not None else None
        if finish_reason and "MAX_TOKENS" in finish_reason.upper():
            raise ValueError(f"Truncated Gemini response (finish_reason={finish_reason})")
        if getattr(response, "parsed", None) is not None:
            parsed = response.parsed
            if isinstance(parsed, GeminiDayPlanPayload):
                return parsed
            return GeminiDayPlanPayload.model_validate(parsed)
        raw_text = (getattr(response, "text", None) or "").strip()
        if not raw_text:
            raise ValueError("Empty Gemini nutrition response.")
        return GeminiDayPlanPayload.model_validate_json(raw_text)

    with ThreadPoolExecutor(max_workers=1) as pool:
        fut = pool.submit(_invoke)
        return fut.result(timeout=timeout_seconds)


def generate_validated_day_with_gemini(
    ctx: PatientSafetyContext,
    eligible: list[FoodItem],
    food_map: dict[str, FoodItem],
    day_index: int,
    avoid_meal_names: Optional[list[str]] = None,
) -> tuple[list[dict], str]:
    """Generates & safety-validates 1 day plan via Gemini.

    Raises:
        GeminiUnavailableError: key missing, timeout, or transport/quota failure.
        NutritionValidationError: Gemini responded but failed safety/food-DB validation twice.
    """
    settings = get_settings()
    api_key = (settings.GEMINI_API_KEY or "").strip()
    if not api_key:
        raise GeminiUnavailableError("GEMINI_API_KEY is not configured.")
    model_name = (settings.GEMINI_MODEL or "gemini-2.5-flash-lite").strip()
    timeout_s = max(20, int(settings.GEMINI_TIMEOUT_SECONDS) + 15)  # allow full 5-meal structured JSON

    avoid = avoid_meal_names or []
    last_violations: list[str] = []

    for attempt in range(2):
        prompt = _build_day_prompt(ctx, eligible, day_index, avoid, retry_violations=last_violations or None)
        try:
            payload = _call_gemini_day(prompt, model_name, api_key, timeout_s)
        except FuturesTimeoutError as exc:
            logger.warning("Gemini nutrition timeout attempt=%d model=%s", attempt + 1, model_name)
            raise GeminiUnavailableError("Gemini request timed out.") from exc
        except (ValidationError, ValueError) as exc:
            summary = _safe_validation_summary(exc)
            last_violations = [summary]
            logger.warning(
                "Gemini nutrition schema invalid attempt=%d model=%s detail=%s",
                attempt + 1,
                model_name,
                summary,
            )
            continue
        except Exception as exc:
            logger.warning("Gemini nutrition API error attempt=%d err=%s", attempt + 1, type(exc).__name__)
            raise GeminiUnavailableError(f"Gemini API error ({type(exc).__name__}).") from exc

        validated_meals, violations = validate_day_plan_payload(payload, food_map, ctx)
        if validated_meals and not violations:
            return validated_meals, model_name
        last_violations = violations
        logger.warning(
            "Gemini nutrition rejected by safety validator attempt=%d count=%d",
            attempt + 1,
            len(violations),
        )

    raise NutritionValidationError(
        "Generated meal suggestions did not pass safety and food-database validation.",
        last_violations,
    )
