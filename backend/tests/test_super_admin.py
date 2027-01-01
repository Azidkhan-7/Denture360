"""Comprehensive security & workflow tests for SUPER_ADMIN bootstrap, RBAC, and privacy boundaries."""

from __future__ import annotations

import secrets
import pytest

from app.bootstrap_super_admin import (
    SUPER_ADMIN_CODE,
    SUPER_ADMIN_EMAIL,
    bootstrap_super_admin,
    validate_password_policy,
)
from app.database import SessionLocal
from app.models import AuditLog, Doctor, Patient, User
from app.security import verify_password


def _hdr(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def test_super_admin_bootstrap_idempotency_and_login_security(client):
    pw_initial = "Sup3r#Adm!n" + secrets.token_hex(4)
    pw_other = "Oth3r#Str0ng" + secrets.token_hex(4)

    # Weak passwords rejected by policy
    assert validate_password_policy("short1!") is not None
    assert validate_password_policy("alllowercase123!") is not None

    db = SessionLocal()
    try:
        # Dry run creates nothing
        dry = bootstrap_super_admin(db, dry_run=True)
        assert dry["status"] == "would_create"
        assert db.query(User).filter(User.email == SUPER_ADMIN_EMAIL).first() is None

        # First run creates canonical SUPER_ADMIN D360-ADMIN-001
        created = bootstrap_super_admin(db, password=pw_initial)
        assert created == {
            "status": "created",
            "admin_code": SUPER_ADMIN_CODE,
            "role": "SUPER_ADMIN",
        }
        sa_row = db.query(User).filter(User.email == SUPER_ADMIN_EMAIL).first()
        assert sa_row is not None
        assert sa_row.role == "SUPER_ADMIN"
        assert sa_row.admin_code == SUPER_ADMIN_CODE
        assert sa_row.is_sample_data is False
        assert sa_row.password_hash != pw_initial
        assert verify_password(pw_initial, sa_row.password_hash)

        # Second run is strictly idempotent and does NOT overwrite password
        second = bootstrap_super_admin(db, password=pw_other)
        assert second["status"] == "skipped_exists"
        db.refresh(sa_row)
        assert verify_password(pw_initial, sa_row.password_hash)
        assert not verify_password(pw_other, sa_row.password_hash)

        # Audit entry written without leaking password
        boot_audit = db.query(AuditLog).filter(AuditLog.action == "admin.super_admin_bootstrapped").first()
        assert boot_audit is not None
        assert pw_initial not in (boot_audit.details_json or "")
    finally:
        db.close()

    # Correct login via /auth/admin/login succeeds
    ok = client.post(
        "/api/v1/auth/admin/login",
        json={"email": SUPER_ADMIN_EMAIL, "password": pw_initial},
    )
    assert ok.status_code == 200, ok.text
    sa_token = ok.json()["access_token"]
    assert ok.json()["user"]["role"] == "SUPER_ADMIN"
    assert ok.json()["user"]["admin_code"] == SUPER_ADMIN_CODE

    # Wrong password returns 401
    bad = client.post(
        "/api/v1/auth/admin/login",
        json={"email": SUPER_ADMIN_EMAIL, "password": "WrongPassword!999"},
    )
    assert bad.status_code == 401

    # Public registration CANNOT create SUPER_ADMIN or admin
    for attempt_role in ("SUPER_ADMIN", "admin"):
        reg_bad = client.post(
            "/api/v1/auth/register",
            json={
                "email": f"evil.{attempt_role.lower()}@example.com",
                "password": "StrongPassword!123",
                "full_name": "Attempt Escalation",
                "role": attempt_role,
            },
        )
        assert reg_bad.status_code == 422

    # Non-SUPER_ADMIN accounts (patient, doctor, caregiver, legacy admin) CANNOT access /admin/login or /admin/*
    for demo_email in (
        "ramesh@denturecare.demo",
        "dr.ananya@denturecare.demo",
        "meera@denturecare.demo",
        "admin@denturecare.demo",
    ):
        admin_gate = client.post(
            "/api/v1/auth/admin/login",
            json={"email": demo_email, "password": "DemoCare#2026"},
        )
        assert admin_gate.status_code == 403, f"Expected 403 for {demo_email}, got {admin_gate.status_code}"

        normal = client.post(
            "/api/v1/auth/login",
            json={"email": demo_email, "password": "DemoCare#2026"},
        )
        assert normal.status_code == 200, f"Regression login failed for {demo_email}"
        tok = normal.json()["access_token"]
        assert client.get("/api/v1/admin/overview", headers=_hdr(tok)).status_code == 403
        assert client.get("/api/v1/admin/users", headers=_hdr(tok)).status_code == 403
        assert client.get("/api/v1/admin/audit-logs", headers=_hdr(tok)).status_code == 403
        assert client.post(
            "/api/v1/doctors/verify",
            headers=_hdr(tok),
            json={"doctor_id": "missing", "status": "verified"},
        ).status_code == 403

    # SUPER_ADMIN cannot deactivate self
    me_id = ok.json()["user"]["id"]
    self_deact = client.put(
        f"/api/v1/admin/users/{me_id}/status",
        headers=_hdr(sa_token),
        json={"is_active": False},
    )
    assert self_deact.status_code == 400


def test_admin_no_unrestricted_clinical_access_and_unverified_doctor_blocked(client):
    # Sign in as pytest Super Admin
    sa_login = client.post(
        "/api/v1/auth/admin/login",
        json={"email": "pytest.superadmin@denturecare.demo", "password": "PytestAdmin#2027!"},
    )
    assert sa_login.status_code == 200
    sa_tok = sa_login.json()["access_token"]

    # Look up seeded patient & doctor IDs
    db = SessionLocal()
    try:
        ramesh_user = db.query(User).filter(User.email == "ramesh@denturecare.demo").first()
        ramesh_pat = db.query(Patient).filter(Patient.user_id == ramesh_user.id).first()
        dr_priya_user = db.query(User).filter(User.email == "dr.priya@denturecare.demo").first()
        dr_priya = db.query(Doctor).filter(Doctor.user_id == dr_priya_user.id).first()
        patient_id = ramesh_pat.id
        priya_id = dr_priya.id
    finally:
        db.close()

    # 1. SUPER_ADMIN must NOT have unrestricted access to clinical records or QR scans
    assert client.get(f"/api/v1/patients/{patient_id}", headers=_hdr(sa_tok)).status_code == 403
    assert client.get(f"/api/v1/patients/{patient_id}/history", headers=_hdr(sa_tok)).status_code == 403
    assert client.get(f"/api/v1/patients/{patient_id}/discomfort", headers=_hdr(sa_tok)).status_code == 403
    assert client.get(f"/api/v1/patients/{patient_id}/documents", headers=_hdr(sa_tok)).status_code == 403
    assert client.get(f"/api/v1/doctors/patients/{patient_id}/clinical-notes", headers=_hdr(sa_tok)).status_code == 403
    assert client.post("/api/v1/qr/scan", headers=_hdr(sa_tok), json={"token": "dcc:qr:fake"}).status_code == 403
    assert client.get(f"/api/v1/doctors/{priya_id}/patients", headers=_hdr(sa_tok)).status_code == 403

    # 2. SUPER_ADMIN sees scheduling metadata ONLY in /appointments (clinical notes stripped)
    appts = client.get("/api/v1/appointments", headers=_hdr(sa_tok))
    assert appts.status_code == 200
    assert len(appts.json()) >= 1
    assert all(a["consultation_notes"] is None and a["patient_notes"] is None for a in appts.json())

    # 3. SUPER_ADMIN /admin/users exposes no medical flags (e.g. alzheimers_flag)
    users_res = client.get("/api/v1/admin/users?role=patient", headers=_hdr(sa_tok))
    assert users_res.status_code == 200
    assert all("alzheimers_flag" not in u and "allergies" not in u for u in users_res.json())

    # 4. Pending doctor (dr.priya) CANNOT view clinical patient records, discomfort, or patient lists
    priya_login = client.post(
        "/api/v1/auth/login",
        json={"email": "dr.priya@denturecare.demo", "password": "DemoCare#2026"},
    )
    assert priya_login.status_code == 200
    priya_tok = priya_login.json()["access_token"]
    assert client.get(f"/api/v1/doctors/{priya_id}/patients", headers=_hdr(priya_tok)).status_code == 403
    assert client.get("/api/v1/doctors/me/discomfort-reports", headers=_hdr(priya_tok)).status_code == 403
    assert client.get(f"/api/v1/patients/{patient_id}", headers=_hdr(priya_tok)).status_code == 403
    priya_sum = client.get("/api/v1/doctors/dashboard/summary", headers=_hdr(priya_tok))
    assert priya_sum.status_code == 200
    assert priya_sum.json()["metrics"]["assigned_patients"] == 0
    assert priya_sum.json()["recent_activity"] == []

    # 5. Requesting additional documents requires notes (422 if missing, 200 when provided)
    no_notes = client.post(
        "/api/v1/doctors/verify",
        headers=_hdr(sa_tok),
        json={"doctor_id": priya_id, "status": "documents_requested", "verification_notes": ""},
    )
    assert no_notes.status_code == 422

    req_docs = client.post(
        "/api/v1/doctors/verify",
        headers=_hdr(sa_tok),
        json={
            "doctor_id": priya_id,
            "status": "documents_requested",
            "verification_notes": "Please upload renewed state dental council registration.",
        },
    )
    assert req_docs.status_code == 200
    assert req_docs.json()["verification_status"] == "documents_requested"

    # Reject -> Approve workflow
    rej = client.post(
        "/api/v1/doctors/verify",
        headers=_hdr(sa_tok),
        json={"doctor_id": priya_id, "status": "rejected", "verification_notes": "Certificate unclear"},
    )
    assert rej.status_code == 200 and rej.json()["verification_status"] == "rejected"

    app_doc = client.post(
        "/api/v1/doctors/verify",
        headers=_hdr(sa_tok),
        json={"doctor_id": priya_id, "status": "verified", "verification_notes": "Documents confirmed"},
    )
    assert app_doc.status_code == 200 and app_doc.json()["verification_status"] == "verified"

    # 6. Account suspension revokes refresh token & blocks login, then reactivation restores access
    mohan_login = client.post(
        "/api/v1/auth/login",
        json={"email": "mohan@denturecare.demo", "password": "DemoCare#2026"},
    )
    assert mohan_login.status_code == 200
    mohan_id = mohan_login.json()["user"]["id"]
    mohan_rt = mohan_login.json()["refresh_token"]

    susp = client.put(
        f"/api/v1/admin/users/{mohan_id}/status",
        headers=_hdr(sa_tok),
        json={"is_active": False, "reason": "Temporary review"},
    )
    assert susp.status_code == 200 and susp.json()["is_active"] is False
    assert client.post("/api/v1/auth/refresh", json={"refresh_token": mohan_rt}).status_code == 401
    assert client.post(
        "/api/v1/auth/login",
        json={"email": "mohan@denturecare.demo", "password": "DemoCare#2026"},
    ).status_code == 403

    react = client.put(
        f"/api/v1/admin/users/{mohan_id}/status",
        headers=_hdr(sa_tok),
        json={"is_active": True, "reason": "Review cleared"},
    )
    assert react.status_code == 200 and react.json()["is_active"] is True
    assert client.post(
        "/api/v1/auth/login",
        json={"email": "mohan@denturecare.demo", "password": "DemoCare#2026"},
    ).status_code == 200

    # 7. Bootstrap refuses escalation when target email already belongs to a different role
    db = SessionLocal()
    try:
        conflict_user = db.query(User).filter(User.email == SUPER_ADMIN_EMAIL).first()
        orig_role = conflict_user.role
        conflict_user.role = "patient"
        db.commit()
        with pytest.raises(RuntimeError, match="different role"):
            bootstrap_super_admin(db, password="AnotherStrong#2027!")
        conflict_user.role = orig_role
        db.commit()
    finally:
        db.close()

    # 8. Confirm existing patient records & appointments remain intact
    ov = client.get("/api/v1/admin/overview", headers=_hdr(sa_tok))
    assert ov.status_code == 200
    assert ov.json()["role_counts"]["patients"] >= 3
    assert sum(ov.json()["appointments_by_status"].values()) >= 4
    logs = client.get("/api/v1/admin/audit-logs?action=doctor.verify", headers=_hdr(sa_tok))
    assert logs.status_code == 200 and len(logs.json()) >= 3
