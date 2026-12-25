export type UserRole = 'patient' | 'doctor' | 'caregiver' | 'admin';
export type LangCode = 'en' | 'hi' | 'mr';

export interface UserSummary {
  id: string;
  email: string;
  full_name: string;
  phone?: string | null;
  role: UserRole;
  preferred_language: LangCode;
  is_active: boolean;
  is_sample_data: boolean;
  last_login_at?: string | null;
}

export interface DentureRecord {
  id: string;
  patient_id: string;
  denture_code: string;
  label: string;
  denture_type: 'complete' | 'rpd';
  arch: 'upper' | 'lower' | 'both';
  material?: string | null;
  clasp_details?: string | null;
  fitting_date?: string | null;
  replacement_due_date?: string | null;
  lab_name?: string | null;
  care_instructions?: string | null;
  status: string;
  created_at: string;
}

export interface DoctorSummary {
  id: string;
  user_id: string;
  full_name: string;
  email: string;
  phone?: string | null;
  license_number: string;
  qualification: string;
  specialization: string;
  clinic_name?: string | null;
  clinic_address?: string | null;
  bio?: string | null;
  years_experience: number;
  consultation_fee?: number | null;
  verification_status: 'pending' | 'verified' | 'rejected' | 'suspended';
  patient_count: number;
  is_sample_data?: boolean;
  availability: Array<{
    id: string;
    day_of_week: number;
    start_time: string;
    end_time: string;
    slot_duration_minutes: number;
    is_active: boolean;
  }>;
}

export interface PatientProfile {
  id: string;
  user_id: string;
  patient_code: string;
  full_name: string;
  email: string;
  phone?: string | null;
  preferred_language: LangCode;
  is_sample_data: boolean;
  date_of_birth?: string | null;
  gender?: string | null;
  address?: string | null;
  emergency_contact_name?: string | null;
  emergency_contact_phone?: string | null;
  emergency_contact_relation?: string | null;
  allergies?: string | null;
  medications?: string | null;
  medical_notes?: string | null;
  memory_support_mode: boolean;
  alzheimers_flag: boolean;
  large_text_mode: boolean;
  voice_guidance_enabled: boolean;
  consent_code?: string;
  assigned_doctor_id?: string | null;
  assigned_doctor?: {
    id: string;
    full_name: string;
    qualification: string;
    specialization: string;
    clinic_name?: string | null;
    clinic_address?: string | null;
    phone?: string | null;
    verification_status: string;
  } | null;
  doctor_care_instructions?: string | null;
  dentures: DentureRecord[];
}

export interface EducationItem {
  id: string;
  slug: string;
  category: string;
  component_key?: string | null;
  language: LangCode;
  title: string;
  summary: string;
  body: string;
  disclaimer: string;
  reading_minutes: number;
}

export interface TrackerRecord {
  id: string;
  denture_id: string;
  denture_code: string;
  denture_label: string;
  denture_type: string;
  patient_id: string;
  tag_uid: string;
  label: string;
  hardware_adapter: string;
  is_simulated: boolean;
  data_source_label: string;
  tracking_disclaimer: string;
  connection_status: string;
  last_reader?: {
    id: string;
    reader_code: string;
    name: string;
    location_label: string;
  } | null;
  last_detected_location?: string | null;
  last_detected_at?: string | null;
}

export interface NotificationItem {
  id: string;
  category: string;
  title: string;
  body: string;
  severity: string;
  delivery_channel: string;
  is_read: boolean;
  is_simulated: boolean;
  created_at: string;
}
