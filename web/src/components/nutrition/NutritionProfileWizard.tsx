import React, { useState } from 'react';
import {
  CheckCircle2,
  ChevronLeft,
  ChevronRight,
  HeartPulse,
  ShieldAlert,
  Utensils,
  Wallet,
  Scale,
  AlertTriangle,
} from 'lucide-react';
import { DentureStage, DietaryPattern, NutritionProfileData } from '../../types';
import { ToggleSwitch } from '../ui';

const STEPS = [
  { id: 0, label: 'Denture & Comfort', icon: HeartPulse },
  { id: 1, label: 'Diet & Preferences', icon: Utensils },
  { id: 2, label: 'Allergies & Safety', icon: ShieldAlert },
  { id: 3, label: 'Nutrition Goals', icon: Scale },
  { id: 4, label: 'Budget & Lifestyle', icon: Wallet },
];

const ALLERGY_OPTIONS = ['dairy', 'gluten', 'egg', 'soy', 'peanut', 'tree_nut', 'fish', 'shellfish', 'sesame'];
const INTOLERANCE_OPTIONS = ['lactose', 'gluten'];
const MEDICAL_FLAG_OPTIONS: { id: string; label: string }[] = [
  { id: 'diabetes', label: 'Diabetes' },
  { id: 'kidney_disease', label: 'Kidney disease' },
  { id: 'heart_disease', label: 'Heart disease / high BP' },
  { id: 'fluid_restriction', label: 'Doctor-ordered fluid restriction' },
];
const EQUIPMENT_OPTIONS = ['stove', 'pressure_cooker', 'blender', 'steamer', 'microwave'];
const CUISINE_OPTIONS = ['Indian', 'South Indian', 'North Indian', 'Maharashtrian', 'Gujarati', 'Global Mild'];

interface NutritionProfileWizardProps {
  profile: NutritionProfileData;
  saving: boolean;
  onSave: (payload: Record<string, any>) => Promise<void>;
}

function toggleChip(list: string[], value: string): string[] {
  return list.includes(value) ? list.filter((x) => x !== value) : [...list, value];
}

export const NutritionProfileWizard: React.FC<NutritionProfileWizardProps> = ({
  profile,
  saving,
  onSave,
}) => {
  const [step, setStep] = useState(0);
  const [form, setForm] = useState({
    has_implant_supported: profile.has_implant_supported,
    denture_stage: profile.denture_stage as DentureStage,
    chewing_comfort: profile.chewing_comfort,
    food_discomfort: profile.food_discomfort,
    swallowing_difficulty: profile.swallowing_difficulty,
    food_tolerance_notes: profile.food_tolerance_notes || '',
    dietary_pattern: profile.dietary_pattern as DietaryPattern,
    jain_preference: profile.jain_preference,
    preferred_cuisines: profile.preferred_cuisines,
    food_dislikes_text: profile.food_dislikes.join(', '),
    available_ingredients_text: profile.available_ingredients.join(', '),
    meal_prep_preference: profile.meal_prep_preference || '',
    food_allergies: profile.food_allergies,
    intolerances: profile.intolerances,
    medical_flags: profile.medical_flags,
    clinician_restrictions: profile.clinician_restrictions || '',
    nutrition_consent_given: profile.nutrition_consent_given,
    share_with_caregiver: profile.share_with_caregiver,
    height_cm: profile.height_cm ?? '',
    weight_kg: profile.weight_kg ?? '',
    activity_level: profile.activity_level,
    nutritional_goal: profile.nutritional_goal,
    meals_per_day: profile.meals_per_day,
    budget_tier: profile.budget_tier,
    weekly_budget_amount: profile.weekly_budget_amount ?? '',
    cooking_ability: profile.cooking_ability,
    cooking_equipment: profile.cooking_equipment,
    preferred_prep_minutes: profile.preferred_prep_minutes,
    local_food_notes: profile.local_food_notes || '',
  });

  const handleSubmit = async () => {
    const splitCsv = (s: string) =>
      s
        .split(',')
        .map((x) => x.trim())
        .filter(Boolean);

    await onSave({
      has_implant_supported: form.has_implant_supported,
      denture_stage: form.denture_stage,
      chewing_comfort: Number(form.chewing_comfort),
      food_discomfort: form.food_discomfort,
      swallowing_difficulty: form.swallowing_difficulty,
      food_tolerance_notes: form.food_tolerance_notes.trim() || null,
      dietary_pattern: form.dietary_pattern,
      jain_preference: form.jain_preference,
      preferred_cuisines: form.preferred_cuisines,
      food_dislikes: splitCsv(form.food_dislikes_text),
      available_ingredients: splitCsv(form.available_ingredients_text),
      meal_prep_preference: form.meal_prep_preference.trim() || null,
      food_allergies: form.food_allergies,
      intolerances: form.intolerances,
      medical_flags: form.medical_flags,
      clinician_restrictions: form.clinician_restrictions.trim() || null,
      nutrition_consent_given: form.nutrition_consent_given,
      share_with_caregiver: form.share_with_caregiver,
      height_cm: form.height_cm === '' ? null : Number(form.height_cm),
      weight_kg: form.weight_kg === '' ? null : Number(form.weight_kg),
      activity_level: form.activity_level,
      nutritional_goal: form.nutritional_goal,
      meals_per_day: Number(form.meals_per_day),
      budget_tier: form.budget_tier,
      weekly_budget_amount: form.weekly_budget_amount === '' ? null : Number(form.weekly_budget_amount),
      cooking_ability: form.cooking_ability,
      cooking_equipment: form.cooking_equipment,
      preferred_prep_minutes: Number(form.preferred_prep_minutes),
      local_food_notes: form.local_food_notes.trim() || null,
    });
  };

  const progressPct = Math.round(((step + 1) / STEPS.length) * 100);

  return (
    <div className="space-y-6">
      {/* Synced Patient Profile Summary (no duplicate identity fields asked!) */}
      <div className="d360-mint-surface rounded-[18px] border border-mint-border p-4 sm:p-5 flex flex-col sm:flex-row sm:items-center justify-between gap-3">
        <div>
          <p className="text-xs font-bold text-deep-teal uppercase tracking-wide">
            Synced automatically from your Denture 360 profile
          </p>
          <p className="text-sm text-charcoal mt-1 leading-relaxed">
            <strong>{profile.existing_patient.full_name}</strong>
            {profile.existing_patient.age_years !== null ? ` · ${profile.existing_patient.age_years} yrs` : ''}
            {profile.existing_patient.gender ? ` · ${profile.existing_patient.gender}` : ''}
            {' · '}
            {profile.existing_patient.dentures.length > 0
              ? profile.existing_patient.dentures.map((d) => `${d.denture_type.toUpperCase()} (${d.arch})`).join(', ')
              : 'No denture record listed yet'}
          </p>
          {profile.existing_patient.allergies_text && (
            <p className="text-xs text-deep-teal mt-1">
              Existing chart allergies merged automatically: <strong>{profile.existing_patient.allergies_text}</strong>
            </p>
          )}
        </div>
        <span className="inline-flex items-center gap-1.5 px-3 py-1 rounded-full bg-white border border-mint-border text-xs font-bold text-deep-teal shrink-0">
          <CheckCircle2 className="w-3.5 h-3.5" aria-hidden="true" />
          No Duplicate Profile
        </span>
      </div>

      {/* Stepper Bar */}
      <div className="d360-card p-5 space-y-4">
        <div className="flex items-center justify-between text-xs font-semibold text-muted-grey">
          <span>
            Step {step + 1} of {STEPS.length}: <strong className="text-charcoal">{STEPS[step].label}</strong>
          </span>
          <span className="tabular-nums text-deep-teal">{progressPct}%</span>
        </div>
        <div className="h-2 rounded-full bg-soft-cream overflow-hidden" role="progressbar" aria-valuenow={progressPct} aria-valuemin={0} aria-valuemax={100}>
          <div className="h-full rounded-full bg-deep-teal transition-all duration-300" style={{ width: `${progressPct}%` }} />
        </div>
        <div className="flex gap-2 overflow-x-auto pb-1">
          {STEPS.map((s) => {
            const Icon = s.icon;
            const active = s.id === step;
            return (
              <button
                key={s.id}
                type="button"
                onClick={() => setStep(s.id)}
                className={`inline-flex items-center gap-2 px-3.5 py-2 rounded-xl text-xs font-bold whitespace-nowrap transition border ${
                  active
                    ? 'bg-deep-teal text-white border-deep-teal'
                    : 'bg-warm-ivory text-charcoal border-warm-border hover:bg-soft-cream'
                }`}
              >
                <Icon className="w-3.5 h-3.5" aria-hidden="true" />
                {s.label}
              </button>
            );
          })}
        </div>
      </div>

      {/* Step Body */}
      <div className="d360-card p-6 sm:p-7 space-y-5">
        {step === 0 && (
          <div className="space-y-5">
            <div>
              <h2 className="font-display text-lg font-bold text-charcoal">Denture Stage & Chewing Comfort</h2>
              <p className="text-sm text-muted-grey mt-1">
                Not every denture wearer needs pureed food. Tell us your current comfort so we recommend safe, enjoyable textures.
              </p>
            </div>
            <div className="grid grid-cols-1 sm:grid-cols-3 gap-3">
              {(
                [
                  { id: 'newly_fitted', title: 'Newly Fitted', desc: 'First weeks adjusting; favors soft & mashable meals.' },
                  { id: 'adjusting', title: 'Still Adjusting', desc: 'Building comfort; easy-to-chew tender foods.' },
                  { id: 'established', title: 'Established Wearer', desc: 'Well-adapted; broader textures if comfortable.' },
                ] as const
              ).map((opt) => (
                <button
                  key={opt.id}
                  type="button"
                  onClick={() => setForm({ ...form, denture_stage: opt.id })}
                  className={`text-left p-4 rounded-2xl border transition ${
                    form.denture_stage === opt.id
                      ? 'bg-light-mint border-deep-teal ring-1 ring-deep-teal'
                      : 'bg-warm-ivory border-warm-border hover:bg-soft-cream'
                  }`}
                >
                  <div className="font-bold text-sm text-charcoal">{opt.title}</div>
                  <div className="text-xs text-muted-grey mt-1 leading-relaxed">{opt.desc}</div>
                </button>
              ))}
            </div>

            <div>
              <label htmlFor="np-comfort" className="block text-sm font-bold text-charcoal mb-2">
                Chewing comfort right now: <span className="text-deep-teal tabular-nums">{form.chewing_comfort} / 5</span>
              </label>
              <div className="flex gap-2">
                {[1, 2, 3, 4, 5].map((n) => (
                  <button
                    key={n}
                    type="button"
                    onClick={() => setForm({ ...form, chewing_comfort: n })}
                    className={`flex-1 h-12 rounded-xl border font-bold text-base tabular-nums transition ${
                      form.chewing_comfort === n
                        ? 'bg-deep-teal text-white border-deep-teal'
                        : 'bg-white text-charcoal border-warm-border hover:bg-soft-cream'
                    }`}
                  >
                    {n}
                  </button>
                ))}
              </div>
              <div className="flex justify-between text-xs text-muted-grey mt-1">
                <span>1 — Very tender</span>
                <span>5 — Very comfortable</span>
              </div>
            </div>

            <div className="space-y-1 rounded-2xl bg-soft-cream/70 border border-warm-border p-4">
              <ToggleSwitch
                checked={form.has_implant_supported}
                onChange={(v) => setForm({ ...form, has_implant_supported: v })}
                label="I wear implant-supported dentures"
                description="Recorded alongside your existing complete / RPD denture chart"
              />
              <ToggleSwitch
                checked={form.food_discomfort}
                onChange={(v) => setForm({ ...form, food_discomfort: v })}
                label="I experience discomfort when chewing certain foods"
                description="Keeps recommendations gentle and flags dental review"
              />
              <ToggleSwitch
                checked={form.swallowing_difficulty}
                onChange={(v) => setForm({ ...form, swallowing_difficulty: v })}
                label="I have difficulty swallowing food or liquids"
                description="Requires speech-language or dental assessment before diet changes"
              />
            </div>

            {form.swallowing_difficulty && (
              <div className="rounded-xl border border-[#EACDC8] bg-[#FCEEEC] p-4 flex items-start gap-3 text-sm text-[#7D2B22]">
                <AlertTriangle className="w-5 h-5 shrink-0 mt-0.5" aria-hidden="true" />
                <p className="leading-relaxed">
                  <strong>Important safety note:</strong> Denture 360 cannot prescribe swallowing-therapy diets. Please consult your dentist or doctor for a proper swallowing evaluation.
                </p>
              </div>
            )}

            <div>
              <label htmlFor="np-tolerance" className="block text-sm font-bold text-charcoal mb-1.5">
                Food tolerance notes (optional)
              </label>
              <textarea
                id="np-tolerance"
                rows={2}
                value={form.food_tolerance_notes}
                onChange={(e) => setForm({ ...form, food_tolerance_notes: e.target.value })}
                placeholder="e.g. Crusty bread hurts upper gum; soups and khichdi feel very comfortable"
                className="d360-input py-3"
              />
            </div>
          </div>
        )}

        {step === 1 && (
          <div className="space-y-5">
            <div>
              <h2 className="font-display text-lg font-bold text-charcoal">Dietary Pattern & Preferences</h2>
              <p className="text-sm text-muted-grey mt-1">
                Every generated meal strictly enforces your dietary pattern, Jain preference, and food dislikes in the backend.
              </p>
            </div>
            <div className="grid grid-cols-2 sm:grid-cols-4 gap-3">
              {(
                [
                  { id: 'vegetarian', label: 'Vegetarian' },
                  { id: 'eggetarian', label: 'Eggetarian' },
                  { id: 'non_vegetarian', label: 'Non-Vegetarian' },
                  { id: 'vegan', label: 'Vegan' },
                ] as const
              ).map((opt) => (
                <button
                  key={opt.id}
                  type="button"
                  onClick={() => setForm({ ...form, dietary_pattern: opt.id })}
                  className={`h-12 rounded-xl border text-sm font-bold transition ${
                    form.dietary_pattern === opt.id
                      ? 'bg-deep-teal text-white border-deep-teal'
                      : 'bg-warm-ivory text-charcoal border-warm-border hover:bg-soft-cream'
                  }`}
                >
                  {opt.label}
                </button>
              ))}
            </div>

            <div className="rounded-2xl bg-soft-cream/70 border border-warm-border px-4 py-2">
              <ToggleSwitch
                checked={form.jain_preference}
                onChange={(v) => setForm({ ...form, jain_preference: v })}
                label="Jain dietary preference"
                description="Excludes onion, garlic, potato, sweet potato, carrot, beetroot, and ginger"
              />
            </div>

            <div>
              <p className="text-sm font-bold text-charcoal mb-2">Preferred cuisines</p>
              <div className="flex flex-wrap gap-2">
                {CUISINE_OPTIONS.map((c) => (
                  <button
                    key={c}
                    type="button"
                    onClick={() => setForm({ ...form, preferred_cuisines: toggleChip(form.preferred_cuisines, c) })}
                    className={`px-3.5 py-2 rounded-full text-xs font-bold border transition ${
                      form.preferred_cuisines.includes(c)
                        ? 'bg-light-mint text-deep-teal border-deep-teal'
                        : 'bg-white text-charcoal border-warm-border hover:bg-soft-cream'
                    }`}
                  >
                    {c}
                  </button>
                ))}
              </div>
            </div>

            <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
              <div>
                <label htmlFor="np-dislikes" className="block text-sm font-bold text-charcoal mb-1.5">
                  Foods you dislike (comma separated)
                </label>
                <input
                  id="np-dislikes"
                  value={form.food_dislikes_text}
                  onChange={(e) => setForm({ ...form, food_dislikes_text: e.target.value })}
                  placeholder="e.g. broccoli, papaya, beetroot"
                  className="d360-input h-12"
                />
              </div>
              <div>
                <label htmlFor="np-pantry" className="block text-sm font-bold text-charcoal mb-1.5">
                  Available ingredients at home
                </label>
                <input
                  id="np-pantry"
                  value={form.available_ingredients_text}
                  onChange={(e) => setForm({ ...form, available_ingredients_text: e.target.value })}
                  placeholder="e.g. moong dal, oats, banana, lauki"
                  className="d360-input h-12"
                />
              </div>
            </div>
          </div>
        )}

        {step === 2 && (
          <div className="space-y-5">
            <div>
              <h2 className="font-display text-lg font-bold text-charcoal">Allergies, Intolerances & Clinical Safety</h2>
              <p className="text-sm text-muted-grey mt-1">
                Selections here are merged with your existing medical chart allergies and blocked deterministically before any meal is saved.
              </p>
            </div>
            <div>
              <p className="text-sm font-bold text-charcoal mb-2">Food allergies</p>
              <div className="flex flex-wrap gap-2">
                {ALLERGY_OPTIONS.map((a) => (
                  <button
                    key={a}
                    type="button"
                    onClick={() => setForm({ ...form, food_allergies: toggleChip(form.food_allergies, a) })}
                    className={`px-3.5 py-2 rounded-full text-xs font-bold capitalize border transition ${
                      form.food_allergies.includes(a)
                        ? 'bg-[#FCEEEC] text-[#8E352A] border-[#C97B72]'
                        : 'bg-white text-charcoal border-warm-border hover:bg-soft-cream'
                    }`}
                  >
                    {a.replace('_', ' ')}
                  </button>
                ))}
              </div>
            </div>

            <div>
              <p className="text-sm font-bold text-charcoal mb-2">Food intolerances</p>
              <div className="flex flex-wrap gap-2">
                {INTOLERANCE_OPTIONS.map((item) => (
                  <button
                    key={item}
                    type="button"
                    onClick={() => setForm({ ...form, intolerances: toggleChip(form.intolerances, item) })}
                    className={`px-3.5 py-2 rounded-full text-xs font-bold capitalize border transition ${
                      form.intolerances.includes(item)
                        ? 'bg-[#FBF3E4] text-[#7A4E0D] border-[#C98821]'
                        : 'bg-white text-charcoal border-warm-border hover:bg-soft-cream'
                    }`}
                  >
                    {item}
                  </button>
                ))}
              </div>
            </div>

            <div>
              <p className="text-sm font-bold text-charcoal mb-2">Conditions requiring professional nutrition review</p>
              <p className="text-xs text-muted-grey mb-2">
                Selecting any option below flags all AI suggestions as <strong>Needs Clinical Review</strong> — never doctor-approved.
              </p>
              <div className="grid grid-cols-1 sm:grid-cols-2 gap-2.5">
                {MEDICAL_FLAG_OPTIONS.map((mf) => (
                  <button
                    key={mf.id}
                    type="button"
                    onClick={() => setForm({ ...form, medical_flags: toggleChip(form.medical_flags, mf.id) })}
                    className={`text-left px-4 py-3 rounded-xl border text-sm font-semibold transition ${
                      form.medical_flags.includes(mf.id)
                        ? 'bg-[#FBF3E4] text-[#6A4811] border-[#C98821]'
                        : 'bg-white text-charcoal border-warm-border hover:bg-soft-cream'
                    }`}
                  >
                    {mf.label}
                  </button>
                ))}
              </div>
            </div>

            <div>
              <label htmlFor="np-clinician" className="block text-sm font-bold text-charcoal mb-1.5">
                Clinician-prescribed dietary restrictions (optional)
              </label>
              <textarea
                id="np-clinician"
                rows={2}
                value={form.clinician_restrictions}
                onChange={(e) => setForm({ ...form, clinician_restrictions: e.target.value })}
                placeholder="e.g. Low sodium as advised by physician"
                className="d360-input py-3"
              />
            </div>

            <div className="rounded-2xl bg-soft-cream/70 border border-warm-border px-4 py-2">
              <ToggleSwitch
                checked={form.nutrition_consent_given}
                onChange={(v) => setForm({ ...form, nutrition_consent_given: v })}
                label="Consent to personalized meal planning storage"
                description="Stores your nutrition preferences privately in your Denture 360 account"
              />
              <ToggleSwitch
                checked={form.share_with_caregiver}
                onChange={(v) => setForm({ ...form, share_with_caregiver: v })}
                label="Allow linked caregivers to assist with meal plans"
                description="Applied when caregiver nutrition sharing is enabled (Phase 3)"
              />
            </div>
          </div>
        )}

        {step === 3 && (
          <div className="space-y-5">
            <div>
              <h2 className="font-display text-lg font-bold text-charcoal">Body Information & Nutritional Goals</h2>
              <p className="text-sm text-muted-grey mt-1">
                Optional inputs unlock Mifflin-St Jeor reference calorie & protein estimates. We never invent targets when data is missing.
              </p>
            </div>
            <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
              <div>
                <label htmlFor="np-height" className="block text-sm font-bold text-charcoal mb-1.5">Height (cm)</label>
                <input
                  id="np-height"
                  type="number"
                  min={80}
                  max={240}
                  value={form.height_cm}
                  onChange={(e) => setForm({ ...form, height_cm: e.target.value })}
                  placeholder="e.g. 165"
                  className="d360-input h-12 tabular-nums"
                />
              </div>
              <div>
                <label htmlFor="np-weight" className="block text-sm font-bold text-charcoal mb-1.5">Weight (kg)</label>
                <input
                  id="np-weight"
                  type="number"
                  min={25}
                  max={260}
                  step="0.5"
                  value={form.weight_kg}
                  onChange={(e) => setForm({ ...form, weight_kg: e.target.value })}
                  placeholder="e.g. 64"
                  className="d360-input h-12 tabular-nums"
                />
              </div>
              <div>
                <label htmlFor="np-activity" className="block text-sm font-bold text-charcoal mb-1.5">Daily activity level</label>
                <select
                  id="np-activity"
                  value={form.activity_level}
                  onChange={(e) => setForm({ ...form, activity_level: e.target.value as any })}
                  className="d360-input h-12"
                >
                  <option value="sedentary">Sedentary (mostly seated)</option>
                  <option value="light">Light (gentle daily walks)</option>
                  <option value="moderate">Moderate (regular exercise)</option>
                  <option value="active">Active</option>
                </select>
              </div>
              <div>
                <label htmlFor="np-goal" className="block text-sm font-bold text-charcoal mb-1.5">General wellness goal</label>
                <select
                  id="np-goal"
                  value={form.nutritional_goal}
                  onChange={(e) => setForm({ ...form, nutritional_goal: e.target.value as any })}
                  className="d360-input h-12"
                >
                  <option value="maintain">Stay nourished & maintain</option>
                  <option value="protein_support">Gentle protein support</option>
                  <option value="gentle_gain">Support healthy weight gain</option>
                  <option value="gentle_loss">Gradual weight management</option>
                </select>
              </div>
            </div>
          </div>
        )}

        {step === 4 && (
          <div className="space-y-5">
            <div>
              <h2 className="font-display text-lg font-bold text-charcoal">Budget & Kitchen Lifestyle</h2>
              <p className="text-sm text-muted-grey mt-1">
                Helps keep ingredients practical, affordable, and comfortable to prepare at home.
              </p>
            </div>
            <div className="grid grid-cols-1 sm:grid-cols-3 gap-3">
              {(['low', 'medium', 'high'] as const).map((tier) => (
                <button
                  key={tier}
                  type="button"
                  onClick={() => setForm({ ...form, budget_tier: tier })}
                  className={`h-12 rounded-xl border text-sm font-bold capitalize transition ${
                    form.budget_tier === tier
                      ? 'bg-deep-teal text-white border-deep-teal'
                      : 'bg-warm-ivory text-charcoal border-warm-border hover:bg-soft-cream'
                  }`}
                >
                  {tier === 'low' ? 'Budget Friendly' : tier === 'medium' ? 'Balanced' : 'Flexible'}
                </button>
              ))}
            </div>
            <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
              <div>
                <label htmlFor="np-budget-amt" className="block text-sm font-bold text-charcoal mb-1.5">Weekly food budget (₹, optional)</label>
                <input
                  id="np-budget-amt"
                  type="number"
                  min={0}
                  value={form.weekly_budget_amount}
                  onChange={(e) => setForm({ ...form, weekly_budget_amount: e.target.value })}
                  placeholder="e.g. 1500"
                  className="d360-input h-12 tabular-nums"
                />
              </div>
              <div>
                <label htmlFor="np-prep-min" className="block text-sm font-bold text-charcoal mb-1.5">Preferred prep time (mins/meal)</label>
                <input
                  id="np-prep-min"
                  type="number"
                  min={5}
                  max={180}
                  value={form.preferred_prep_minutes}
                  onChange={(e) => setForm({ ...form, preferred_prep_minutes: Number(e.target.value || 30) })}
                  className="d360-input h-12 tabular-nums"
                />
              </div>
            </div>
            <div>
              <p className="text-sm font-bold text-charcoal mb-2">Available kitchen equipment</p>
              <div className="flex flex-wrap gap-2">
                {EQUIPMENT_OPTIONS.map((eq) => (
                  <button
                    key={eq}
                    type="button"
                    onClick={() => setForm({ ...form, cooking_equipment: toggleChip(form.cooking_equipment, eq) })}
                    className={`px-3.5 py-2 rounded-full text-xs font-bold capitalize border transition ${
                      form.cooking_equipment.includes(eq)
                        ? 'bg-light-mint text-deep-teal border-deep-teal'
                        : 'bg-white text-charcoal border-warm-border hover:bg-soft-cream'
                    }`}
                  >
                    {eq.replace('_', ' ')}
                  </button>
                ))}
              </div>
            </div>
            <div>
              <label htmlFor="np-local" className="block text-sm font-bold text-charcoal mb-1.5">Local food availability notes (optional)</label>
              <input
                id="np-local"
                value={form.local_food_notes}
                onChange={(e) => setForm({ ...form, local_food_notes: e.target.value })}
                placeholder="e.g. Fresh seasonal gourds and millets readily available"
                className="d360-input h-12"
              />
            </div>
          </div>
        )}

        {/* Navigation Footer */}
        <div className="pt-4 border-t border-warm-border flex flex-wrap items-center justify-between gap-3">
          <button
            type="button"
            disabled={step === 0}
            onClick={() => setStep((s) => Math.max(0, s - 1))}
            className="d360-btn-secondary h-11 px-4 text-sm disabled:opacity-45"
          >
            <ChevronLeft className="w-4 h-4" aria-hidden="true" />
            Previous
          </button>

          <div className="flex items-center gap-2.5">
            {step < STEPS.length - 1 ? (
              <button
                type="button"
                onClick={() => setStep((s) => Math.min(STEPS.length - 1, s + 1))}
                className="d360-btn-primary h-11 px-5 text-sm"
              >
                Next Step
                <ChevronRight className="w-4 h-4" aria-hidden="true" />
              </button>
            ) : (
              <button
                type="button"
                disabled={saving}
                onClick={handleSubmit}
                className="d360-btn-primary h-12 px-6 text-sm"
              >
                <CheckCircle2 className="w-4 h-4" aria-hidden="true" />
                {saving ? 'Saving Profile…' : 'Save Nutrition Profile'}
              </button>
            )}
          </div>
        </div>
      </div>
    </div>
  );
};
