"""Bedtime denture-removal reminder calculation and localized messages (EN / HI / MR)."""

from __future__ import annotations

from datetime import datetime, time, timedelta, timezone
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

DEFAULT_REMINDER_MESSAGES = {
    "en": (
        "It's almost bedtime. Please follow your denture-care routine and remove "
        "your denture as recommended by your dentist."
    ),
    "hi": (
        "अब सोने का समय होने वाला है। कृपया अपने डेंचर की देखभाल की दिनचर्या का पालन करें "
        "और अपने दंत चिकित्सक की सलाह के अनुसार डेंचर निकालें।"
    ),
    "mr": (
        "आता झोपण्याची वेळ होत आहे. कृपया तुमच्या डेंचरच्या काळजीची दैनंदिन पद्धत पाळा "
        "आणि तुमच्या दंतवैद्यांच्या सल्ल्यानुसार डेंचर काढून ठेवा."
    ),
}

REMINDER_TITLES = {
    "en": "Bedtime Denture-Care Reminder",
    "hi": "सोने से पहले डेंचर देखभाल अनुस्मारक",
    "mr": "झोपण्यापूर्वी डेंचर काळजी स्मरणपत्र",
}


def calculate_reminder_time(bedtime_hhmm: str, minutes_before: int) -> str:
    """Computes HH:MM reminder time before bedtime, wrapping safely across midnight.

    Example: bedtime="22:00", minutes_before=30 -> "21:30"
             bedtime="00:15", minutes_before=30 -> "23:45"
    """
    parts = bedtime_hhmm.split(":")
    if len(parts) != 2:
        raise ValueError("Bedtime must use HH:MM 24-hour format.")
    hour, minute = int(parts[0]), int(parts[1])
    if not (0 <= hour <= 23 and 0 <= minute <= 59):
        raise ValueError("Bedtime hour/minute out of valid range.")
    if minutes_before not in (15, 30, 45):
        raise ValueError("Reminder interval must be 15, 30, or 45 minutes before bedtime.")

    total_minutes = (hour * 60 + minute - minutes_before) % (24 * 60)
    rh, rm = divmod(total_minutes, 60)
    return f"{rh:02d}:{rm:02d}"


def next_scheduled_datetime(reminder_hhmm: str, tz_name: str = "Asia/Kolkata") -> datetime:
    """Returns next UTC datetime occurrence for a daily HH:MM time in the patient's timezone."""
    try:
        tz = ZoneInfo(tz_name)
    except (ZoneInfoNotFoundError, KeyError):
        tz = timezone.utc

    now_local = datetime.now(tz)
    hour, minute = map(int, reminder_hhmm.split(":"))
    candidate = datetime.combine(now_local.date(), time(hour, minute), tzinfo=tz)
    if candidate <= now_local:
        candidate = candidate + timedelta(days=1)
    return candidate.astimezone(timezone.utc)


def resolve_reminder_message(
    language: str,
    doctor_care_instructions: str | None = None,
    schedule_override: str | None = None,
) -> tuple[str, str, bool]:
    """Dentist's care instructions always take precedence over generic reminders."""
    lang = language if language in DEFAULT_REMINDER_MESSAGES else "en"
    title = REMINDER_TITLES[lang]
    if schedule_override and schedule_override.strip():
        return title, schedule_override.strip(), True
    if doctor_care_instructions and doctor_care_instructions.strip():
        return title, doctor_care_instructions.strip(), True
    return title, DEFAULT_REMINDER_MESSAGES[lang], False
