from __future__ import annotations

from datetime import timedelta

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.adapters.notifications import NotificationPayload, get_notification_adapter
from app.database import get_db
from app.models import Caregiver, CaregiverLink, Patient, Reminder, SleepSchedule, User
from app.schemas.care import ReminderActionRequest, SleepScheduleUpsert
from app.security import utcnow
from app.services.permissions import (
    assert_can_view_patient,
    get_current_user,
    get_patient_for_user,
)
from app.services.reminders import (
    calculate_reminder_time,
    next_scheduled_datetime,
    resolve_reminder_message,
)

router = APIRouter(tags=["Bedtime Reminders"])


def _serialize_schedule(s: SleepSchedule, patient: Patient) -> dict:
    title, message, is_doc = resolve_reminder_message(
        s.voice_language,
        doctor_care_instructions=patient.doctor_care_instructions,
        schedule_override=s.doctor_override_message,
    )
    return {
        "id": s.id,
        "patient_id": s.patient_id,
        "bedtime": s.bedtime,
        "reminder_minutes_before": s.reminder_minutes_before,
        "calculated_reminder_time": s.calculated_reminder_time,
        "timezone": s.timezone,
        "alarm_sound": s.alarm_sound,
        "voice_enabled": s.voice_enabled,
        "voice_language": s.voice_language,
        "snooze_minutes": s.snooze_minutes,
        "caregiver_escalation_minutes": s.caregiver_escalation_minutes,
        "is_enabled": s.is_enabled,
        "doctor_override_message": s.doctor_override_message,
        "active_title": title,
        "active_message": message,
        "is_doctor_instruction": is_doc,
        "preview_options": {
            "15": calculate_reminder_time(s.bedtime, 15),
            "30": calculate_reminder_time(s.bedtime, 30),
            "45": calculate_reminder_time(s.bedtime, 45),
        },
        "native_alarm_note": (
            "On the Flutter Android mobile app, changes reschedule exact native alarms via "
            "android_alarm_manager_plus & flutter_local_notifications (persisted across reboot)."
        ),
    }


def _upsert_schedule(db: Session, patient: Patient, payload: SleepScheduleUpsert) -> dict:
    try:
        calc_time = calculate_reminder_time(payload.bedtime, payload.reminder_minutes_before)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc))

    sched = db.query(SleepSchedule).filter(SleepSchedule.patient_id == patient.id).first()
    if not sched:
        sched = SleepSchedule(patient_id=patient.id)
        db.add(sched)

    sched.bedtime = payload.bedtime
    sched.reminder_minutes_before = payload.reminder_minutes_before
    sched.calculated_reminder_time = calc_time
    sched.timezone = payload.timezone
    sched.alarm_sound = payload.alarm_sound
    sched.voice_enabled = payload.voice_enabled
    sched.voice_language = payload.voice_language
    sched.snooze_minutes = payload.snooze_minutes
    sched.caregiver_escalation_minutes = payload.caregiver_escalation_minutes
    sched.is_enabled = payload.is_enabled
    db.flush()

    # Cancel pending scheduled bedtime reminders before creating the rescheduled occurrence
    db.query(Reminder).filter(
        Reminder.patient_id == patient.id,
        Reminder.reminder_type == "bedtime_removal",
        Reminder.status == "scheduled",
    ).update({"status": "cancelled"})

    if payload.is_enabled:
        title, message, is_doc = resolve_reminder_message(
            payload.voice_language,
            doctor_care_instructions=patient.doctor_care_instructions,
            schedule_override=sched.doctor_override_message,
        )
        db.add(
            Reminder(
                patient_id=patient.id,
                sleep_schedule_id=sched.id,
                reminder_type="bedtime_removal",
                title=title,
                message=message,
                language=payload.voice_language,
                scheduled_for=next_scheduled_datetime(calc_time, payload.timezone),
                status="scheduled",
                is_doctor_instruction=is_doc,
            )
        )

    db.commit()
    db.refresh(sched)
    return _serialize_schedule(sched, patient)


@router.get("/sleep-schedule")
def get_sleep_schedule(
    patient_id: str | None = Query(default=None),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if patient_id:
        patient = db.get(Patient, patient_id)
        if not patient:
            raise HTTPException(status_code=404, detail="Patient not found.")
        assert_can_view_patient(db, current_user, patient)
    else:
        patient = get_patient_for_user(db, current_user)

    sched = db.query(SleepSchedule).filter(SleepSchedule.patient_id == patient.id).first()
    if not sched:
        return _upsert_schedule(db, patient, SleepScheduleUpsert())
    return _serialize_schedule(sched, patient)


@router.post("/sleep-schedule", status_code=status.HTTP_201_CREATED)
def create_sleep_schedule(
    payload: SleepScheduleUpsert,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    patient = get_patient_for_user(db, current_user)
    return _upsert_schedule(db, patient, payload)


@router.put("/sleep-schedule")
def update_sleep_schedule(
    payload: SleepScheduleUpsert,
    patient_id: str | None = Query(default=None),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if patient_id:
        patient = db.get(Patient, patient_id)
        if not patient:
            raise HTTPException(status_code=404, detail="Patient not found.")
        assert_can_view_patient(db, current_user, patient)
    else:
        patient = get_patient_for_user(db, current_user)
    return _upsert_schedule(db, patient, payload)


@router.get("/reminders")
def list_reminders(
    patient_id: str | None = Query(default=None),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if patient_id:
        patient = db.get(Patient, patient_id)
        if not patient:
            raise HTTPException(status_code=404, detail="Patient not found.")
        assert_can_view_patient(db, current_user, patient)
    else:
        patient = get_patient_for_user(db, current_user)

    rows = (
        db.query(Reminder)
        .filter(Reminder.patient_id == patient.id)
        .order_by(Reminder.scheduled_for.desc())
        .limit(40)
        .all()
    )
    return [
        {
            "id": r.id,
            "patient_id": r.patient_id,
            "reminder_type": r.reminder_type,
            "title": r.title,
            "message": r.message,
            "language": r.language,
            "scheduled_for": r.scheduled_for.isoformat(),
            "status": r.status,
            "snoozed_until": r.snoozed_until.isoformat() if r.snoozed_until else None,
            "confirmed_at": r.confirmed_at.isoformat() if r.confirmed_at else None,
            "caregiver_notified_at": r.caregiver_notified_at.isoformat() if r.caregiver_notified_at else None,
            "is_doctor_instruction": r.is_doctor_instruction,
        }
        for r in rows
    ]


@router.post("/reminders/{reminder_id}/action")
def act_on_reminder(
    reminder_id: str,
    payload: ReminderActionRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    reminder = db.get(Reminder, reminder_id)
    if not reminder:
        raise HTTPException(status_code=404, detail="Reminder not found.")
    patient = db.get(Patient, reminder.patient_id)
    if not patient:
        raise HTTPException(status_code=404, detail="Patient not found.")
    assert_can_view_patient(db, current_user, patient)

    now = utcnow()
    notifier = get_notification_adapter()

    if payload.action == "confirm":
        reminder.status = "confirmed"
        reminder.confirmed_at = now
        reminder.snoozed_until = None
    elif payload.action == "snooze":
        mins = payload.snooze_minutes or 10
        reminder.status = "snoozed"
        reminder.snoozed_until = now + timedelta(minutes=mins)
    elif payload.action == "trigger":
        reminder.status = "triggered"
        notifier.dispatch(
            db,
            NotificationPayload(
                user_id=patient.user_id,
                category="bedtime_reminder",
                title=reminder.title,
                body=reminder.message,
                severity="info",
                metadata={"reminder_id": reminder.id, "language": reminder.language},
            ),
        )
    elif payload.action == "mark_unconfirmed":
        # Non-shaming status: do not assume definitely missed — notify authorized caregiver gently
        reminder.status = "not_confirmed"
        reminder.caregiver_notified_at = now
        patient_user = db.get(User, patient.user_id)
        p_name = patient_user.full_name if patient_user else "Patient"
        links = (
            db.query(CaregiverLink)
            .filter(
                CaregiverLink.patient_id == patient.id,
                CaregiverLink.status == "approved",
                CaregiverLink.notify_missed_reminders.is_(True),
            )
            .all()
        )
        for link in links:
            cg = db.get(Caregiver, link.caregiver_id)
            if cg:
                notifier.dispatch(
                    db,
                    NotificationPayload(
                        user_id=cg.user_id,
                        category="caregiver_alert",
                        title=f"Gentle check-in: {p_name}",
                        body=(
                            f"The bedtime denture-care reminder ({reminder.title}) has not yet been confirmed. "
                            "A gentle check-in may help — unconfirmed does not necessarily mean missed."
                        ),
                        severity="warning",
                        metadata={"patient_id": patient.id, "reminder_id": reminder.id},
                    ),
                )

    db.commit()
    db.refresh(reminder)
    return {
        "id": reminder.id,
        "status": reminder.status,
        "snoozed_until": reminder.snoozed_until.isoformat() if reminder.snoozed_until else None,
        "confirmed_at": reminder.confirmed_at.isoformat() if reminder.confirmed_at else None,
        "caregiver_notified_at": reminder.caregiver_notified_at.isoformat() if reminder.caregiver_notified_at else None,
    }
