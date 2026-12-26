from __future__ import annotations

from datetime import date
from typing import Literal, Optional

from pydantic import BaseModel, Field

ContentType = Literal["thought", "challenge", "gratitude_prompt", "affirmation"]
LanguageCode = Literal["en", "hi", "mr"]
MoodChoice = Literal["very_happy", "happy", "okay", "low", "stressed"]
PreferenceCode = Literal["encouragement", "self_care", "confidence", "denture_adjustment"]
JourneyStage = Literal["new_wearer", "adjusting", "experienced"]


class GeneratePositivityRequest(BaseModel):
    content_type: ContentType
    language: LanguageCode = "en"
    mood: Optional[MoodChoice] = None
    preference: Optional[PreferenceCode] = None
    journey_stage: Optional[JourneyStage] = None
    refresh: bool = False


# Strict structured schemas returned by Gemini (validated before reaching clients)
class GeminiThoughtPayload(BaseModel):
    thought: str = Field(min_length=8, max_length=320)


class GeminiChallengePayload(BaseModel):
    title: str = Field(min_length=4, max_length=120)
    challenge: str = Field(min_length=10, max_length=320)
    category: Literal["confidence", "self_care", "movement", "connection", "routine", "gratitude"] = "self_care"


class GeminiGratitudePromptPayload(BaseModel):
    gratitude_prompt: str = Field(min_length=8, max_length=240)


class GeminiAffirmationPayload(BaseModel):
    affirmation: str = Field(min_length=8, max_length=260)


class GratitudeJournalCreate(BaseModel):
    session_date: Optional[date] = None
    prompt_text: Optional[str] = Field(default=None, max_length=280)
    entries: list[str] = Field(min_length=1, max_length=3)


class GratitudeJournalUpdate(BaseModel):
    entry_text: str = Field(min_length=1, max_length=800)


class ReflectionMoodCreate(BaseModel):
    mood: MoodChoice
    note: Optional[str] = Field(default=None, max_length=300)
    log_date: Optional[date] = None
