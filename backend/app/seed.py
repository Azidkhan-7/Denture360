"""Idempotent sample seed script for Denture Care Connect (Phase 1 demo).

All seeded users carry `is_sample_data = True` so every portal clearly marks
them as demonstration records.

Demo credentials (local prototype only):
  Admin:     admin@denturecare.demo      / DemoCare#2026
  Doctor 1:  dr.ananya@denturecare.demo  / DemoCare#2026  (Verified Prosthodontist)
  Doctor 2:  dr.vikram@denturecare.demo  / DemoCare#2026  (Verified General Dentist)
  Doctor 3:  dr.priya@denturecare.demo   / DemoCare#2026  (Pending Verification)
  Patient 1: ramesh@denturecare.demo     / DemoCare#2026  (Complete Denture, Alzheimer's Mode)
  Patient 2: sunita@denturecare.demo     / DemoCare#2026  (RPD with Cobalt-Chrome Clasps)
  Patient 3: mohan@denturecare.demo      / DemoCare#2026  (Complete Upper Denture)
  Caregiver: meera@denturecare.demo      / DemoCare#2026  (Linked to Ramesh & Sunita)
"""

from __future__ import annotations

from datetime import date, datetime, timedelta, timezone

from sqlalchemy.orm import Session

from app.database import Base, SessionLocal, engine
from app.models import (
    Appointment,
    Caregiver,
    CaregiverLink,
    CareTask,
    ClinicalNote,
    Denture,
    DiscomfortLog,
    Doctor,
    DoctorAvailability,
    EducationalContent,
    MoodLog,
    Notification,
    Patient,
    PatientHistory,
    PatientQrToken,
    PositivityMessage,
    QrAccessLog,
    Reminder,
    RfidDetection,
    RfidDevice,
    RfidReader,
    SleepSchedule,
    TaskLog,
    User,
)
from app.security import hash_password, hash_token, utcnow
from app.services.audit import record_audit_log
from app.services.qr import generate_qr_token_value
from app.services.reminders import calculate_reminder_time, next_scheduled_datetime

DEMO_PASSWORD = "DemoCare#2026"


def seed_database(db: Session | None = None) -> None:
    owns_session = db is None
    if db is None:
        Base.metadata.create_all(bind=engine)
        db = SessionLocal()

    try:
        if db.query(User).filter(User.email == "admin@denturecare.demo").first():
            print("Seed data already present — skipping.")
            return

        now = utcnow()
        today = date.today()
        pw_hash = hash_password(DEMO_PASSWORD)

        # Admin
        admin = User(
            email="admin@denturecare.demo",
            password_hash=pw_hash,
            full_name="Kavita Joshi",
            phone="+91 98200 10001",
            role="admin",
            preferred_language="en",
            is_sample_data=True,
        )
        db.add(admin)
        db.flush()

        # Doctors
        dr1_user = User(
            email="dr.ananya@denturecare.demo",
            password_hash=pw_hash,
            full_name="Dr. Ananya Rao",
            phone="+91 98201 20011",
            role="doctor",
            preferred_language="en",
            is_sample_data=True,
        )
        dr2_user = User(
            email="dr.vikram@denturecare.demo",
            password_hash=pw_hash,
            full_name="Dr. Vikram Mehta",
            phone="+91 98201 20022",
            role="doctor",
            preferred_language="hi",
            is_sample_data=True,
        )
        dr3_user = User(
            email="dr.priya@denturecare.demo",
            password_hash=pw_hash,
            full_name="Dr. Priya Nair",
            phone="+91 98201 20033",
            role="doctor",
            preferred_language="mr",
            is_sample_data=True,
        )
        db.add_all([dr1_user, dr2_user, dr3_user])
        db.flush()

        dr1 = Doctor(
            user_id=dr1_user.id,
            license_number="MDC-2014-48219",
            qualification="BDS, MDS (Prosthodontics)",
            specialization="Complete Dentures & Geriatric Prosthodontics",
            clinic_name="Sahyadri Smile & Prosthetic Clinic",
            clinic_address="14 Prabhat Road, Deccan Gymkhana, Pune 411004",
            bio="12 years guiding senior patients and families through complete denture adaptation and RPD maintenance.",
            years_experience=12,
            consultation_fee=800.0,
            verification_status="verified",
            verified_by_user_id=admin.id,
            verified_at=now - timedelta(days=90),
            verification_notes="Maharashtra State Dental Council registration verified.",
        )
        dr2 = Doctor(
            user_id=dr2_user.id,
            license_number="MDC-2017-61304",
            qualification="BDS, Fellowship in Implant & RPD Care",
            specialization="Removable Partial Dentures (RPD) & Oral Hygiene",
            clinic_name="Seva Dental Studio",
            clinic_address="208 Linking Road, Bandra West, Mumbai 400050",
            bio="Focused on precision cobalt-chromium RPD fit, clasp comfort adjustments, and preventive gum care.",
            years_experience=9,
            consultation_fee=700.0,
            verification_status="verified",
            verified_by_user_id=admin.id,
            verified_at=now - timedelta(days=60),
            verification_notes="License verified.",
        )
        dr3 = Doctor(
            user_id=dr3_user.id,
            license_number="MDC-2021-77892",
            qualification="BDS, MDS (Oral Medicine)",
            specialization="Geriatric Oral Medicine & Mucosa Care",
            clinic_name="Kothrud Gentle Dental",
            clinic_address="82 Karve Road, Kothrud, Pune 411038",
            bio="Awaiting administrative verification of dental council certificate.",
            years_experience=5,
            consultation_fee=600.0,
            verification_status="pending",
        )
        db.add_all([dr1, dr2, dr3])
        db.flush()

        for doc in (dr1, dr2, dr3):
            for day in range(0, 6):
                db.add(
                    DoctorAvailability(
                        doctor_id=doc.id,
                        day_of_week=day,
                        start_time="09:30",
                        end_time="12:30",
                        slot_duration_minutes=30,
                    )
                )
                if day < 5:
                    db.add(
                        DoctorAvailability(
                            doctor_id=doc.id,
                            day_of_week=day,
                            start_time="15:30",
                            end_time="17:30",
                            slot_duration_minutes=30,
                        )
                    )

        # Patients
        p1_user = User(
            email="ramesh@denturecare.demo",
            password_hash=pw_hash,
            full_name="Ramesh Deshmukh",
            phone="+91 98230 30011",
            role="patient",
            preferred_language="mr",
            is_sample_data=True,
        )
        p2_user = User(
            email="sunita@denturecare.demo",
            password_hash=pw_hash,
            full_name="Sunita Kulkarni",
            phone="+91 98230 30022",
            role="patient",
            preferred_language="en",
            is_sample_data=True,
        )
        p3_user = User(
            email="mohan@denturecare.demo",
            password_hash=pw_hash,
            full_name="Mohan Iyer",
            phone="+91 98230 30033",
            role="patient",
            preferred_language="hi",
            is_sample_data=True,
        )
        db.add_all([p1_user, p2_user, p3_user])
        db.flush()

        p1 = Patient(
            user_id=p1_user.id,
            patient_code="DCC-RAM101",
            date_of_birth=date(1949, 4, 18),
            gender="Male",
            address="Flat 4B, Ashoka Society, Shivajinagar, Pune",
            emergency_contact_name="Meera Deshmukh",
            emergency_contact_phone="+91 98230 40011",
            emergency_contact_relation="Daughter",
            allergies="None reported",
            medications="Donepezil 5mg (evening), Amlodipine 5mg (morning)",
            medical_notes="Early-stage Alzheimer's memory support enabled. Prefers Marathi voice prompts and calm visual cues.",
            memory_support_mode=True,
            alzheimers_flag=True,
            large_text_mode=True,
            voice_guidance_enabled=True,
            consent_code="CARE-RAM101",
            assigned_doctor_id=dr1.id,
            doctor_care_instructions="Remove both upper and lower dentures every night after dinner. Soak fully submerged in clean cool water with a mild cleansing tablet twice weekly.",
        )
        p2 = Patient(
            user_id=p2_user.id,
            patient_code="DCC-SUN202",
            date_of_birth=date(1956, 11, 6),
            gender="Female",
            address="21 Gulmohar Park, Aundh, Pune",
            emergency_contact_name="Arjun Kulkarni",
            emergency_contact_phone="+91 98230 40022",
            emergency_contact_relation="Son",
            allergies="Mild sensitivity to strong mint flavoring",
            medications="Metformin 500mg",
            medical_notes="Adapting well to cobalt-chromium RPD clasps.",
            memory_support_mode=False,
            alzheimers_flag=False,
            large_text_mode=True,
            voice_guidance_enabled=True,
            consent_code="CARE-SUN202",
            assigned_doctor_id=dr1.id,
            doctor_care_instructions="Clean carefully beneath the metallic clasps with a soft interdental brush. Do not bend clasps when removing.",
        )
        p3 = Patient(
            user_id=p3_user.id,
            patient_code="DCC-MOH303",
            date_of_birth=date(1952, 8, 29),
            gender="Male",
            address="9 Marine Lines East, Mumbai",
            emergency_contact_name="Lakshmi Iyer",
            emergency_contact_phone="+91 98230 40033",
            emergency_contact_relation="Spouse",
            allergies="No known drug allergies",
            medications="Aspirin 75mg",
            medical_notes="Upper complete denture fitted 4 months ago; periodic gum massage advised.",
            memory_support_mode=False,
            alzheimers_flag=False,
            large_text_mode=True,
            voice_guidance_enabled=True,
            consent_code="CARE-MOH303",
            assigned_doctor_id=dr2.id,
            doctor_care_instructions="Rinse mouth with lukewarm saltwater once daily and keep denture immersed overnight.",
        )
        db.add_all([p1, p2, p3])
        db.flush()

        # Caregiver
        cg_user = User(
            email="meera@denturecare.demo",
            password_hash=pw_hash,
            full_name="Meera Deshmukh",
            phone="+91 98230 40011",
            role="caregiver",
            preferred_language="en",
            is_sample_data=True,
        )
        db.add(cg_user)
        db.flush()
        cg = Caregiver(
            user_id=cg_user.id,
            relationship_default="Daughter & Primary Caregiver",
            emergency_available=True,
        )
        db.add(cg)
        db.flush()

        db.add_all([
            CaregiverLink(
                caregiver_id=cg.id,
                patient_id=p1.id,
                relationship_label="Daughter (Authorized Representative)",
                status="approved",
                consent_basis="legal_representative",
                authorized_by_user_id=p1_user.id,
                authorized_at=now - timedelta(days=45),
                notify_missed_reminders=True,
                notify_discomfort=True,
                notify_rfid_alerts=True,
                escalation_minutes=30,
            ),
            CaregiverLink(
                caregiver_id=cg.id,
                patient_id=p2.id,
                relationship_label="Family Friend",
                status="approved",
                consent_basis="patient_consent",
                authorized_by_user_id=p2_user.id,
                authorized_at=now - timedelta(days=20),
                notify_missed_reminders=True,
                notify_discomfort=True,
                notify_rfid_alerts=True,
                escalation_minutes=45,
            ),
        ])

        # Dentures
        d1 = Denture(
            patient_id=p1.id,
            denture_code="DEN-RAM-CMP1",
            label="Full Upper & Lower Acrylic Denture",
            denture_type="complete",
            arch="both",
            material="High-impact heat-cured PMMA acrylic, Vita A2 teeth",
            fitting_date=today - timedelta(days=190),
            replacement_due_date=today + timedelta(days=1635),
            lab_name="Sahyadri Precision Dental Lab",
            care_instructions="Rinse over folded towel. Store submerged in clean cool water overnight.",
            status="active",
        )
        d2 = Denture(
            patient_id=p2.id,
            denture_code="DEN-SUN-RPD1",
            label="Upper Cobalt-Chrome RPD (Clasped)",
            denture_type="rpd",
            arch="upper",
            material="Co-Cr cast metallic palatal strap + PMMA saddle",
            clasp_details="Aker clasps on upper left/right first molars with occlusal rests.",
            fitting_date=today - timedelta(days=110),
            replacement_due_date=today + timedelta(days=1715),
            lab_name="Deccan Prosthetics Studio",
            care_instructions="Insert and remove evenly with both thumbs — never bite into place.",
            status="active",
        )
        d3 = Denture(
            patient_id=p3.id,
            denture_code="DEN-MOH-CMP1",
            label="Upper Complete Denture",
            denture_type="complete",
            arch="upper",
            material="Heat-cured acrylic with subtle palatal rugae",
            fitting_date=today - timedelta(days=130),
            replacement_due_date=today + timedelta(days=1695),
            lab_name="Mumbai Smile Lab",
            care_instructions="Brush lightly with non-abrasive cleanser before soaking.",
            status="active",
        )
        db.add_all([d1, d2, d3])
        db.flush()

        # Patient History (immutable timeline)
        db.add_all([
            PatientHistory(
                patient_id=p1.id,
                denture_id=d1.id,
                record_type="fitting",
                title="Final complete denture delivery & bite check",
                description="Upper and lower acrylic complete dentures delivered. Retention and speech articulation satisfactory.",
                recorded_by_user_id=dr1_user.id,
                recorded_at=now - timedelta(days=190),
            ),
            PatientHistory(
                patient_id=p1.id,
                denture_id=d1.id,
                record_type="adaptation",
                title="2-week adaptation review",
                description="Minor pressure spot eased on lower lingual border. Patient eating soft meals comfortably.",
                recorded_by_user_id=dr1_user.id,
                recorded_at=now - timedelta(days=174),
            ),
            PatientHistory(
                patient_id=p1.id,
                record_type="hygiene_note",
                title="Bedtime visual reminder routine introduced",
                description="Caregiver and dentist aligned on 9:30 PM Marathi voice prompt prior to 10:00 PM sleep time.",
                recorded_by_user_id=dr1_user.id,
                recorded_at=now - timedelta(days=45),
            ),
            PatientHistory(
                patient_id=p2.id,
                denture_id=d2.id,
                record_type="fitting",
                title="Cast cobalt-chromium RPD placement",
                description="Clasp retention calibrated on bilateral molar abutments. Patient practiced two-handed removal.",
                recorded_by_user_id=dr1_user.id,
                recorded_at=now - timedelta(days=110),
            ),
            PatientHistory(
                patient_id=p3.id,
                denture_id=d3.id,
                record_type="fitting",
                title="Upper complete denture fitting",
                description="Good palatal seal achieved. Advised overnight removal to rest maxillary mucosa.",
                recorded_by_user_id=dr2_user.id,
                recorded_at=now - timedelta(days=130),
            ),
        ])

        # Sleep Schedules & Reminders
        for pat, bedtime, mins_before, lang, override in [
            (p1, "22:00", 30, "mr", p1.doctor_care_instructions),
            (p2, "22:30", 30, "en", p2.doctor_care_instructions),
            (p3, "21:45", 15, "hi", None),
        ]:
            calc = calculate_reminder_time(bedtime, mins_before)
            ss = SleepSchedule(
                patient_id=pat.id,
                bedtime=bedtime,
                reminder_minutes_before=mins_before,
                calculated_reminder_time=calc,
                voice_language=lang,
                alarm_sound="gentle_chime",
                caregiver_escalation_minutes=30 if pat.alzheimers_flag else 45,
                doctor_override_message=override,
            )
            db.add(ss)
            db.flush()
            db.add(
                Reminder(
                    patient_id=pat.id,
                    sleep_schedule_id=ss.id,
                    title="Bedtime Denture-Care Reminder",
                    message=override or "It's almost bedtime. Please follow your denture-care routine and remove your denture as recommended by your dentist.",
                    language=lang,
                    scheduled_for=next_scheduled_datetime(calc, "Asia/Kolkata"),
                    status="scheduled",
                    is_doctor_instruction=bool(override),
                )
            )
            # Add two historical reminders
            db.add(
                Reminder(
                    patient_id=pat.id,
                    sleep_schedule_id=ss.id,
                    title="Bedtime Denture-Care Reminder",
                    message=override or "Please follow your denture-care routine before sleep.",
                    language=lang,
                    scheduled_for=now - timedelta(days=1),
                    status="confirmed" if pat.id != p1.id else "not_confirmed",
                    confirmed_at=(now - timedelta(days=1, minutes=-8)) if pat.id != p1.id else None,
                    caregiver_notified_at=(now - timedelta(days=1, minutes=-35)) if pat.id == p1.id else None,
                    is_doctor_instruction=bool(override),
                )
            )

        # Care Tasks & 14 days of realistic logs
        task_templates = [
            ("Rinse denture after breakfast", "नाश्ते के बाद डेंचर धोएं", "नाश्त्यानंतर डेंचर धुवा", "Hold over a soft towel and rinse carefully with lukewarm water.", "morning", "08:30", 1),
            ("Massage gums and brush tongue", "मसूड़ों और जीभ को नरम ब्रश से साफ करें", "हिरड्या आणि जीभ मऊ ब्रशने स्वच्छ करा", "Use an extra-soft toothbrush to keep oral tissues healthy and clean.", "morning", "08:40", 2),
            ("Clean denture & clasp surfaces", "डेंचर और क्लैस्प को सावधानी से साफ करें", "डेंचर आणि क्लॅस्प काळजीपूर्वक स्वच्छ करा", "Brush gently with a non-abrasive denture cleanser; avoid hot water.", "evening", "20:30", 3),
            ("Remove & soak denture overnight", "रात को डेंचर निकालकर पानी में रखें", "रात्री डेंचर काढून पाण्यात भिजवा", "Keep dentures submerged in clean water overnight so gums can rest.", "bedtime", "21:30", 4),
        ]
        for pat in (p1, p2, p3):
            created_tasks = []
            for title, hi, mr, instr, period, stime, order in task_templates:
                t = CareTask(
                    patient_id=pat.id,
                    created_by_user_id=dr1_user.id if pat.assigned_doctor_id == dr1.id else dr2_user.id,
                    title=title,
                    title_hi=hi,
                    title_mr=mr,
                    instructions=instr,
                    routine_period=period,
                    scheduled_time=stime,
                    is_doctor_prescribed=order in (3, 4),
                    sort_order=order,
                )
                db.add(t)
                created_tasks.append(t)
            db.flush()

            for days_back in range(13, -1, -1):
                log_d = today - timedelta(days=days_back)
                for idx, t in enumerate(created_tasks):
                    # Leave today's evening/bedtime tasks partially unrecorded for interactive demo
                    if days_back == 0 and idx >= 2:
                        continue
                    if pat.id == p1.id and (days_back + idx) % 9 == 0:
                        st = "not_confirmed"
                    elif (days_back + idx) % 11 == 0:
                        st = "skipped"
                    else:
                        st = "completed"
                    db.add(
                        TaskLog(
                            care_task_id=t.id,
                            patient_id=pat.id,
                            log_date=log_d,
                            status=st,
                            completed_at=(datetime.combine(log_d, datetime.min.time(), tzinfo=timezone.utc) + timedelta(hours=9 + idx * 3)) if st == "completed" else None,
                            notes="Assisted by caregiver Meera" if (pat.id == p1.id and st == "completed" and idx >= 2) else None,
                            recorded_by_user_id=pat.user_id,
                        )
                    )

        # Appointments
        db.add_all([
            Appointment(
                patient_id=p1.id,
                doctor_id=dr1.id,
                appointment_date=today,
                slot_time="10:30",
                reason="Quarterly complete denture comfort check",
                visit_type="routine_check",
                status="confirmed",
                patient_notes="Daughter Meera accompanying.",
                follow_up_date=today + timedelta(days=90),
            ),
            Appointment(
                patient_id=p2.id,
                doctor_id=dr1.id,
                appointment_date=today,
                slot_time="11:30",
                reason="RPD clasp tension & minor rubbing review",
                visit_type="adjustment",
                status="confirmed",
                patient_notes="Left molar clasp feels slightly snug.",
            ),
            Appointment(
                patient_id=p3.id,
                doctor_id=dr2.id,
                appointment_date=today + timedelta(days=2),
                slot_time="10:00",
                reason="Routine palatal seal & gum evaluation",
                visit_type="routine_check",
                status="requested",
            ),
            Appointment(
                patient_id=p1.id,
                doctor_id=dr1.id,
                appointment_date=today - timedelta(days=30),
                slot_time="16:00",
                reason="Oral mucosa check & hygiene counseling",
                visit_type="follow_up",
                status="completed",
                consultation_notes="Gums healthy and well-hydrated. Reinforced gentle Marathi voice reminder schedule.",
                follow_up_date=today,
            ),
        ])

        # Clinical Notes
        db.add_all([
            ClinicalNote(
                patient_id=p1.id,
                doctor_id=dr1.id,
                note_type="follow_up",
                title="Adaptation & Memory Support Check",
                body="Oral tissues show no inflammation. Family reports calm bedtime removal routine when voice prompt plays in Marathi at 9:30 PM.",
                care_instruction_override=p1.doctor_care_instructions,
                is_visible_to_patient=True,
            ),
            ClinicalNote(
                patient_id=p2.id,
                doctor_id=dr1.id,
                note_type="adjustment",
                title="Left Molar Aker Clasp Assessment",
                body="Planned light polish on buccal clasp arm at today's visit. Advised patient to continue inserting with bilateral thumb pressure.",
                care_instruction_override=p2.doctor_care_instructions,
                is_visible_to_patient=True,
            ),
        ])

        # Discomfort Logs
        db.add_all([
            DiscomfortLog(
                patient_id=p2.id,
                denture_id=d2.id,
                location="Upper left molar clasp area",
                symptom_type="rubbing",
                severity=3,
                description="Slight snug sensation after eating crisp toast yesterday evening.",
                status="open",
            ),
            DiscomfortLog(
                patient_id=p1.id,
                denture_id=d1.id,
                location="Lower right gum border",
                symptom_type="soreness",
                severity=2,
                description="Mild tenderness noticed by caregiver during morning rinse; settled after warm water rinse.",
                status="reviewed",
                doctor_response="Monitor over 48 hours and bring denture to today's 10:30 AM appointment for border smoothing.",
                reviewed_by_doctor_id=dr1.id,
                reviewed_at=now - timedelta(hours=18),
            ),
        ])

        # QR Tokens (opaque random tokens — NO medical data embedded inside QR!)
        for pat, label in [
            (p1, "Ramesh Deshmukh — Memory Support ID Card"),
            (p2, "Sunita Kulkarni — Patient ID Card"),
            (p3, "Mohan Iyer — Patient ID Card"),
        ]:
            raw_tok = generate_qr_token_value()
            qr = PatientQrToken(
                patient_id=pat.id,
                token=raw_tok,
                token_hash=hash_token(raw_tok),
                label=label,
                expires_at=now + timedelta(days=180),
                created_by_user_id=pat.user_id,
            )
            db.add(qr)
            db.flush()
            if pat.id == p1.id:
                db.add(
                    QrAccessLog(
                        qr_token_id=qr.id,
                        patient_id=p1.id,
                        scanned_by_user_id=dr1_user.id,
                        access_granted=True,
                        access_mode="assigned_doctor",
                        reason="Routine check-in verification",
                        accessed_at=now - timedelta(days=5),
                    )
                )

        # Simulated RFID Readers & Devices (Phase 1 Demo ONLY)
        reader_night = RfidReader(
            reader_code="RDR-NIGHTSTAND-01",
            name="Nightstand Soaking Case Reader (Simulated)",
            location_label="Bedroom Nightstand Case",
            room_label="Master Bedroom",
            hardware_type="SIMULATED_PHASE1_READER",
            is_online=True,
            is_simulated=True,
            last_heartbeat_at=now - timedelta(minutes=2),
        )
        reader_bath = RfidReader(
            reader_code="RDR-BATH-02",
            name="Bathroom Vanity Reader (Simulated)",
            location_label="Bathroom Sink Shelf",
            room_label="Attached Bathroom",
            hardware_type="SIMULATED_PHASE1_READER",
            is_online=True,
            is_simulated=True,
            last_heartbeat_at=now - timedelta(minutes=4),
        )
        reader_dining = RfidReader(
            reader_code="RDR-DINING-03",
            name="Dining Sideboard Reader (Simulated)",
            location_label="Dining Room Tray Zone",
            room_label="Dining Area",
            hardware_type="SIMULATED_PHASE1_READER",
            is_online=True,
            is_simulated=True,
            last_heartbeat_at=now - timedelta(minutes=7),
        )
        db.add_all([reader_night, reader_bath, reader_dining])
        db.flush()

        dev1 = RfidDevice(
            denture_id=d1.id,
            patient_id=p1.id,
            tag_uid="SIM-TAG-DCC-001",
            label="Ramesh Complete Denture Tag (Demo)",
            hardware_adapter="simulated",
            is_simulated=True,
            connection_status="connected",
            last_reader_id=reader_night.id,
            last_detected_location="Bedroom Nightstand Case",
            last_detected_at=now - timedelta(minutes=18),
        )
        dev2 = RfidDevice(
            denture_id=d2.id,
            patient_id=p2.id,
            tag_uid="SIM-TAG-DCC-002",
            label="Sunita RPD Clasp Tag (Demo)",
            hardware_adapter="simulated",
            is_simulated=True,
            connection_status="connected",
            last_reader_id=reader_bath.id,
            last_detected_location="Bathroom Sink Shelf",
            last_detected_at=now - timedelta(hours=2),
        )
        db.add_all([dev1, dev2])
        db.flush()

        db.add_all([
            RfidDetection(
                rfid_device_id=dev1.id,
                rfid_reader_id=reader_night.id,
                reported_location="Bedroom Nightstand Case",
                signal_strength_rssi=-41,
                proximity_zone="immediate",
                is_simulated=True,
                data_source="SIMULATED_PHASE1",
                notes="Simulated overnight soaking placement detection.",
                detected_at=now - timedelta(minutes=18),
            ),
            RfidDetection(
                rfid_device_id=dev1.id,
                rfid_reader_id=reader_bath.id,
                reported_location="Bathroom Sink Shelf",
                signal_strength_rssi=-62,
                proximity_zone="near",
                is_simulated=True,
                data_source="SIMULATED_PHASE1",
                notes="Simulated morning rinse proximity scan.",
                detected_at=now - timedelta(hours=7),
            ),
            RfidDetection(
                rfid_device_id=dev1.id,
                rfid_reader_id=reader_dining.id,
                reported_location="Dining Room Tray Zone",
                signal_strength_rssi=-89,
                proximity_zone="out_of_range",
                is_simulated=True,
                data_source="SIMULATED_PHASE1",
                alert_generated=True,
                notes="Simulated proximity drop demo event.",
                detected_at=now - timedelta(days=1, hours=3),
            ),
            RfidDetection(
                rfid_device_id=dev2.id,
                rfid_reader_id=reader_bath.id,
                reported_location="Bathroom Sink Shelf",
                signal_strength_rssi=-46,
                proximity_zone="immediate",
                is_simulated=True,
                data_source="SIMULATED_PHASE1",
                notes="Simulated post-breakfast rinse.",
                detected_at=now - timedelta(hours=2),
            ),
        ])

        # Notifications
        db.add_all([
            Notification(
                user_id=cg_user.id,
                category="caregiver_alert",
                title="Gentle check-in: Ramesh Deshmukh",
                body="Yesterday's bedtime denture reminder has not yet been confirmed. Unconfirmed does not necessarily mean missed.",
                severity="warning",
                is_simulated=False,
                created_at=now - timedelta(hours=12),
            ),
            Notification(
                user_id=dr1_user.id,
                category="discomfort",
                title="Discomfort report: Sunita Kulkarni",
                body="Severity 3/5 (rubbing) near upper left molar clasp area.",
                severity="info",
                created_at=now - timedelta(hours=6),
            ),
            Notification(
                user_id=p1_user.id,
                category="rfid_demo_alert",
                title="[SIMULATED] Denture proximity check",
                body="Demo alert: Ramesh Complete Denture Tag left Bedroom Nightstand Case range briefly.",
                severity="info",
                is_simulated=True,
                created_at=now - timedelta(days=1),
            ),
        ])

        # Educational Content (including 3D Denture Studio component guidance!)
        edu_rows = [
            (
                "3d-tooth-care",
                "3d_component",
                "tooth",
                "en",
                "Artificial Teeth — Gentle Daily Brushing",
                "How to keep acrylic and composite denture teeth clean without scratching their surface.",
                "Artificial teeth are crafted to look natural and support comfortable chewing, yet they are softer than natural tooth enamel. Brush them once daily with a soft denture brush and a non-abrasive denture cleanser instead of gritty whitening toothpaste. Always brush over a folded towel or half-filled basin of water so an accidental slip will not chip the teeth.",
                2,
            ),
            (
                "3d-gum-base",
                "3d_component",
                "gum_base",
                "en",
                "Acrylic Gum Base — Tissue Fit & Overnight Soaking",
                "Why the pink acrylic base needs gentle cleaning and overnight hydration.",
                "The gum-coloured PMMA acrylic base sits directly over your oral ridge and palate. Plaque and food film can gather along the tissue-facing side if not rinsed after meals. Soak the base fully submerged in cool or lukewarm clean water overnight—never boiling water, which can warp its precision fit. Giving your gums 6–8 hours of rest during sleep helps prevent soreness and irritation.",
                3,
            ),
            (
                "3d-rpd-clasp",
                "3d_component",
                "clasp",
                "en",
                "RPD Metallic Clasps — Protecting Natural Anchor Teeth",
                "Special care for cobalt-chromium clasps and occlusal rests on Removable Partial Dentures.",
                "RPD clasps wrap gently around neighboring natural teeth to hold your partial denture steadily in place. Use a small soft brush to clean inside the curved clasp arms where plaque collects, and brush your anchor teeth carefully twice a day. Always remove the RPD using both hands evenly along its path of insertion—never bite it into place or pry a single clasp, as bending changes retention.",
                3,
            ),
            (
                "3d-major-connector",
                "3d_component",
                "major_connector",
                "en",
                "Major Connector Framework — Palatal Strap Care",
                "Maintaining the rigid cast framework that unites left and right RPD saddles.",
                "The cast cobalt-chromium major connector distributes chewing forces comfortably across your arch. Avoid bleach-based household cleaners, which can corrode and dull dental alloys over time. Rinse thoroughly after soaking and inspect for rough spots before placing; report any looseness or bending directly to your dentist rather than adjusting it at home.",
                2,
            ),
            (
                "storage-overnight-guide",
                "storage",
                None,
                "en",
                "Safe Overnight Storage Routine",
                "Simple habits that protect dentures from drying, warping, or accidental loss.",
                "1. Remove your denture before sleeping.\n2. Rinse thoroughly under cool running water.\n3. Place in a dedicated, clearly labeled soaking case kept on the same bedside spot every night.\n4. Refresh the soaking water every morning.\nConsistency makes it effortless to find dentures—especially helpful for older adults and memory-support households.",
                3,
            ),
            (
                "hygiene-complete-denture-hi",
                "hygiene",
                None,
                "hi",
                "डेंचर की दैनिक देखभाल के सरल नियम",
                "सुबह और रात में डेंचर की सुरक्षित सफाई कैसे करें।",
                "भोजन के बाद डेंचर को निकालकर गुनगुने या ठंडे पानी से धीरे से धोएं। गर्म पानी का उपयोग न करें क्योंकि इससे डेंचर का आकार बदल सकता है। सोने से पहले डेंचर को हमेशा साफ पानी में भिगोकर रखें ताकि आपके मसूड़ों को आराम मिले।",
                2,
            ),
            (
                "hygiene-complete-denture-mr",
                "hygiene",
                None,
                "mr",
                "डेंचरची दैनंदिन काळजी कशी घ्यावी",
                "दररोज डेंचर स्वच्छ व सुरक्षित ठेवण्यासाठी सोप्या टिप्स.",
                "जेवणानंतर डेंचर मऊ टॉवेलवर धरून कोमट किंवा थंड पाण्याने हळूवार स्वच्छ धुवा. उकळते पाणी वापरू नका. रात्री झोपण्यापूर्वी डेंचर काढून स्वच्छ पाण्यात भिजत ठेवा जेणेकरून हिरड्यांना विश्रांती मिळेल आणि आराम वाटेल.",
                2,
            ),
            (
                "adaptation-comfort-guide",
                "adaptation",
                None,
                "en",
                "Adjusting Comfortably in Your First Weeks",
                "Soft foods, calm speech practice, and when to check in with your dentist.",
                "It is normal for a new complete or partial denture to feel unfamiliar at first. Begin with soft, easy-to-chew foods cut into smaller pieces, chew evenly on both sides, and read aloud slowly for a few minutes each day to build confidence. Log any persistent rubbing or sore spots in the app so your dentist can schedule a quick, gentle adjustment.",
                4,
            ),
        ]
        for slug, cat, comp, lang, title, summary, body, mins in edu_rows:
            db.add(
                EducationalContent(
                    slug=slug,
                    category=cat,
                    component_key=comp,
                    language=lang,
                    title=title,
                    summary=summary,
                    body=body,
                    reading_minutes=mins,
                    created_by_user_id=admin.id,
                )
            )

        # Daily Dose of Positivity (EN / HI / MR)
        positivity_rows = [
            (
                1,
                "Every new day is another chance to smile.",
                "हर नया दिन मुस्कुराने का एक नया अवसर लेकर आता है।",
                "प्रत्येक नवीन दिवस हसण्याची एक नवीन संधी घेऊन येतो.",
                "morning",
            ),
            (
                2,
                "Small moments of care today build lasting comfort tomorrow.",
                "आज की छोटी-छोटी देखभाल कल के आराम की नींव रखती है।",
                "आजची छोटी काळजी उद्याच्या आरामाची पायाभरणी करते.",
                "warmth",
            ),
            (
                3,
                "You are supported, cared for, and never walking this journey alone.",
                "आप सुरक्षित हैं, आपका ध्यान रखा जाता है, और आप इस सफ़र में अकेले नहीं हैं।",
                "तुमची काळजी घेतली जाते आणि या प्रवासात तुम्ही कधीही एकटे नाही.",
                "support",
            ),
            (
                4,
                "Gentle routines bring peace to the body and calm to the mind.",
                "सौम्य दिनचर्या शरीर को आराम और मन को शांति देती है।",
                "शांत दैनंदिन सवयी शरीराला आराम आणि मनाला प्रसन्नता देतात.",
                "calm",
            ),
            (
                5,
                "Your smile holds decades of kindness, laughter, and wisdom.",
                "आपकी मुस्कान में वर्षों की स्नेहिल यादें और अनुभव बसते हैं।",
                "तुमच्या हास्यात अनेक वर्षांचा स्नेह आणि अनुभव दडलेला आहे.",
                "warmth",
            ),
            (
                6,
                "Progress does not have to be perfect — showing up gently is enough.",
                "हर कदम परिपूर्ण होना ज़रूरी नहीं — प्यार से प्रयास करना ही पर्याप्त है।",
                "प्रत्येक गोष्ट परिपूर्ण असावीच असे नाही — शांतपणे प्रयत्न करणेच पुरेसे आहे.",
                "calm",
            ),
            (
                7,
                "A rested smile feels lighter in the morning.",
                "आराम के बाद सुबह की मुस्कान और भी हल्की व ताज़ी लगती है।",
                "विश्रांतीनंतर सकाळचे हास्य अधिक प्रसन्न वाटते.",
                "morning",
            ),
        ]
        for day_idx, en, hi, mr, theme in positivity_rows:
            db.add(
                PositivityMessage(
                    day_index=day_idx,
                    message_en=en,
                    message_hi=hi,
                    message_mr=mr,
                    theme=theme,
                )
            )

        # Sample mood log
        db.add(MoodLog(user_id=p1_user.id, mood="peaceful", note="Calm morning after good rest", log_date=today))

        record_audit_log(
            db,
            action="system.seed_demo_data",
            entity_type="system",
            actor_user_id=admin.id,
            details={"note": "Seeded clearly labeled Phase 1 sample records."},
        )
        db.commit()
        print("Denture Care Connect sample seed data created successfully.")
    finally:
        if owns_session:
            db.close()


if __name__ == "__main__":
    seed_database()
