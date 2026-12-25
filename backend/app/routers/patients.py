from __future__ import annotations

import json
import os
from pathlib import Path
import secrets

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, Request, UploadFile, status
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session

from app.config import get_settings
from app.database import get_db
from app.models import (
    Caregiver,
    CaregiverLink,
    Denture,
    DiscomfortLog,
    Doctor,
    Patient,
    PatientDocument,
    PatientHistory,
    User,
)
from app.schemas.clinical import (
    DentureCreate,
    DentureUpdate,
    DiscomfortCreate,
    PatientHistoryCreate,
    PatientProfileUpdate,
)
from app.services.audit import record_audit_log
from app.services.permissions import (
    assert_can_view_patient,
    client_ip,
    get_current_user,
    get_patient_for_user,
)
from app.services.qr import generate_denture_code

router = APIRouter(prefix="/patients", tags=["Patients"])


def _serialize_denture(d: Denture) -> dict:
    return {
        "id": d.id,
        "patient_id": d.patient_id,
        "denture_code": d.denture_code,
        "label": d.label,
        "denture_type": d.denture_type,
        "arch": d.arch,
        "material": d.material,
        "clasp_details": d.clasp_details,
        "fitting_date": d.fitting_date.isoformat() if d.fitting_date else None,
        "replacement_due_date": d.replacement_due_date.isoformat() if d.replacement_due_date else None,
        "lab_name": d.lab_name,
        "care_instructions": d.care_instructions,
        "status": d.status,
        "created_at": d.created_at.isoformat(),
    }


def _serialize_patient(db: Session, patient: Patient, include_consent_code: bool = False) -> dict:
    user = db.get(User, patient.user_id)
    doctor_data = None
    if patient.assigned_doctor_id:
        doc = db.get(Doctor, patient.assigned_doctor_id)
        if doc:
            doc_user = db.get(User, doc.user_id)
            doctor_data = {
                "id": doc.id,
                "full_name": doc_user.full_name if doc_user else "Unknown",
                "qualification": doc.qualification,
                "specialization": doc.specialization,
                "clinic_name": doc.clinic_name,
                "clinic_address": doc.clinic_address,
                "phone": doc_user.phone if doc_user else None,
                "verification_status": doc.verification_status,
            }
    dentures = db.query(Denture).filter(Denture.patient_id == patient.id).order_by(Denture.created_at.desc()).all()
    data = {
        "id": patient.id,
        "user_id": patient.user_id,
        "patient_code": patient.patient_code,
        "full_name": user.full_name if user else "",
        "email": user.email if user else "",
        "phone": user.phone if user else None,
        "preferred_language": user.preferred_language if user else "en",
        "is_sample_data": user.is_sample_data if user else False,
        "date_of_birth": patient.date_of_birth.isoformat() if patient.date_of_birth else None,
        "gender": patient.gender,
        "address": patient.address,
        "emergency_contact_name": patient.emergency_contact_name,
        "emergency_contact_phone": patient.emergency_contact_phone,
        "emergency_contact_relation": patient.emergency_contact_relation,
        "allergies": patient.allergies,
        "medications": patient.medications,
        "medical_notes": patient.medical_notes,
        "memory_support_mode": patient.memory_support_mode,
        "alzheimers_flag": patient.alzheimers_flag,
        "large_text_mode": patient.large_text_mode,
        "voice_guidance_enabled": patient.voice_guidance_enabled,
        "assigned_doctor_id": patient.assigned_doctor_id,
        "assigned_doctor": doctor_data,
        "doctor_care_instructions": patient.doctor_care_instructions,
        "dentures": [_serialize_denture(d) for d in dentures],
        "created_at": patient.created_at.isoformat(),
    }
    if include_consent_code:
        data["consent_code"] = patient.consent_code
    return data


@router.get("/me")
def get_my_patient_profile(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    patient = get_patient_for_user(db, current_user)
    return _serialize_patient(db, patient, include_consent_code=True)


@router.put("/me")
def update_my_patient_profile(
    payload: PatientProfileUpdate,
    request: Request,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    patient = get_patient_for_user(db, current_user)
    changes: dict = {}

    if payload.full_name is not None:
        current_user.full_name = payload.full_name.strip()
        changes["full_name"] = current_user.full_name
    if payload.phone is not None:
        current_user.phone = payload.phone.strip()
        changes["phone"] = current_user.phone
    if payload.preferred_language is not None:
        current_user.preferred_language = payload.preferred_language
        changes["preferred_language"] = payload.preferred_language
    if payload.fcm_device_token is not None:
        current_user.fcm_device_token = payload.fcm_device_token

    if payload.assigned_doctor_id is not None:
        doc = db.get(Doctor, payload.assigned_doctor_id)
        if not doc or doc.verification_status != "verified":
            raise HTTPException(status_code=400, detail="Selected doctor is not verified or does not exist.")
        if patient.assigned_doctor_id != doc.id:
            patient.assigned_doctor_id = doc.id
            doc_user = db.get(User, doc.user_id)
            changes["assigned_doctor_id"] = doc.id
            db.add(
                PatientHistory(
                    patient_id=patient.id,
                    record_type="profile_snapshot",
                    title="Assigned dentist updated",
                    description=f"Connected with {doc_user.full_name if doc_user else doc.id} ({doc.specialization}).",
                    recorded_by_user_id=current_user.id,
                )
            )

    scalar_fields = [
        "date_of_birth",
        "gender",
        "address",
        "emergency_contact_name",
        "emergency_contact_phone",
        "emergency_contact_relation",
        "allergies",
        "medications",
        "medical_notes",
        "memory_support_mode",
        "alzheimers_flag",
        "large_text_mode",
        "voice_guidance_enabled",
    ]
    for field in scalar_fields:
        value = getattr(payload, field)
        if value is not None:
            old_val = getattr(patient, field)
            if old_val != value:
                setattr(patient, field, value)
                changes[field] = str(value)

    if changes:
        # Preserve immutable snapshot without overwriting prior history
        db.add(
            PatientHistory(
                patient_id=patient.id,
                record_type="profile_snapshot",
                title="Patient profile updated",
                description="Updated fields: " + ", ".join(changes.keys()),
                recorded_by_user_id=current_user.id,
                metadata_json=json.dumps(changes),
            )
        )
        record_audit_log(
            db,
            action="patient.update_profile",
            entity_type="patient",
            actor_user_id=current_user.id,
            entity_id=patient.id,
            details={"fields": list(changes.keys())},
            ip_address=client_ip(request),
        )
    db.commit()
    db.refresh(patient)
    return _serialize_patient(db, patient, include_consent_code=True)


@router.get("/me/dentures")
def list_my_dentures(current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    patient = get_patient_for_user(db, current_user)
    dentures = db.query(Denture).filter(Denture.patient_id == patient.id).order_by(Denture.created_at.desc()).all()
    return [_serialize_denture(d) for d in dentures]


@router.post("/me/dentures", status_code=status.HTTP_201_CREATED)
def register_my_denture(
    payload: DentureCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    patient = get_patient_for_user(db, current_user)
    denture = Denture(
        patient_id=patient.id,
        denture_code=generate_denture_code(),
        label=payload.label.strip(),
        denture_type=payload.denture_type,
        arch=payload.arch,
        material=payload.material,
        clasp_details=payload.clasp_details,
        fitting_date=payload.fitting_date,
        replacement_due_date=payload.replacement_due_date,
        lab_name=payload.lab_name,
        care_instructions=payload.care_instructions,
        status="active",
    )
    db.add(denture)
    db.flush()

    type_label = "Complete Denture" if payload.denture_type == "complete" else "Removable Partial Denture (RPD)"
    db.add(
        PatientHistory(
            patient_id=patient.id,
            denture_id=denture.id,
            record_type="fitting",
            title=f"Registered {type_label}: {denture.label}",
            description=(
                f"Arch: {denture.arch}. Material: {denture.material or 'Standard acrylic'}."
                + (f" Clasps: {denture.clasp_details}." if denture.clasp_details else "")
            ),
            recorded_by_user_id=current_user.id,
        )
    )
    db.commit()
    db.refresh(denture)
    return _serialize_denture(denture)


@router.put("/me/dentures/{denture_id}")
def update_my_denture(
    denture_id: str,
    payload: DentureUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    patient = get_patient_for_user(db, current_user)
    denture = db.query(Denture).filter(Denture.id == denture_id, Denture.patient_id == patient.id).first()
    if not denture:
        raise HTTPException(status_code=404, detail="Denture record not found.")

    changes = {}
    for field in ["label", "material", "clasp_details", "fitting_date", "replacement_due_date", "lab_name", "care_instructions", "status"]:
        val = getattr(payload, field)
        if val is not None:
            setattr(denture, field, val)
            changes[field] = str(val)

    if changes:
        db.add(
            PatientHistory(
                patient_id=patient.id,
                denture_id=denture.id,
                record_type="replacement" if payload.status == "replaced" else "profile_snapshot",
                title=f"Denture record updated: {denture.label}",
                description="Updated fields: " + ", ".join(changes.keys()),
                recorded_by_user_id=current_user.id,
                metadata_json=json.dumps(changes),
            )
        )
    db.commit()
    db.refresh(denture)
    return _serialize_denture(denture)


@router.get("/me/caregivers")
def list_my_caregivers(current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    patient = get_patient_for_user(db, current_user)
    links = db.query(CaregiverLink).filter(CaregiverLink.patient_id == patient.id).order_by(CaregiverLink.created_at.desc()).all()
    results = []
    for link in links:
        cg = db.get(Caregiver, link.caregiver_id)
        cg_user = db.get(User, cg.user_id) if cg else None
        results.append(
            {
                "id": link.id,
                "caregiver_id": link.caregiver_id,
                "full_name": cg_user.full_name if cg_user else "Unknown",
                "email": cg_user.email if cg_user else "",
                "phone": cg_user.phone if cg_user else None,
                "relationship_label": link.relationship_label,
                "status": link.status,
                "consent_basis": link.consent_basis,
                "notify_missed_reminders": link.notify_missed_reminders,
                "notify_discomfort": link.notify_discomfort,
                "notify_rfid_alerts": link.notify_rfid_alerts,
                "escalation_minutes": link.escalation_minutes,
                "authorized_at": link.authorized_at.isoformat() if link.authorized_at else None,
            }
        )
    return results


@router.get("/{patient_id}")
def get_patient_detail(
    patient_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    patient = db.get(Patient, patient_id)
    if not patient:
        raise HTTPException(status_code=404, detail="Patient not found.")
    assert_can_view_patient(db, current_user, patient)
    include_consent = current_user.id == patient.user_id or current_user.role == "admin"
    return _serialize_patient(db, patient, include_consent_code=include_consent)


@router.get("/{patient_id}/history")
def get_patient_history(
    patient_id: str,
    record_type: str | None = Query(default=None),
    search: str | None = Query(default=None),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    patient = db.get(Patient, patient_id)
    if not patient:
        raise HTTPException(status_code=404, detail="Patient not found.")
    assert_can_view_patient(db, current_user, patient)

    q = db.query(PatientHistory).filter(PatientHistory.patient_id == patient_id)
    if record_type:
        q = q.filter(PatientHistory.record_type == record_type)
    if search:
        pattern = f"%{search.strip()}%"
        q = q.filter((PatientHistory.title.ilike(pattern)) | (PatientHistory.description.ilike(pattern)))
    rows = q.order_by(PatientHistory.recorded_at.desc()).all()

    result = []
    for row in rows:
        author = db.get(User, row.recorded_by_user_id) if row.recorded_by_user_id else None
        result.append(
            {
                "id": row.id,
                "patient_id": row.patient_id,
                "denture_id": row.denture_id,
                "record_type": row.record_type,
                "title": row.title,
                "description": row.description,
                "recorded_by_name": author.full_name if author else "System",
                "recorded_by_role": author.role if author else "system",
                "recorded_at": row.recorded_at.isoformat(),
                "metadata": json.loads(row.metadata_json) if row.metadata_json else None,
            }
        )
    return result


@router.post("/{patient_id}/history", status_code=status.HTTP_201_CREATED)
def add_patient_history(
    patient_id: str,
    payload: PatientHistoryCreate,
    request: Request,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    patient = db.get(Patient, patient_id)
    if not patient:
        raise HTTPException(status_code=404, detail="Patient not found.")
    assert_can_view_patient(db, current_user, patient)
    if current_user.role == "caregiver":
        raise HTTPException(status_code=403, detail="Caregivers cannot add clinical history entries.")

    entry = PatientHistory(
        patient_id=patient_id,
        record_type=payload.record_type,
        title=payload.title.strip(),
        description=payload.description.strip(),
        denture_id=payload.denture_id,
        recorded_by_user_id=current_user.id,
    )
    db.add(entry)
    record_audit_log(
        db,
        action="patient_history.create",
        entity_type="patient_history",
        actor_user_id=current_user.id,
        entity_id=patient_id,
        details={"record_type": payload.record_type, "title": payload.title},
        ip_address=client_ip(request),
    )
    db.commit()
    db.refresh(entry)
    return {
        "id": entry.id,
        "patient_id": entry.patient_id,
        "record_type": entry.record_type,
        "title": entry.title,
        "description": entry.description,
        "recorded_by_name": current_user.full_name,
        "recorded_by_role": current_user.role,
        "recorded_at": entry.recorded_at.isoformat(),
    }


@router.get("/{patient_id}/discomfort")
def list_discomfort_logs(
    patient_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    patient = db.get(Patient, patient_id)
    if not patient:
        raise HTTPException(status_code=404, detail="Patient not found.")
    assert_can_view_patient(db, current_user, patient)
    logs = (
        db.query(DiscomfortLog)
        .filter(DiscomfortLog.patient_id == patient_id)
        .order_by(DiscomfortLog.created_at.desc())
        .all()
    )
    return [
        {
            "id": l.id,
            "patient_id": l.patient_id,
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
        for l in logs
    ]


@router.post("/{patient_id}/discomfort", status_code=status.HTTP_201_CREATED)
def report_discomfort(
    patient_id: str,
    payload: DiscomfortCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    patient = db.get(Patient, patient_id)
    if not patient:
        raise HTTPException(status_code=404, detail="Patient not found.")
    assert_can_view_patient(db, current_user, patient)
    log = DiscomfortLog(
        patient_id=patient_id,
        denture_id=payload.denture_id,
        location=payload.location.strip(),
        symptom_type=payload.symptom_type.strip(),
        severity=payload.severity,
        description=payload.description.strip(),
        status="open",
    )
    db.add(log)
    db.flush()

    from app.adapters.notifications import NotificationPayload, get_notification_adapter

    notifier = get_notification_adapter()
    patient_user = db.get(User, patient.user_id)
    p_name = patient_user.full_name if patient_user else "Patient"

    if patient.assigned_doctor_id:
        doc = db.get(Doctor, patient.assigned_doctor_id)
        if doc:
            notifier.dispatch(
                db,
                NotificationPayload(
                    user_id=doc.user_id,
                    category="discomfort",
                    title=f"Discomfort report: {p_name}",
                    body=f"Severity {payload.severity}/5 ({payload.symptom_type}) near {payload.location}.",
                    severity="warning" if payload.severity >= 4 else "info",
                    metadata={"patient_id": patient.id, "discomfort_id": log.id},
                ),
            )

    links = (
        db.query(CaregiverLink)
        .filter(
            CaregiverLink.patient_id == patient.id,
            CaregiverLink.status == "approved",
            CaregiverLink.notify_discomfort.is_(True),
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
                    category="discomfort",
                    title=f"Comfort update from {p_name}",
                    body=f"Reported {payload.symptom_type} near {payload.location} (level {payload.severity}/5).",
                    severity="warning" if payload.severity >= 4 else "info",
                    metadata={"patient_id": patient.id, "discomfort_id": log.id},
                ),
            )

    db.add(
        PatientHistory(
            patient_id=patient.id,
            denture_id=payload.denture_id,
            record_type="adaptation",
            title=f"Discomfort reported: {payload.symptom_type} ({payload.severity}/5)",
            description=f"Location: {payload.location}. {payload.description}",
            recorded_by_user_id=current_user.id,
        )
    )
    db.commit()
    db.refresh(log)
    return {
        "id": log.id,
        "patient_id": log.patient_id,
        "location": log.location,
        "symptom_type": log.symptom_type,
        "severity": log.severity,
        "description": log.description,
        "status": log.status,
        "created_at": log.created_at.isoformat(),
    }


@router.get("/{patient_id}/documents")
def list_documents(
    patient_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    patient = db.get(Patient, patient_id)
    if not patient:
        raise HTTPException(status_code=404, detail="Patient not found.")
    assert_can_view_patient(db, current_user, patient)
    docs = (
        db.query(PatientDocument)
        .filter(PatientDocument.patient_id == patient_id)
        .order_by(PatientDocument.created_at.desc())
        .all()
    )
    return [
        {
            "id": d.id,
            "title": d.title,
            "document_type": d.document_type,
            "original_filename": d.original_filename,
            "content_type": d.content_type,
            "size_bytes": d.size_bytes,
            "created_at": d.created_at.isoformat(),
        }
        for d in docs
    ]


@router.post("/{patient_id}/documents", status_code=status.HTTP_201_CREATED)
async def upload_document(
    patient_id: str,
    title: str = Form(...),
    document_type: str = Form("dental_record"),
    file: UploadFile = File(...),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    patient = db.get(Patient, patient_id)
    if not patient:
        raise HTTPException(status_code=404, detail="Patient not found.")
    assert_can_view_patient(db, current_user, patient)
    allowed_types = {"application/pdf", "image/png", "image/jpeg", "image/webp", "text/plain"}
    if file.content_type not in allowed_types:
        raise HTTPException(status_code=400, detail="Only PDF, PNG, JPEG, WEBP, or TXT dental documents are supported.")
    raw = await file.read()
    if len(raw) > 8 * 1024 * 1024:
        raise HTTPException(status_code=400, detail="Document exceeds 8 MB maximum size.")

    upload_dir = Path(get_settings().UPLOAD_DIR)
    upload_dir.mkdir(parents=True, exist_ok=True)
    ext = Path(file.filename or "doc.bin").suffix[:10]
    storage_key = f"{secrets.token_hex(16)}{ext}"
    (upload_dir / storage_key).write_bytes(raw)

    doc = PatientDocument(
        patient_id=patient.id,
        uploaded_by_user_id=current_user.id,
        document_type=document_type,
        title=title.strip(),
        original_filename=os.path.basename(file.filename or "document"),
        storage_key=storage_key,
        content_type=file.content_type or "application/octet-stream",
        size_bytes=len(raw),
    )
    db.add(doc)
    db.commit()
    db.refresh(doc)
    return {
        "id": doc.id,
        "title": doc.title,
        "document_type": doc.document_type,
        "original_filename": doc.original_filename,
        "size_bytes": doc.size_bytes,
        "created_at": doc.created_at.isoformat(),
    }


@router.get("/{patient_id}/documents/{document_id}/download")
def download_document(
    patient_id: str,
    document_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    patient = db.get(Patient, patient_id)
    if not patient:
        raise HTTPException(status_code=404, detail="Patient not found.")
    assert_can_view_patient(db, current_user, patient)
    doc = (
        db.query(PatientDocument)
        .filter(PatientDocument.id == document_id, PatientDocument.patient_id == patient_id)
        .first()
    )
    if not doc:
        raise HTTPException(status_code=404, detail="Document not found.")
    path = Path(get_settings().UPLOAD_DIR) / doc.storage_key
    if not path.exists():
        raise HTTPException(status_code=404, detail="Stored file not found on disk.")
    return FileResponse(path, media_type=doc.content_type, filename=doc.original_filename)
