from __future__ import annotations

from datetime import date, timedelta

from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy.orm import Session

from app.adapters.notifications import NotificationPayload, get_notification_adapter
from app.database import get_db
from app.models import (
    Appointment,
    Caregiver,
    CaregiverLink,
    CareTask,
    Denture,
    DiscomfortLog,
    Doctor,
    Notification,
    Patient,
    Reminder,
    SleepSchedule,
    TaskLog,
    User,
)
from app.schemas.care import CaregiverLinkRequest, CaregiverLinkUpdate
from app.security import utcnow
from app.services.audit import record_audit_log
from app.services.permissions import (
    client_ip,
    get_caregiver_for_user,
    get_current_user,
    require_roles,
)

router = APIRouter(prefix="/caregivers", tags=["Caregivers"])


@router.post("/link-request", status_code=status.HTTP_201_CREATED)
def request_patient_link(
    payload: CaregiverLinkRequest,
    request: Request,
    current_user: User = Depends(require_roles("caregiver")),
    db: Session = Depends(get_db),
):
    cg = get_caregiver_for_user(db, current_user)
    code = payload.consent_code.strip().upper()
    patient = db.query(Patient).filter(Patient.consent_code == code).first()
    if not patient:
        raise HTTPException(
            status_code=404,
            detail="No patient found matching that consent code. Ask the patient or authorized representative to share their code.",
        )

    existing = (
        db.query(CaregiverLink)
        .filter(CaregiverLink.caregiver_id == cg.id, CaregiverLink.patient_id == patient.id)
        .first()
    )
    if existing and existing.status == "approved":
        raise HTTPException(status_code=409, detail="You are already connected to this patient.")
    if existing:
        existing.status = "pending"
        existing.relationship_label = payload.relationship_label
        existing.consent_basis = payload.consent_basis
        link = existing
    else:
        link = CaregiverLink(
            caregiver_id=cg.id,
            patient_id=patient.id,
            relationship_label=payload.relationship_label,
            consent_basis=payload.consent_basis,
            status="pending",
        )
        db.add(link)
    db.flush()

    get_notification_adapter().dispatch(
        db,
        NotificationPayload(
            user_id=patient.user_id,
            category="caregiver_alert",
            title="Caregiver connection request",
            body=f"{current_user.full_name} ({payload.relationship_label}) requested authorized access to help support your daily routine.",
            severity="info",
            metadata={"link_id": link.id},
        ),
    )
    record_audit_log(
        db,
        action="caregiver.link_requested",
        entity_type="caregiver_link",
        actor_user_id=current_user.id,
        entity_id=link.id,
        details={"patient_id": patient.id},
        ip_address=client_ip(request),
    )
    db.commit()
    return {
        "id": link.id,
        "patient_id": patient.id,
        "status": link.status,
        "message": "Connection request sent. Waiting for patient consent approval.",
    }


@router.put("/links/{link_id}")
def update_link(
    link_id: str,
    payload: CaregiverLinkUpdate,
    request: Request,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    link = db.get(CaregiverLink, link_id)
    if not link:
        raise HTTPException(status_code=404, detail="Caregiver link not found.")
    patient = db.get(Patient, link.patient_id)
    cg = db.get(Caregiver, link.caregiver_id)

    is_patient_owner = patient and patient.user_id == current_user.id
    is_caregiver_owner = cg and cg.user_id == current_user.id
    is_admin = current_user.role == "SUPER_ADMIN"

    if not (is_patient_owner or is_caregiver_owner or is_admin):
        raise HTTPException(status_code=403, detail="Not authorized to update this caregiver link.")

    # Only patient (or admin acting on documented legal representative basis) may approve access
    if payload.status == "approved" and not (is_patient_owner or is_admin):
        raise HTTPException(status_code=403, detail="Patient consent or admin verification is required to approve access.")

    if payload.status is not None:
        link.status = payload.status
        if payload.status == "approved":
            link.authorized_by_user_id = current_user.id
            link.authorized_at = utcnow()
            if cg:
                get_notification_adapter().dispatch(
                    db,
                    NotificationPayload(
                        user_id=cg.user_id,
                        category="caregiver_alert",
                        title="Caregiver access approved",
                        body="You can now view authorized hygiene records and reminder updates.",
                        severity="info",
                    ),
                )

    for field in ["notify_missed_reminders", "notify_discomfort", "notify_rfid_alerts", "escalation_minutes"]:
        val = getattr(payload, field)
        if val is not None:
            setattr(link, field, val)

    record_audit_log(
        db,
        action="caregiver.link_updated",
        entity_type="caregiver_link",
        actor_user_id=current_user.id,
        entity_id=link.id,
        details={"status": link.status},
        ip_address=client_ip(request),
    )
    db.commit()
    return {
        "id": link.id,
        "status": link.status,
        "notify_missed_reminders": link.notify_missed_reminders,
        "notify_discomfort": link.notify_discomfort,
        "notify_rfid_alerts": link.notify_rfid_alerts,
        "escalation_minutes": link.escalation_minutes,
    }


@router.get("/dashboard")
def caregiver_dashboard(
    current_user: User = Depends(require_roles("caregiver")),
    db: Session = Depends(get_db),
):
    cg = get_caregiver_for_user(db, current_user)
    links = db.query(CaregiverLink).filter(CaregiverLink.caregiver_id == cg.id).order_by(CaregiverLink.created_at.desc()).all()
    today = date.today()
    patients_data = []

    for link in links:
        p = db.get(Patient, link.patient_id)
        if not p:
            continue
        pu = db.get(User, p.user_id)
        if link.status != "approved":
            patients_data.append(
                {
                    "link_id": link.id,
                    "patient_id": p.id,
                    "patient_name": pu.full_name if pu else "Patient",
                    "relationship_label": link.relationship_label,
                    "status": link.status,
                    "authorized": False,
                }
            )
            continue

        tasks = db.query(CareTask).filter(CareTask.patient_id == p.id, CareTask.is_active.is_(True)).all()
        logs_by_task = {
            l.care_task_id: l
            for l in db.query(TaskLog).filter(TaskLog.patient_id == p.id, TaskLog.log_date == today).all()
        }
        status_counts = {"completed": 0, "skipped": 0, "not_confirmed": 0, "not_recorded": 0}
        task_items = []
        for t in tasks:
            lg = logs_by_task.get(t.id)
            st = lg.status if lg else "not_recorded"
            status_counts[st] = status_counts.get(st, 0) + 1
            task_items.append(
                {
                    "task_id": t.id,
                    "title": t.title,
                    "routine_period": t.routine_period,
                    "scheduled_time": t.scheduled_time,
                    "status": st,
                    "completed_at": lg.completed_at.isoformat() if lg and lg.completed_at else None,
                    "notes": lg.notes if lg else None,
                }
            )

        sched = db.query(SleepSchedule).filter(SleepSchedule.patient_id == p.id).first()
        latest_rem = (
            db.query(Reminder)
            .filter(Reminder.patient_id == p.id)
            .order_by(Reminder.scheduled_for.desc())
            .first()
        )
        upcoming_appts = (
            db.query(Appointment)
            .filter(
                Appointment.patient_id == p.id,
                Appointment.appointment_date >= today,
                Appointment.status.in_(["requested", "confirmed", "rescheduled"]),
            )
            .order_by(Appointment.appointment_date, Appointment.slot_time)
            .limit(3)
            .all()
        )
        appt_rows = []
        for a in upcoming_appts:
            doc = db.get(Doctor, a.doctor_id)
            du = db.get(User, doc.user_id) if doc else None
            appt_rows.append(
                {
                    "id": a.id,
                    "doctor_name": du.full_name if du else "Doctor",
                    "appointment_date": a.appointment_date.isoformat(),
                    "slot_time": a.slot_time,
                    "reason": a.reason,
                    "status": a.status,
                }
            )

        discomfort = (
            db.query(DiscomfortLog)
            .filter(DiscomfortLog.patient_id == p.id, DiscomfortLog.status == "open")
            .order_by(DiscomfortLog.created_at.desc())
            .limit(3)
            .all()
        )
        dentures = db.query(Denture).filter(Denture.patient_id == p.id, Denture.status == "active").all()

        # Weekly summary
        week_start = today - timedelta(days=6)
        week_logs = db.query(TaskLog).filter(TaskLog.patient_id == p.id, TaskLog.log_date >= week_start).all()
        weekly = []
        for i in range(7):
            d = week_start + timedelta(days=i)
            day_logs = [x for x in week_logs if x.log_date == d]
            weekly.append(
                {
                    "date": d.isoformat(),
                    "label": d.strftime("%a"),
                    "completed": sum(1 for x in day_logs if x.status == "completed"),
                    "skipped": sum(1 for x in day_logs if x.status == "skipped"),
                    "not_confirmed": sum(1 for x in day_logs if x.status == "not_confirmed"),
                    "not_recorded": sum(1 for x in day_logs if x.status == "not_recorded"),
                }
            )

        patients_data.append(
            {
                "link_id": link.id,
                "patient_id": p.id,
                "patient_code": p.patient_code,
                "patient_name": pu.full_name if pu else "Patient",
                "patient_phone": pu.phone if pu else None,
                "preferred_language": pu.preferred_language if pu else "en",
                "alzheimers_flag": p.alzheimers_flag,
                "memory_support_mode": p.memory_support_mode,
                "relationship_label": link.relationship_label,
                "consent_basis": link.consent_basis,
                "status": link.status,
                "authorized": True,
                "notify_missed_reminders": link.notify_missed_reminders,
                "notify_discomfort": link.notify_discomfort,
                "notify_rfid_alerts": link.notify_rfid_alerts,
                "escalation_minutes": link.escalation_minutes,
                "dentures": [{"id": d.id, "label": d.label, "denture_type": d.denture_type, "arch": d.arch} for d in dentures],
                "today_status_counts": status_counts,
                "today_tasks": task_items,
                "weekly_hygiene": weekly,
                "bedtime_status": {
                    "bedtime": sched.bedtime if sched else "22:00",
                    "reminder_time": sched.calculated_reminder_time if sched else "21:30",
                    "minutes_before": sched.reminder_minutes_before if sched else 30,
                    "latest_reminder_status": latest_rem.status if latest_rem else "not_recorded",
                    "latest_reminder_at": latest_rem.scheduled_for.isoformat() if latest_rem else None,
                    "confirmed_at": latest_rem.confirmed_at.isoformat() if latest_rem and latest_rem.confirmed_at else None,
                },
                "upcoming_appointments": appt_rows,
                "open_discomfort": [
                    {
                        "id": d.id,
                        "location": d.location,
                        "symptom_type": d.symptom_type,
                        "severity": d.severity,
                        "created_at": d.created_at.isoformat(),
                    }
                    for d in discomfort
                ],
                "doctor_care_instructions": p.doctor_care_instructions,
            }
        )

    alerts = (
        db.query(Notification)
        .filter(Notification.user_id == current_user.id)
        .order_by(Notification.created_at.desc())
        .limit(15)
        .all()
    )
    return {
        "caregiver": {
            "id": cg.id,
            "full_name": current_user.full_name,
            "email": current_user.email,
            "relationship_default": cg.relationship_default,
        },
        "patients": patients_data,
        "recent_alerts": [
            {
                "id": n.id,
                "category": n.category,
                "title": n.title,
                "body": n.body,
                "severity": n.severity,
                "is_read": n.is_read,
                "is_simulated": n.is_simulated,
                "created_at": n.created_at.isoformat(),
            }
            for n in alerts
        ],
    }
