"""Normalized SQLAlchemy 2.0 models for Denture Care Connect.

Compatible with PostgreSQL 15+ (production) and SQLite 3 (Phase 1 local dev).
Includes all 22 core tables requested in the architecture specification plus
supporting tables for refresh token revocation, doctor availability, positivity
messages, favorites, mood logs, and dental document metadata.
"""

from __future__ import annotations

from datetime import date, datetime, timezone
import uuid
from typing import Optional

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Date,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base


def _uuid() -> str:
    return str(uuid.uuid4())


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


class TimestampMixin:
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=_utcnow, nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=_utcnow, onupdate=_utcnow, nullable=False
    )


# 1. users
class User(Base, TimestampMixin):
    __tablename__ = "users"
    __table_args__ = (
        CheckConstraint("role IN ('patient','doctor','caregiver','admin','SUPER_ADMIN')", name="ck_users_role"),
        CheckConstraint("preferred_language IN ('en','hi','mr')", name="ck_users_lang"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    email: Mapped[str] = mapped_column(String(255), unique=True, index=True, nullable=False)
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    full_name: Mapped[str] = mapped_column(String(160), nullable=False)
    phone: Mapped[Optional[str]] = mapped_column(String(32), nullable=True)
    role: Mapped[str] = mapped_column(String(24), index=True, nullable=False)
    admin_code: Mapped[Optional[str]] = mapped_column(String(32), unique=True, index=True, nullable=True)
    preferred_language: Mapped[str] = mapped_column(String(8), default="en", nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    is_sample_data: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    fcm_device_token: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    last_login_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)

    patient_profile: Mapped[Optional[Patient]] = relationship(back_populates="user", uselist=False)
    doctor_profile: Mapped[Optional[Doctor]] = relationship(
        back_populates="user", uselist=False, foreign_keys="Doctor.user_id"
    )
    caregiver_profile: Mapped[Optional[Caregiver]] = relationship(back_populates="user", uselist=False)


# Supporting: refresh_tokens (secure logout/revocation)
class RefreshToken(Base):
    __tablename__ = "refresh_tokens"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False)
    token_hash: Mapped[str] = mapped_column(String(64), unique=True, index=True, nullable=False)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    revoked_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, nullable=False)


# 2. doctors
class Doctor(Base, TimestampMixin):
    __tablename__ = "doctors"
    __table_args__ = (
        CheckConstraint(
            "verification_status IN ('pending','verified','rejected','suspended','documents_requested')",
            name="ck_doctors_verification_status",
        ),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), unique=True, nullable=False)
    license_number: Mapped[str] = mapped_column(String(80), unique=True, nullable=False)
    qualification: Mapped[str] = mapped_column(String(200), nullable=False)
    specialization: Mapped[str] = mapped_column(String(160), nullable=False)
    clinic_name: Mapped[Optional[str]] = mapped_column(String(200), nullable=True)
    clinic_address: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    bio: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    years_experience: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    consultation_fee: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    verification_status: Mapped[str] = mapped_column(String(24), default="pending", index=True, nullable=False)
    verified_by_user_id: Mapped[Optional[str]] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    verified_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    verification_notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    user: Mapped[User] = relationship(back_populates="doctor_profile", foreign_keys=[user_id])
    availability: Mapped[list[DoctorAvailability]] = relationship(
        back_populates="doctor", cascade="all, delete-orphan"
    )
    assigned_patients: Mapped[list[Patient]] = relationship(back_populates="assigned_doctor")


# Supporting: doctor_availability
class DoctorAvailability(Base):
    __tablename__ = "doctor_availability"
    __table_args__ = (
        CheckConstraint("day_of_week >= 0 AND day_of_week <= 6", name="ck_doc_avail_day"),
        UniqueConstraint("doctor_id", "day_of_week", "start_time", "end_time", name="uq_doc_avail_window"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    doctor_id: Mapped[str] = mapped_column(ForeignKey("doctors.id", ondelete="CASCADE"), index=True, nullable=False)
    day_of_week: Mapped[int] = mapped_column(Integer, nullable=False)  # 0=Mon .. 6=Sun
    start_time: Mapped[str] = mapped_column(String(5), nullable=False)  # HH:MM
    end_time: Mapped[str] = mapped_column(String(5), nullable=False)    # HH:MM
    slot_duration_minutes: Mapped[int] = mapped_column(Integer, default=30, nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    doctor: Mapped[Doctor] = relationship(back_populates="availability")


# 3. patients
class Patient(Base, TimestampMixin):
    __tablename__ = "patients"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), unique=True, nullable=False)
    patient_code: Mapped[str] = mapped_column(String(32), unique=True, index=True, nullable=False)
    date_of_birth: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    gender: Mapped[Optional[str]] = mapped_column(String(32), nullable=True)
    address: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    emergency_contact_name: Mapped[Optional[str]] = mapped_column(String(160), nullable=True)
    emergency_contact_phone: Mapped[Optional[str]] = mapped_column(String(32), nullable=True)
    emergency_contact_relation: Mapped[Optional[str]] = mapped_column(String(80), nullable=True)
    allergies: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    medications: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    medical_notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    memory_support_mode: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    alzheimers_flag: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    large_text_mode: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    voice_guidance_enabled: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    consent_code: Mapped[str] = mapped_column(String(16), unique=True, index=True, nullable=False)
    assigned_doctor_id: Mapped[Optional[str]] = mapped_column(
        ForeignKey("doctors.id", ondelete="SET NULL"), index=True, nullable=True
    )
    doctor_care_instructions: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    user: Mapped[User] = relationship(back_populates="patient_profile")
    assigned_doctor: Mapped[Optional[Doctor]] = relationship(back_populates="assigned_patients")
    dentures: Mapped[list[Denture]] = relationship(back_populates="patient", cascade="all, delete-orphan")


# 4. caregivers
class Caregiver(Base, TimestampMixin):
    __tablename__ = "caregivers"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), unique=True, nullable=False)
    relationship_default: Mapped[Optional[str]] = mapped_column(String(80), nullable=True)
    emergency_available: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    notification_preferences_json: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    user: Mapped[User] = relationship(back_populates="caregiver_profile")
    links: Mapped[list[CaregiverLink]] = relationship(back_populates="caregiver", cascade="all, delete-orphan")


# 5. caregiver_links
class CaregiverLink(Base, TimestampMixin):
    __tablename__ = "caregiver_links"
    __table_args__ = (
        CheckConstraint("status IN ('pending','approved','revoked')", name="ck_caregiver_link_status"),
        UniqueConstraint("caregiver_id", "patient_id", name="uq_caregiver_patient_link"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    caregiver_id: Mapped[str] = mapped_column(ForeignKey("caregivers.id", ondelete="CASCADE"), index=True, nullable=False)
    patient_id: Mapped[str] = mapped_column(ForeignKey("patients.id", ondelete="CASCADE"), index=True, nullable=False)
    relationship_label: Mapped[str] = mapped_column(String(80), default="Family Member", nullable=False)
    status: Mapped[str] = mapped_column(String(24), default="pending", index=True, nullable=False)
    consent_basis: Mapped[str] = mapped_column(
        String(80), default="patient_consent", nullable=False
    )  # patient_consent | legal_representative
    authorized_by_user_id: Mapped[Optional[str]] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    authorized_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    notify_missed_reminders: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    notify_discomfort: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    notify_rfid_alerts: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    escalation_minutes: Mapped[int] = mapped_column(Integer, default=45, nullable=False)

    caregiver: Mapped[Caregiver] = relationship(back_populates="links")
    patient: Mapped[Patient] = relationship()


# 6. dentures
class Denture(Base, TimestampMixin):
    __tablename__ = "dentures"
    __table_args__ = (
        CheckConstraint("denture_type IN ('complete','rpd')", name="ck_dentures_type"),
        CheckConstraint("arch IN ('upper','lower','both')", name="ck_dentures_arch"),
        CheckConstraint("status IN ('active','replaced','repair','lost')", name="ck_dentures_status"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    patient_id: Mapped[str] = mapped_column(ForeignKey("patients.id", ondelete="CASCADE"), index=True, nullable=False)
    denture_code: Mapped[str] = mapped_column(String(40), unique=True, index=True, nullable=False)
    label: Mapped[str] = mapped_column(String(120), nullable=False)
    denture_type: Mapped[str] = mapped_column(String(24), nullable=False)  # complete | rpd
    arch: Mapped[str] = mapped_column(String(16), nullable=False)          # upper | lower | both
    material: Mapped[Optional[str]] = mapped_column(String(160), nullable=True)
    clasp_details: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    fitting_date: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    replacement_due_date: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    lab_name: Mapped[Optional[str]] = mapped_column(String(160), nullable=True)
    care_instructions: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    status: Mapped[str] = mapped_column(String(24), default="active", nullable=False)

    patient: Mapped[Patient] = relationship(back_populates="dentures")


# 7. patient_history (append-only / immutable historical records)
class PatientHistory(Base):
    __tablename__ = "patient_history"
    __table_args__ = (
        Index("ix_patient_history_patient_recorded", "patient_id", "recorded_at"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    patient_id: Mapped[str] = mapped_column(ForeignKey("patients.id", ondelete="CASCADE"), index=True, nullable=False)
    record_type: Mapped[str] = mapped_column(
        String(40), index=True, nullable=False
    )  # fitting | treatment | adaptation | profile_snapshot | medication | appointment | hygiene_note | replacement
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    recorded_by_user_id: Mapped[Optional[str]] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    denture_id: Mapped[Optional[str]] = mapped_column(ForeignKey("dentures.id", ondelete="SET NULL"), nullable=True)
    metadata_json: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    recorded_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, nullable=False)


# Supporting: patient_documents
class PatientDocument(Base):
    __tablename__ = "patient_documents"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    patient_id: Mapped[str] = mapped_column(ForeignKey("patients.id", ondelete="CASCADE"), index=True, nullable=False)
    uploaded_by_user_id: Mapped[Optional[str]] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    document_type: Mapped[str] = mapped_column(String(48), default="record", nullable=False)
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    original_filename: Mapped[str] = mapped_column(String(255), nullable=False)
    storage_key: Mapped[str] = mapped_column(String(255), unique=True, nullable=False)
    content_type: Mapped[str] = mapped_column(String(120), nullable=False)
    size_bytes: Mapped[int] = mapped_column(Integer, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, nullable=False)


# 8. appointments
class Appointment(Base, TimestampMixin):
    __tablename__ = "appointments"
    __table_args__ = (
        CheckConstraint(
            "status IN ('requested','confirmed','completed','cancelled','rescheduled','no_show')",
            name="ck_appointments_status",
        ),
        Index("ix_appointments_doctor_date", "doctor_id", "appointment_date", "slot_time"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    patient_id: Mapped[str] = mapped_column(ForeignKey("patients.id", ondelete="CASCADE"), index=True, nullable=False)
    doctor_id: Mapped[str] = mapped_column(ForeignKey("doctors.id", ondelete="CASCADE"), index=True, nullable=False)
    appointment_date: Mapped[date] = mapped_column(Date, index=True, nullable=False)
    slot_time: Mapped[str] = mapped_column(String(5), nullable=False)  # HH:MM
    duration_minutes: Mapped[int] = mapped_column(Integer, default=30, nullable=False)
    reason: Mapped[str] = mapped_column(String(240), nullable=False)
    visit_type: Mapped[str] = mapped_column(String(40), default="routine_check", nullable=False)
    status: Mapped[str] = mapped_column(String(24), default="requested", index=True, nullable=False)
    patient_notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    consultation_notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    follow_up_date: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    cancelled_reason: Mapped[Optional[str]] = mapped_column(Text, nullable=True)


# 9. clinical_notes
class ClinicalNote(Base, TimestampMixin):
    __tablename__ = "clinical_notes"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    patient_id: Mapped[str] = mapped_column(ForeignKey("patients.id", ondelete="CASCADE"), index=True, nullable=False)
    doctor_id: Mapped[str] = mapped_column(ForeignKey("doctors.id", ondelete="CASCADE"), index=True, nullable=False)
    appointment_id: Mapped[Optional[str]] = mapped_column(
        ForeignKey("appointments.id", ondelete="SET NULL"), nullable=True
    )
    note_type: Mapped[str] = mapped_column(String(40), default="consultation", nullable=False)
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    body: Mapped[str] = mapped_column(Text, nullable=False)
    care_instruction_override: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    is_visible_to_patient: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)


# 10. care_tasks
class CareTask(Base, TimestampMixin):
    __tablename__ = "care_tasks"
    __table_args__ = (
        CheckConstraint("routine_period IN ('morning','afternoon','evening','bedtime','custom')", name="ck_care_task_period"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    patient_id: Mapped[str] = mapped_column(ForeignKey("patients.id", ondelete="CASCADE"), index=True, nullable=False)
    created_by_user_id: Mapped[Optional[str]] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    title: Mapped[str] = mapped_column(String(160), nullable=False)
    title_hi: Mapped[Optional[str]] = mapped_column(String(200), nullable=True)
    title_mr: Mapped[Optional[str]] = mapped_column(String(200), nullable=True)
    instructions: Mapped[str] = mapped_column(Text, nullable=False)
    routine_period: Mapped[str] = mapped_column(String(24), default="morning", nullable=False)
    scheduled_time: Mapped[str] = mapped_column(String(5), default="08:00", nullable=False)
    is_doctor_prescribed: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    sort_order: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)


# 11. task_logs (explicitly distinguishes completed / skipped / not_confirmed / not_recorded)
class TaskLog(Base, TimestampMixin):
    __tablename__ = "task_logs"
    __table_args__ = (
        CheckConstraint(
            "status IN ('completed','skipped','not_confirmed','not_recorded')",
            name="ck_task_log_status",
        ),
        UniqueConstraint("care_task_id", "log_date", name="uq_task_log_daily"),
        Index("ix_task_logs_patient_date", "patient_id", "log_date"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    care_task_id: Mapped[str] = mapped_column(ForeignKey("care_tasks.id", ondelete="CASCADE"), index=True, nullable=False)
    patient_id: Mapped[str] = mapped_column(ForeignKey("patients.id", ondelete="CASCADE"), index=True, nullable=False)
    log_date: Mapped[date] = mapped_column(Date, index=True, nullable=False)
    status: Mapped[str] = mapped_column(String(24), default="not_recorded", nullable=False)
    completed_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    recorded_by_user_id: Mapped[Optional[str]] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), nullable=True)


# 12. sleep_schedules
class SleepSchedule(Base, TimestampMixin):
    __tablename__ = "sleep_schedules"
    __table_args__ = (
        CheckConstraint("reminder_minutes_before IN (15, 30, 45)", name="ck_sleep_minutes_before"),
        CheckConstraint("voice_language IN ('en','hi','mr')", name="ck_sleep_voice_lang"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    patient_id: Mapped[str] = mapped_column(ForeignKey("patients.id", ondelete="CASCADE"), unique=True, nullable=False)
    bedtime: Mapped[str] = mapped_column(String(5), default="22:00", nullable=False)  # HH:MM
    reminder_minutes_before: Mapped[int] = mapped_column(Integer, default=30, nullable=False)
    calculated_reminder_time: Mapped[str] = mapped_column(String(5), default="21:30", nullable=False)
    timezone: Mapped[str] = mapped_column(String(64), default="Asia/Kolkata", nullable=False)
    alarm_sound: Mapped[str] = mapped_column(String(48), default="gentle_chime", nullable=False)
    voice_enabled: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    voice_language: Mapped[str] = mapped_column(String(8), default="en", nullable=False)
    snooze_minutes: Mapped[int] = mapped_column(Integer, default=10, nullable=False)
    caregiver_escalation_minutes: Mapped[int] = mapped_column(Integer, default=45, nullable=False)
    doctor_override_message: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    is_enabled: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)


# 13. reminders
class Reminder(Base, TimestampMixin):
    __tablename__ = "reminders"
    __table_args__ = (
        CheckConstraint(
            "status IN ('scheduled','triggered','snoozed','confirmed','not_confirmed','cancelled')",
            name="ck_reminders_status",
        ),
        Index("ix_reminders_patient_scheduled", "patient_id", "scheduled_for"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    patient_id: Mapped[str] = mapped_column(ForeignKey("patients.id", ondelete="CASCADE"), index=True, nullable=False)
    sleep_schedule_id: Mapped[Optional[str]] = mapped_column(
        ForeignKey("sleep_schedules.id", ondelete="SET NULL"), nullable=True
    )
    reminder_type: Mapped[str] = mapped_column(String(32), default="bedtime_removal", nullable=False)
    title: Mapped[str] = mapped_column(String(180), nullable=False)
    message: Mapped[str] = mapped_column(Text, nullable=False)
    language: Mapped[str] = mapped_column(String(8), default="en", nullable=False)
    scheduled_for: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    status: Mapped[str] = mapped_column(String(24), default="scheduled", index=True, nullable=False)
    snoozed_until: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    confirmed_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    caregiver_notified_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    is_doctor_instruction: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)


# 14. discomfort_logs
class DiscomfortLog(Base, TimestampMixin):
    __tablename__ = "discomfort_logs"
    __table_args__ = (
        CheckConstraint("severity >= 1 AND severity <= 5", name="ck_discomfort_severity"),
        CheckConstraint("status IN ('open','reviewed','resolved')", name="ck_discomfort_status"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    patient_id: Mapped[str] = mapped_column(ForeignKey("patients.id", ondelete="CASCADE"), index=True, nullable=False)
    denture_id: Mapped[Optional[str]] = mapped_column(ForeignKey("dentures.id", ondelete="SET NULL"), nullable=True)
    location: Mapped[str] = mapped_column(String(120), nullable=False)  # upper gum, clasp area, molar, palate...
    symptom_type: Mapped[str] = mapped_column(String(80), nullable=False)  # soreness, loose_fit, rubbing, ulcer...
    severity: Mapped[int] = mapped_column(Integer, nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    status: Mapped[str] = mapped_column(String(24), default="open", index=True, nullable=False)
    doctor_response: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    reviewed_by_doctor_id: Mapped[Optional[str]] = mapped_column(
        ForeignKey("doctors.id", ondelete="SET NULL"), nullable=True
    )
    reviewed_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)


# 15. patient_qr_tokens (opaque random token only — NO medical data embedded in QR)
class PatientQrToken(Base, TimestampMixin):
    __tablename__ = "patient_qr_tokens"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    patient_id: Mapped[str] = mapped_column(ForeignKey("patients.id", ondelete="CASCADE"), index=True, nullable=False)
    token: Mapped[str] = mapped_column(String(96), unique=True, index=True, nullable=False)
    token_hash: Mapped[str] = mapped_column(String(64), unique=True, index=True, nullable=False)
    label: Mapped[str] = mapped_column(String(120), default="Primary Patient Identification QR", nullable=False)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    is_revoked: Mapped[bool] = mapped_column(Boolean, default=False, index=True, nullable=False)
    revoked_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    revoked_reason: Mapped[Optional[str]] = mapped_column(String(200), nullable=True)
    created_by_user_id: Mapped[Optional[str]] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), nullable=True)


# 16. qr_access_logs
class QrAccessLog(Base):
    __tablename__ = "qr_access_logs"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    qr_token_id: Mapped[Optional[str]] = mapped_column(
        ForeignKey("patient_qr_tokens.id", ondelete="SET NULL"), index=True, nullable=True
    )
    patient_id: Mapped[Optional[str]] = mapped_column(
        ForeignKey("patients.id", ondelete="SET NULL"), index=True, nullable=True
    )
    scanned_by_user_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False)
    access_granted: Mapped[bool] = mapped_column(Boolean, nullable=False)
    access_mode: Mapped[str] = mapped_column(
        String(32), default="assigned_doctor", nullable=False
    )  # assigned_doctor | emergency_override | admin_audit | denied
    reason: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    ip_address: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    accessed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, index=True, nullable=False)


# 17. rfid_readers
class RfidReader(Base, TimestampMixin):
    __tablename__ = "rfid_readers"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    reader_code: Mapped[str] = mapped_column(String(64), unique=True, index=True, nullable=False)
    name: Mapped[str] = mapped_column(String(160), nullable=False)
    location_label: Mapped[str] = mapped_column(String(160), nullable=False)  # proximity zone e.g. "Nightstand Case"
    room_label: Mapped[Optional[str]] = mapped_column(String(120), nullable=True)
    hardware_type: Mapped[str] = mapped_column(String(64), default="SIMULATED_PHASE1_READER", nullable=False)
    is_online: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    is_simulated: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    last_heartbeat_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)


# 18. rfid_devices (tag paired to denture)
class RfidDevice(Base, TimestampMixin):
    __tablename__ = "rfid_devices"
    __table_args__ = (
        CheckConstraint("connection_status IN ('paired','connected','standby','disconnected')", name="ck_rfid_conn"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    denture_id: Mapped[str] = mapped_column(ForeignKey("dentures.id", ondelete="CASCADE"), unique=True, nullable=False)
    patient_id: Mapped[str] = mapped_column(ForeignKey("patients.id", ondelete="CASCADE"), index=True, nullable=False)
    tag_uid: Mapped[str] = mapped_column(String(80), unique=True, index=True, nullable=False)
    label: Mapped[str] = mapped_column(String(140), nullable=False)
    hardware_adapter: Mapped[str] = mapped_column(String(40), default="simulated", nullable=False)
    is_simulated: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    connection_status: Mapped[str] = mapped_column(String(24), default="connected", nullable=False)
    battery_percent: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    last_reader_id: Mapped[Optional[str]] = mapped_column(
        ForeignKey("rfid_readers.id", ondelete="SET NULL"), nullable=True
    )
    last_detected_location: Mapped[Optional[str]] = mapped_column(String(160), nullable=True)
    last_detected_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)


# 19. rfid_detections
class RfidDetection(Base):
    __tablename__ = "rfid_detections"
    __table_args__ = (
        Index("ix_rfid_detections_device_time", "rfid_device_id", "detected_at"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    rfid_device_id: Mapped[str] = mapped_column(
        ForeignKey("rfid_devices.id", ondelete="CASCADE"), index=True, nullable=False
    )
    rfid_reader_id: Mapped[Optional[str]] = mapped_column(
        ForeignKey("rfid_readers.id", ondelete="SET NULL"), index=True, nullable=True
    )
    reported_location: Mapped[str] = mapped_column(String(160), nullable=False)
    signal_strength_rssi: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    proximity_zone: Mapped[str] = mapped_column(String(40), default="near", nullable=False)  # immediate | near | out_of_range
    is_simulated: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    data_source: Mapped[str] = mapped_column(String(40), default="SIMULATED_PHASE1", nullable=False)
    alert_generated: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    detected_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, nullable=False)


# 20. notifications
class Notification(Base):
    __tablename__ = "notifications"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False)
    category: Mapped[str] = mapped_column(
        String(40), index=True, nullable=False
    )  # bedtime_reminder | caregiver_alert | appointment | rfid_demo_alert | discomfort | system | qr_access
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    body: Mapped[str] = mapped_column(Text, nullable=False)
    severity: Mapped[str] = mapped_column(String(16), default="info", nullable=False)
    delivery_channel: Mapped[str] = mapped_column(String(32), default="in_app_dev", nullable=False)
    is_read: Mapped[bool] = mapped_column(Boolean, default=False, index=True, nullable=False)
    is_simulated: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    metadata_json: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, index=True, nullable=False)


# 21. educational_content
class EducationalContent(Base, TimestampMixin):
    __tablename__ = "educational_content"
    __table_args__ = (
        CheckConstraint("language IN ('en','hi','mr')", name="ck_edu_lang"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    slug: Mapped[str] = mapped_column(String(120), unique=True, index=True, nullable=False)
    category: Mapped[str] = mapped_column(
        String(48), index=True, nullable=False
    )  # hygiene | storage | complete_denture | rpd_clasp | nutrition | adaptation | 3d_component
    component_key: Mapped[Optional[str]] = mapped_column(
        String(48), index=True, nullable=True
    )  # tooth | gum_base | clasp | major_connector
    language: Mapped[str] = mapped_column(String(8), default="en", nullable=False)
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    summary: Mapped[str] = mapped_column(String(320), nullable=False)
    body: Mapped[str] = mapped_column(Text, nullable=False)
    disclaimer: Mapped[str] = mapped_column(
        String(320),
        default="Educational guidance only. Always follow your dentist's personalized advice.",
        nullable=False,
    )
    reading_minutes: Mapped[int] = mapped_column(Integer, default=3, nullable=False)
    is_published: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    created_by_user_id: Mapped[Optional[str]] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), nullable=True)


# Supporting: positivity_messages (Daily Dose of Positivity EN/HI/MR)
class PositivityMessage(Base, TimestampMixin):
    __tablename__ = "positivity_messages"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    day_index: Mapped[int] = mapped_column(Integer, unique=True, nullable=False)
    message_en: Mapped[str] = mapped_column(Text, nullable=False)
    message_hi: Mapped[str] = mapped_column(Text, nullable=False)
    message_mr: Mapped[str] = mapped_column(Text, nullable=False)
    theme: Mapped[str] = mapped_column(String(48), default="warmth", nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)


# Supporting: favorite_messages
class FavoriteMessage(Base):
    __tablename__ = "favorite_messages"
    __table_args__ = (
        UniqueConstraint("user_id", "positivity_message_id", name="uq_user_favorite_msg"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False)
    positivity_message_id: Mapped[str] = mapped_column(
        ForeignKey("positivity_messages.id", ondelete="CASCADE"), nullable=False
    )
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, nullable=False)


# Supporting: mood_logs
class MoodLog(Base):
    __tablename__ = "mood_logs"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False)
    mood: Mapped[str] = mapped_column(String(32), nullable=False)  # peaceful | hopeful | comfortable | tired | tender
    note: Mapped[Optional[str]] = mapped_column(String(240), nullable=True)
    log_date: Mapped[date] = mapped_column(Date, index=True, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, nullable=False)


# 22. audit_logs
class AuditLog(Base):
    __tablename__ = "audit_logs"
    __table_args__ = (
        Index("ix_audit_logs_created_action", "created_at", "action"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    actor_user_id: Mapped[Optional[str]] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), index=True, nullable=True
    )
    action: Mapped[str] = mapped_column(String(80), index=True, nullable=False)
    entity_type: Mapped[str] = mapped_column(String(64), index=True, nullable=False)
    entity_id: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    outcome: Mapped[str] = mapped_column(String(24), default="success", nullable=False)
    details_json: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    ip_address: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, nullable=False)


# ---------------------------------------------------------------------------
# Video Learning Hub (additive tables — leaves educational_content untouched)
# ---------------------------------------------------------------------------

# 23. video_categories
class VideoCategory(Base, TimestampMixin):
    __tablename__ = "video_categories"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    slug: Mapped[str] = mapped_column(String(80), unique=True, index=True, nullable=False)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    description: Mapped[str] = mapped_column(String(320), nullable=False)
    icon_key: Mapped[str] = mapped_column(String(40), default="play-circle", nullable=False)
    sort_order: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    videos: Mapped[list[EducationalVideo]] = relationship(back_populates="category")


# 24. educational_videos
class EducationalVideo(Base, TimestampMixin):
    __tablename__ = "educational_videos"
    __table_args__ = (
        CheckConstraint(
            "availability_status IN ('available','unavailable','restricted')",
            name="ck_edu_videos_availability",
        ),
        Index("ix_edu_videos_pub_feat_cat", "is_published", "is_featured", "category_id"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    youtube_video_id: Mapped[str] = mapped_column(String(20), unique=True, index=True, nullable=False)
    category_id: Mapped[str] = mapped_column(
        ForeignKey("video_categories.id", ondelete="RESTRICT"), index=True, nullable=False
    )
    title: Mapped[str] = mapped_column(String(220), nullable=False)
    description: Mapped[str] = mapped_column(Text, default="", nullable=False)
    thumbnail_url: Mapped[str] = mapped_column(String(500), nullable=False)
    channel_name: Mapped[str] = mapped_column(String(180), nullable=False)
    channel_id: Mapped[Optional[str]] = mapped_column(String(80), nullable=True)
    duration_seconds: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    duration_label: Mapped[str] = mapped_column(String(20), default="0:00", nullable=False)
    published_at_youtube: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    is_embeddable: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    availability_status: Mapped[str] = mapped_column(String(24), default="available", nullable=False)
    source_credibility_note: Mapped[Optional[str]] = mapped_column(String(240), nullable=True)
    disclaimer: Mapped[str] = mapped_column(
        String(360),
        default="Videos are for general educational purposes and do not replace professional dental consultation.",
        nullable=False,
    )
    is_featured: Mapped[bool] = mapped_column(Boolean, default=False, index=True, nullable=False)
    is_published: Mapped[bool] = mapped_column(Boolean, default=False, index=True, nullable=False)
    approved_by_user_id: Mapped[Optional[str]] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    approved_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    metadata_refreshed_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    created_by_user_id: Mapped[Optional[str]] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )

    category: Mapped[VideoCategory] = relationship(back_populates="videos")


# 25. user_saved_videos (Watch Later — private per user)
class UserSavedVideo(Base):
    __tablename__ = "user_saved_videos"
    __table_args__ = (
        UniqueConstraint("user_id", "video_id", name="uq_user_saved_video"),
        Index("ix_user_saved_videos_user_created", "user_id", "created_at"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False)
    video_id: Mapped[str] = mapped_column(
        ForeignKey("educational_videos.id", ondelete="CASCADE"), index=True, nullable=False
    )
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, nullable=False)


# 26. video_watch_history (Recently Watched — private per user)
class VideoWatchHistory(Base):
    __tablename__ = "video_watch_history"
    __table_args__ = (
        UniqueConstraint("user_id", "video_id", name="uq_user_video_watch"),
        Index("ix_video_watch_history_user_last", "user_id", "last_watched_at"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False)
    video_id: Mapped[str] = mapped_column(
        ForeignKey("educational_videos.id", ondelete="CASCADE"), index=True, nullable=False
    )
    watch_count: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    last_watched_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, nullable=False)


# 27. user_video_completions (Completed status — private per user)
class UserVideoCompletion(Base):
    __tablename__ = "user_video_completions"
    __table_args__ = (
        UniqueConstraint("user_id", "video_id", name="uq_user_video_completion"),
        Index("ix_user_video_completions_user_done", "user_id", "completed_at"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False)
    video_id: Mapped[str] = mapped_column(
        ForeignKey("educational_videos.id", ondelete="CASCADE"), index=True, nullable=False
    )
    completed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, nullable=False)


# 28. youtube_search_cache (quota protection & search caching)
class YouTubeSearchCache(Base):
    __tablename__ = "youtube_search_cache"
    __table_args__ = (
        Index("ix_yt_cache_created", "created_at"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    query_hash: Mapped[str] = mapped_column(String(64), unique=True, index=True, nullable=False)
    query_text: Mapped[str] = mapped_column(String(240), nullable=False)
    max_results: Mapped[int] = mapped_column(Integer, default=10, nullable=False)
    response_json: Mapped[str] = mapped_column(Text, nullable=False)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, nullable=False)


# ---------------------------------------------------------------------------
# Daily Positivity with Gemini (additive tables — reuses mood_logs directly)
# ---------------------------------------------------------------------------

# 29. positivity_generated_items (dynamic AI/fallback history & cache per user)
class PositivityGeneratedItem(Base):
    __tablename__ = "positivity_generated_items"
    __table_args__ = (
        CheckConstraint(
            "content_type IN ('thought','challenge','gratitude_prompt','affirmation')",
            name="ck_pos_gen_content_type",
        ),
        CheckConstraint("language IN ('en','hi','mr')", name="ck_pos_gen_lang"),
        CheckConstraint("source IN ('gemini','fallback')", name="ck_pos_gen_source"),
        Index(
            "ix_pos_gen_user_type_lang_created",
            "user_id",
            "content_type",
            "language",
            "created_at",
        ),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False)
    content_type: Mapped[str] = mapped_column(String(32), index=True, nullable=False)
    language: Mapped[str] = mapped_column(String(8), default="en", nullable=False)
    mood_context: Mapped[Optional[str]] = mapped_column(String(32), nullable=True)
    preference_context: Mapped[Optional[str]] = mapped_column(String(48), nullable=True)
    content_text: Mapped[str] = mapped_column(Text, nullable=False)
    challenge_title: Mapped[Optional[str]] = mapped_column(String(140), nullable=True)
    challenge_category: Mapped[Optional[str]] = mapped_column(String(48), nullable=True)
    source: Mapped[str] = mapped_column(String(24), default="fallback", nullable=False)
    model_name: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    safety_notice: Mapped[Optional[str]] = mapped_column(String(240), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, index=True, nullable=False)


# 30. positivity_saved_thoughts (user's favourite generated thoughts/affirmations)
class PositivitySavedThought(Base):
    __tablename__ = "positivity_saved_thoughts"
    __table_args__ = (
        UniqueConstraint("user_id", "generated_item_id", name="uq_pos_saved_user_item"),
        Index("ix_pos_saved_user_created", "user_id", "created_at"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False)
    generated_item_id: Mapped[str] = mapped_column(
        ForeignKey("positivity_generated_items.id", ondelete="CASCADE"), index=True, nullable=False
    )
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, nullable=False)


# 31. positivity_challenge_completions (duplicate-safe completed challenges)
class PositivityChallengeCompletion(Base):
    __tablename__ = "positivity_challenge_completions"
    __table_args__ = (
        UniqueConstraint("user_id", "generated_item_id", name="uq_pos_challenge_user_item"),
        Index("ix_pos_challenge_user_done", "user_id", "completed_at"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False)
    generated_item_id: Mapped[str] = mapped_column(
        ForeignKey("positivity_generated_items.id", ondelete="CASCADE"), index=True, nullable=False
    )
    completed_date: Mapped[date] = mapped_column(Date, index=True, nullable=False)
    completed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, nullable=False)


# 32. gratitude_journal_entries (strictly private owner-only journal, max 3/session)
class GratitudeJournalEntry(Base, TimestampMixin):
    __tablename__ = "gratitude_journal_entries"
    __table_args__ = (
        CheckConstraint("slot_number BETWEEN 1 AND 3", name="ck_gratitude_slot_range"),
        UniqueConstraint("user_id", "session_date", "slot_number", name="uq_gratitude_user_date_slot"),
        Index("ix_gratitude_user_date", "user_id", "session_date"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False)
    session_date: Mapped[date] = mapped_column(Date, index=True, nullable=False)
    slot_number: Mapped[int] = mapped_column(Integer, nullable=False)
    prompt_text: Mapped[Optional[str]] = mapped_column(String(280), nullable=True)
    entry_text: Mapped[str] = mapped_column(Text, nullable=False)


# ---------------------------------------------------------------------------
# Nutrition & AI Meal Planner — Phase 1 (additive, reuses patients & dentures)
# ---------------------------------------------------------------------------

# 33. nutrition_profiles (1-to-1 extension of patients; zero identity duplication)
class NutritionProfile(Base, TimestampMixin):
    __tablename__ = "nutrition_profiles"
    __table_args__ = (
        CheckConstraint(
            "denture_stage IN ('newly_fitted','adjusting','established')",
            name="ck_nutr_prof_denture_stage",
        ),
        CheckConstraint(
            "chewing_comfort >= 1 AND chewing_comfort <= 5",
            name="ck_nutr_prof_chewing_comfort",
        ),
        CheckConstraint(
            "dietary_pattern IN ('vegetarian','eggetarian','non_vegetarian','vegan')",
            name="ck_nutr_prof_diet",
        ),
        CheckConstraint(
            "activity_level IN ('sedentary','light','moderate','active')",
            name="ck_nutr_prof_activity",
        ),
        CheckConstraint(
            "budget_tier IN ('low','medium','high')",
            name="ck_nutr_prof_budget",
        ),
        CheckConstraint(
            "meals_per_day >= 3 AND meals_per_day <= 6",
            name="ck_nutr_prof_meals_per_day",
        ),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    patient_id: Mapped[str] = mapped_column(
        ForeignKey("patients.id", ondelete="CASCADE"), unique=True, index=True, nullable=False
    )
    user_id: Mapped[str] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), unique=True, index=True, nullable=False
    )
    # Denture comfort & chewing context (denture_type/arch/fitting_date read from dentures table)
    has_implant_supported: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    denture_stage: Mapped[str] = mapped_column(String(24), default="adjusting", nullable=False)
    chewing_comfort: Mapped[int] = mapped_column(Integer, default=3, nullable=False)
    food_discomfort: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    swallowing_difficulty: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    food_tolerance_notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    clinician_max_texture: Mapped[Optional[str]] = mapped_column(String(24), nullable=True)

    # Dietary preferences
    dietary_pattern: Mapped[str] = mapped_column(String(24), default="vegetarian", nullable=False)
    jain_preference: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    preferred_cuisines_json: Mapped[str] = mapped_column(Text, default='["Indian"]', nullable=False)
    food_dislikes_json: Mapped[str] = mapped_column(Text, default="[]", nullable=False)
    available_ingredients_json: Mapped[str] = mapped_column(Text, default="[]", nullable=False)
    meal_prep_preference: Mapped[Optional[str]] = mapped_column(String(120), nullable=True)

    # Allergies & restrictions (merged with Patient.allergies by safety engine)
    food_allergies_json: Mapped[str] = mapped_column(Text, default="[]", nullable=False)
    intolerances_json: Mapped[str] = mapped_column(Text, default="[]", nullable=False)
    medical_flags_json: Mapped[str] = mapped_column(Text, default="[]", nullable=False)
    clinician_restrictions: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    nutrition_consent_given: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    share_with_caregiver: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)

    # Anthropometrics & nutritional goals (DOB & gender read from patients table)
    height_cm: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    weight_kg: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    activity_level: Mapped[str] = mapped_column(String(24), default="light", nullable=False)
    nutritional_goal: Mapped[str] = mapped_column(String(48), default="maintain", nullable=False)
    meals_per_day: Mapped[int] = mapped_column(Integer, default=5, nullable=False)

    # Budget & lifestyle
    budget_tier: Mapped[str] = mapped_column(String(16), default="low", nullable=False)
    weekly_budget_amount: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    cooking_ability: Mapped[str] = mapped_column(String(40), default="simple_home_cooking", nullable=False)
    cooking_equipment_json: Mapped[str] = mapped_column(
        Text, default='["stove","pressure_cooker","blender"]', nullable=False
    )
    preferred_prep_minutes: Mapped[int] = mapped_column(Integer, default=30, nullable=False)
    meal_schedule_json: Mapped[str] = mapped_column(
        Text,
        default='{"breakfast":"08:00","mid_morning":"11:00","lunch":"13:30","evening_snack":"16:30","dinner":"19:30"}',
        nullable=False,
    )
    local_food_notes: Mapped[Optional[str]] = mapped_column(String(240), nullable=True)


# 34. food_items (trusted reference food catalog; immutable food_key sent to Gemini)
class FoodItem(Base, TimestampMixin):
    __tablename__ = "food_items"
    __table_args__ = (
        CheckConstraint(
            "default_texture IN ('very_soft','soft_mashable','easy_to_chew','regular')",
            name="ck_food_default_texture",
        ),
        CheckConstraint(
            "cookable_min_texture IN ('very_soft','soft_mashable','easy_to_chew','regular')",
            name="ck_food_min_texture",
        ),
        CheckConstraint("cost_tier IN ('low','medium','high')", name="ck_food_cost_tier"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    food_key: Mapped[str] = mapped_column(String(64), unique=True, index=True, nullable=False)
    name: Mapped[str] = mapped_column(String(160), nullable=False)
    category: Mapped[str] = mapped_column(String(40), index=True, nullable=False)
    dietary_tags_json: Mapped[str] = mapped_column(Text, default="[]", nullable=False)
    allergens_json: Mapped[str] = mapped_column(Text, default="[]", nullable=False)
    intolerances_json: Mapped[str] = mapped_column(Text, default="[]", nullable=False)
    default_texture: Mapped[str] = mapped_column(String(24), nullable=False)
    cookable_min_texture: Mapped[str] = mapped_column(String(24), nullable=False)
    typical_serving_g: Mapped[float] = mapped_column(Float, default=100.0, nullable=False)
    household_unit: Mapped[str] = mapped_column(String(80), default="100g", nullable=False)
    cost_tier: Mapped[str] = mapped_column(String(16), default="low", nullable=False)
    source_reference: Mapped[str] = mapped_column(String(120), nullable=False)
    is_verified: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    nutrition: Mapped[Optional[FoodNutrition]] = relationship(
        back_populates="food_item", uselist=False, cascade="all, delete-orphan"
    )


# 35. food_nutrition (verified per-100g composition values)
class FoodNutrition(Base):
    __tablename__ = "food_nutrition"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    food_item_id: Mapped[str] = mapped_column(
        ForeignKey("food_items.id", ondelete="CASCADE"), unique=True, index=True, nullable=False
    )
    calories_kcal: Mapped[float] = mapped_column(Float, nullable=False)
    protein_g: Mapped[float] = mapped_column(Float, nullable=False)
    carbs_g: Mapped[float] = mapped_column(Float, nullable=False)
    fat_g: Mapped[float] = mapped_column(Float, nullable=False)
    fiber_g: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    calcium_mg: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    iron_mg: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    sodium_mg: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    potassium_mg: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    vitamin_c_mg: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    vitamin_d_mcg: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)

    food_item: Mapped[FoodItem] = relationship(back_populates="nutrition")


# 36. meal_plans (versioned daily & weekly plans per patient)
class MealPlan(Base, TimestampMixin):
    __tablename__ = "meal_plans"
    __table_args__ = (
        CheckConstraint("plan_scope IN ('daily','weekly')", name="ck_meal_plan_scope"),
        CheckConstraint(
            "review_status IN ('ai_draft','needs_clinical_review','clinician_modified','reviewed_approved','rejected')",
            name="ck_meal_plan_review_status",
        ),
        CheckConstraint(
            "generation_source IN ('gemini','validated_composer')",
            name="ck_meal_plan_gen_source",
        ),
        Index("ix_meal_plans_patient_scope_active", "patient_id", "plan_scope", "is_active"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    patient_id: Mapped[str] = mapped_column(ForeignKey("patients.id", ondelete="CASCADE"), index=True, nullable=False)
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False)
    plan_scope: Mapped[str] = mapped_column(String(16), nullable=False)  # daily | weekly
    plan_date: Mapped[date] = mapped_column(Date, index=True, nullable=False)
    version_number: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, index=True, nullable=False)
    parent_plan_id: Mapped[Optional[str]] = mapped_column(
        ForeignKey("meal_plans.id", ondelete="SET NULL"), nullable=True
    )
    max_texture_applied: Mapped[str] = mapped_column(String(24), nullable=False)
    texture_rationale: Mapped[str] = mapped_column(Text, nullable=False)
    review_status: Mapped[str] = mapped_column(String(32), default="ai_draft", index=True, nullable=False)
    generation_source: Mapped[str] = mapped_column(String(28), nullable=False)
    model_name: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    safety_flags_json: Mapped[str] = mapped_column(Text, default="[]", nullable=False)
    target_calories_kcal: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    target_protein_g: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    avg_daily_calories_kcal: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    avg_daily_protein_g: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    avg_daily_carbs_g: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    avg_daily_fat_g: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    avg_daily_fiber_g: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    disclaimer: Mapped[str] = mapped_column(
        String(420),
        default=(
            "Estimated nutritional values calculated from IFCT 2017 / USDA FDC reference data per 100g. "
            "AI-generated suggestions are NOT doctor-approved and do not replace professional medical or dietetic advice."
        ),
        nullable=False,
    )

    items: Mapped[list[MealPlanItem]] = relationship(
        back_populates="meal_plan", cascade="all, delete-orphan", order_by="MealPlanItem.day_index, MealPlanItem.sort_order"
    )


# 37. meal_plan_items (validated meals with food-DB computed macros & micros)
class MealPlanItem(Base, TimestampMixin):
    __tablename__ = "meal_plan_items"
    __table_args__ = (
        CheckConstraint(
            "meal_slot IN ('breakfast','mid_morning','lunch','evening_snack','dinner')",
            name="ck_meal_item_slot",
        ),
        CheckConstraint(
            "texture_category IN ('very_soft','soft_mashable','easy_to_chew','regular')",
            name="ck_meal_item_texture",
        ),
        Index("ix_meal_items_plan_day", "meal_plan_id", "day_index", "sort_order"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    meal_plan_id: Mapped[str] = mapped_column(
        ForeignKey("meal_plans.id", ondelete="CASCADE"), index=True, nullable=False
    )
    day_index: Mapped[int] = mapped_column(Integer, default=0, nullable=False)  # 0..6
    meal_date: Mapped[date] = mapped_column(Date, index=True, nullable=False)
    meal_slot: Mapped[str] = mapped_column(String(24), nullable=False)
    sort_order: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    meal_name: Mapped[str] = mapped_column(String(200), nullable=False)
    ingredients_json: Mapped[str] = mapped_column(Text, nullable=False)
    instructions_json: Mapped[str] = mapped_column(Text, nullable=False)
    prep_time_minutes: Mapped[int] = mapped_column(Integer, default=20, nullable=False)
    serving_size: Mapped[str] = mapped_column(String(120), nullable=False)
    texture_category: Mapped[str] = mapped_column(String(24), nullable=False)
    chewing_suitability_explanation: Mapped[str] = mapped_column(Text, nullable=False)
    calories_kcal: Mapped[float] = mapped_column(Float, nullable=False)
    protein_g: Mapped[float] = mapped_column(Float, nullable=False)
    carbs_g: Mapped[float] = mapped_column(Float, nullable=False)
    fat_g: Mapped[float] = mapped_column(Float, nullable=False)
    fiber_g: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    calcium_mg: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    iron_mg: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    sodium_mg: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    potassium_mg: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    vitamin_c_mg: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    vitamin_d_mcg: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    allergen_warnings_json: Mapped[str] = mapped_column(Text, default="[]", nullable=False)
    alternatives_json: Mapped[str] = mapped_column(Text, default="[]", nullable=False)
    safety_status: Mapped[str] = mapped_column(String(24), default="validated", nullable=False)
    review_status: Mapped[str] = mapped_column(String(28), default="ai_generated", nullable=False)

    meal_plan: Mapped[MealPlan] = relationship(back_populates="items")


# 38. nutrition_generation_logs (quota & deduplication — zero PII or journal text)
class NutritionGenerationLog(Base):
    __tablename__ = "nutrition_generation_logs"
    __table_args__ = (
        Index("ix_nutr_gen_user_created", "user_id", "created_at"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False)
    request_hash: Mapped[Optional[str]] = mapped_column(String(64), index=True, nullable=True)
    generation_type: Mapped[str] = mapped_column(String(24), nullable=False)  # daily | weekly | regenerate
    status: Mapped[str] = mapped_column(String(24), nullable=False)  # success | validation_failed | error | quota
    source: Mapped[Optional[str]] = mapped_column(String(28), nullable=True)
    model_name: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    error_code: Mapped[Optional[str]] = mapped_column(String(80), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, nullable=False)
