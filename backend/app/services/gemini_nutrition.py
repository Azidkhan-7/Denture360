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
import re
from typing import Any, Optional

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


_DIAG_REDACT_PATTERNS: tuple[tuple[re.Pattern[str], str], ...] = (
    (re.compile(r"\bAIza[0-9A-Za-z\-_]{20,}\b"), "[REDACTED_KEY]"),
    (re.compile(r"\bAQ\.[0-9A-Za-z\-_.]{12,}\b"), "[REDACTED_KEY]"),
    (re.compile(r"\bya29\.[0-9A-Za-z\-_.]+\b"), "[REDACTED_KEY]"),
    (re.compile(r"(?i)(authorization\s*[:=]\s*)(?:bearer\s+)?[^\s,;\"']+"), r"\1[REDACTED]"),
    (re.compile(r"(?i)(bearer\s+)[A-Za-z0-9\-._~+/]+=*"), r"\1[REDACTED]"),
    (re.compile(r"(?i)(x-goog-api-key\s*[:=]\s*)[^\s,;\"']+"), r"\1[REDACTED]"),
    (re.compile(r"(?i)([?&](?:key|api_key|access_token)=)[^&\s\"']+"), r"\1[REDACTED]"),
    (re.compile(r"(?i)((?:api[_-]?key|access_token|secret|password)\s*[:=]\s*)[\"']?[^\s,;\"']+"), r"\1[REDACTED]"),
    (re.compile(r"\b[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}\b"), "[REDACTED_EMAIL]"),
    (re.compile(r"\b[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}\b"), "[REDACTED_ID]"),
    (re.compile(r"(?<!\d)(?:\+\d[\d\-\s]{8,}\d|\d{10,})(?!\d)"), "[REDACTED_NUMBER]"),
)

_PROMPT_MARKERS: tuple[str, ...] = (
    "HARD BLOCKED ALLERGENS",
    "HARD BLOCKED INTOLERANCES",
    "AVOID DISLIKED FOODS",
    "ALLOWED_FOOD_KEYS",
    "Denture summary:",
    "PREVIOUS RESPONSE REJECTED",
)


def _sanitize_diag_text(value: Any, *, api_key: str = "", prompt: str = "", max_len: int = 240) -> str:
    if value is None:
        return "none"
    text = re.sub(r"\s+", " ", str(value)).strip()
    if not text:
        return "none"
    if api_key and len(api_key) >= 6:
        text = text.replace(api_key, "[REDACTED_KEY]")
    for marker in _PROMPT_MARKERS:
        if marker in text:
            return "[REDACTED_PROMPT_CONTENT]"
    if prompt:
        for line in prompt.splitlines():
            stripped = line.strip()
            if len(stripped) >= 24 and stripped in text:
                text = text.replace(stripped, "[REDACTED_PROMPT_CONTENT]")
    for pattern, repl in _DIAG_REDACT_PATTERNS:
        text = pattern.sub(repl, text)
    if len(text) > max_len:
        text = text[: max_len - 3] + "..."
    return text


def _extract_api_error_diag(exc: Any, *, api_key: str = "", prompt: str = "") -> dict[str, Any]:
    raw_code = getattr(exc, "code", None)
    http_status: Any = raw_code if isinstance(raw_code, int) and raw_code else "unknown"
    google_status = _sanitize_diag_text(getattr(exc, "status", None), api_key=api_key, max_len=64)
    message = _sanitize_diag_text(getattr(exc, "message", None), api_key=api_key, prompt=prompt, max_len=240)

    reasons: list[str] = []
    raw_details = getattr(exc, "details", None)
    if isinstance(raw_details, dict):
        err_obj = raw_details.get("error") if isinstance(raw_details.get("error"), dict) else raw_details
        top_reason = err_obj.get("reason")
        if isinstance(top_reason, str) and top_reason.strip():
            reasons.append(top_reason.strip())
        detail_items = err_obj.get("details")
        if isinstance(detail_items, list):
            for item in detail_items:
                if isinstance(item, dict):
                    item_reason = item.get("reason")
                    if isinstance(item_reason, str) and item_reason.strip() and item_reason.strip() not in reasons:
                        reasons.append(item_reason.strip())
                    elif item.get("fieldViolations") and "fieldViolations" not in reasons:
                        reasons.append("fieldViolations")
    reason_text = _sanitize_diag_text(",".join(reasons[:3]) if reasons else None, api_key=api_key, max_len=120)
    return {
        "code": http_status,
        "status": google_status,
        "reason": reason_text,
        "message": message,
    }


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


# Compact, unbounded schema for Gemini constrained decoding (avoids FSM state-limit 400s).
# Strict length, numeric, array-count, allergen, diet, texture, and food-DB checks remain
# enforced server-side via GeminiDayPlanPayload.model_validate_json() and validate_day_plan_payload().
_GEMINI_DAY_RESPONSE_SCHEMA: dict[str, Any] = {
    "type": "OBJECT",
    "properties": {
        "day_index": {"type": "INTEGER"},
        "meals": {
            "type": "ARRAY",
            "items": {
                "type": "OBJECT",
                "properties": {
                    "meal_slot": {"type": "STRING", "enum": list(MEAL_SLOTS)},
                    "meal_name": {"type": "STRING"},
                    "ingredients": {
                        "type": "ARRAY",
                        "items": {
                            "type": "OBJECT",
                            "properties": {
                                "food_key": {"type": "STRING"},
                                "quantity_g": {"type": "NUMBER"},
                                "prep_note": {"type": "STRING"},
                            },
                            "required": ["food_key", "quantity_g"],
                        },
                    },
                    "instructions": {"type": "ARRAY", "items": {"type": "STRING"}},
                    "prep_time_minutes": {"type": "INTEGER"},
                    "serving_size": {"type": "STRING"},
                    "texture_category": {"type": "STRING", "enum": list(TEXTURE_LABELS.keys())},
                    "chewing_suitability_explanation": {"type": "STRING"},
                    "suitable_alternatives": {"type": "ARRAY", "items": {"type": "STRING"}},
                },
                "required": [
                    "meal_slot",
                    "meal_name",
                    "ingredients",
                    "instructions",
                    "prep_time_minutes",
                    "serving_size",
                    "texture_category",
                    "chewing_suitability_explanation",
                ],
            },
        },
    },
    "required": ["day_index", "meals"],
}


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
            response_schema=_GEMINI_DAY_RESPONSE_SCHEMA,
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

    from google.genai import errors as genai_errors

    avoid = avoid_meal_names or []
    last_violations: list[str] = []

    for attempt in range(2):
        prompt = _build_day_prompt(ctx, eligible, day_index, avoid, retry_violations=last_violations or None)
        try:
            payload = _call_gemini_day(prompt, model_name, api_key, timeout_s)
        except FuturesTimeoutError as exc:
            logger.warning("Gemini nutrition timeout attempt=%d model=%s", attempt + 1, model_name)
            raise GeminiUnavailableError("Gemini request timed out.") from exc
        except genai_errors.APIError as exc:
            diag = _extract_api_error_diag(exc, api_key=api_key, prompt=prompt)
            logger.warning(
                "Gemini nutrition APIError attempt=%d model=%s http_status=%s google_status=%s reason=%s message=%s",
                attempt + 1,
                model_name,
                diag["code"],
                diag["status"],
                diag["reason"],
                diag["message"],
            )
            raise GeminiUnavailableError(
                "Gemini API error "
                f"(http_status={diag['code']}, google_status={diag['status']}, "
                f"reason={diag['reason']}, message={diag['message']})."
            ) from exc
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
