from __future__ import annotations

from datetime import date, datetime
from typing import Literal, Optional

from pydantic import BaseModel, Field


class CareTaskCreate(BaseModel):
    patient_id: Optional[str] = None
    title: str = Field(min_length=2, max_length=160)
    title_hi: Optional[str] = None
    title_mr: Optional[str] = None
    instructions: str = Field(min_length=2)
    routine_period: Literal["morning", "afternoon", "evening", "bedtime", "custom"] = "morning"
    scheduled_time: str = Field(default="08:00", pattern=r"^\d{2}:\d{2}$")
    is_doctor_prescribed: bool = False


class TaskCompleteRequest(BaseModel):
    status: Literal["completed", "skipped", "not_confirmed", "not_recorded"] = "completed"
    log_date: Optional[date] = None
    notes: Optional[str] = None


class SleepScheduleUpsert(BaseModel):
    bedtime: str = Field(default="22:00", pattern=r"^\d{2}:\d{2}$")
    reminder_minutes_before: Literal[15, 30, 45] = 30
    timezone: str = "Asia/Kolkata"
    alarm_sound: str = "gentle_chime"
    voice_enabled: bool = True
    voice_language: Literal["en", "hi", "mr"] = "en"
    snooze_minutes: int = Field(default=10, ge=5, le=30)
    caregiver_escalation_minutes: int = Field(default=45, ge=10, le=180)
    is_enabled: bool = True


class ReminderActionRequest(BaseModel):
    action: Literal["confirm", "snooze", "trigger", "mark_unconfirmed"]
    snooze_minutes: Optional[int] = Field(default=None, ge=5, le=30)


class CaregiverLinkRequest(BaseModel):
    consent_code: str = Field(min_length=4, max_length=32)
    relationship_label: str = Field(default="Family Caregiver", max_length=80)
    consent_basis: Literal["patient_consent", "legal_representative"] = "patient_consent"


class CaregiverLinkUpdate(BaseModel):
    status: Optional[Literal["pending", "approved", "revoked"]] = None
    notify_missed_reminders: Optional[bool] = None
    notify_discomfort: Optional[bool] = None
    notify_rfid_alerts: Optional[bool] = None
    escalation_minutes: Optional[int] = Field(default=None, ge=10, le=180)


class QrGenerateRequest(BaseModel):
    label: str = Field(default="Primary Patient Identification QR", max_length=120)
    expiry_days: int = Field(default=180, ge=1, le=730)
    patient_id: Optional[str] = None


class QrScanRequest(BaseModel):
    token: str = Field(min_length=8)
    emergency_override: bool = False
    reason: Optional[str] = Field(default=None, max_length=240)


class QrRevokeRequest(BaseModel):
    qr_token_id: Optional[str] = None
    patient_id: Optional[str] = None
    reason: str = Field(default="Revoked by user for security", max_length=200)


class RfidRegisterRequest(BaseModel):
    denture_id: str
    tag_uid: str = Field(min_length=3, max_length=80)
    label: str = Field(min_length=2, max_length=140)


class RfidConnectRequest(BaseModel):
    tracker_id: str
    reader_code: Optional[str] = None
    connection_status: Literal["paired", "connected", "standby", "disconnected"] = "connected"


class RfidDetectionCreate(BaseModel):
    tracker_id: Optional[str] = None
    tag_uid: Optional[str] = None
    reader_code: str
    reported_location: Optional[str] = None
    signal_strength_rssi: Optional[int] = Field(default=None, ge=-120, le=0)
    proximity_zone: Literal["immediate", "near", "out_of_range"] = "near"
    notes: Optional[str] = None


class RfidReaderCreate(BaseModel):
    reader_code: str = Field(min_length=2, max_length=64)
    name: str = Field(min_length=2, max_length=160)
    location_label: str = Field(min_length=2, max_length=160)
    room_label: Optional[str] = None
