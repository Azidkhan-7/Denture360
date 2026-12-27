"""Google Gemini integration for Denture360 Daily Positivity.

Security & safety guarantees:
- Backend-only using the official `google-genai` SDK and `GEMINI_API_KEY` env var.
- Sends ONLY non-sensitive personalization (language, mood label, general preference,
  general denture-journey stage, and short anti-repetition snippets). NEVER sends
  medical records, diagnoses, medications, clinical history, or private journal text.
- Strict Pydantic validation on structured JSON output.
- No fake attributions, no medical advice, no denture-repair instructions.
- Graceful multilingual (EN / HI / MR Devanagari) fallback on missing key, timeout,
  invalid JSON, quota/429, or transient errors.
- Structured logging contains metadata only — never API keys or private journal text.
"""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor, TimeoutError as FuturesTimeoutError
import logging
import random
import re
from typing import Any, Optional

from pydantic import ValidationError

from app.config import get_settings
from app.schemas.daily_positivity import (
    GeminiAffirmationPayload,
    GeminiChallengePayload,
    GeminiGratitudePromptPayload,
    GeminiThoughtPayload,
)

logger = logging.getLogger("denture360.daily_positivity")

DENTAL_CONCERN_PATTERN = re.compile(
    r"\b(pain|painful|hurts?|hurting|bleed|bleeding|blood|sore|sores|ulcer|swollen|swelling|infection|pus|broken|crack|cracked|sharp|loose|fever|numb|दर्द|खून|सूजन|छाला|दुखणे|रक्त|सूज)\b",
    re.IGNORECASE,
)

DISCOMFORT_NOTICES: dict[str, str] = {
    "en": "If you are experiencing pain, bleeding, sores, or discomfort, please reach out to your dentist for personalized care. Daily Positivity offers encouragement only and does not replace dental advice.",
    "hi": "यदि आपको दर्द, खून आना, छाले या असहजता महसूस हो रही है, तो कृपया अपनी व्यक्तिगत जांच के लिए दंत चिकित्सक से संपर्क करें। यह संदेश केवल भावनात्मक प्रोत्साहन के लिए है।",
    "mr": "जर तुम्हाला वेदना, रक्तस्त्राव, जखम किंवा अस्वस्थता वाटत असेल, तर कृपया आपल्या दंतवैद्यांशी संपर्क साधा. हा संदेश केवळ प्रोत्साहनासाठी आहे.",
}

WELLNESS_DISCLAIMER: dict[str, str] = {
    "en": "For personal reflection and encouragement only. Not medical or dental advice.",
    "hi": "केवल व्यक्तिगत चिंतन और प्रोत्साहन के लिए। यह चिकित्सा या दंत सलाह नहीं है।",
    "mr": "केवळ वैयक्तिक चिंतन आणि प्रोत्साहनासाठी. ही वैद्यकीय किंवा दंत सल्ला नाही.",
}

# Reject fabricated attribution dashes like `— Albert Einstein` or `"..." - Gandhi`
_ATTRIBUTION_RE = re.compile(r"(?:\s[—–-]\s*[A-Z][A-Za-z.\s]{2,40}$)")

# Curated multilingual fallback pools (zero attributions, zero fixed calendar plans)
FALLBACK_THOUGHTS: dict[str, list[str]] = {
    "en": [
        "Every small moment you give yourself patience builds quiet confidence for tomorrow.",
        "Comfort grows gently with practice. Honor the steady progress you have already made.",
        "Your smile belongs to you — calm, warm, and worthy of gentle care today.",
        "Taking things one unhurried step at a time is more than enough today.",
        "Kindness toward yourself makes every routine feel lighter and more peaceful.",
        "You do not need perfection today; steady, gentle effort carries real strength.",
        "A peaceful mind and a rested body help you welcome each day with quiet grace.",
        "Even quiet adjustments are meaningful victories worth noticing today.",
    ],
    "hi": [
        "खुद को दिया गया हर थोड़ा धैर्य कल के लिए शांत आत्मविश्वास बनाता है।",
        "अभ्यास के साथ आराम धीरे-धीरे बढ़ता है। आपने अब तक जो प्रगति की है, उसका सम्मान करें।",
        "आपकी मुस्कान शांत, आत्मीय और आज की कोमल देखभाल की हकदार है।",
        "आज हर काम को आराम से, एक-एक कदम करके करना बिल्कुल पर्याप्त है।",
        "खुद के प्रति दयालु रहने से हर दिनचर्या हल्की और सुकूनभरी लगती है।",
        "आज पूर्णता जरूरी नहीं है; आपका शांत और नियमित प्रयास ही आपकी असली ताकत है।",
    ],
    "mr": [
        "स्वतःला दिलेला थोडासा धीर उद्यासाठी शांत आत्मविश्वास घडवतो.",
        "सरावाने सोयीस्करपणा हळूहळू वाढतो. आतापर्यंत केलेल्या प्रगतीचा आदर करा.",
        "तुमचे स्मित शांत, उबदार आणि आजच्या मऊ काळजीसाठी पात्र आहे.",
        "आज प्रत्येक गोष्ट निवांतपणे, एकेक पाऊल पुढे टाकणे पुरेसे आहे.",
        "स्वतःशी दयाळूपणे वागल्याने रोजची दिनचर्या हलकी आणि समाधानी वाटते.",
        "आज परिपूर्णता आवश्यक नाही; तुमचा शांत आणि सातत्यपूर्ण प्रयत्न हीच खरी ताकद आहे.",
    ],
}

FALLBACK_CHALLENGES: dict[str, list[dict[str, str]]] = {
    "en": [
        {"title": "Gentle Mirror Smile", "challenge": "Pause in front of a mirror and share one relaxed, unhurried smile with yourself.", "category": "confidence"},
        {"title": "Warm Evening Care", "challenge": "Follow your regular gentle denture-cleaning routine tonight while playing calm music.", "category": "routine"},
        {"title": "Five-Minute Fresh Air", "challenge": "Sit near a sunlit window or take a short, comfortable stroll and notice three pleasant sights.", "category": "movement"},
        {"title": "Kind Voice Check-In", "challenge": "Call or sit with a family member or friend and share one small good moment from your day.", "category": "connection"},
        {"title": "Self-Appreciation Pause", "challenge": "Name one everyday strength or thoughtful habit you feel proud of right now.", "category": "gratitude"},
        {"title": "Three Calm Breaths", "challenge": "Rest your hands comfortably, relax your shoulders, and take three slow, gentle breaths.", "category": "self_care"},
    ],
    "hi": [
        {"title": "शांत मुस्कान का पल", "challenge": "आईने के सामने एक पल रुककर अपने आप को एक सहज और सुकूनभरी मुस्कान दें।", "category": "confidence"},
        {"title": "सौम्य रात्रि देखभाल", "challenge": "आज रात अपने नियमित डेंचर सफाई अभ्यास को शांत मन से पूरा करें।", "category": "routine"},
        {"title": "धूप और ताज़ी हवा", "challenge": "यदि सहज लगे तो खिड़की के पास बैठें या थोड़ी आरामदायक टहल करें और तीन सुंदर चीज़ें देखें।", "category": "movement"},
        {"title": "अपनों के साथ एक पल", "challenge": "परिवार के किसी सदस्य या मित्र से बात करें और आज का एक अच्छा अनुभव साझा करें।", "category": "connection"},
        {"title": "स्वयं की सराहना", "challenge": "आज अपनी किसी एक अच्छी आदत या शांत धैर्य की मन ही मन प्रशंसा करें।", "category": "gratitude"},
        {"title": "तीन गहरी शांत सांसें", "challenge": "कंधों को ढीला छोड़ें और आराम से तीन धीमी, शांत सांसें लें।", "category": "self_care"},
    ],
    "mr": [
        {"title": "शांत स्मिताचा क्षण", "challenge": "आरशासमोर थोडा वेळ थांबून स्वतःला एक सहज आणि समाधानी स्मित द्या.", "category": "confidence"},
        {"title": "रात्रीची मऊ काळजी", "challenge": "आज रात्री तुमची नियमित डेंचर स्वच्छतेची सवय शांत मनाने पूर्ण करा.", "category": "routine"},
        {"title": "ताज्या हवेचा विसावा", "challenge": "सोयीस्कर वाटल्यास खिडकीजवळ बसा किंवा थोडा आरामदायक फेरफटका मारा.", "category": "movement"},
        {"title": "आपुलकीचा संवाद", "challenge": "कुटुंबातील व्यक्ती किंवा मित्राशी बोलून आजची एक छोटीशी चांगली गोष्ट सांगा.", "category": "connection"},
        {"title": "स्वतःचे कौतुक", "challenge": "आज तुमच्यातील एका चांगल्या सवयीबद्दल किंवा संयमाबद्दल स्वतःचे मनापासून कौतुक करा.", "category": "gratitude"},
        {"title": "तीन शांत श्वास", "challenge": "खांदे सैल सोडा आणि निवांतपणे तीन संथ, शांत श्वास घ्या.", "category": "self_care"},
    ],
}

FALLBACK_GRATITUDE_PROMPTS: dict[str, list[str]] = {
    "en": [
        "What small comfort made your day feel a little gentler?",
        "Who brought a moment of warmth, kindness, or calm into your week?",
        "What simple routine or sound brought you quiet peace today?",
        "What small step forward are you thankful to yourself for taking?",
        "Which pleasant memory or meal lifted your spirits recently?",
    ],
    "hi": [
        "आज किस छोटी सी आरामदायक बात ने आपका दिन हल्का बना दिया?",
        "हाल ही में किस व्यक्ति ने आपके जीवन में थोड़ा अपनापन या शांति जोड़ी?",
        "आज की किस साधारण आदत या आवाज़ ने आपको सुकून दिया?",
        "आज अपने किस छोटे प्रयास के लिए आप स्वयं का धन्यवाद करना चाहेंगे?",
    ],
    "mr": [
        "आजच्या कोणत्या छोट्याशा सोयीमुळे तुम्हाला निवांत वाटले?",
        "अलीकडे कोणी तुमच्या दिवसात थोडा उबदारपणा किंवा शांतता आणली?",
        "आजच्या कोणत्या साध्या सवयीमुळे किंवा आवाजामुळे मनाला समाधान मिळाले?",
        "आजच्या कोणत्या छोट्याशा प्रयत्नासाठी तुम्ही स्वतःचे आभार मानाल?",
    ],
}

FALLBACK_AFFIRMATIONS: dict[str, list[str]] = {
    "en": [
        "I deserve patience, comfort, and gentle kindness every day.",
        "My pace is steady and right for me.",
        "I care for my smile with calm appreciation and pride.",
        "I welcome each day with quiet hope and self-respect.",
        "Small caring habits help me feel grounded and confident.",
    ],
    "hi": [
        "मैं हर दिन धैर्य, आराम और कोमल सम्मान का हकदार हूं।",
        "मेरी अपनी गति बिल्कुल सही और संतुलित है।",
        "मैं शांत मन और आत्मसम्मान के साथ अपनी मुस्कान की देखभाल करता हूं।",
        "छोटी-छोटी अच्छी आदतें मुझे हर दिन आत्मविश्वास देती हैं।",
    ],
    "mr": [
        "मी दररोज धीर, आराम आणि आपुलकीच्या आदरासाठी पात्र आहे.",
        "माझी स्वतःची गती माझ्यासाठी अगदी योग्य आणि शांत आहे.",
        "मी शांत मनाने आणि अभिमानाने माझ्या स्मिताची काळजी घेतो.",
        "छोट्या चांगल्या सवयी मला दररोज आत्मविश्वास देतात.",
    ],
}

_LANGUAGE_NAMES = {"en": "English", "hi": "Hindi (written strictly in Devanagari script)", "mr": "Marathi (written strictly in Devanagari script)"}


def detect_dental_concern(text: str | None) -> bool:
    if not text:
        return False
    return bool(DENTAL_CONCERN_PATTERN.search(text))


def _safety_notice_for(language: str, has_concern: bool) -> Optional[str]:
    if has_concern:
        return DISCOMFORT_NOTICES.get(language, DISCOMFORT_NOTICES["en"])
    return None


def _clean_text(text: str) -> str:
    cleaned = re.sub(r"\s+", " ", (text or "").strip())
    cleaned = cleaned.strip('"“”\'')
    cleaned = _ATTRIBUTION_RE.sub("", cleaned).strip()
    return cleaned


def _pick_fresh(pool: list[Any], recent_texts: list[str], key: Optional[str] = None) -> Any:
    recent_norm = {re.sub(r"\s+", " ", r.strip().lower()) for r in recent_texts if r}
    candidates = []
    for item in pool:
        txt = item[key] if key else str(item)
        if re.sub(r"\s+", " ", txt.strip().lower()) not in recent_norm:
            candidates.append(item)
    return random.choice(candidates if candidates else pool)


def _system_instruction() -> str:
    return (
        "You are a warm, calm, dignified wellness companion inside Denture360, a healthcare app "
        "supporting adults and seniors adjusting to complete or partial dentures. "
        "Write natural, human, respectful prose suitable for older adults — never childish, never preachy. "
        "STRICT RULES: "
        "1. Never fabricate quotes or attribute lines to famous people. "
        "2. Never diagnose conditions, recommend medicines, prescribe treatments, or advise repairing/adjusting dentures. "
        "3. Never make medical claims, promise outcomes, or shame users about appearance or denture struggles. "
        "4. Never suggest physically demanding or risky tasks. "
        "5. Output strictly valid JSON matching the requested schema."
    )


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
    "Current reflection mood:",
    "Gentle theme preference:",
    "General denture-adjustment stage:",
    "Avoid repeating these recent ideas:",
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


def _call_gemini_structured(prompt: str, response_schema: type, timeout_seconds: int, model_name: str, api_key: str) -> Any:
    """Executes one Gemini request via official google-genai SDK with timeout + 1 retry."""
    from google import genai
    from google.genai import errors as genai_errors
    from google.genai import types

    def _invoke():
        client = genai.Client(api_key=api_key)
        config = types.GenerateContentConfig(
            system_instruction=_system_instruction(),
            response_mime_type="application/json",
            response_schema=response_schema,
            temperature=0.85,
            max_output_tokens=220,
        )
        response = client.models.generate_content(
            model=model_name,
            contents=prompt,
            config=config,
        )
        if getattr(response, "parsed", None) is not None:
            return response.parsed
        raw_text = (getattr(response, "text", None) or "").strip()
        if not raw_text:
            raise ValueError("Empty Gemini response.")
        return response_schema.model_validate_json(raw_text)

    last_err: Exception | None = None
    last_diag: str | None = None
    for attempt in range(2):
        with ThreadPoolExecutor(max_workers=1) as pool:
            fut = pool.submit(_invoke)
            try:
                return fut.result(timeout=timeout_seconds)
            except FuturesTimeoutError as exc:
                last_err = exc
                last_diag = None
                logger.warning("Gemini timeout on attempt %d (model=%s)", attempt + 1, model_name)
            except genai_errors.APIError as exc:
                last_err = exc
                diag = _extract_api_error_diag(exc, api_key=api_key, prompt=prompt)
                last_diag = (
                    f"APIError(http_status={diag['code']}, google_status={diag['status']}, "
                    f"reason={diag['reason']}, message={diag['message']})"
                )
                logger.warning(
                    "Gemini APIError on attempt %d (model=%s, http_status=%s, google_status=%s, reason=%s, message=%s)",
                    attempt + 1,
                    model_name,
                    diag["code"],
                    diag["status"],
                    diag["reason"],
                    diag["message"],
                )
            except (ValidationError, ValueError) as exc:
                last_err = exc
                last_diag = None
                logger.warning("Gemini validation error on attempt %d (model=%s)", attempt + 1, model_name)
                break
            except Exception as exc:
                last_err = exc
                last_diag = None
                logger.warning("Gemini transient error on attempt %d (model=%s, err=%s)", attempt + 1, model_name, type(exc).__name__)
    detail = last_diag if last_diag else (type(last_err).__name__ if last_err else "unknown")
    raise RuntimeError(f"Gemini call failed: {detail}")


def _build_context_lines(
    language: str,
    mood: Optional[str],
    preference: Optional[str],
    journey_stage: Optional[str],
    recent_texts: list[str],
) -> str:
    parts = [f"Language: {_LANGUAGE_NAMES.get(language, 'English')}."]
    if mood:
        parts.append(f"Current reflection mood: {mood.replace('_', ' ')}.")
    if preference:
        parts.append(f"Gentle theme preference: {preference.replace('_', ' ')}.")
    if journey_stage:
        parts.append(f"General denture-adjustment stage: {journey_stage.replace('_', ' ')}.")
    if recent_texts:
        trimmed = [t[:90] for t in recent_texts[:5] if t]
        parts.append("Avoid repeating these recent ideas: " + " | ".join(trimmed))
    return " ".join(parts)


def generate_thought(
    *,
    language: str = "en",
    mood: Optional[str] = None,
    preference: Optional[str] = None,
    journey_stage: Optional[str] = None,
    recent_texts: Optional[list[str]] = None,
) -> dict[str, Any]:
    recent = recent_texts or []
    settings = get_settings()
    api_key = (settings.GEMINI_API_KEY or "").strip()
    model_name = (settings.GEMINI_MODEL or "gemini-2.5-flash-lite").strip()

    if api_key:
        prompt = (
            "Generate ONE original, warm, comforting Thought of the Moment (1–2 sentences) "
            "for a denture-care patient. "
            + _build_context_lines(language, mood, preference, journey_stage, recent)
        )
        try:
            parsed: GeminiThoughtPayload = _call_gemini_structured(
                prompt, GeminiThoughtPayload, settings.GEMINI_TIMEOUT_SECONDS, model_name, api_key
            )
            thought = _clean_text(parsed.thought)
            if len(thought) >= 8 and not detect_dental_concern(thought):
                return {
                    "content_type": "thought",
                    "content_text": thought,
                    "challenge_title": None,
                    "challenge_category": None,
                    "source": "gemini",
                    "model_name": model_name,
                    "safety_notice": None,
                }
        except Exception as exc:
            logger.info("Using fallback thought (reason=%s)", type(exc).__name__)

    text = _pick_fresh(FALLBACK_THOUGHTS.get(language, FALLBACK_THOUGHTS["en"]), recent)
    return {
        "content_type": "thought",
        "content_text": text,
        "challenge_title": None,
        "challenge_category": None,
        "source": "fallback",
        "model_name": None,
        "safety_notice": None,
    }


def generate_challenge(
    *,
    language: str = "en",
    mood: Optional[str] = None,
    preference: Optional[str] = None,
    journey_stage: Optional[str] = None,
    recent_texts: Optional[list[str]] = None,
) -> dict[str, Any]:
    recent = recent_texts or []
    settings = get_settings()
    api_key = (settings.GEMINI_API_KEY or "").strip()
    model_name = (settings.GEMINI_MODEL or "gemini-2.5-flash-lite").strip()

    if api_key:
        prompt = (
            "Generate ONE gentle, realistic, safe Daily Positive Challenge an older adult can do today "
            "(1 short sentence + concise title). No physically demanding or risky tasks. "
            "No denture repair or medical advice. "
            + _build_context_lines(language, mood, preference, journey_stage, recent)
        )
        try:
            parsed: GeminiChallengePayload = _call_gemini_structured(
                prompt, GeminiChallengePayload, settings.GEMINI_TIMEOUT_SECONDS, model_name, api_key
            )
            challenge_text = _clean_text(parsed.challenge)
            title = _clean_text(parsed.title)[:120]
            if len(challenge_text) >= 10 and title and not detect_dental_concern(challenge_text):
                return {
                    "content_type": "challenge",
                    "content_text": challenge_text,
                    "challenge_title": title,
                    "challenge_category": parsed.category,
                    "source": "gemini",
                    "model_name": model_name,
                    "safety_notice": None,
                }
        except Exception as exc:
            logger.info("Using fallback challenge (reason=%s)", type(exc).__name__)

    picked = _pick_fresh(FALLBACK_CHALLENGES.get(language, FALLBACK_CHALLENGES["en"]), recent, key="challenge")
    return {
        "content_type": "challenge",
        "content_text": picked["challenge"],
        "challenge_title": picked["title"],
        "challenge_category": picked["category"],
        "source": "fallback",
        "model_name": None,
        "safety_notice": None,
    }


def generate_gratitude_prompt(
    *,
    language: str = "en",
    mood: Optional[str] = None,
    preference: Optional[str] = None,
    journey_stage: Optional[str] = None,
    recent_texts: Optional[list[str]] = None,
) -> dict[str, Any]:
    recent = recent_texts or []
    settings = get_settings()
    api_key = (settings.GEMINI_API_KEY or "").strip()
    model_name = (settings.GEMINI_MODEL or "gemini-2.5-flash-lite").strip()

    if api_key:
        prompt = (
            "Generate ONE calm, open-ended gratitude journal prompt question (1 short sentence). "
            + _build_context_lines(language, mood, preference, journey_stage, recent)
        )
        try:
            parsed: GeminiGratitudePromptPayload = _call_gemini_structured(
                prompt, GeminiGratitudePromptPayload, settings.GEMINI_TIMEOUT_SECONDS, model_name, api_key
            )
            prompt_text = _clean_text(parsed.gratitude_prompt)
            if len(prompt_text) >= 8:
                return {
                    "content_type": "gratitude_prompt",
                    "content_text": prompt_text,
                    "challenge_title": None,
                    "challenge_category": None,
                    "source": "gemini",
                    "model_name": model_name,
                    "safety_notice": None,
                }
        except Exception as exc:
            logger.info("Using fallback gratitude prompt (reason=%s)", type(exc).__name__)

    text = _pick_fresh(FALLBACK_GRATITUDE_PROMPTS.get(language, FALLBACK_GRATITUDE_PROMPTS["en"]), recent)
    return {
        "content_type": "gratitude_prompt",
        "content_text": text,
        "challenge_title": None,
        "challenge_category": None,
        "source": "fallback",
        "model_name": None,
        "safety_notice": None,
    }


def generate_affirmation(
    *,
    language: str = "en",
    mood: Optional[str] = None,
    preference: Optional[str] = None,
    journey_stage: Optional[str] = None,
    recent_texts: Optional[list[str]] = None,
) -> dict[str, Any]:
    recent = recent_texts or []
    settings = get_settings()
    api_key = (settings.GEMINI_API_KEY or "").strip()
    model_name = (settings.GEMINI_MODEL or "gemini-2.5-flash-lite").strip()

    if api_key:
        prompt = (
            "Generate ONE gentle first-person encouraging affirmation (1 short sentence) "
            "supporting patience, dignity, and confidence. "
            + _build_context_lines(language, mood, preference, journey_stage, recent)
        )
        try:
            parsed: GeminiAffirmationPayload = _call_gemini_structured(
                prompt, GeminiAffirmationPayload, settings.GEMINI_TIMEOUT_SECONDS, model_name, api_key
            )
            aff_text = _clean_text(parsed.affirmation)
            if len(aff_text) >= 8:
                return {
                    "content_type": "affirmation",
                    "content_text": aff_text,
                    "challenge_title": None,
                    "challenge_category": None,
                    "source": "gemini",
                    "model_name": model_name,
                    "safety_notice": None,
                }
        except Exception as exc:
            logger.info("Using fallback affirmation (reason=%s)", type(exc).__name__)

    text = _pick_fresh(FALLBACK_AFFIRMATIONS.get(language, FALLBACK_AFFIRMATIONS["en"]), recent)
    return {
        "content_type": "affirmation",
        "content_text": text,
        "challenge_title": None,
        "challenge_category": None,
        "source": "fallback",
        "model_name": None,
        "safety_notice": None,
    }
