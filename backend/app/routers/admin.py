from __future__ import annotations

import json
from datetime import date, timedelta

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import (
    Appointment,
    AuditLog,
    Caregiver,
    CaregiverLink,
    Denture,
    DiscomfortLog,
    Doctor,
    EducationalContent,
    Patient,
    PositivityMessage,
    QrAccessLog,
    RfidDetection,
    RfidDevice,
    TaskLog,
    User,
)
from app.schemas.platform import (
    AdminAssignDoctorRequest,
    AdminUserStatusRequest,
    EducationalContentCreate,
    EducationalContentUpdate,
    PositivityCreate,
)
from app.services.audit import record_audit_log
from app.services.permissions import client_ip, require_roles

router = APIRouter(prefix="/admin", tags=["Administration"])


@router.get("/overview")
def admin_overview(
    _admin: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
):
    today = date.today()
    role_counts = {
        "patients": db.query(User).filter(User.role == "patient").count(),
        "doctors": db.query(User).filter(User.role == "doctor").count(),
        "caregivers": db.query(User).filter(User.role == "caregiver").count(),
        "admins": db.query(User).filter(User.role == "admin").count(),
    }
    appt_by_status = {}
    for st in ["requested", "confirmed", "completed", "cancelled", "rescheduled"]:
        appt_by_status[st] = db.query(Appointment).filter(Appointment.status == st).count()

    activity_series = []
    for i in range(6, -1, -1):
        d = today - timedelta(days=i)
        logs = db.query(TaskLog).filter(TaskLog.log_date == d).all()
        activity_series.append(
            {
                "date": d.isoformat(),
                "label": d.strftime("%a"),
                "completed": sum(1 for x in logs if x.status == "completed"),
                "skipped": sum(1 for x in logs if x.status == "skipped"),
                "not_confirmed": sum(1 for x in logs if x.status == "not_confirmed"),
            }
        )

    return {
        "role_counts": role_counts,
        "pending_doctor_verifications": db.query(Doctor).filter(Doctor.verification_status == "pending").count(),
        "verified_doctors": db.query(Doctor).filter(Doctor.verification_status == "verified").count(),
        "active_dentures": db.query(Denture).filter(Denture.status == "active").count(),
        "caregiver_links_approved": db.query(CaregiverLink).filter(CaregiverLink.status == "approved").count(),
        "open_discomfort_reports": db.query(DiscomfortLog).filter(DiscomfortLog.status == "open").count(),
        "qr_scans_total": db.query(QrAccessLog).count(),
        "rfid_simulated_devices": db.query(RfidDevice).filter(RfidDevice.is_simulated.is_(True)).count(),
        "rfid_detections_total": db.query(RfidDetection).count(),
        "appointments_by_status": appt_by_status,
        "hygiene_series": activity_series,
    }


@router.get("/users")
def list_users(
    role: str | None = Query(default=None),
    _admin: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
):
    q = db.query(User)
    if role:
        q = q.filter(User.role == role)
    users = q.order_by(User.created_at.desc()).all()
    out = []
    for u in users:
        extra = {}
        if u.role == "doctor":
            d = db.query(Doctor).filter(Doctor.user_id == u.id).first()
            if d:
                extra = {
                    "doctor_id": d.id,
                    "license_number": d.license_number,
                    "specialization": d.specialization,
                    "qualification": d.qualification,
                    "verification_status": d.verification_status,
                }
        elif u.role == "patient":
            p = db.query(Patient).filter(Patient.user_id == u.id).first()
            if p:
                extra = {
                    "patient_id": p.id,
                    "patient_code": p.patient_code,
                    "assigned_doctor_id": p.assigned_doctor_id,
                    "alzheimers_flag": p.alzheimers_flag,
                }
        elif u.role == "caregiver":
            c = db.query(Caregiver).filter(Caregiver.user_id == u.id).first()
            if c:
                extra = {
                    "caregiver_id": c.id,
                    "linked_patients": db.query(CaregiverLink)
                    .filter(CaregiverLink.caregiver_id == c.id, CaregiverLink.status == "approved")
                    .count(),
                }
        out.append(
            {
                "id": u.id,
                "email": u.email,
                "full_name": u.full_name,
                "phone": u.phone,
                "role": u.role,
                "preferred_language": u.preferred_language,
                "is_active": u.is_active,
                "is_sample_data": u.is_sample_data,
                "created_at": u.created_at.isoformat(),
                **extra,
            }
        )
    return out


@router.put("/users/{user_id}/status")
def set_user_status(
    user_id: str,
    payload: AdminUserStatusRequest,
    request: Request,
    admin_user: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
):
    u = db.get(User, user_id)
    if not u:
        raise HTTPException(status_code=404, detail="User not found.")
    if u.id == admin_user.id and not payload.is_active:
        raise HTTPException(status_code=400, detail="Administrators cannot deactivate their own account.")
    u.is_active = payload.is_active
    record_audit_log(
        db,
        action="admin.user_status_change",
        entity_type="user",
        actor_user_id=admin_user.id,
        entity_id=u.id,
        details={"is_active": payload.is_active},
        ip_address=client_ip(request),
    )
    db.commit()
    return {"id": u.id, "is_active": u.is_active}


@router.post("/assign-doctor")
def assign_doctor_to_patient(
    payload: AdminAssignDoctorRequest,
    request: Request,
    admin_user: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
):
    p = db.get(Patient, payload.patient_id)
    d = db.get(Doctor, payload.doctor_id)
    if not p or not d:
        raise HTTPException(status_code=404, detail="Patient or doctor not found.")
    if d.verification_status != "verified":
        raise HTTPException(status_code=400, detail="Only verified doctors can be assigned to patients.")
    p.assigned_doctor_id = d.id
    record_audit_log(
        db,
        action="admin.assign_doctor",
        entity_type="patient",
        actor_user_id=admin_user.id,
        entity_id=p.id,
        details={"doctor_id": d.id},
        ip_address=client_ip(request),
    )
    db.commit()
    return {"patient_id": p.id, "assigned_doctor_id": d.id}


@router.get("/caregiver-links")
def list_all_caregiver_links(
    _admin: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
):
    links = db.query(CaregiverLink).order_by(CaregiverLink.created_at.desc()).all()
    out = []
    for l in links:
        cg = db.get(Caregiver, l.caregiver_id)
        cgu = db.get(User, cg.user_id) if cg else None
        p = db.get(Patient, l.patient_id)
        pu = db.get(User, p.user_id) if p else None
        out.append(
            {
                "id": l.id,
                "caregiver_name": cgu.full_name if cgu else "",
                "patient_name": pu.full_name if pu else "",
                "relationship_label": l.relationship_label,
                "consent_basis": l.consent_basis,
                "status": l.status,
                "authorized_at": l.authorized_at.isoformat() if l.authorized_at else None,
            }
        )
    return out


@router.get("/content")
def admin_list_content(
    _admin: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
):
    rows = db.query(EducationalContent).order_by(EducationalContent.updated_at.desc()).all()
    return [
        {
            "id": r.id,
            "slug": r.slug,
            "category": r.category,
            "component_key": r.component_key,
            "language": r.language,
            "title": r.title,
            "summary": r.summary,
            "body": r.body,
            "reading_minutes": r.reading_minutes,
            "is_published": r.is_published,
        }
        for r in rows
    ]


@router.post("/content", status_code=status.HTTP_201_CREATED)
def admin_create_content(
    payload: EducationalContentCreate,
    admin_user: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
):
    if db.query(EducationalContent).filter(EducationalContent.slug == payload.slug).first():
        raise HTTPException(status_code=409, detail="Content slug already exists.")
    item = EducationalContent(**payload.model_dump(), created_by_user_id=admin_user.id)
    db.add(item)
    record_audit_log(
        db,
        action="admin.content_create",
        entity_type="educational_content",
        actor_user_id=admin_user.id,
        details={"slug": payload.slug},
    )
    db.commit()
    db.refresh(item)
    return {"id": item.id, "slug": item.slug, "title": item.title}


@router.put("/content/{content_id}")
def admin_update_content(
    content_id: str,
    payload: EducationalContentUpdate,
    admin_user: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
):
    item = db.get(EducationalContent, content_id)
    if not item:
        raise HTTPException(status_code=404, detail="Educational content not found.")
    for k, v in payload.model_dump(exclude_unset=True).items():
        setattr(item, k, v)
    record_audit_log(
        db,
        action="admin.content_update",
        entity_type="educational_content",
        actor_user_id=admin_user.id,
        entity_id=item.id,
    )
    db.commit()
    return {"id": item.id, "title": item.title, "is_published": item.is_published}


@router.delete("/content/{content_id}")
def admin_delete_content(
    content_id: str,
    _admin: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
):
    item = db.get(EducationalContent, content_id)
    if not item:
        raise HTTPException(status_code=404, detail="Educational content not found.")
    db.delete(item)
    db.commit()
    return {"deleted": True}


@router.post("/positivity", status_code=status.HTTP_201_CREATED)
def admin_create_positivity(
    payload: PositivityCreate,
    _admin: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
):
    if db.query(PositivityMessage).filter(PositivityMessage.day_index == payload.day_index).first():
        raise HTTPException(status_code=409, detail="A message already exists for this day index.")
    row = PositivityMessage(**payload.model_dump())
    db.add(row)
    db.commit()
    db.refresh(row)
    return {"id": row.id, "day_index": row.day_index}


@router.get("/audit-logs")
def list_audit_logs(
    action: str | None = Query(default=None),
    limit: int = Query(default=100, ge=1, le=500),
    _admin: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
):
    q = db.query(AuditLog)
    if action:
        q = q.filter(AuditLog.action.ilike(f"%{action.strip()}%"))
    rows = q.order_by(AuditLog.created_at.desc()).limit(limit).all()
    out = []
    for r in rows:
        actor = db.get(User, r.actor_user_id) if r.actor_user_id else None
        out.append(
            {
                "id": r.id,
                "actor_name": actor.full_name if actor else "Anonymous / System",
                "actor_role": actor.role if actor else "system",
                "action": r.action,
                "entity_type": r.entity_type,
                "entity_id": r.entity_id,
                "outcome": r.outcome,
                "details": json.loads(r.details_json) if r.details_json else None,
                "ip_address": r.ip_address,
                "created_at": r.created_at.isoformat(),
            }
        )
    return out
