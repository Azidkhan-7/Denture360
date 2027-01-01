from __future__ import annotations

from datetime import date, datetime
from typing import Literal, Optional

from pydantic import BaseModel, Field


class PatientProfileUpdate(BaseModel):
    full_name: Optional[str] = Field(default=None, max_length=160)
    phone: Optional[str] = Field(default=None, max_length=32)
    preferred_language: Optional[Literal["en", "hi", "mr"]] = None
    date_of_birth: Optional[date] = None
    gender: Optional[str] = Field(default=None, max_length=32)
    address: Optional[str] = None
    emergency_contact_name: Optional[str] = Field(default=None, max_length=160)
    emergency_contact_phone: Optional[str] = Field(default=None, max_length=32)
    emergency_contact_relation: Optional[str] = Field(default=None, max_length=80)
    allergies: Optional[str] = None
    medications: Optional[str] = None
    medical_notes: Optional[str] = None
    memory_support_mode: Optional[bool] = None
    alzheimers_flag: Optional[bool] = None
    large_text_mode: Optional[bool] = None
    voice_guidance_enabled: Optional[bool] = None
    assigned_doctor_id: Optional[str] = None
    fcm_device_token: Optional[str] = None


class DentureCreate(BaseModel):
    label: str = Field(min_length=2, max_length=120)
    denture_type: Literal["complete", "rpd"]
    arch: Literal["upper", "lower", "both"]
    material: Optional[str] = Field(default="Heat-cured PMMA acrylic", max_length=160)
    clasp_details: Optional[str] = None
    fitting_date: Optional[date] = None
    replacement_due_date: Optional[date] = None
    lab_name: Optional[str] = None
    care_instructions: Optional[str] = None


class DentureUpdate(BaseModel):
    label: Optional[str] = None
    material: Optional[str] = None
    clasp_details: Optional[str] = None
    fitting_date: Optional[date] = None
    replacement_due_date: Optional[date] = None
    lab_name: Optional[str] = None
    care_instructions: Optional[str] = None
    status: Optional[Literal["active", "replaced", "repair", "lost"]] = None


class PatientHistoryCreate(BaseModel):
    record_type: Literal[
        "fitting",
        "treatment",
        "adaptation",
        "profile_snapshot",
        "medication",
        "appointment",
        "hygiene_note",
        "replacement",
    ] = "treatment"
    title: str = Field(min_length=2, max_length=200)
    description: str = Field(min_length=2)
    denture_id: Optional[str] = None


class DoctorVerifyRequest(BaseModel):
    doctor_id: str
    status: Literal["verified", "rejected", "suspended", "pending", "documents_requested"]
    verification_notes: Optional[str] = Field(default=None, max_length=1000)


class DoctorProfileUpdate(BaseModel):
    full_name: Optional[str] = None
    phone: Optional[str] = None
    qualification: Optional[str] = None
    specialization: Optional[str] = None
    clinic_name: Optional[str] = None
    clinic_address: Optional[str] = None
    bio: Optional[str] = None
    years_experience: Optional[int] = Field(default=None, ge=0, le=70)
    consultation_fee: Optional[float] = Field(default=None, ge=0)


class AvailabilitySlotInput(BaseModel):
    day_of_week: int = Field(ge=0, le=6)
    start_time: str = Field(pattern=r"^\d{2}:\d{2}$")
    end_time: str = Field(pattern=r"^\d{2}:\d{2}$")
    slot_duration_minutes: int = Field(default=30, ge=15, le=90)
    is_active: bool = True


class AppointmentCreate(BaseModel):
    doctor_id: str
    patient_id: Optional[str] = None
    appointment_date: date
    slot_time: str = Field(pattern=r"^\d{2}:\d{2}$")
    duration_minutes: int = Field(default=30, ge=15, le=90)
    reason: str = Field(min_length=2, max_length=240)
    visit_type: str = Field(default="routine_check", max_length=40)
    patient_notes: Optional[str] = None


class AppointmentUpdate(BaseModel):
    appointment_date: Optional[date] = None
    slot_time: Optional[str] = Field(default=None, pattern=r"^\d{2}:\d{2}$")
    status: Optional[Literal["requested", "confirmed", "completed", "cancelled", "rescheduled", "no_show"]] = None
    consultation_notes: Optional[str] = None
    follow_up_date: Optional[date] = None
    cancelled_reason: Optional[str] = None
    patient_notes: Optional[str] = None


class ClinicalNoteCreate(BaseModel):
    patient_id: str
    appointment_id: Optional[str] = None
    note_type: str = Field(default="consultation", max_length=40)
    title: str = Field(min_length=2, max_length=200)
    body: str = Field(min_length=2)
    care_instruction_override: Optional[str] = None
    is_visible_to_patient: bool = True


class DiscomfortCreate(BaseModel):
    denture_id: Optional[str] = None
    location: str = Field(min_length=2, max_length=120)
    symptom_type: str = Field(min_length=2, max_length=80)
    severity: int = Field(ge=1, le=5)
    description: str = Field(min_length=2)


class DiscomfortReview(BaseModel):
    status: Literal["open", "reviewed", "resolved"] = "reviewed"
    doctor_response: str = Field(min_length=2)


class PatientInstructionUpdate(BaseModel):
    doctor_care_instructions: str = Field(min_length=2)
    update_bedtime_override: bool = True
