from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy.orm import Session

from app.config import get_settings
from app.database import get_db
from app.models import (
    Caregiver,
    CareTask,
    Doctor,
    DoctorAvailability,
    Patient,
    PatientHistory,
    PatientQrToken,
    RefreshToken,
    Reminder,
    SleepSchedule,
    User,
)
from app.schemas.auth import (
    AuthTokenResponse,
    ForgotPasswordRequest,
    LoginRequest,
    LogoutRequest,
    RefreshRequest,
    RegisterRequest,
    UserSummary,
)
from app.security import (
    create_access_token,
    create_refresh_token,
    hash_password,
    hash_token,
    utcnow,
    verify_password,
)
from app.services.audit import record_audit_log
from app.services.permissions import client_ip, get_current_user
from app.services.qr import generate_consent_code, generate_patient_code, generate_qr_token_value
from app.services.reminders import (
    calculate_reminder_time,
    next_scheduled_datetime,
    resolve_reminder_message,
)
from datetime import timedelta

router = APIRouter(prefix="/auth", tags=["Authentication"])


def _seed_default_patient_tasks(db: Session, patient: Patient, actor_user_id: str) -> None:
    defaults = [
        (
            "Rinse denture after breakfast",
            "नाश्ते के बाद डेंचर को गुनगुने पानी से धोएं",
            "नाश्त्यानंतर डेंचर कोमट पाण्याने स्वच्छ धुवा",
            "Remove your denture carefully over a towel or basin of water and rinse away food particles with cool or lukewarm water.",
            "morning",
            "08:30",
            1,
        ),
        (
            "Clean gums, tongue & palate gently",
            "मसूड़ों, जीभ और तालू को नरम ब्रश से साफ करें",
            "हिरड्या, जीभ आणि टाळू मऊ ब्रशने हळूवार स्वच्छ करा",
            "Use a soft-bristled toothbrush and mild oral rinse to gently massage gums and keep oral tissues fresh.",
            "morning",
            "08:40",
            2,
        ),
        (
            "Brush denture with non-abrasive cleanser",
            "डेंचर को सौम्य क्लींजर से ब्रश करें",
            "डेंचर सौम्य क्लींजरने हळूवार ब्रश करा",
            "Use a soft denture brush and denture-safe cleanser (avoid regular whitening toothpaste). Pay extra care around RPD clasps.",
            "evening",
            "20:30",
            3,
        ),
        (
            "Remove and soak denture overnight",
            "रात में डेंचर निकालकर सुरक्षित पानी में भिगोएं",
            "रात्री डेंचर काढून स्वच्छ पाण्यात भिजत ठेवा",
            "Follow your bedtime reminder: remove your denture before sleep and place it fully submerged in clean water or soaking solution.",
            "bedtime",
            "21:30",
            4,
        ),
    ]
    for title, hi, mr, instr, period, sched, order in defaults:
        db.add(
            CareTask(
                patient_id=patient.id,
                created_by_user_id=actor_user_id,
                title=title,
                title_hi=hi,
                title_mr=mr,
                instructions=instr,
                routine_period=period,
                scheduled_time=sched,
                sort_order=order,
            )
        )


def _issue_tokens(db: Session, user: User) -> tuple[str, str]:
    access_token = create_access_token(user.id, user.role, user.email)
    raw_refresh, refresh_hash, expires_at = create_refresh_token(user.id)
    db.add(RefreshToken(user_id=user.id, token_hash=refresh_hash, expires_at=expires_at))
    return access_token, raw_refresh


def _profile_id_for_user(db: Session, user: User) -> str | None:
    if user.role == "patient":
        p = db.query(Patient).filter(Patient.user_id == user.id).first()
        return p.id if p else None
    if user.role == "doctor":
        d = db.query(Doctor).filter(Doctor.user_id == user.id).first()
        return d.id if d else None
    if user.role == "caregiver":
        c = db.query(Caregiver).filter(Caregiver.user_id == user.id).first()
        return c.id if c else None
    return None


@router.post("/register", response_model=AuthTokenResponse, status_code=status.HTTP_201_CREATED)
def register(payload: RegisterRequest, request: Request, db: Session = Depends(get_db)):
    email = payload.email.lower().strip()
    existing = db.query(User).filter(User.email == email).first()
    if existing:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An account with this email address already exists.",
        )

    user = User(
        email=email,
        password_hash=hash_password(payload.password),
        full_name=payload.full_name.strip(),
        phone=payload.phone,
        role=payload.role,
        preferred_language=payload.preferred_language,
        is_active=True,
        is_sample_data=False,
        last_login_at=utcnow(),
    )
    db.add(user)
    db.flush()

    settings = get_settings()
    profile_id: str | None = None

    if payload.role == "patient":
        patient = Patient(
            user_id=user.id,
            patient_code=generate_patient_code(),
            consent_code=generate_consent_code(),
            alzheimers_flag=payload.alzheimers_flag,
            memory_support_mode=payload.memory_support_mode or payload.alzheimers_flag,
            large_text_mode=True,
            voice_guidance_enabled=True,
        )
        db.add(patient)
        db.flush()
        profile_id = patient.id

        # Create default bedtime schedule (10:00 PM, 30 min prior -> 9:30 PM)
        calc_time = calculate_reminder_time(settings.DEFAULT_BEDTIME, settings.DEFAULT_REMINDER_MINUTES_BEFORE)
        sleep_sched = SleepSchedule(
            patient_id=patient.id,
            bedtime=settings.DEFAULT_BEDTIME,
            reminder_minutes_before=settings.DEFAULT_REMINDER_MINUTES_BEFORE,
            calculated_reminder_time=calc_time,
            voice_language=payload.preferred_language,
            caregiver_escalation_minutes=settings.DEFAULT_CAREGIVER_ESCALATION_MINUTES,
        )
        db.add(sleep_sched)
        db.flush()

        title, message, is_doc = resolve_reminder_message(payload.preferred_language)
        db.add(
            Reminder(
                patient_id=patient.id,
                sleep_schedule_id=sleep_sched.id,
                title=title,
                message=message,
                language=payload.preferred_language,
                scheduled_for=next_scheduled_datetime(calc_time, sleep_sched.timezone),
                status="scheduled",
                is_doctor_instruction=is_doc,
            )
        )

        # Create opaque QR token (no PHI inside)
        raw_qr = generate_qr_token_value()
        db.add(
            PatientQrToken(
                patient_id=patient.id,
                token=raw_qr,
                token_hash=hash_token(raw_qr),
                expires_at=utcnow() + timedelta(days=settings.QR_DEFAULT_EXPIRY_DAYS),
                created_by_user_id=user.id,
            )
        )

        _seed_default_patient_tasks(db, patient, user.id)
        db.add(
            PatientHistory(
                patient_id=patient.id,
                record_type="profile_snapshot",
                title="Patient record created",
                description="Registered on Denture Care Connect with default hygiene checklist and 10:00 PM bedtime schedule.",
                recorded_by_user_id=user.id,
            )
        )

    elif payload.role == "doctor":
        license_no = (payload.license_number or "").strip()
        if not license_no:
            raise HTTPException(
                status_code=422,
                detail="Dental council license number is required for doctor registration.",
            )
        if db.query(Doctor).filter(Doctor.license_number == license_no).first():
            raise HTTPException(status_code=409, detail="A doctor with this license number is already registered.")
        doctor = Doctor(
            user_id=user.id,
            license_number=license_no,
            qualification=(payload.qualification or "BDS").strip(),
            specialization=(payload.specialization or "Prosthodontics & Denture Care").strip(),
            clinic_name=payload.clinic_name,
            clinic_address=payload.clinic_address,
            years_experience=payload.years_experience,
            verification_status="pending",
        )
        db.add(doctor)
        db.flush()
        profile_id = doctor.id

        # Sensible Mon–Sat morning/afternoon default windows
        for day in range(0, 6):
            db.add(
                DoctorAvailability(
                    doctor_id=doctor.id,
                    day_of_week=day,
                    start_time="09:30",
                    end_time="12:30",
                    slot_duration_minutes=30,
                )
            )

    elif payload.role == "caregiver":
        caregiver = Caregiver(
            user_id=user.id,
            relationship_default=payload.relationship_default or "Family Member",
        )
        db.add(caregiver)
        db.flush()
        profile_id = caregiver.id

    access_token, raw_refresh = _issue_tokens(db, user)
    record_audit_log(
        db,
        action="auth.register",
        entity_type="user",
        actor_user_id=user.id,
        entity_id=user.id,
        details={"role": user.role},
        ip_address=client_ip(request),
    )
    db.commit()
    db.refresh(user)

    return AuthTokenResponse(
        access_token=access_token,
        refresh_token=raw_refresh,
        user=UserSummary.model_validate(user),
        profile_id=profile_id,
    )


@router.post("/login", response_model=AuthTokenResponse)
def login(payload: LoginRequest, request: Request, db: Session = Depends(get_db)):
    email = payload.email.lower().strip()
    user = db.query(User).filter(User.email == email).first()
    if not user or not verify_password(payload.password, user.password_hash):
        record_audit_log(
            db,
            action="auth.login_failed",
            entity_type="user",
            outcome="denied",
            details={"email": email},
            ip_address=client_ip(request),
        )
        db.commit()
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password.",
        )
    if not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="This account has been deactivated. Please contact an administrator.",
        )

    user.last_login_at = utcnow()
    access_token, raw_refresh = _issue_tokens(db, user)
    record_audit_log(
        db,
        action="auth.login",
        entity_type="user",
        actor_user_id=user.id,
        entity_id=user.id,
        ip_address=client_ip(request),
    )
    db.commit()
    db.refresh(user)

    return AuthTokenResponse(
        access_token=access_token,
        refresh_token=raw_refresh,
        user=UserSummary.model_validate(user),
        profile_id=_profile_id_for_user(db, user),
    )


@router.post("/admin/login", response_model=AuthTokenResponse)
def admin_login(payload: LoginRequest, request: Request, db: Session = Depends(get_db)):
    email = payload.email.lower().strip()
    user = db.query(User).filter(User.email == email).first()
    if not user or not verify_password(payload.password, user.password_hash):
        record_audit_log(
            db,
            action="auth.admin_login_failed",
            entity_type="user",
            outcome="denied",
            details={"email": email},
            ip_address=client_ip(request),
        )
        db.commit()
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid administrator credentials.",
        )
    if user.role != "SUPER_ADMIN":
        record_audit_log(
            db,
            action="auth.admin_login_denied",
            entity_type="user",
            actor_user_id=user.id,
            entity_id=user.id,
            outcome="denied",
            details={"role": user.role},
            ip_address=client_ip(request),
        )
        db.commit()
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Super Admin authorization is required to access the Admin Portal.",
        )
    if not user.is_active:
        record_audit_log(
            db,
            action="auth.admin_login_denied",
            entity_type="user",
            actor_user_id=user.id,
            entity_id=user.id,
            outcome="denied",
            details={"reason": "inactive"},
            ip_address=client_ip(request),
        )
        db.commit()
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="This administrator account is inactive.",
        )

    user.last_login_at = utcnow()
    access_token, raw_refresh = _issue_tokens(db, user)
    record_audit_log(
        db,
        action="auth.admin_login",
        entity_type="user",
        actor_user_id=user.id,
        entity_id=user.id,
        details={"admin_code": user.admin_code},
        ip_address=client_ip(request),
    )
    db.commit()
    db.refresh(user)

    return AuthTokenResponse(
        access_token=access_token,
        refresh_token=raw_refresh,
        user=UserSummary.model_validate(user),
        profile_id=None,
    )


@router.post("/refresh", response_model=AuthTokenResponse)
def refresh(payload: RefreshRequest, db: Session = Depends(get_db)):
    token_hash = hash_token(payload.refresh_token)
    rt = db.query(RefreshToken).filter(RefreshToken.token_hash == token_hash).first()
    now = utcnow()
    if not rt or rt.revoked_at is not None:
        raise HTTPException(status_code=401, detail="Refresh token is invalid or revoked.")
    expires_at = rt.expires_at
    if expires_at.tzinfo is None:
        expires_at = expires_at.replace(tzinfo=now.tzinfo)
    if expires_at < now:
        raise HTTPException(status_code=401, detail="Refresh token has expired. Please sign in again.")

    user = db.get(User, rt.user_id)
    if not user or not user.is_active:
        raise HTTPException(status_code=401, detail="Account unavailable.")

    # Rotate refresh token
    rt.revoked_at = now
    access_token, new_refresh = _issue_tokens(db, user)
    db.commit()

    return AuthTokenResponse(
        access_token=access_token,
        refresh_token=new_refresh,
        user=UserSummary.model_validate(user),
        profile_id=_profile_id_for_user(db, user),
    )


@router.post("/logout")
def logout(
    payload: LogoutRequest,
    request: Request,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    now = utcnow()
    if payload.refresh_token:
        rt = (
            db.query(RefreshToken)
            .filter(
                RefreshToken.token_hash == hash_token(payload.refresh_token),
                RefreshToken.user_id == current_user.id,
            )
            .first()
        )
        if rt and not rt.revoked_at:
            rt.revoked_at = now
    else:
        db.query(RefreshToken).filter(
            RefreshToken.user_id == current_user.id,
            RefreshToken.revoked_at.is_(None),
        ).update({"revoked_at": now})

    record_audit_log(
        db,
        action="auth.logout",
        entity_type="user",
        actor_user_id=current_user.id,
        entity_id=current_user.id,
        ip_address=client_ip(request),
    )
    db.commit()
    return {"message": "Signed out successfully."}


@router.post("/forgot-password")
def forgot_password(payload: ForgotPasswordRequest, db: Session = Depends(get_db)):
    # Always return generic message to avoid account enumeration.
    user = db.query(User).filter(User.email == payload.email.lower().strip()).first()
    if user:
        record_audit_log(
            db,
            action="auth.password_reset_requested",
            entity_type="user",
            entity_id=user.id,
            details={"note": "Dev mode: SMTP/email provider not configured."},
        )
        db.commit()
    return {
        "message": "If an account exists for that email, a password reset link has been queued (development mode: email delivery is simulated).",
        "delivery_mode": "dev_simulated",
    }


@router.get("/me")
def get_me(current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return {
        "user": UserSummary.model_validate(current_user),
        "profile_id": _profile_id_for_user(db, current_user),
    }
