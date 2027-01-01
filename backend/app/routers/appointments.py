from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from sqlalchemy.orm import Session

from app.adapters.notifications import NotificationPayload, get_notification_adapter
from app.database import get_db
from app.models import (
    Appointment,
    Caregiver,
    CaregiverLink,
    Doctor,
    Patient,
    PatientHistory,
    User,
)
from app.schemas.clinical import AppointmentCreate, AppointmentUpdate
from app.services.audit import record_audit_log
from app.services.permissions import (
    assert_can_view_patient,
    client_ip,
    get_current_user,
    get_doctor_for_user,
    get_patient_for_user,
)

router = APIRouter(prefix="/appointments", tags=["Appointments"])


def _serialize_appointment(db: Session, a: Appointment, *, include_clinical_notes: bool = True) -> dict:
    p = db.get(Patient, a.patient_id)
    pu = db.get(User, p.user_id) if p else None
    doc = db.get(Doctor, a.doctor_id)
    du = db.get(User, doc.user_id) if doc else None
    return {
        "id": a.id,
        "patient_id": a.patient_id,
        "patient_name": pu.full_name if pu else "Patient",
        "doctor_id": a.doctor_id,
        "doctor_name": du.full_name if du else "Doctor",
        "doctor_specialization": doc.specialization if doc else "",
        "clinic_name": doc.clinic_name if doc else "",
        "appointment_date": a.appointment_date.isoformat(),
        "slot_time": a.slot_time,
        "duration_minutes": a.duration_minutes,
        "reason": a.reason,
        "visit_type": a.visit_type,
        "status": a.status,
        "patient_notes": a.patient_notes if include_clinical_notes else None,
        "consultation_notes": a.consultation_notes if include_clinical_notes else None,
        "follow_up_date": a.follow_up_date.isoformat() if a.follow_up_date else None,
        "cancelled_reason": a.cancelled_reason,
        "created_at": a.created_at.isoformat(),
    }


def _check_slot_available(
    db: Session,
    doctor_id: str,
    appt_date,
    slot_time: str,
    exclude_id: str | None = None,
) -> None:
    q = db.query(Appointment).filter(
        Appointment.doctor_id == doctor_id,
        Appointment.appointment_date == appt_date,
        Appointment.slot_time == slot_time,
        Appointment.status != "cancelled",
    )
    if exclude_id:
        q = q.filter(Appointment.id != exclude_id)
    if q.first():
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"The slot {appt_date} at {slot_time} is already booked. Please choose another available time.",
        )


@router.post("", status_code=status.HTTP_201_CREATED)
def book_appointment(
    payload: AppointmentCreate,
    request: Request,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    doc = db.get(Doctor, payload.doctor_id)
    if not doc or doc.verification_status != "verified":
        raise HTTPException(status_code=400, detail="Selected doctor is not verified or unavailable.")

    if current_user.role == "patient":
        patient = get_patient_for_user(db, current_user)
    elif current_user.role == "doctor":
        if not payload.patient_id:
            raise HTTPException(status_code=422, detail="patient_id is required when scheduling for a patient.")
        patient = db.get(Patient, payload.patient_id)
        if not patient:
            raise HTTPException(status_code=404, detail="Patient not found.")
        assert_can_view_patient(db, current_user, patient)
    else:
        raise HTTPException(status_code=403, detail="Only patients or verified doctors can book clinical appointments.")

    _check_slot_available(db, doc.id, payload.appointment_date, payload.slot_time)

    # Auto-connect patient to chosen verified doctor if unassigned
    if not patient.assigned_doctor_id:
        patient.assigned_doctor_id = doc.id

    appt = Appointment(
        patient_id=patient.id,
        doctor_id=doc.id,
        appointment_date=payload.appointment_date,
        slot_time=payload.slot_time,
        duration_minutes=payload.duration_minutes,
        reason=payload.reason.strip(),
        visit_type=payload.visit_type,
        status="confirmed" if current_user.role == "doctor" else "requested",
        patient_notes=payload.patient_notes,
    )
    db.add(appt)
    db.flush()

    notifier = get_notification_adapter()
    du = db.get(User, doc.user_id)
    pu = db.get(User, patient.user_id)
    notifier.dispatch(
        db,
        NotificationPayload(
            user_id=doc.user_id,
            category="appointment",
            title=f"Appointment scheduled: {pu.full_name if pu else 'Patient'}",
            body=f"{payload.appointment_date} at {payload.slot_time} — {payload.reason}",
            metadata={"appointment_id": appt.id},
        ),
    )
    notifier.dispatch(
        db,
        NotificationPayload(
            user_id=patient.user_id,
            category="appointment",
            title="Appointment confirmation",
            body=f"Your visit with {du.full_name if du else 'your dentist'} on {payload.appointment_date} at {payload.slot_time} is {appt.status}.",
            metadata={"appointment_id": appt.id},
        ),
    )
    db.add(
        PatientHistory(
            patient_id=patient.id,
            record_type="appointment",
            title=f"Appointment {appt.status}: {payload.appointment_date} {payload.slot_time}",
            description=f"{payload.reason} with {du.full_name if du else 'Doctor'}.",
            recorded_by_user_id=current_user.id,
        )
    )
    record_audit_log(
        db,
        action="appointment.create",
        entity_type="appointment",
        actor_user_id=current_user.id,
        entity_id=appt.id,
        details={"doctor_id": doc.id, "date": str(payload.appointment_date), "slot": payload.slot_time},
        ip_address=client_ip(request),
    )
    db.commit()
    db.refresh(appt)
    return _serialize_appointment(db, appt)


@router.get("")
def list_appointments(
    status_filter: str | None = Query(default=None, alias="status"),
    patient_id: str | None = Query(default=None),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    q = db.query(Appointment)
    if current_user.role == "patient":
        p = get_patient_for_user(db, current_user)
        q = q.filter(Appointment.patient_id == p.id)
    elif current_user.role == "doctor":
        doc = get_doctor_for_user(db, current_user)
        q = q.filter(Appointment.doctor_id == doc.id)
    elif current_user.role == "caregiver":
        cg = db.query(Caregiver).filter(Caregiver.user_id == current_user.id).first()
        approved_ids = [
            l.patient_id
            for l in db.query(CaregiverLink)
            .filter(CaregiverLink.caregiver_id == cg.id, CaregiverLink.status == "approved")
            .all()
        ] if cg else []
        if not approved_ids:
            return []
        q = q.filter(Appointment.patient_id.in_(approved_ids))
    elif current_user.role != "SUPER_ADMIN":
        raise HTTPException(status_code=403, detail="Not authorized to list platform appointments.")

    if patient_id:
        p = db.get(Patient, patient_id)
        if not p:
            return []
        assert_can_view_patient(db, current_user, p)
        q = q.filter(Appointment.patient_id == patient_id)
    if status_filter:
        q = q.filter(Appointment.status == status_filter)

    rows = q.order_by(Appointment.appointment_date.desc(), Appointment.slot_time.desc()).all()
    include_notes = current_user.role not in ("SUPER_ADMIN", "admin")
    return [_serialize_appointment(db, a, include_clinical_notes=include_notes) for a in rows]


@router.put("/{appointment_id}")
def update_appointment(
    appointment_id: str,
    payload: AppointmentUpdate,
    request: Request,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    appt = db.get(Appointment, appointment_id)
    if not appt:
        raise HTTPException(status_code=404, detail="Appointment not found.")

    patient = db.get(Patient, appt.patient_id)
    doc = db.get(Doctor, appt.doctor_id)
    allowed = (
        (patient and patient.user_id == current_user.id)
        or (doc and doc.user_id == current_user.id)
    )
    if not allowed:
        raise HTTPException(status_code=403, detail="Not authorized to modify this appointment.")

    new_date = payload.appointment_date or appt.appointment_date
    new_slot = payload.slot_time or appt.slot_time
    if new_date != appt.appointment_date or new_slot != appt.slot_time:
        _check_slot_available(db, appt.doctor_id, new_date, new_slot, exclude_id=appt.id)
        appt.appointment_date = new_date
        appt.slot_time = new_slot
        if payload.status is None:
            appt.status = "rescheduled"

    if payload.status is not None:
        if current_user.role == "patient" and payload.status not in ("cancelled", "rescheduled"):
            raise HTTPException(status_code=403, detail="Patients can only cancel or reschedule appointments.")
        appt.status = payload.status
    if payload.patient_notes is not None:
        appt.patient_notes = payload.patient_notes
    if payload.consultation_notes is not None and current_user.role == "doctor":
        appt.consultation_notes = payload.consultation_notes
    if payload.follow_up_date is not None and current_user.role == "doctor":
        appt.follow_up_date = payload.follow_up_date
    if payload.cancelled_reason is not None:
        appt.cancelled_reason = payload.cancelled_reason

    if appt.status == "completed" and appt.consultation_notes and patient:
        db.add(
            PatientHistory(
                patient_id=patient.id,
                record_type="treatment",
                title=f"Consultation completed ({appt.appointment_date})",
                description=appt.consultation_notes,
                recorded_by_user_id=current_user.id,
            )
        )
    if patient:
        get_notification_adapter().dispatch(
            db,
            NotificationPayload(
                user_id=patient.user_id,
                category="appointment",
                title=f"Appointment {appt.status}",
                body=f"Your appointment on {appt.appointment_date} at {appt.slot_time} is now {appt.status}.",
                metadata={"appointment_id": appt.id},
            ),
        )
    record_audit_log(
        db,
        action="appointment.update",
        entity_type="appointment",
        actor_user_id=current_user.id,
        entity_id=appt.id,
        details={"status": appt.status, "date": str(appt.appointment_date), "slot": appt.slot_time},
        ip_address=client_ip(request),
    )
    db.commit()
    db.refresh(appt)
    return _serialize_appointment(db, appt)


@router.delete("/{appointment_id}")
def cancel_appointment(
    appointment_id: str,
    request: Request,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    appt = db.get(Appointment, appointment_id)
    if not appt:
        raise HTTPException(status_code=404, detail="Appointment not found.")
    patient = db.get(Patient, appt.patient_id)
    doc = db.get(Doctor, appt.doctor_id)
    if not (
        (patient and patient.user_id == current_user.id)
        or (doc and doc.user_id == current_user.id)
    ):
        raise HTTPException(status_code=403, detail="Not authorized to cancel this appointment.")

    appt.status = "cancelled"
    appt.cancelled_reason = appt.cancelled_reason or f"Cancelled by {current_user.role}"
    record_audit_log(
        db,
        action="appointment.cancel",
        entity_type="appointment",
        actor_user_id=current_user.id,
        entity_id=appt.id,
        ip_address=client_ip(request),
    )
    db.commit()
    return {"id": appt.id, "status": "cancelled", "message": "Appointment cancelled."}
