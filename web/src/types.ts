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

export interface VideoCategory {
  id: string;
  slug: string;
  name: string;
  description: string;
  icon_key: string;
  sort_order: number;
  video_count: number;
}

export interface EducationalVideoItem {
  id: string;
  youtube_video_id: string;
  category_id: string;
  category_slug: string;
  category_name: string;
  title: string;
  description: string;
  thumbnail_url: string;
  channel_name: string;
  channel_id?: string | null;
  duration_seconds: number;
  duration_label: string;
  published_at_youtube?: string | null;
  is_embeddable: boolean;
  availability_status: 'available' | 'unavailable' | 'restricted';
  source_credibility_note?: string | null;
  disclaimer: string;
  is_featured: boolean;
  is_published: boolean;
  approved_at?: string | null;
  metadata_refreshed_at?: string | null;
  created_at: string;
  updated_at: string;
  is_saved: boolean;
  is_completed: boolean;
  last_watched_at?: string | null;
  watch_count: number;
  completed_at?: string;
}

export interface YouTubeSearchCandidate {
  youtube_video_id: string;
  title: string;
  description: string;
  thumbnail_url: string;
  channel_name: string;
  channel_id?: string | null;
  duration_seconds: number;
  duration_label: string;
  published_at_youtube?: string | null;
  is_embeddable: boolean;
  availability_status: 'available' | 'unavailable' | 'restricted';
  appears_reputable_source: boolean;
  already_in_library?: boolean;
}

export type PositivityLang = 'en' | 'hi' | 'mr';
export type PositivityMood = 'very_happy' | 'happy' | 'okay' | 'low' | 'stressed';
export type PositivityPreference = 'encouragement' | 'self_care' | 'confidence' | 'denture_adjustment';

export interface PositivityGeneratedItem {
  id: string;
  content_type: 'thought' | 'challenge' | 'gratitude_prompt' | 'affirmation';
  language: PositivityLang;
  mood_context?: string | null;
  preference_context?: string | null;
  content_text: string;
  challenge_title?: string | null;
  challenge_category?: string | null;
  source: 'gemini' | 'fallback';
  model_name?: string | null;
  safety_notice?: string | null;
  is_favorite: boolean;
  is_completed: boolean;
  completed_at?: string | null;
  created_at: string;
}

export interface PositivityProgress {
  completed_challenges: number;
  journal_entries: number;
  journal_sessions: number;
  saved_thoughts: number;
  mood_check_ins: number;
  active_days_last_30: number;
  current_streak_days: number;
  best_streak_days: number;
}

export interface PositivityDashboard {
  language: PositivityLang;
  greeting_name: string;
  gemini_configured: boolean;
  daily_refresh_used: number;
  daily_refresh_limit: number;
  disclaimer: string;
  today_thought: PositivityGeneratedItem & { cached?: boolean };
  today_challenge: PositivityGeneratedItem & { cached?: boolean };
  gratitude_prompt: PositivityGeneratedItem;
  today_affirmation: PositivityGeneratedItem;
  latest_mood: {
    id: string;
    mood: string;
    note?: string | null;
    log_date: string;
    created_at: string;
  } | null;
  today_journal_count: number;
  saved_preview: PositivityGeneratedItem[];
  progress: PositivityProgress;
}

export interface GratitudeEntry {
  id: string;
  session_date: string;
  slot_number: number;
  prompt_text?: string | null;
  entry_text: string;
  created_at: string;
  updated_at: string;
}

export interface GratitudeSession {
  session_date: string;
  entries: GratitudeEntry[];
}
