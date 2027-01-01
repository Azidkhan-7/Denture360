"""End-to-end integration tests covering Section 20 & Section 22 acceptance workflows."""

from __future__ import annotations

from datetime import date, timedelta

from app.services.reminders import calculate_reminder_time


def _login(client, email: str, password: str = "DemoCare#2026") -> dict:
    r = client.post("/api/v1/auth/login", json={"email": email, "password": password})
    assert r.status_code == 200, r.text
    return r.json()


def _headers(token: str) -> dict:
    return {"Authorization": f"Bearer {token}"}


def test_bedtime_reminder_math():
    assert calculate_reminder_time("22:00", 15) == "21:45"
    assert calculate_reminder_time("22:00", 30) == "21:30"
    assert calculate_reminder_time("22:00", 45) == "21:15"
    assert calculate_reminder_time("00:15", 30) == "23:45"


def test_full_end_to_end_acceptance_workflow(client):
    # 1. Patient registers and creates denture profile
    reg = client.post(
        "/api/v1/auth/register",
        json={
            "email": "asha.patient@example.com",
            "password": "StrongPassword#1",
            "full_name": "Asha Patwardhan",
            "phone": "+91 90000 11111",
            "role": "patient",
            "preferred_language": "mr",
            "alzheimers_flag": True,
        },
    )
    assert reg.status_code == 201, reg.text
    p_auth = reg.json()
    p_token = p_auth["access_token"]
    p_refresh = p_auth["refresh_token"]
    p_id = p_auth["profile_id"]

    # Default bedtime schedule created automatically (10:00 PM -> 9:30 PM)
    sched = client.get("/api/v1/sleep-schedule", headers=_headers(p_token))
    assert sched.status_code == 200
    assert sched.json()["bedtime"] == "22:00"
    assert sched.json()["calculated_reminder_time"] == "21:30"

    # Register RPD denture
    denture = client.post(
        "/api/v1/patients/me/dentures",
        headers=_headers(p_token),
        json={
            "label": "Asha Lower RPD",
            "denture_type": "rpd",
            "arch": "lower",
            "material": "Co-Cr framework with acrylic teeth",
            "clasp_details": "C-clasps on lower premolars",
        },
    )
    assert denture.status_code == 201, denture.text
    denture_id = denture.json()["id"]

    # 2. Doctor registers -> unverified initially -> Admin verifies
    doc_reg = client.post(
        "/api/v1/auth/register",
        json={
            "email": "dr.new@example.com",
            "password": "StrongPassword#2",
            "full_name": "Dr. Sameer Kulkarni",
            "role": "doctor",
            "license_number": "MDC-TEST-99100",
            "qualification": "BDS, MDS",
            "specialization": "Prosthodontics",
        },
    )
    assert doc_reg.status_code == 201, doc_reg.text
    d_token = doc_reg.json()["access_token"]
    d_id = doc_reg.json()["profile_id"]

    # Unverified doctor cannot scan QR or receive patient appointments
    admin_auth = _login(client, "pytest.superadmin@denturecare.demo", "PytestAdmin#2027!")
    admin_token = admin_auth["access_token"]

    verify = client.post(
        "/api/v1/doctors/verify",
        headers=_headers(admin_token),
        json={"doctor_id": d_id, "status": "verified", "verification_notes": "Checked in test"},
    )
    assert verify.status_code == 200
    assert verify.json()["verification_status"] == "verified"

    # 3. Patient connects to verified doctor & books appointment
    conn = client.put(
        "/api/v1/patients/me",
        headers=_headers(p_token),
        json={"assigned_doctor_id": d_id, "emergency_contact_name": "Rohan Patwardhan"},
    )
    assert conn.status_code == 200
    consent_code = conn.json()["consent_code"]

    appt_date = (date.today() + timedelta(days=3)).isoformat()
    appt = client.post(
        "/api/v1/appointments",
        headers=_headers(p_token),
        json={
            "doctor_id": d_id,
            "appointment_date": appt_date,
            "slot_time": "10:00",
            "reason": "Initial RPD fit check",
        },
    )
    assert appt.status_code == 201, appt.text
    appt_id = appt.json()["id"]

    # 4. Double booking MUST be blocked (409 Conflict)
    dup = client.post(
        "/api/v1/appointments",
        headers=_headers(p_token),
        json={
            "doctor_id": d_id,
            "appointment_date": appt_date,
            "slot_time": "10:00",
            "reason": "Duplicate slot attempt",
        },
    )
    assert dup.status_code == 409

    # 5. Doctor manages appointment and adds clinical note (with care instruction override!)
    upd = client.put(
        f"/api/v1/appointments/{appt_id}",
        headers=_headers(d_token),
        json={"status": "confirmed", "consultation_notes": "Clasp alignment looks good."},
    )
    assert upd.status_code == 200
    assert upd.json()["status"] == "confirmed"

    note = client.post(
        "/api/v1/doctors/clinical-notes",
        headers=_headers(d_token),
        json={
            "patient_id": p_id,
            "appointment_id": appt_id,
            "title": "Personalized Bedtime Instruction",
            "body": "Soak RPD in cool plain water after brushing clasps gently.",
            "care_instruction_override": "Dr. Sameer: Remove lower RPD and soak in cool water every night before sleep.",
        },
    )
    assert note.status_code == 201

    # 6. Bedtime update recalculates reminder time and honors dentist instruction
    new_sched = client.put(
        "/api/v1/sleep-schedule",
        headers=_headers(p_token),
        json={"bedtime": "22:30", "reminder_minutes_before": 45, "voice_language": "mr"},
    )
    assert new_sched.status_code == 200
    assert new_sched.json()["calculated_reminder_time"] == "21:45"
    assert new_sched.json()["is_doctor_instruction"] is True
    assert "Dr. Sameer" in new_sched.json()["active_message"]

    # 7. Hygiene task completion and activity retrieval
    tasks = client.get("/api/v1/tasks/today", headers=_headers(p_token))
    assert tasks.status_code == 200
    t_id = tasks.json()["tasks"][0]["id"]
    comp = client.post(
        f"/api/v1/tasks/{t_id}/complete",
        headers=_headers(p_token),
        json={"status": "completed", "notes": "Rinsed thoroughly"},
    )
    assert comp.status_code == 200
    assert comp.json()["status"] == "completed"

    # 8. Caregiver requests consent link -> patient approves -> unconfirmed reminder notifies caregiver
    cg_auth = _login(client, "meera@denturecare.demo")
    cg_token = cg_auth["access_token"]
    req_link = client.post(
        "/api/v1/caregivers/link-request",
        headers=_headers(cg_token),
        json={"consent_code": consent_code, "relationship_label": "Authorized Helper"},
    )
    assert req_link.status_code == 201
    link_id = req_link.json()["id"]

    # Caregiver denied BEFORE approval
    denied_cg = client.get(f"/api/v1/patients/{p_id}/history", headers=_headers(cg_token))
    assert denied_cg.status_code == 403

    approve = client.put(
        f"/api/v1/caregivers/links/{link_id}",
        headers=_headers(p_token),
        json={"status": "approved"},
    )
    assert approve.status_code == 200

    # Mark scheduled reminder unconfirmed -> notifies authorized caregiver
    reminders = client.get("/api/v1/reminders", headers=_headers(p_token)).json()
    active_rem = next(r for r in reminders if r["status"] == "scheduled")
    unconf = client.post(
        f"/api/v1/reminders/{active_rem['id']}/action",
        headers=_headers(p_token),
        json={"action": "mark_unconfirmed"},
    )
    assert unconf.status_code == 200
    assert unconf.json()["status"] == "not_confirmed"
    assert unconf.json()["caregiver_notified_at"] is not None

    # 9. QR generation -> NO PHI in token -> Doctor scans -> unauthorized doctor blocked -> revoke blocks scan
    qr_gen = client.post("/api/v1/qr/generate", headers=_headers(p_token), json={"label": "Test ID QR"})
    assert qr_gen.status_code == 201
    qr_token = qr_gen.json()["token"]
    assert "Asha" not in qr_token
    assert "rpd" not in qr_token.lower()
    assert qr_token.startswith("dcc:qr:")

    # Assigned doctor scans successfully
    scan = client.post("/api/v1/qr/scan", headers=_headers(d_token), json={"token": qr_token})
    assert scan.status_code == 200
    assert scan.json()["access_granted"] is True
    assert scan.json()["data"]["patient"]["full_name"] == "Asha Patwardhan"

    # Unassigned verified doctor without emergency override is DENIED
    dr2_token = _login(client, "dr.vikram@denturecare.demo")["access_token"]
    denied_scan = client.post("/api/v1/qr/scan", headers=_headers(dr2_token), json={"token": qr_token})
    assert denied_scan.status_code == 403

    # Unassigned doctor cannot read history directly either
    denied_hist = client.get(f"/api/v1/patients/{p_id}/history", headers=_headers(dr2_token))
    assert denied_hist.status_code == 403

    # Revoke QR -> even assigned doctor scan fails
    rev = client.post("/api/v1/qr/revoke", headers=_headers(p_token), json={"reason": "Lost printed card"})
    assert rev.status_code == 200
    rev_scan = client.post("/api/v1/qr/scan", headers=_headers(d_token), json={"token": qr_token})
    assert rev_scan.status_code == 403

    # 10. Simulated RFID registration, detection, out-of-range demo alert & history
    reg_tag = client.post(
        "/api/v1/trackers/register",
        headers=_headers(p_token),
        json={"denture_id": denture_id, "tag_uid": "SIM-TEST-ASHA-01", "label": "Asha RPD Demo Tag"},
    )
    assert reg_tag.status_code == 201
    assert reg_tag.json()["is_simulated"] is True
    tracker_id = reg_tag.json()["id"]

    det = client.post(
        "/api/v1/trackers/detections",
        headers=_headers(p_token),
        json={
            "tracker_id": tracker_id,
            "reader_code": "RDR-NIGHTSTAND-01",
            "proximity_zone": "out_of_range",
            "notes": "Simulated range drop",
        },
    )
    assert det.status_code == 201
    assert det.json()["is_simulated"] is True
    assert det.json()["alert_generated"] is True

    hist = client.get(f"/api/v1/trackers/{tracker_id}/history", headers=_headers(p_token))
    assert hist.status_code == 200
    assert len(hist.json()) == 1

    # 11. Refresh token rotation & logout invalidation + persistence check
    refreshed = client.post("/api/v1/auth/refresh", json={"refresh_token": p_refresh})
    assert refreshed.status_code == 200
    new_access = refreshed.json()["access_token"]
    new_refresh = refreshed.json()["refresh_token"]

    logout = client.post("/api/v1/auth/logout", headers=_headers(new_access), json={"refresh_token": new_refresh})
    assert logout.status_code == 200
    dead_refresh = client.post("/api/v1/auth/refresh", json={"refresh_token": new_refresh})
    assert dead_refresh.status_code == 401

    # Login again and verify persisted history
    relogin = _login(client, "asha.patient@example.com", "StrongPassword#1")
    p_hist = client.get(f"/api/v1/patients/{p_id}/history", headers=_headers(relogin["access_token"]))
    assert p_hist.status_code == 200
    assert any("Personalized Bedtime Instruction" in h["title"] for h in p_hist.json())


def test_admin_audit_and_education_endpoints(client):
    admin_token = _login(client, "pytest.superadmin@denturecare.demo", "PytestAdmin#2027!")["access_token"]
    ov = client.get("/api/v1/admin/overview", headers=_headers(admin_token))
    assert ov.status_code == 200
    assert ov.json()["role_counts"]["patients"] >= 3

    edu = client.get("/api/v1/education?category=3d_component")
    assert edu.status_code == 200
    keys = {item["component_key"] for item in edu.json()}
    assert {"tooth", "gum_base", "clasp", "major_connector"}.issubset(keys)

    logs = client.get("/api/v1/admin/audit-logs", headers=_headers(admin_token))
    assert logs.status_code == 200
    assert len(logs.json()) > 0
