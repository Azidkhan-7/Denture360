"""Centralized authentication dependencies and strict RBAC checks."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Optional

from fastapi import Depends, HTTPException, Request, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
import jwt
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import Caregiver, CaregiverLink, Doctor, Patient, QrAccessLog, User
from app.security import decode_access_token

bearer_scheme = HTTPBearer(auto_error=False)

SUPER_ADMIN_ROLE = "SUPER_ADMIN"


def get_current_user(
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(bearer_scheme),
    db: Session = Depends(get_db),
) -> User:
    if not credentials or credentials.scheme.lower() != "bearer":
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication required. Please sign in.",
        )
    try:
        payload = decode_access_token(credentials.credentials)
    except jwt.ExpiredSignatureError:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Your session has expired. Please refresh or sign in again.",
        )
    except jwt.InvalidTokenError:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid authentication token.",
        )
    user_id = payload.get("sub")
    user = db.get(User, user_id)
    if not user or not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="User account is unavailable or inactive.",
        )
    return user


def require_roles(*allowed_roles: str):
    def _checker(current_user: User = Depends(get_current_user)) -> User:
        if current_user.role not in allowed_roles:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"This action requires role: {', '.join(allowed_roles)}.",
            )
        return current_user

    return _checker


def require_super_admin(current_user: User = Depends(get_current_user)) -> User:
    if current_user.role != SUPER_ADMIN_ROLE:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="This action requires SUPER_ADMIN authorization.",
        )
    return current_user


def get_patient_for_user(db: Session, user: User) -> Patient:
    patient = db.query(Patient).filter(Patient.user_id == user.id).first()
    if not patient:
        raise HTTPException(status_code=404, detail="Patient profile not found for this account.")
    return patient


def get_doctor_for_user(db: Session, user: User) -> Doctor:
    doctor = db.query(Doctor).filter(Doctor.user_id == user.id).first()
    if not doctor:
        raise HTTPException(status_code=404, detail="Doctor profile not found for this account.")
    return doctor


def get_caregiver_for_user(db: Session, user: User) -> Caregiver:
    caregiver = db.query(Caregiver).filter(Caregiver.user_id == user.id).first()
    if not caregiver:
        raise HTTPException(status_code=404, detail="Caregiver profile not found for this account.")
    return caregiver


def has_recent_qr_authorization(db: Session, doctor_user_id: str, patient_id: str, hours: int = 24) -> bool:
    cutoff = datetime.now(timezone.utc) - timedelta(hours=hours)
    recent = (
        db.query(QrAccessLog)
        .filter(
            QrAccessLog.scanned_by_user_id == doctor_user_id,
            QrAccessLog.patient_id == patient_id,
            QrAccessLog.access_granted.is_(True),
            QrAccessLog.accessed_at >= cutoff,
        )
        .first()
    )
    return recent is not None


def assert_can_view_patient(db: Session, user: User, patient: Patient) -> None:
    """Enforces least-privilege access to patient records across all roles."""
    if user.role in (SUPER_ADMIN_ROLE, "admin"):
        raise HTTPException(
            status_code=403,
            detail="Administrative accounts do not have unrestricted access to clinical patient records.",
        )
    if user.role == "patient":
        if patient.user_id == user.id:
            return
        raise HTTPException(status_code=403, detail="You may only access your own patient record.")
    if user.role == "doctor":
        doctor = db.query(Doctor).filter(Doctor.user_id == user.id).first()
        if not doctor:
            raise HTTPException(status_code=403, detail="Doctor profile required.")
        if doctor.verification_status != "verified":
            raise HTTPException(
                status_code=403,
                detail="Doctor verification is required before accessing clinical patient records.",
            )
        if patient.assigned_doctor_id == doctor.id:
            return
        if has_recent_qr_authorization(db, user.id, patient.id):
            return
        raise HTTPException(
            status_code=403,
            detail="Access denied. You are not assigned to this patient and have no active QR authorization.",
        )
    if user.role == "caregiver":
        caregiver = db.query(Caregiver).filter(Caregiver.user_id == user.id).first()
        if not caregiver:
            raise HTTPException(status_code=403, detail="Caregiver profile required.")
        link = (
            db.query(CaregiverLink)
            .filter(
                CaregiverLink.caregiver_id == caregiver.id,
                CaregiverLink.patient_id == patient.id,
                CaregiverLink.status == "approved",
            )
            .first()
        )
        if link:
            return
        raise HTTPException(
            status_code=403,
            detail="Access denied. Patient consent is required to view this record.",
        )
    raise HTTPException(status_code=403, detail="Unauthorized role.")


def client_ip(request: Optional[Request]) -> Optional[str]:
    if not request:
        return None
    return request.client.host if request.client else None
