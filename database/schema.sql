-- Denture Care Connect — PostgreSQL 15+ Reference Schema (Phase 1 & Phase 2 Ready)
-- Canonical schema is managed via SQLAlchemy 2.0 + Alembic migrations (backend/alembic/).
-- This DDL mirrors the Alembic migration for direct PostgreSQL initialization & documentation.

CREATE EXTENSION IF NOT EXISTS "pgcrypto";

CREATE TABLE users (
    id VARCHAR(36) PRIMARY KEY,
    email VARCHAR(255) NOT NULL UNIQUE,
    password_hash VARCHAR(255) NOT NULL,
    full_name VARCHAR(160) NOT NULL,
    phone VARCHAR(32),
    role VARCHAR(24) NOT NULL CHECK (role IN ('patient','doctor','caregiver','admin')),
    preferred_language VARCHAR(8) NOT NULL DEFAULT 'en' CHECK (preferred_language IN ('en','hi','mr')),
    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    is_sample_data BOOLEAN NOT NULL DEFAULT FALSE,
    fcm_device_token VARCHAR(255),
    last_login_at TIMESTAMPTZ,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
CREATE INDEX ix_users_role ON users(role);

CREATE TABLE refresh_tokens (
    id VARCHAR(36) PRIMARY KEY,
    user_id VARCHAR(36) NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    token_hash VARCHAR(64) NOT NULL UNIQUE,
    expires_at TIMESTAMPTZ NOT NULL,
    revoked_at TIMESTAMPTZ,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE doctors (
    id VARCHAR(36) PRIMARY KEY,
    user_id VARCHAR(36) NOT NULL UNIQUE REFERENCES users(id) ON DELETE CASCADE,
    license_number VARCHAR(80) NOT NULL UNIQUE,
    qualification VARCHAR(200) NOT NULL,
    specialization VARCHAR(160) NOT NULL,
    clinic_name VARCHAR(200),
    clinic_address TEXT,
    bio TEXT,
    years_experience INTEGER NOT NULL DEFAULT 0,
    consultation_fee DOUBLE PRECISION,
    verification_status VARCHAR(24) NOT NULL DEFAULT 'pending'
        CHECK (verification_status IN ('pending','verified','rejected','suspended')),
    verified_by_user_id VARCHAR(36) REFERENCES users(id) ON DELETE SET NULL,
    verified_at TIMESTAMPTZ,
    verification_notes TEXT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE doctor_availability (
    id VARCHAR(36) PRIMARY KEY,
    doctor_id VARCHAR(36) NOT NULL REFERENCES doctors(id) ON DELETE CASCADE,
    day_of_week INTEGER NOT NULL CHECK (day_of_week BETWEEN 0 AND 6),
    start_time VARCHAR(5) NOT NULL,
    end_time VARCHAR(5) NOT NULL,
    slot_duration_minutes INTEGER NOT NULL DEFAULT 30,
    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    CONSTRAINT uq_doc_avail_window UNIQUE (doctor_id, day_of_week, start_time, end_time)
);

CREATE TABLE patients (
    id VARCHAR(36) PRIMARY KEY,
    user_id VARCHAR(36) NOT NULL UNIQUE REFERENCES users(id) ON DELETE CASCADE,
    patient_code VARCHAR(32) NOT NULL UNIQUE,
    date_of_birth DATE,
    gender VARCHAR(32),
    address TEXT,
    emergency_contact_name VARCHAR(160),
    emergency_contact_phone VARCHAR(32),
    emergency_contact_relation VARCHAR(80),
    allergies TEXT,
    medications TEXT,
    medical_notes TEXT,
    memory_support_mode BOOLEAN NOT NULL DEFAULT FALSE,
    alzheimers_flag BOOLEAN NOT NULL DEFAULT FALSE,
    large_text_mode BOOLEAN NOT NULL DEFAULT TRUE,
    voice_guidance_enabled BOOLEAN NOT NULL DEFAULT TRUE,
    consent_code VARCHAR(16) NOT NULL UNIQUE,
    assigned_doctor_id VARCHAR(36) REFERENCES doctors(id) ON DELETE SET NULL,
    doctor_care_instructions TEXT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE caregivers (
    id VARCHAR(36) PRIMARY KEY,
    user_id VARCHAR(36) NOT NULL UNIQUE REFERENCES users(id) ON DELETE CASCADE,
    relationship_default VARCHAR(80),
    emergency_available BOOLEAN NOT NULL DEFAULT TRUE,
    notification_preferences_json TEXT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE caregiver_links (
    id VARCHAR(36) PRIMARY KEY,
    caregiver_id VARCHAR(36) NOT NULL REFERENCES caregivers(id) ON DELETE CASCADE,
    patient_id VARCHAR(36) NOT NULL REFERENCES patients(id) ON DELETE CASCADE,
    relationship_label VARCHAR(80) NOT NULL DEFAULT 'Family Member',
    status VARCHAR(24) NOT NULL DEFAULT 'pending' CHECK (status IN ('pending','approved','revoked')),
    consent_basis VARCHAR(80) NOT NULL DEFAULT 'patient_consent',
    authorized_by_user_id VARCHAR(36) REFERENCES users(id) ON DELETE SET NULL,
    authorized_at TIMESTAMPTZ,
    notify_missed_reminders BOOLEAN NOT NULL DEFAULT TRUE,
    notify_discomfort BOOLEAN NOT NULL DEFAULT TRUE,
    notify_rfid_alerts BOOLEAN NOT NULL DEFAULT TRUE,
    escalation_minutes INTEGER NOT NULL DEFAULT 45,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CONSTRAINT uq_caregiver_patient_link UNIQUE (caregiver_id, patient_id)
);

CREATE TABLE dentures (
    id VARCHAR(36) PRIMARY KEY,
    patient_id VARCHAR(36) NOT NULL REFERENCES patients(id) ON DELETE CASCADE,
    denture_code VARCHAR(40) NOT NULL UNIQUE,
    label VARCHAR(120) NOT NULL,
    denture_type VARCHAR(24) NOT NULL CHECK (denture_type IN ('complete','rpd')),
    arch VARCHAR(16) NOT NULL CHECK (arch IN ('upper','lower','both')),
    material VARCHAR(160),
    clasp_details TEXT,
    fitting_date DATE,
    replacement_due_date DATE,
    lab_name VARCHAR(160),
    care_instructions TEXT,
    status VARCHAR(24) NOT NULL DEFAULT 'active' CHECK (status IN ('active','replaced','repair','lost')),
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE patient_history (
    id VARCHAR(36) PRIMARY KEY,
    patient_id VARCHAR(36) NOT NULL REFERENCES patients(id) ON DELETE CASCADE,
    record_type VARCHAR(40) NOT NULL,
    title VARCHAR(200) NOT NULL,
    description TEXT NOT NULL,
    recorded_by_user_id VARCHAR(36) REFERENCES users(id) ON DELETE SET NULL,
    denture_id VARCHAR(36) REFERENCES dentures(id) ON DELETE SET NULL,
    metadata_json TEXT,
    recorded_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
CREATE INDEX ix_patient_history_patient_recorded ON patient_history(patient_id, recorded_at);

CREATE TABLE patient_documents (
    id VARCHAR(36) PRIMARY KEY,
    patient_id VARCHAR(36) NOT NULL REFERENCES patients(id) ON DELETE CASCADE,
    uploaded_by_user_id VARCHAR(36) REFERENCES users(id) ON DELETE SET NULL,
    document_type VARCHAR(48) NOT NULL DEFAULT 'record',
    title VARCHAR(200) NOT NULL,
    original_filename VARCHAR(255) NOT NULL,
    storage_key VARCHAR(255) NOT NULL UNIQUE,
    content_type VARCHAR(120) NOT NULL,
    size_bytes INTEGER NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE appointments (
    id VARCHAR(36) PRIMARY KEY,
    patient_id VARCHAR(36) NOT NULL REFERENCES patients(id) ON DELETE CASCADE,
    doctor_id VARCHAR(36) NOT NULL REFERENCES doctors(id) ON DELETE CASCADE,
    appointment_date DATE NOT NULL,
    slot_time VARCHAR(5) NOT NULL,
    duration_minutes INTEGER NOT NULL DEFAULT 30,
    reason VARCHAR(240) NOT NULL,
    visit_type VARCHAR(40) NOT NULL DEFAULT 'routine_check',
    status VARCHAR(24) NOT NULL DEFAULT 'requested'
        CHECK (status IN ('requested','confirmed','completed','cancelled','rescheduled','no_show')),
    patient_notes TEXT,
    consultation_notes TEXT,
    follow_up_date DATE,
    cancelled_reason TEXT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
CREATE INDEX ix_appointments_doctor_date ON appointments(doctor_id, appointment_date, slot_time);

CREATE TABLE clinical_notes (
    id VARCHAR(36) PRIMARY KEY,
    patient_id VARCHAR(36) NOT NULL REFERENCES patients(id) ON DELETE CASCADE,
    doctor_id VARCHAR(36) NOT NULL REFERENCES doctors(id) ON DELETE CASCADE,
    appointment_id VARCHAR(36) REFERENCES appointments(id) ON DELETE SET NULL,
    note_type VARCHAR(40) NOT NULL DEFAULT 'consultation',
    title VARCHAR(200) NOT NULL,
    body TEXT NOT NULL,
    care_instruction_override TEXT,
    is_visible_to_patient BOOLEAN NOT NULL DEFAULT TRUE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE care_tasks (
    id VARCHAR(36) PRIMARY KEY,
    patient_id VARCHAR(36) NOT NULL REFERENCES patients(id) ON DELETE CASCADE,
    created_by_user_id VARCHAR(36) REFERENCES users(id) ON DELETE SET NULL,
    title VARCHAR(160) NOT NULL,
    title_hi VARCHAR(200),
    title_mr VARCHAR(200),
    instructions TEXT NOT NULL,
    routine_period VARCHAR(24) NOT NULL DEFAULT 'morning'
        CHECK (routine_period IN ('morning','afternoon','evening','bedtime','custom')),
    scheduled_time VARCHAR(5) NOT NULL DEFAULT '08:00',
    is_doctor_prescribed BOOLEAN NOT NULL DEFAULT FALSE,
    sort_order INTEGER NOT NULL DEFAULT 0,
    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE task_logs (
    id VARCHAR(36) PRIMARY KEY,
    care_task_id VARCHAR(36) NOT NULL REFERENCES care_tasks(id) ON DELETE CASCADE,
    patient_id VARCHAR(36) NOT NULL REFERENCES patients(id) ON DELETE CASCADE,
    log_date DATE NOT NULL,
    status VARCHAR(24) NOT NULL DEFAULT 'not_recorded'
        CHECK (status IN ('completed','skipped','not_confirmed','not_recorded')),
    completed_at TIMESTAMPTZ,
    notes TEXT,
    recorded_by_user_id VARCHAR(36) REFERENCES users(id) ON DELETE SET NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CONSTRAINT uq_task_log_daily UNIQUE (care_task_id, log_date)
);

CREATE TABLE sleep_schedules (
    id VARCHAR(36) PRIMARY KEY,
    patient_id VARCHAR(36) NOT NULL UNIQUE REFERENCES patients(id) ON DELETE CASCADE,
    bedtime VARCHAR(5) NOT NULL DEFAULT '22:00',
    reminder_minutes_before INTEGER NOT NULL DEFAULT 30 CHECK (reminder_minutes_before IN (15, 30, 45)),
    calculated_reminder_time VARCHAR(5) NOT NULL DEFAULT '21:30',
    timezone VARCHAR(64) NOT NULL DEFAULT 'Asia/Kolkata',
    alarm_sound VARCHAR(48) NOT NULL DEFAULT 'gentle_chime',
    voice_enabled BOOLEAN NOT NULL DEFAULT TRUE,
    voice_language VARCHAR(8) NOT NULL DEFAULT 'en' CHECK (voice_language IN ('en','hi','mr')),
    snooze_minutes INTEGER NOT NULL DEFAULT 10,
    caregiver_escalation_minutes INTEGER NOT NULL DEFAULT 45,
    doctor_override_message TEXT,
    is_enabled BOOLEAN NOT NULL DEFAULT TRUE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE reminders (
    id VARCHAR(36) PRIMARY KEY,
    patient_id VARCHAR(36) NOT NULL REFERENCES patients(id) ON DELETE CASCADE,
    sleep_schedule_id VARCHAR(36) REFERENCES sleep_schedules(id) ON DELETE SET NULL,
    reminder_type VARCHAR(32) NOT NULL DEFAULT 'bedtime_removal',
    title VARCHAR(180) NOT NULL,
    message TEXT NOT NULL,
    language VARCHAR(8) NOT NULL DEFAULT 'en',
    scheduled_for TIMESTAMPTZ NOT NULL,
    status VARCHAR(24) NOT NULL DEFAULT 'scheduled'
        CHECK (status IN ('scheduled','triggered','snoozed','confirmed','not_confirmed','cancelled')),
    snoozed_until TIMESTAMPTZ,
    confirmed_at TIMESTAMPTZ,
    caregiver_notified_at TIMESTAMPTZ,
    is_doctor_instruction BOOLEAN NOT NULL DEFAULT FALSE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE discomfort_logs (
    id VARCHAR(36) PRIMARY KEY,
    patient_id VARCHAR(36) NOT NULL REFERENCES patients(id) ON DELETE CASCADE,
    denture_id VARCHAR(36) REFERENCES dentures(id) ON DELETE SET NULL,
    location VARCHAR(120) NOT NULL,
    symptom_type VARCHAR(80) NOT NULL,
    severity INTEGER NOT NULL CHECK (severity BETWEEN 1 AND 5),
    description TEXT NOT NULL,
    status VARCHAR(24) NOT NULL DEFAULT 'open' CHECK (status IN ('open','reviewed','resolved')),
    doctor_response TEXT,
    reviewed_by_doctor_id VARCHAR(36) REFERENCES doctors(id) ON DELETE SET NULL,
    reviewed_at TIMESTAMPTZ,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE patient_qr_tokens (
    id VARCHAR(36) PRIMARY KEY,
    patient_id VARCHAR(36) NOT NULL REFERENCES patients(id) ON DELETE CASCADE,
    token VARCHAR(96) NOT NULL UNIQUE,
    token_hash VARCHAR(64) NOT NULL UNIQUE,
    label VARCHAR(120) NOT NULL DEFAULT 'Primary Patient Identification QR',
    expires_at TIMESTAMPTZ NOT NULL,
    is_revoked BOOLEAN NOT NULL DEFAULT FALSE,
    revoked_at TIMESTAMPTZ,
    revoked_reason VARCHAR(200),
    created_by_user_id VARCHAR(36) REFERENCES users(id) ON DELETE SET NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE qr_access_logs (
    id VARCHAR(36) PRIMARY KEY,
    qr_token_id VARCHAR(36) REFERENCES patient_qr_tokens(id) ON DELETE SET NULL,
    patient_id VARCHAR(36) REFERENCES patients(id) ON DELETE SET NULL,
    scanned_by_user_id VARCHAR(36) NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    access_granted BOOLEAN NOT NULL,
    access_mode VARCHAR(32) NOT NULL DEFAULT 'assigned_doctor',
    reason TEXT,
    ip_address VARCHAR(64),
    accessed_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE rfid_readers (
    id VARCHAR(36) PRIMARY KEY,
    reader_code VARCHAR(64) NOT NULL UNIQUE,
    name VARCHAR(160) NOT NULL,
    location_label VARCHAR(160) NOT NULL,
    room_label VARCHAR(120),
    hardware_type VARCHAR(64) NOT NULL DEFAULT 'SIMULATED_PHASE1_READER',
    is_online BOOLEAN NOT NULL DEFAULT TRUE,
    is_simulated BOOLEAN NOT NULL DEFAULT TRUE,
    last_heartbeat_at TIMESTAMPTZ,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE rfid_devices (
    id VARCHAR(36) PRIMARY KEY,
    denture_id VARCHAR(36) NOT NULL UNIQUE REFERENCES dentures(id) ON DELETE CASCADE,
    patient_id VARCHAR(36) NOT NULL REFERENCES patients(id) ON DELETE CASCADE,
    tag_uid VARCHAR(80) NOT NULL UNIQUE,
    label VARCHAR(140) NOT NULL,
    hardware_adapter VARCHAR(40) NOT NULL DEFAULT 'simulated',
    is_simulated BOOLEAN NOT NULL DEFAULT TRUE,
    connection_status VARCHAR(24) NOT NULL DEFAULT 'connected'
        CHECK (connection_status IN ('paired','connected','standby','disconnected')),
    battery_percent INTEGER,
    last_reader_id VARCHAR(36) REFERENCES rfid_readers(id) ON DELETE SET NULL,
    last_detected_location VARCHAR(160),
    last_detected_at TIMESTAMPTZ,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE rfid_detections (
    id VARCHAR(36) PRIMARY KEY,
    rfid_device_id VARCHAR(36) NOT NULL REFERENCES rfid_devices(id) ON DELETE CASCADE,
    rfid_reader_id VARCHAR(36) REFERENCES rfid_readers(id) ON DELETE SET NULL,
    reported_location VARCHAR(160) NOT NULL,
    signal_strength_rssi INTEGER,
    proximity_zone VARCHAR(40) NOT NULL DEFAULT 'near',
    is_simulated BOOLEAN NOT NULL DEFAULT TRUE,
    data_source VARCHAR(40) NOT NULL DEFAULT 'SIMULATED_PHASE1',
    alert_generated BOOLEAN NOT NULL DEFAULT FALSE,
    notes TEXT,
    detected_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE notifications (
    id VARCHAR(36) PRIMARY KEY,
    user_id VARCHAR(36) NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    category VARCHAR(40) NOT NULL,
    title VARCHAR(200) NOT NULL,
    body TEXT NOT NULL,
    severity VARCHAR(16) NOT NULL DEFAULT 'info',
    delivery_channel VARCHAR(32) NOT NULL DEFAULT 'in_app_dev',
    is_read BOOLEAN NOT NULL DEFAULT FALSE,
    is_simulated BOOLEAN NOT NULL DEFAULT FALSE,
    metadata_json TEXT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE educational_content (
    id VARCHAR(36) PRIMARY KEY,
    slug VARCHAR(120) NOT NULL UNIQUE,
    category VARCHAR(48) NOT NULL,
    component_key VARCHAR(48),
    language VARCHAR(8) NOT NULL DEFAULT 'en' CHECK (language IN ('en','hi','mr')),
    title VARCHAR(200) NOT NULL,
    summary VARCHAR(320) NOT NULL,
    body TEXT NOT NULL,
    disclaimer VARCHAR(320) NOT NULL DEFAULT 'Educational guidance only. Always follow your dentist''s personalized advice.',
    reading_minutes INTEGER NOT NULL DEFAULT 3,
    is_published BOOLEAN NOT NULL DEFAULT TRUE,
    created_by_user_id VARCHAR(36) REFERENCES users(id) ON DELETE SET NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE positivity_messages (
    id VARCHAR(36) PRIMARY KEY,
    day_index INTEGER NOT NULL UNIQUE,
    message_en TEXT NOT NULL,
    message_hi TEXT NOT NULL,
    message_mr TEXT NOT NULL,
    theme VARCHAR(48) NOT NULL DEFAULT 'warmth',
    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE favorite_messages (
    id VARCHAR(36) PRIMARY KEY,
    user_id VARCHAR(36) NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    positivity_message_id VARCHAR(36) NOT NULL REFERENCES positivity_messages(id) ON DELETE CASCADE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CONSTRAINT uq_user_favorite_msg UNIQUE (user_id, positivity_message_id)
);

CREATE TABLE mood_logs (
    id VARCHAR(36) PRIMARY KEY,
    user_id VARCHAR(36) NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    mood VARCHAR(32) NOT NULL,
    note VARCHAR(240),
    log_date DATE NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE audit_logs (
    id VARCHAR(36) PRIMARY KEY,
    actor_user_id VARCHAR(36) REFERENCES users(id) ON DELETE SET NULL,
    action VARCHAR(80) NOT NULL,
    entity_type VARCHAR(64) NOT NULL,
    entity_id VARCHAR(64),
    outcome VARCHAR(24) NOT NULL DEFAULT 'success',
    details_json TEXT,
    ip_address VARCHAR(64),
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
CREATE INDEX ix_audit_logs_created_action ON audit_logs(created_at, action);
