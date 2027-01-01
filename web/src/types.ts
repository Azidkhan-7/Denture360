export type UserRole = 'patient' | 'doctor' | 'caregiver' | 'admin' | 'SUPER_ADMIN';
export type LangCode = 'en' | 'hi' | 'mr';

export interface UserSummary {
  id: string;
  email: string;
  full_name: string;
  phone?: string | null;
  role: UserRole;
  admin_code?: string | null;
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
  verification_status: 'pending' | 'verified' | 'rejected' | 'suspended' | 'documents_requested';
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

/* Nutrition & AI Meal Planner — Phase 1 */
export type TextureCategory = 'very_soft' | 'soft_mashable' | 'easy_to_chew' | 'regular';
export type DietaryPattern = 'vegetarian' | 'eggetarian' | 'non_vegetarian' | 'vegan';
export type DentureStage = 'newly_fitted' | 'adjusting' | 'established';
export type MealSlot = 'breakfast' | 'mid_morning' | 'lunch' | 'evening_snack' | 'dinner';

export interface NutritionSafetyFlag {
  code: string;
  severity: 'high' | 'warning' | 'info' | string;
  message: string;
}

export interface NutritionProfileData {
  id: string;
  patient_id: string;
  onboarding_complete: boolean;
  existing_patient: {
    full_name: string;
    age_years: number | null;
    date_of_birth: string | null;
    gender: string | null;
    allergies_text: string | null;
    has_assigned_doctor: boolean;
    dentures: Array<{
      id: string;
      label: string;
      denture_type: string;
      arch: string;
      fitting_date: string | null;
      status: string;
    }>;
  };
  has_implant_supported: boolean;
  denture_stage: DentureStage;
  chewing_comfort: number;
  food_discomfort: boolean;
  swallowing_difficulty: boolean;
  food_tolerance_notes: string | null;
  clinician_max_texture: TextureCategory | null;
  dietary_pattern: DietaryPattern;
  jain_preference: boolean;
  preferred_cuisines: string[];
  food_dislikes: string[];
  available_ingredients: string[];
  meal_prep_preference: string | null;
  food_allergies: string[];
  intolerances: string[];
  medical_flags: string[];
  clinician_restrictions: string | null;
  nutrition_consent_given: boolean;
  share_with_caregiver: boolean;
  height_cm: number | null;
  weight_kg: number | null;
  activity_level: 'sedentary' | 'light' | 'moderate' | 'active';
  nutritional_goal: 'maintain' | 'gentle_loss' | 'gentle_gain' | 'protein_support';
  meals_per_day: number;
  budget_tier: 'low' | 'medium' | 'high';
  weekly_budget_amount: number | null;
  cooking_ability: string;
  cooking_equipment: string[];
  preferred_prep_minutes: number;
  meal_schedule: Record<string, string>;
  local_food_notes: string | null;
  safety_summary: {
    max_texture: TextureCategory;
    max_texture_label: string;
    texture_rationale: string;
    blocked_allergens: string[];
    blocked_intolerances: string[];
    recent_open_discomfort_count: number;
    requires_clinical_review: boolean;
    safety_flags: NutritionSafetyFlag[];
    target_calories_kcal: number | null;
    target_protein_g: number | null;
    target_note: string | null;
  };
  updated_at: string | null;
}

export interface MealNutritionBreakdown {
  calories_kcal: number;
  protein_g: number;
  carbs_g: number;
  fat_g: number;
  fiber_g: number;
  calcium_mg?: number;
  iron_mg?: number;
  sodium_mg?: number;
  potassium_mg?: number;
  vitamin_c_mg?: number;
  vitamin_d_mcg?: number;
}

export interface MealPlanItemData {
  id: string;
  day_index: number;
  meal_date: string;
  meal_slot: MealSlot;
  sort_order: number;
  meal_name: string;
  ingredients: Array<{
    food_key: string;
    name: string;
    quantity_g: number;
    household_unit: string;
    prep_note: string;
    source_reference: string;
  }>;
  instructions: string[];
  prep_time_minutes: number;
  serving_size: string;
  texture_category: TextureCategory;
  texture_label: string;
  chewing_suitability_explanation: string;
  nutrition: MealNutritionBreakdown;
  allergen_warnings: string[];
  suitable_alternatives: string[];
  safety_status: string;
  review_status: string;
}

export interface MealPlanDay {
  day_index: number;
  meal_date: string;
  totals: MealNutritionBreakdown;
  meals: MealPlanItemData[];
}

export interface MealPlanData {
  id: string;
  plan_scope: 'daily' | 'weekly';
  plan_date: string;
  version_number: number;
  is_active: boolean;
  parent_plan_id: string | null;
  max_texture_applied: TextureCategory;
  max_texture_label: string;
  texture_rationale: string;
  review_status: 'ai_draft' | 'needs_clinical_review' | 'clinician_modified' | 'reviewed_approved' | 'rejected';
  generation_source: 'gemini' | 'validated_composer';
  model_name: string | null;
  safety_flags: NutritionSafetyFlag[];
  target_calories_kcal: number | null;
  target_protein_g: number | null;
  avg_daily_nutrition: MealNutritionBreakdown;
  disclaimer: string;
  days: MealPlanDay[];
  created_at: string;
}

export interface MealPlanVersionSummary {
  id: string;
  plan_scope: 'daily' | 'weekly';
  plan_date: string;
  version_number: number;
  is_active: boolean;
  review_status: string;
  generation_source: 'gemini' | 'validated_composer';
  max_texture_applied: TextureCategory;
  avg_daily_calories_kcal: number;
  avg_daily_protein_g: number;
  created_at: string;
}

export interface NutritionDashboardData {
  greeting_name: string;
  gemini_configured: boolean;
  food_catalog_count: number;
  daily_ai_used: number;
  daily_ai_limit: number;
  total_plan_versions: number;
  profile: NutritionProfileData;
  active_daily_plan: MealPlanData | null;
  active_weekly_plan: MealPlanData | null;
}
