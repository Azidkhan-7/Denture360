from __future__ import annotations

from datetime import date, timedelta

from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy.orm import Session

from app.adapters.notifications import NotificationPayload, get_notification_adapter
from app.database import get_db
from app.models import (
    Caregiver,
    CaregiverLink,
    CareTask,
    Denture,
    DiscomfortLog,
    Doctor,
    Patient,
    PatientHistory,
    PatientQrToken,
    QrAccessLog,
    Reminder,
    TaskLog,
    User,
    Appointment,
)
from app.schemas.care import QrGenerateRequest, QrRevokeRequest, QrScanRequest
from app.security import hash_token, utcnow
from app.services.audit import record_audit_log
from app.services.permissions import (
    assert_can_view_patient,
    client_ip,
    get_current_user,
    get_patient_for_user,
    require_roles,
)
from app.services.qr import generate_qr_token_value, parse_qr_payload

router = APIRouter(prefix="/qr", tags=["Alzheimer's Support & QR Identification"])


def _build_authorized_qr_summary(db: Session, patient: Patient) -> dict:
    user = db.get(User, patient.user_id)
    doc_info = None
    if patient.assigned_doctor_id:
        doc = db.get(Doctor, patient.assigned_doctor_id)
        if doc:
            du = db.get(User, doc.user_id)
            doc_info = {
                "id": doc.id,
                "full_name": du.full_name if du else "",
                "phone": du.phone if du else None,
                "clinic_name": doc.clinic_name,
                "specialization": doc.specialization,
            }

    caregivers = []
    links = db.query(CaregiverLink).filter(CaregiverLink.patient_id == patient.id, CaregiverLink.status == "approved").all()
    for l in links:
        cg = db.get(Caregiver, l.caregiver_id)
        cu = db.get(User, cg.user_id) if cg else None
        if cu:
            caregivers.append(
                {
                    "full_name": cu.full_name,
                    "phone": cu.phone,
                    "relationship": l.relationship_label,
                    "consent_basis": l.consent_basis,
                }
            )

    dentures = db.query(Denture).filter(Denture.patient_id == patient.id).all()
    tasks = db.query(CareTask).filter(CareTask.patient_id == patient.id, CareTask.is_active.is_(True)).all()
    logs_week = (
        db.query(TaskLog)
        .filter(TaskLog.patient_id == patient.id, TaskLog.log_date >= date.today() - timedelta(days=6))
        .all()
    )
    reminders = (
        db.query(Reminder)
        .filter(Reminder.patient_id == patient.id)
        .order_by(Reminder.scheduled_for.desc())
        .limit(5)
        .all()
    )
    appts = (
        db.query(Appointment)
        .filter(Appointment.patient_id == patient.id)
        .order_by(Appointment.appointment_date.desc())
        .limit(5)
        .all()
    )
    discomfort = (
        db.query(DiscomfortLog)
        .filter(DiscomfortLog.patient_id == patient.id)
        .order_by(DiscomfortLog.created_at.desc())
        .limit(5)
        .all()
    )
    history = (
        db.query(PatientHistory)
        .filter(PatientHistory.patient_id == patient.id)
        .order_by(PatientHistory.recorded_at.desc())
        .limit(8)
        .all()
    )

    return {
        "patient": {
            "id": patient.id,
            "patient_code": patient.patient_code,
            "full_name": user.full_name if user else "",
            "phone": user.phone if user else None,
            "preferred_language": user.preferred_language if user else "en",
            "date_of_birth": patient.date_of_birth.isoformat() if patient.date_of_birth else None,
            "alzheimers_flag": patient.alzheimers_flag,
            "memory_support_mode": patient.memory_support_mode,
            "allergies": patient.allergies,
            "medications": patient.medications,
            "emergency_contact_name": patient.emergency_contact_name,
            "emergency_contact_phone": patient.emergency_contact_phone,
            "doctor_care_instructions": patient.doctor_care_instructions,
        },
        "assigned_doctor": doc_info,
        "caregivers": caregivers,
        "dentures": [
            {
                "id": d.id,
                "denture_code": d.denture_code,
                "label": d.label,
                "denture_type": d.denture_type,
                "arch": d.arch,
                "fitting_date": d.fitting_date.isoformat() if d.fitting_date else None,
                "replacement_due_date": d.replacement_due_date.isoformat() if d.replacement_due_date else None,
                "status": d.status,
            }
            for d in dentures
        ],
        "recent_hygiene_summary": {
            "active_tasks": len(tasks),
            "last_7_days": {
                "completed": sum(1 for l in logs_week if l.status == "completed"),
                "skipped": sum(1 for l in logs_week if l.status == "skipped"),
                "not_confirmed": sum(1 for l in logs_week if l.status == "not_confirmed"),
                "not_recorded": sum(1 for l in logs_week if l.status == "not_recorded"),
            },
        },
        "reminder_history": [
            {
                "title": r.title,
                "status": r.status,
                "scheduled_for": r.scheduled_for.isoformat(),
                "confirmed_at": r.confirmed_at.isoformat() if r.confirmed_at else None,
            }
            for r in reminders
        ],
        "recent_appointments": [
            {
                "appointment_date": a.appointment_date.isoformat(),
                "slot_time": a.slot_time,
                "reason": a.reason,
                "status": a.status,
            }
            for a in appts
        ],
        "discomfort_reports": [
            {
                "location": d.location,
                "symptom_type": d.symptom_type,
                "severity": d.severity,
                "status": d.status,
                "created_at": d.created_at.isoformat(),
            }
            for d in discomfort
        ],
        "recent_history": [
            {
                "record_type": h.record_type,
                "title": h.title,
                "description": h.description,
                "recorded_at": h.recorded_at.isoformat(),
            }
            for h in history
        ],
    }


@router.get("/my-token")
def get_my_qr_token(
    patient_id: str | None = None,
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

    token_row = (
        db.query(PatientQrToken)
        .filter(PatientQrToken.patient_id == patient.id, PatientQrToken.is_revoked.is_(False))
        .order_by(PatientQrToken.created_at.desc())
        .first()
    )
    if not token_row:
        return {"active": False, "token": None, "message": "No active QR credential. Generate one below."}

    now = utcnow()
    exp = token_row.expires_at if token_row.expires_at.tzinfo else token_row.expires_at.replace(tzinfo=now.tzinfo)
    return {
        "active": exp > now,
        "id": token_row.id,
        "token": token_row.token,
        "label": token_row.label,
        "expires_at": token_row.expires_at.isoformat(),
        "is_revoked": token_row.is_revoked,
        "security_note": "Contains an opaque random identifier only. Zero medical or personal data is encoded inside this QR image.",
    }


@router.post("/generate", status_code=status.HTTP_201_CREATED)
def generate_qr(
    payload: QrGenerateRequest,
    request: Request,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if payload.patient_id:
        patient = db.get(Patient, payload.patient_id)
        if not patient:
            raise HTTPException(status_code=404, detail="Patient not found.")
        assert_can_view_patient(db, current_user, patient)
        if current_user.role == "doctor":
            raise HTTPException(status_code=403, detail="Patients, authorized caregivers, or admins manage QR generation.")
    else:
        patient = get_patient_for_user(db, current_user)

    now = utcnow()
    # Revoke prior active tokens when regenerating
    db.query(PatientQrToken).filter(
        PatientQrToken.patient_id == patient.id, PatientQrToken.is_revoked.is_(False)
    ).update({"is_revoked": True, "revoked_at": now, "revoked_reason": "Superseded by newly generated QR"})

    raw_token = generate_qr_token_value()
    row = PatientQrToken(
        patient_id=patient.id,
        token=raw_token,
        token_hash=hash_token(raw_token),
        label=payload.label,
        expires_at=now + timedelta(days=payload.expiry_days),
        created_by_user_id=current_user.id,
    )
    db.add(row)
    db.flush()
    record_audit_log(
        db,
        action="qr.generate",
        entity_type="patient_qr_token",
        actor_user_id=current_user.id,
        entity_id=row.id,
        details={"patient_id": patient.id, "expiry_days": payload.expiry_days},
        ip_address=client_ip(request),
    )
    db.commit()
    db.refresh(row)
    return {
        "id": row.id,
        "patient_id": row.patient_id,
        "token": row.token,
        "label": row.label,
        "expires_at": row.expires_at.isoformat(),
        "is_revoked": row.is_revoked,
        "security_note": "No medical information is embedded in the QR code. Authenticated authorization is verified on every scan.",
    }


@router.post("/scan")
def scan_qr(
    payload: QrScanRequest,
    request: Request,
    current_user: User = Depends(require_roles("doctor", "admin")),
    db: Session = Depends(get_db),
):
    raw_token = parse_qr_payload(payload.token)
    token_hash = hash_token(raw_token)
    token_row = db.query(PatientQrToken).filter(PatientQrToken.token_hash == token_hash).first()
    ip = client_ip(request)
    now = utcnow()

    if not token_row:
        db.add(
            QrAccessLog(
                scanned_by_user_id=current_user.id,
                access_granted=False,
                access_mode="denied",
                reason="Invalid or unrecognized QR token",
                ip_address=ip,
            )
        )
        db.commit()
        raise HTTPException(status_code=404, detail="Invalid or unrecognized QR credential.")

    patient = db.get(Patient, token_row.patient_id)
    exp = token_row.expires_at if token_row.expires_at.tzinfo else token_row.expires_at.replace(tzinfo=now.tzinfo)
    if token_row.is_revoked or exp < now or not patient:
        reason = "QR token has been revoked." if token_row.is_revoked else "QR token has expired."
        db.add(
            QrAccessLog(
                qr_token_id=token_row.id,
                patient_id=token_row.patient_id,
                scanned_by_user_id=current_user.id,
                access_granted=False,
                access_mode="denied",
                reason=reason,
                ip_address=ip,
            )
        )
        db.commit()
        raise HTTPException(status_code=403, detail=reason + " Please ask the patient or caregiver to regenerate a new QR.")

    access_mode = "admin_audit"
    if current_user.role == "doctor":
        doc = db.query(Doctor).filter(Doctor.user_id == current_user.id).first()
        if not doc or doc.verification_status != "verified":
            db.add(
                QrAccessLog(
                    qr_token_id=token_row.id,
                    patient_id=patient.id,
                    scanned_by_user_id=current_user.id,
                    access_granted=False,
                    access_mode="denied",
                    reason="Doctor account is not verified",
                    ip_address=ip,
                )
            )
            db.commit()
            raise HTTPException(
                status_code=403,
                detail="Only admin-verified doctors can scan patient QR credentials.",
            )
        if patient.assigned_doctor_id == doc.id:
            access_mode = "assigned_doctor"
        elif payload.emergency_override and (payload.reason and len(payload.reason.strip()) >= 8):
            access_mode = "emergency_override"
            get_notification_adapter().dispatch(
                db,
                NotificationPayload(
                    user_id=patient.user_id,
                    category="qr_access",
                    title="Emergency QR record access logged",
                    body=f"Dr. {current_user.full_name} accessed your record via QR. Reason: {payload.reason.strip()}",
                    severity="warning",
                    metadata={"doctor_id": doc.id, "qr_token_id": token_row.id},
                ),
            )
        else:
            db.add(
                QrAccessLog(
                    qr_token_id=token_row.id,
                    patient_id=patient.id,
                    scanned_by_user_id=current_user.id,
                    access_granted=False,
                    access_mode="denied",
                    reason="Unassigned doctor without documented emergency override reason",
                    ip_address=ip,
                )
            )
            db.commit()
            raise HTTPException(
                status_code=403,
                detail=(
                    "You are not assigned to this patient. To perform an emergency care lookup, "
                    "enable emergency access and provide a documented clinical reason (minimum 8 characters)."
                ),
            )

    log = QrAccessLog(
        qr_token_id=token_row.id,
        patient_id=patient.id,
        scanned_by_user_id=current_user.id,
        access_granted=True,
        access_mode=access_mode,
        reason=payload.reason or f"Authenticated {access_mode} QR scan",
        ip_address=ip,
    )
    db.add(log)
    record_audit_log(
        db,
        action="qr.scan_granted",
        entity_type="patient_qr_token",
        actor_user_id=current_user.id,
        entity_id=token_row.id,
        details={"patient_id": patient.id, "access_mode": access_mode},
        ip_address=ip,
    )
    db.commit()

    return {
        "access_granted": True,
        "access_mode": access_mode,
        "qr_token_id": token_row.id,
        "scanned_at": now.isoformat(),
        "data": _build_authorized_qr_summary(db, patient),
    }


@router.get("/patient/{token}/activity")
def get_qr_patient_activity(
    token: str,
    current_user: User = Depends(require_roles("doctor", "admin")),
    db: Session = Depends(get_db),
):
    raw_token = parse_qr_payload(token)
    token_row = db.query(PatientQrToken).filter(PatientQrToken.token_hash == hash_token(raw_token)).first()
    if not token_row or token_row.is_revoked:
        raise HTTPException(status_code=404, detail="Active QR token not found.")
    patient = db.get(Patient, token_row.patient_id)
    if not patient:
        raise HTTPException(status_code=404, detail="Patient not found.")
    assert_can_view_patient(db, current_user, patient)
    return _build_authorized_qr_summary(db, patient)


@router.post("/revoke")
def revoke_qr(
    payload: QrRevokeRequest,
    request: Request,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    now = utcnow()
    if payload.qr_token_id:
        row = db.get(PatientQrToken, payload.qr_token_id)
        if not row:
            raise HTTPException(status_code=404, detail="QR token not found.")
        patient = db.get(Patient, row.patient_id)
        if not patient:
            raise HTTPException(status_code=404, detail="Patient not found.")
        assert_can_view_patient(db, current_user, patient)
        if current_user.role == "doctor":
            raise HTTPException(status_code=403, detail="Doctors cannot revoke a patient's QR credential.")
        row.is_revoked = True
        row.revoked_at = now
        row.revoked_reason = payload.reason
        count = 1
    else:
        if payload.patient_id:
            patient = db.get(Patient, payload.patient_id)
            if not patient:
                raise HTTPException(status_code=404, detail="Patient not found.")
            assert_can_view_patient(db, current_user, patient)
        else:
            patient = get_patient_for_user(db, current_user)
        count = (
            db.query(PatientQrToken)
            .filter(PatientQrToken.patient_id == patient.id, PatientQrToken.is_revoked.is_(False))
            .update({"is_revoked": True, "revoked_at": now, "revoked_reason": payload.reason})
        )

    record_audit_log(
        db,
        action="qr.revoke",
        entity_type="patient_qr_token",
        actor_user_id=current_user.id,
        details={"revoked_count": count, "reason": payload.reason},
        ip_address=client_ip(request),
    )
    db.commit()
    return {"revoked_count": count, "message": "QR credential revoked successfully."}


@router.get("/access-logs")
def list_qr_access_logs(
    patient_id: str | None = None,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    q = db.query(QrAccessLog)
    if current_user.role == "patient":
        p = get_patient_for_user(db, current_user)
        q = q.filter(QrAccessLog.patient_id == p.id)
    elif current_user.role == "doctor":
        q = q.filter(QrAccessLog.scanned_by_user_id == current_user.id)
    elif current_user.role == "admin":
        if patient_id:
            q = q.filter(QrAccessLog.patient_id == patient_id)
    else:
        raise HTTPException(status_code=403, detail="Not authorized to inspect QR access logs.")

    rows = q.order_by(QrAccessLog.accessed_at.desc()).limit(50).all()
    out = []
    for r in rows:
        scanner = db.get(User, r.scanned_by_user_id)
        p = db.get(Patient, r.patient_id) if r.patient_id else None
        pu = db.get(User, p.user_id) if p else None
        out.append(
            {
                "id": r.id,
                "patient_id": r.patient_id,
                "patient_name": pu.full_name if pu else "Unknown",
                "scanned_by_name": scanner.full_name if scanner else "Unknown",
                "access_granted": r.access_granted,
                "access_mode": r.access_mode,
                "reason": r.reason,
                "accessed_at": r.accessed_at.isoformat(),
            }
        )
    return out
