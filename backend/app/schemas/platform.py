from __future__ import annotations

from typing import Literal, Optional

from pydantic import BaseModel, Field


class EducationalContentCreate(BaseModel):
    slug: str = Field(min_length=2, max_length=120)
    category: str = Field(max_length=48)
    component_key: Optional[str] = Field(default=None, max_length=48)
    language: Literal["en", "hi", "mr"] = "en"
    title: str = Field(min_length=2, max_length=200)
    summary: str = Field(min_length=2, max_length=320)
    body: str = Field(min_length=5)
    reading_minutes: int = Field(default=3, ge=1, le=30)
    is_published: bool = True


class EducationalContentUpdate(BaseModel):
    title: Optional[str] = None
    summary: Optional[str] = None
    body: Optional[str] = None
    category: Optional[str] = None
    component_key: Optional[str] = None
    reading_minutes: Optional[int] = None
    is_published: Optional[bool] = None


class PositivityCreate(BaseModel):
    day_index: int = Field(ge=1, le=366)
    message_en: str = Field(min_length=5)
    message_hi: str = Field(min_length=2)
    message_mr: str = Field(min_length=2)
    theme: str = "warmth"


class MoodLogCreate(BaseModel):
    mood: Literal["peaceful", "hopeful", "comfortable", "tired", "tender"]
    note: Optional[str] = Field(default=None, max_length=240)


class AdminAssignDoctorRequest(BaseModel):
    patient_id: str
    doctor_id: str


class AdminUserStatusRequest(BaseModel):
    is_active: bool
    reason: Optional[str] = Field(default=None, max_length=240)
