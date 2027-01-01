from __future__ import annotations

from datetime import date, datetime, time, timedelta
from typing import List

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from sqlalchemy.orm import Session

from app.adapters.notifications import NotificationPayload, get_notification_adapter
from app.database import get_db
from app.models import (
    Appointment,
    ClinicalNote,
    Denture,
    DiscomfortLog,
    Doctor,
    DoctorAvailability,
    Patient,
    PatientHistory,
    QrAccessLog,
    SleepSchedule,
    TaskLog,
    User,
)
from app.schemas.clinical import (
    AvailabilitySlotInput,
    ClinicalNoteCreate,
    DiscomfortReview,
    DoctorProfileUpdate,
    DoctorVerifyRequest,
    PatientInstructionUpdate,
)
from app.security import utcnow
from app.services.audit import record_audit_log
from app.services.permissions import (
    assert_can_view_patient,
    client_ip,
    get_current_user,
    get_doctor_for_user,
    require_roles,
    require_super_admin,
)

router = APIRouter(prefix="/doctors", tags=["Doctors"])


def _serialize_doctor(db: Session, doc: Doctor) -> dict:
    user = db.get(User, doc.user_id)
    avail = (
        db.query(DoctorAvailability)
        .filter(DoctorAvailability.doctor_id == doc.id, DoctorAvailability.is_active.is_(True))
        .order_by(DoctorAvailability.day_of_week, DoctorAvailability.start_time)
        .all()
    )
    patient_count = db.query(Patient).filter(Patient.assigned_doctor_id == doc.id).count()
    return {
        "id": doc.id,
        "user_id": doc.user_id,
        "full_name": user.full_name if user else "",
        "email": user.email if user else "",
        "phone": user.phone if user else None,
        "is_active": user.is_active if user else False,
        "is_sample_data": user.is_sample_data if user else False,
        "license_number": doc.license_number,
        "qualification": doc.qualification,
        "specialization": doc.specialization,
        "clinic_name": doc.clinic_name,
        "clinic_address": doc.clinic_address,
        "bio": doc.bio,
        "years_experience": doc.years_experience,
        "consultation_fee": doc.consultation_fee,
        "verification_status": doc.verification_status,
        "verified_at": doc.verified_at.isoformat() if doc.verified_at else None,
        "verification_notes": doc.verification_notes,
        "patient_count": patient_count,
        "availability": [
            {
                "id": a.id,
                "day_of_week": a.day_of_week,
                "start_time": a.start_time,
                "end_time": a.end_time,
                "slot_duration_minutes": a.slot_duration_minutes,
                "is_active": a.is_active,
            }
            for a in avail
        ],
    }


@router.get("")
def list_doctors(
    verified_only: bool = Query(default=False),
    search: str | None = Query(default=None),
    db: Session = Depends(get_db),
):
    q = db.query(Doctor).join(User, Doctor.user_id == User.id).filter(User.is_active.is_(True))
    if verified_only:
        q = q.filter(Doctor.verification_status == "verified")
    if search:
        pattern = f"%{search.strip()}%"
        q = q.filter(
            (User.full_name.ilike(pattern))
            | (Doctor.specialization.ilike(pattern))
            | (Doctor.clinic_name.ilike(pattern))
        )
    doctors = q.order_by(Doctor.verification_status.desc(), User.full_name.asc()).all()
    return [_serialize_doctor(db, d) for d in doctors]


@router.get("/me")
def get_my_doctor_profile(
    current_user: User = Depends(require_roles("doctor")),
    db: Session = Depends(get_db),
):
    doc = get_doctor_for_user(db, current_user)
    return _serialize_doctor(db, doc)


@router.put("/me")
def update_my_doctor_profile(
    payload: DoctorProfileUpdate,
    current_user: User = Depends(require_roles("doctor")),
    db: Session = Depends(get_db),
):
    doc = get_doctor_for_user(db, current_user)
    if payload.full_name is not None:
        current_user.full_name = payload.full_name.strip()
    if payload.phone is not None:
        current_user.phone = payload.phone.strip()
    for field in ["qualification", "specialization", "clinic_name", "clinic_address", "bio", "years_experience", "consultation_fee"]:
        val = getattr(payload, field)
        if val is not None:
            setattr(doc, field, val)
    db.commit()
    db.refresh(doc)
    return _serialize_doctor(db, doc)


@router.put("/me/availability")
def replace_my_availability(
    slots: List[AvailabilitySlotInput],
    current_user: User = Depends(require_roles("doctor")),
    db: Session = Depends(get_db),
):
    doc = get_doctor_for_user(db, current_user)
    db.query(DoctorAvailability).filter(DoctorAvailability.doctor_id == doc.id).delete()
    for s in slots:
        if s.start_time >= s.end_time:
            raise HTTPException(status_code=422, detail=f"Start time {s.start_time} must precede end time {s.end_time}.")
        db.add(
            DoctorAvailability(
                doctor_id=doc.id,
                day_of_week=s.day_of_week,
                start_time=s.start_time,
                end_time=s.end_time,
                slot_duration_minutes=s.slot_duration_minutes,
                is_active=s.is_active,
            )
        )
    db.commit()
    return _serialize_doctor(db, doc)


@router.get("/dashboard/summary")
def doctor_dashboard_summary(
    current_user: User = Depends(require_roles("doctor")),
    db: Session = Depends(get_db),
):
    doc = get_doctor_for_user(db, current_user)
    if doc.verification_status != "verified":
        # Unverified doctors may view their own verification status banner only — zero clinical data
        return {
            "doctor": _serialize_doctor(db, doc),
            "metrics": {
                "assigned_patients": 0,
                "memory_support_patients": 0,
                "today_appointments": 0,
                "open_discomfort_reports": 0,
                "pending_follow_ups": 0,
                "pending_requests": 0,
            },
            "today_appointments": [],
            "upcoming_follow_ups": [],
            "hygiene_trend": [],
            "recent_activity": [],
        }
    today = date.today()
    week_ago = today - timedelta(days=6)

    assigned = db.query(Patient).filter(Patient.assigned_doctor_id == doc.id).all()
    patient_ids = [p.id for p in assigned]

    today_appointments = (
        db.query(Appointment)
        .filter(Appointment.doctor_id == doc.id, Appointment.appointment_date == today)
        .order_by(Appointment.slot_time)
        .all()
    )
    upcoming_follow_ups = (
        db.query(Appointment)
        .filter(
            Appointment.doctor_id == doc.id,
            Appointment.follow_up_date.is_not(None),
            Appointment.follow_up_date >= today,
        )
        .order_by(Appointment.follow_up_date)
        .limit(10)
        .all()
    )
    open_discomfort = (
        db.query(DiscomfortLog)
        .filter(DiscomfortLog.patient_id.in_(patient_ids), DiscomfortLog.status == "open")
        .count()
        if patient_ids
        else 0
    )

    hygiene_trend = []
    for i in range(7):
        d = week_ago + timedelta(days=i)
        logs = (
            db.query(TaskLog).filter(TaskLog.patient_id.in_(patient_ids), TaskLog.log_date == d).all()
            if patient_ids
            else []
        )
        hygiene_trend.append(
            {
                "date": d.isoformat(),
                "label": d.strftime("%a"),
                "completed": sum(1 for x in logs if x.status == "completed"),
                "skipped": sum(1 for x in logs if x.status == "skipped"),
                "not_confirmed": sum(1 for x in logs if x.status == "not_confirmed"),
                "not_recorded": sum(1 for x in logs if x.status == "not_recorded"),
            }
        )

    recent_activity = []
    if patient_ids:
        hist = (
            db.query(PatientHistory)
            .filter(PatientHistory.patient_id.in_(patient_ids))
            .order_by(PatientHistory.recorded_at.desc())
            .limit(8)
            .all()
        )
        for h in hist:
            p = db.get(Patient, h.patient_id)
            pu = db.get(User, p.user_id) if p else None
            recent_activity.append(
                {
                    "id": h.id,
                    "patient_id": h.patient_id,
                    "patient_name": pu.full_name if pu else "Patient",
                    "record_type": h.record_type,
                    "title": h.title,
                    "recorded_at": h.recorded_at.isoformat(),
                }
            )

    def _appt_row(a: Appointment) -> dict:
        p = db.get(Patient, a.patient_id)
        pu = db.get(User, p.user_id) if p else None
        return {
            "id": a.id,
            "patient_id": a.patient_id,
            "patient_name": pu.full_name if pu else "Patient",
            "appointment_date": a.appointment_date.isoformat(),
            "slot_time": a.slot_time,
            "reason": a.reason,
            "status": a.status,
            "follow_up_date": a.follow_up_date.isoformat() if a.follow_up_date else None,
        }

    return {
        "doctor": _serialize_doctor(db, doc),
        "metrics": {
            "assigned_patients": len(assigned),
            "memory_support_patients": sum(1 for p in assigned if p.alzheimers_flag or p.memory_support_mode),
            "today_appointments": len(today_appointments),
            "open_discomfort_reports": open_discomfort,
            "pending_follow_ups": len(upcoming_follow_ups),
            "pending_requests": db.query(Appointment)
            .filter(Appointment.doctor_id == doc.id, Appointment.status == "requested")
            .count(),
        },
        "today_appointments": [_appt_row(a) for a in today_appointments],
        "upcoming_follow_ups": [_appt_row(a) for a in upcoming_follow_ups],
        "hygiene_trend": hygiene_trend,
        "recent_activity": recent_activity,
    }


@router.get("/me/discomfort-reports")
def doctor_discomfort_reports(
    status_filter: str | None = Query(default=None, alias="status"),
    current_user: User = Depends(require_roles("doctor")),
    db: Session = Depends(get_db),
):
    doc = get_doctor_for_user(db, current_user)
    if doc.verification_status != "verified":
        raise HTTPException(
            status_code=403,
            detail="Doctor verification is required before viewing patient discomfort reports.",
        )
    patient_ids = [p.id for p in db.query(Patient).filter(Patient.assigned_doctor_id == doc.id).all()]
    if not patient_ids:
        return []
    q = db.query(DiscomfortLog).filter(DiscomfortLog.patient_id.in_(patient_ids))
    if status_filter:
        q = q.filter(DiscomfortLog.status == status_filter)
    logs = q.order_by(DiscomfortLog.severity.desc(), DiscomfortLog.created_at.desc()).all()
    out = []
    for l in logs:
        p = db.get(Patient, l.patient_id)
        pu = db.get(User, p.user_id) if p else None
        out.append(
            {
                "id": l.id,
                "patient_id": l.patient_id,
                "patient_name": pu.full_name if pu else "Patient",
                "denture_id": l.denture_id,
                "location": l.location,
                "symptom_type": l.symptom_type,
                "severity": l.severity,
                "description": l.description,
                "status": l.status,
                "doctor_response": l.doctor_response,
                "reviewed_at": l.reviewed_at.isoformat() if l.reviewed_at else None,
                "created_at": l.created_at.isoformat(),
            }
        )
    return out


@router.put("/discomfort/{log_id}/review")
def review_discomfort(
    log_id: str,
    payload: DiscomfortReview,
    current_user: User = Depends(require_roles("doctor")),
    db: Session = Depends(get_db),
):
    doc = get_doctor_for_user(db, current_user)
    log = db.get(DiscomfortLog, log_id)
    if not log:
        raise HTTPException(status_code=404, detail="Discomfort report not found.")
    patient = db.get(Patient, log.patient_id)
    if not patient:
        raise HTTPException(status_code=404, detail="Patient not found.")
    assert_can_view_patient(db, current_user, patient)
    log.status = payload.status
    log.doctor_response = payload.doctor_response.strip()
    log.reviewed_by_doctor_id = doc.id
    log.reviewed_at = utcnow()
    get_notification_adapter().dispatch(
        db,
        NotificationPayload(
            user_id=patient.user_id,
            category="discomfort",
            title=f"Dentist reviewed your {log.symptom_type} report",
            body=log.doctor_response,
            severity="info",
            metadata={"discomfort_id": log.id},
        ),
    )
    db.commit()
    return {"id": log.id, "status": log.status, "doctor_response": log.doctor_response}


@router.post("/clinical-notes", status_code=status.HTTP_201_CREATED)
def create_clinical_note(
    payload: ClinicalNoteCreate,
    current_user: User = Depends(require_roles("doctor")),
    db: Session = Depends(get_db),
):
    doc = get_doctor_for_user(db, current_user)
    patient = db.get(Patient, payload.patient_id)
    if not patient:
        raise HTTPException(status_code=404, detail="Patient not found.")
    assert_can_view_patient(db, current_user, patient)

    note = ClinicalNote(
        patient_id=patient.id,
        doctor_id=doc.id,
        appointment_id=payload.appointment_id,
        note_type=payload.note_type,
        title=payload.title.strip(),
        body=payload.body.strip(),
        care_instruction_override=payload.care_instruction_override,
        is_visible_to_patient=payload.is_visible_to_patient,
    )
    db.add(note)
    if payload.care_instruction_override:
        patient.doctor_care_instructions = payload.care_instruction_override.strip()
        sched = db.query(SleepSchedule).filter(SleepSchedule.patient_id == patient.id).first()
        if sched:
            sched.doctor_override_message = payload.care_instruction_override.strip()
    db.add(
        PatientHistory(
            patient_id=patient.id,
            record_type="treatment",
            title=f"Clinical note: {note.title}",
            description=note.body,
            recorded_by_user_id=current_user.id,
        )
    )
    db.commit()
    db.refresh(note)
    return {
        "id": note.id,
        "patient_id": note.patient_id,
        "doctor_id": note.doctor_id,
        "note_type": note.note_type,
        "title": note.title,
        "body": note.body,
        "care_instruction_override": note.care_instruction_override,
        "is_visible_to_patient": note.is_visible_to_patient,
        "created_at": note.created_at.isoformat(),
    }


@router.get("/patients/{patient_id}/clinical-notes")
def list_clinical_notes(
    patient_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    patient = db.get(Patient, patient_id)
    if not patient:
        raise HTTPException(status_code=404, detail="Patient not found.")
    assert_can_view_patient(db, current_user, patient)
    q = db.query(ClinicalNote).filter(ClinicalNote.patient_id == patient_id)
    if current_user.role in ("patient", "caregiver"):
        q = q.filter(ClinicalNote.is_visible_to_patient.is_(True))
    notes = q.order_by(ClinicalNote.created_at.desc()).all()
    out = []
    for n in notes:
        doc = db.get(Doctor, n.doctor_id)
        doc_user = db.get(User, doc.user_id) if doc else None
        out.append(
            {
                "id": n.id,
                "patient_id": n.patient_id,
                "doctor_id": n.doctor_id,
                "doctor_name": doc_user.full_name if doc_user else "Doctor",
                "appointment_id": n.appointment_id,
                "note_type": n.note_type,
                "title": n.title,
                "body": n.body,
                "care_instruction_override": n.care_instruction_override,
                "is_visible_to_patient": n.is_visible_to_patient,
                "created_at": n.created_at.isoformat(),
            }
        )
    return out


@router.put("/patients/{patient_id}/instructions")
def update_patient_instructions(
    patient_id: str,
    payload: PatientInstructionUpdate,
    current_user: User = Depends(require_roles("doctor")),
    db: Session = Depends(get_db),
):
    patient = db.get(Patient, patient_id)
    if not patient:
        raise HTTPException(status_code=404, detail="Patient not found.")
    assert_can_view_patient(db, current_user, patient)
    patient.doctor_care_instructions = payload.doctor_care_instructions.strip()
    if payload.update_bedtime_override:
        sched = db.query(SleepSchedule).filter(SleepSchedule.patient_id == patient.id).first()
        if sched:
            sched.doctor_override_message = patient.doctor_care_instructions
    db.add(
        PatientHistory(
            patient_id=patient.id,
            record_type="hygiene_note",
            title="Personalized dentist care instructions updated",
            description=patient.doctor_care_instructions,
            recorded_by_user_id=current_user.id,
        )
    )
    db.commit()
    return {"patient_id": patient.id, "doctor_care_instructions": patient.doctor_care_instructions}


@router.get("/{doctor_id}/slots")
def get_available_slots(
    doctor_id: str,
    slot_date: date = Query(..., alias="date"),
    db: Session = Depends(get_db),
):
    doc = db.get(Doctor, doctor_id)
    if not doc or doc.verification_status != "verified":
        raise HTTPException(status_code=404, detail="Verified doctor not found.")

    weekday = slot_date.weekday()
    windows = (
        db.query(DoctorAvailability)
        .filter(
            DoctorAvailability.doctor_id == doctor_id,
            DoctorAvailability.day_of_week == weekday,
            DoctorAvailability.is_active.is_(True),
        )
        .order_by(DoctorAvailability.start_time)
        .all()
    )
    booked = {
        a.slot_time
        for a in db.query(Appointment)
        .filter(
            Appointment.doctor_id == doctor_id,
            Appointment.appointment_date == slot_date,
            Appointment.status != "cancelled",
        )
        .all()
    }

    slots = []
    for w in windows:
        sh, sm = map(int, w.start_time.split(":"))
        eh, em = map(int, w.end_time.split(":"))
        cur = datetime.combine(slot_date, time(sh, sm))
        end_dt = datetime.combine(slot_date, time(eh, em))
        step = timedelta(minutes=w.slot_duration_minutes)
        while cur + step <= end_dt:
            label = cur.strftime("%H:%M")
            slots.append(
                {
                    "time": label,
                    "duration_minutes": w.slot_duration_minutes,
                    "available": label not in booked,
                }
            )
            cur += step

    return {"doctor_id": doctor_id, "date": slot_date.isoformat(), "slots": slots}


@router.get("/{doctor_id}")
def get_doctor_detail(doctor_id: str, db: Session = Depends(get_db)):
    doc = db.get(Doctor, doctor_id)
    if not doc:
        raise HTTPException(status_code=404, detail="Doctor not found.")
    return _serialize_doctor(db, doc)


@router.post("/verify")
def verify_doctor(
    payload: DoctorVerifyRequest,
    request: Request,
    admin_user: User = Depends(require_super_admin),
    db: Session = Depends(get_db),
):
    doc = db.get(Doctor, payload.doctor_id)
    if not doc:
        raise HTTPException(status_code=404, detail="Doctor not found.")
    notes_clean = (payload.verification_notes or "").strip() or None
    if payload.status == "documents_requested" and not notes_clean:
        raise HTTPException(
            status_code=422,
            detail="Please specify which additional documents are requested.",
        )
    previous_status = doc.verification_status
    doc.verification_status = payload.status
    doc.verification_notes = notes_clean
    doc.verified_by_user_id = admin_user.id
    doc.verified_at = utcnow() if payload.status == "verified" else doc.verified_at

    status_label = payload.status.replace("_", " ").title()
    get_notification_adapter().dispatch(
        db,
        NotificationPayload(
            user_id=doc.user_id,
            category="system",
            title=f"Doctor verification status: {status_label}",
            body=notes_clean or f"Your profile has been marked as {status_label.lower()} by a Super Admin.",
            severity="info" if payload.status == "verified" else "warning",
        ),
    )
    record_audit_log(
        db,
        action="doctor.verify",
        entity_type="doctor",
        actor_user_id=admin_user.id,
        entity_id=doc.id,
        details={
            "previous_status": previous_status,
            "status": payload.status,
            "notes": notes_clean,
        },
        ip_address=client_ip(request),
    )
    db.commit()
    db.refresh(doc)
    return _serialize_doctor(db, doc)


@router.get("/{doctor_id}/patients")
def get_doctor_patients(
    doctor_id: str,
    search: str | None = Query(default=None),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    doc = db.get(Doctor, doctor_id)
    if not doc:
        raise HTTPException(status_code=404, detail="Doctor not found.")
    if current_user.role == "doctor":
        if doc.user_id != current_user.id:
            raise HTTPException(status_code=403, detail="Doctors can only list their own assigned patients.")
        if doc.verification_status != "verified":
            raise HTTPException(
                status_code=403,
                detail="Doctor verification is required before accessing clinical patient lists.",
            )
    else:
        raise HTTPException(
            status_code=403,
            detail="Only the assigned verified doctor can list clinical patient records.",
        )

    # Include directly assigned patients + patients temporarily authorized via QR scan in last 24h
    cutoff = utcnow() - timedelta(hours=24)
    qr_patient_ids = {
        r.patient_id
        for r in db.query(QrAccessLog)
        .filter(
            QrAccessLog.scanned_by_user_id == doc.user_id,
            QrAccessLog.access_granted.is_(True),
            QrAccessLog.accessed_at >= cutoff,
            QrAccessLog.patient_id.is_not(None),
        )
        .all()
    }

    q = (
        db.query(Patient)
        .join(User, Patient.user_id == User.id)
        .filter((Patient.assigned_doctor_id == doctor_id) | (Patient.id.in_(qr_patient_ids)))
    )
    if search:
        pattern = f"%{search.strip()}%"
        q = q.filter(
            (User.full_name.ilike(pattern))
            | (Patient.patient_code.ilike(pattern))
            | (User.email.ilike(pattern))
        )
    patients = q.order_by(User.full_name.asc()).all()
    out = []
    for p in patients:
        pu = db.get(User, p.user_id)
        dentures = db.query(Denture).filter(Denture.patient_id == p.id, Denture.status == "active").all()
        open_disc = db.query(DiscomfortLog).filter(DiscomfortLog.patient_id == p.id, DiscomfortLog.status == "open").count()
        today_logs = db.query(TaskLog).filter(TaskLog.patient_id == p.id, TaskLog.log_date == date.today()).all()
        completed_today = sum(1 for l in today_logs if l.status == "completed")
        out.append(
            {
                "id": p.id,
                "patient_code": p.patient_code,
                "full_name": pu.full_name if pu else "",
                "email": pu.email if pu else "",
                "phone": pu.phone if pu else None,
                "preferred_language": pu.preferred_language if pu else "en",
                "alzheimers_flag": p.alzheimers_flag,
                "memory_support_mode": p.memory_support_mode,
                "access_type": "assigned" if p.assigned_doctor_id == doctor_id else "qr_authorized",
                "denture_types": list({d.denture_type for d in dentures}),
                "active_denture_count": len(dentures),
                "open_discomfort_count": open_disc,
                "completed_tasks_today": completed_today,
                "is_sample_data": pu.is_sample_data if pu else False,
            }
        )
    return out
