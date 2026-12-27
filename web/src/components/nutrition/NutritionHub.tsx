import React, { useCallback, useEffect, useState } from 'react';
import {
  Utensils,
  Sparkles,
  CalendarDays,
  UserCheck,
  RefreshCw,
  ShieldCheck,
  AlertTriangle,
  Clock,
  ChevronDown,
  ChevronUp,
  Info,
  History,
  CheckCircle2,
  Leaf,
} from 'lucide-react';
import {
  ResponsiveContainer,
  BarChart,
  Bar,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  Legend,
} from 'recharts';
import { apiRequest, formatShortDate } from '../../lib/api';
import {
  MealPlanData,
  MealPlanItemData,
  MealPlanVersionSummary,
  NutritionDashboardData,
} from '../../types';
import {
  AlertBox,
  EmptyState,
  LoadingSkeleton,
  PageHeading,
  StatusBadge,
  useToast,
} from '../ui';
import { NutritionProfileWizard } from './NutritionProfileWizard';

type NutritionTab = 'overview' | 'daily' | 'weekly' | 'profile';

const SLOT_LABELS: Record<string, string> = {
  breakfast: 'Breakfast',
  mid_morning: 'Mid-Morning Snack',
  lunch: 'Lunch',
  evening_snack: 'Evening Snack',
  dinner: 'Dinner',
};

const SOURCE_BADGE: Record<string, { label: string; cls: string }> = {
  gemini: {
    label: 'AI-Composed (Gemini) · Food-DB Validated',
    cls: 'bg-light-mint text-deep-teal border-mint-border',
  },
  validated_composer: {
    label: 'Rule-Based Composer (AI Offline) · Food-DB Validated',
    cls: 'bg-[#FBF3E4] text-[#7A4E0D] border-[#EBD8B4]',
  },
};

const REVIEW_LABEL: Record<string, { label: string; tone: string }> = {
  ai_draft: { label: 'AI Draft — Not Doctor Approved', tone: 'bg-soft-cream text-charcoal border-warm-border' },
  needs_clinical_review: { label: 'Needs Clinical Review', tone: 'bg-[#FCEEEC] text-[#8E352A] border-[#EACDC8]' },
  reviewed_approved: { label: 'Professionally Approved', tone: 'bg-light-mint text-deep-teal border-mint-border' },
  clinician_modified: { label: 'Clinician Modified', tone: 'bg-light-mint text-deep-teal border-mint-border' },
  rejected: { label: 'Rejected — Needs Revision', tone: 'bg-[#FCEEEC] text-[#8E352A] border-[#EACDC8]' },
};

const MealDetailCard: React.FC<{ meal: MealPlanItemData; defaultOpen?: boolean }> = ({
  meal,
  defaultOpen = false,
}) => {
  const [open, setOpen] = useState(defaultOpen);

  return (
    <article className="d360-card overflow-hidden transition-shadow hover:shadow-elevated">
      <button
        type="button"
        onClick={() => setOpen((o) => !o)}
        aria-expanded={open}
        className="w-full text-left p-5 flex flex-col sm:flex-row sm:items-center justify-between gap-3 hover:bg-warm-ivory/60 transition"
      >
        <div className="min-w-0 space-y-1">
          <div className="flex flex-wrap items-center gap-2">
            <span className="text-[11px] font-bold uppercase tracking-wider text-deep-teal">
              {SLOT_LABELS[meal.meal_slot] || meal.meal_slot}
            </span>
            <span className="px-2.5 py-0.5 rounded-full text-[11px] font-semibold bg-light-mint text-deep-teal border border-mint-border">
              {meal.texture_label}
            </span>
            <span className="inline-flex items-center gap-1 text-xs text-muted-grey tabular-nums">
              <Clock className="w-3.5 h-3.5" aria-hidden="true" />
              {meal.prep_time_minutes} min
            </span>
          </div>
          <h3 className="font-display text-base sm:text-lg font-bold text-charcoal leading-snug">
            {meal.meal_name}
          </h3>
          <p className="text-xs text-muted-grey leading-relaxed">{meal.serving_size}</p>
        </div>

        <div className="flex items-center gap-4 shrink-0">
          <div className="text-right tabular-nums">
            <div className="font-display text-lg font-bold text-charcoal leading-none">
              {Math.round(meal.nutrition.calories_kcal)} kcal
            </div>
            <div className="text-[11px] text-muted-grey mt-1">
              P {meal.nutrition.protein_g}g · C {meal.nutrition.carbs_g}g · F {meal.nutrition.fat_g}g
            </div>
          </div>
          <span className="w-9 h-9 rounded-xl bg-soft-cream flex items-center justify-center text-charcoal">
            {open ? <ChevronUp className="w-4 h-4" /> : <ChevronDown className="w-4 h-4" />}
          </span>
        </div>
      </button>

      {open && (
        <div className="border-t border-warm-border bg-warm-ivory/45 p-5 space-y-5">
          {/* Chewing suitability */}
          <div className="rounded-xl bg-light-mint/70 border border-mint-border px-4 py-3 text-sm text-charcoal">
            <strong className="text-deep-teal">Chewing suitability:</strong> {meal.chewing_suitability_explanation}
          </div>

          <div className="grid grid-cols-1 lg:grid-cols-2 gap-5">
            <div>
              <h4 className="text-xs font-bold uppercase tracking-wide text-muted-grey mb-2.5">
                Verified Ingredients & Quantities
              </h4>
              <ul className="space-y-2">
                {meal.ingredients.map((ing, i) => (
                  <li key={`${ing.food_key}-${i}`} className="flex items-start justify-between gap-3 text-sm bg-white rounded-xl border border-warm-border px-3.5 py-2.5">
                    <div>
                      <div className="font-semibold text-charcoal">{ing.name}</div>
                      {ing.prep_note && <div className="text-xs text-muted-grey mt-0.5">{ing.prep_note}</div>}
                    </div>
                    <span className="text-xs font-bold text-deep-teal tabular-nums whitespace-nowrap">
                      {ing.quantity_g}g
                    </span>
                  </li>
                ))}
              </ul>
            </div>

            <div>
              <h4 className="text-xs font-bold uppercase tracking-wide text-muted-grey mb-2.5">
                Preparation Steps
              </h4>
              <ol className="space-y-2 list-decimal list-inside text-sm text-charcoal bg-white rounded-xl border border-warm-border p-4 leading-relaxed">
                {meal.instructions.map((step, i) => (
                  <li key={i}>{step}</li>
                ))}
              </ol>
            </div>
          </div>

          {/* Macros + Micronutrients */}
          <div className="rounded-xl bg-white border border-warm-border p-4 space-y-2">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <h4 className="text-xs font-bold uppercase tracking-wide text-muted-grey">
                Estimated Nutrition (calculated from reference food table)
              </h4>
              <span className="text-[11px] text-muted-grey">IFCT 2017 / USDA FDC</span>
            </div>
            <div className="grid grid-cols-2 sm:grid-cols-4 lg:grid-cols-6 gap-2.5 text-center tabular-nums">
              {[
                { label: 'Energy', val: `${Math.round(meal.nutrition.calories_kcal)} kcal` },
                { label: 'Protein', val: `${meal.nutrition.protein_g} g` },
                { label: 'Carbs', val: `${meal.nutrition.carbs_g} g` },
                { label: 'Fat', val: `${meal.nutrition.fat_g} g` },
                { label: 'Fibre', val: `${meal.nutrition.fiber_g} g` },
                { label: 'Calcium', val: `${Math.round(meal.nutrition.calcium_mg || 0)} mg` },
                { label: 'Iron', val: `${(meal.nutrition.iron_mg || 0).toFixed(1)} mg` },
                { label: 'Sodium', val: `${Math.round(meal.nutrition.sodium_mg || 0)} mg` },
                { label: 'Potassium', val: `${Math.round(meal.nutrition.potassium_mg || 0)} mg` },
                { label: 'Vitamin C', val: `${(meal.nutrition.vitamin_c_mg || 0).toFixed(1)} mg` },
                { label: 'Vitamin D', val: `${(meal.nutrition.vitamin_d_mcg || 0).toFixed(1)} mcg` },
              ].map((m, idx) => (
                <div key={m.label} className={`rounded-lg bg-soft-cream/65 px-2.5 py-2 ${idx === 0 ? 'col-span-2 sm:col-span-1 lg:col-span-2 bg-light-mint/70 border border-mint-border/70' : ''}`}>
                  <div className="text-[10px] font-semibold text-muted-grey uppercase">{m.label}</div>
                  <div className="text-xs font-bold text-charcoal mt-0.5">{m.val}</div>
                </div>
              ))}
            </div>
          </div>

          <div className="grid grid-cols-1 md:grid-cols-2 gap-4 text-xs">
            {meal.allergen_warnings.length > 0 && (
              <div className="rounded-xl bg-[#FBF6EC] border border-[#EBD8B4] p-3.5 text-[#6A4811]">
                <strong className="block mb-1">Allergy & Notice Tags</strong>
                {meal.allergen_warnings.join(' · ')}
              </div>
            )}
            {meal.suitable_alternatives.length > 0 && (
              <div className="rounded-xl bg-white border border-warm-border p-3.5 text-charcoal">
                <strong className="block mb-1 text-deep-teal">Suitable Ideas</strong>
                {meal.suitable_alternatives.join(' · ')}
              </div>
            )}
          </div>
        </div>
      )}
    </article>
  );
};

export const NutritionHub: React.FC = () => {
  const { pushToast } = useToast();
  const [tab, setTab] = useState<NutritionTab>('overview');
  const [dash, setDash] = useState<NutritionDashboardData | null>(null);
  const [versions, setVersions] = useState<MealPlanVersionSummary[]>([]);
  const [inspectedPlan, setInspectedPlan] = useState<MealPlanData | null>(null);
  const [selectedDayIdx, setSelectedDayIdx] = useState(0);
  const [loading, setLoading] = useState(true);
  const [generating, setGenerating] = useState(false);
  const [savingProfile, setSavingProfile] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [lastFallbackNotice, setLastFallbackNotice] = useState<string | null>(null);

  const loadAll = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const [d, v] = await Promise.all([
        apiRequest<NutritionDashboardData>('/nutrition/dashboard'),
        apiRequest<MealPlanVersionSummary[]>('/nutrition/plans/versions'),
      ]);
      setDash(d);
      setVersions(v);
    } catch (err: any) {
      setError(err?.message || 'Unable to load Nutrition & Meal Planner.');
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    loadAll();
  }, [loadAll]);

  const handleSaveProfile = async (payload: Record<string, any>) => {
    setSavingProfile(true);
    try {
      await apiRequest('/nutrition/profile', {
        method: 'PUT',
        body: JSON.stringify(payload),
      });
      pushToast('success', 'Nutrition profile saved. Your texture & safety checks updated.');
      await loadAll();
      setTab('overview');
    } catch (err: any) {
      pushToast('error', err?.message || 'Could not save nutrition profile.');
    } finally {
      setSavingProfile(false);
    }
  };

  const handleGenerate = async (scope: 'daily' | 'weekly') => {
    setGenerating(true);
    setError(null);
    setLastFallbackNotice(null);
    try {
      const res = await apiRequest<{ plan: MealPlanData; fallback_notice: string | null }>(
        '/nutrition/plans/generate',
        {
          method: 'POST',
          body: JSON.stringify({ plan_scope: scope, use_ai_fallback_composer: true }),
        },
      );
      setInspectedPlan(null);
      if (res.fallback_notice) setLastFallbackNotice(res.fallback_notice);
      pushToast(
        'success',
        scope === 'weekly'
          ? `7-day plan v${res.plan.version_number} saved and validated.`
          : `Daily plan v${res.plan.version_number} saved and validated.`,
      );
      await loadAll();
      setTab(scope);
      setSelectedDayIdx(0);
    } catch (err: any) {
      const msg = typeof err?.message === 'string' ? err.message : 'Unable to generate meal plan.';
      setError(msg);
      pushToast('error', msg);
    } finally {
      setGenerating(false);
    }
  };

  const handleRegenerate = async (planId: string, dayIndex?: number) => {
    setGenerating(true);
    setError(null);
    try {
      const res = await apiRequest<{ plan: MealPlanData; fallback_notice: string | null }>(
        `/nutrition/plans/${planId}/regenerate`,
        {
          method: 'POST',
          body: JSON.stringify({
            day_index: typeof dayIndex === 'number' ? dayIndex : null,
            use_ai_fallback_composer: true,
          }),
        },
      );
      setInspectedPlan(null);
      if (res.fallback_notice) setLastFallbackNotice(res.fallback_notice);
      pushToast(
        'success',
        typeof dayIndex === 'number'
          ? `Regenerated Day ${dayIndex + 1} in v${res.plan.version_number}. Other 6 days preserved.`
          : `Created new plan version v${res.plan.version_number}. Previous version preserved.`,
      );
      await loadAll();
    } catch (err: any) {
      pushToast('error', err?.message || 'Unable to regenerate plan.');
    } finally {
      setGenerating(false);
    }
  };

  const openVersion = async (versionId: string) => {
    try {
      const res = await apiRequest<{ plan: MealPlanData }>(`/nutrition/plans/${versionId}`);
      setInspectedPlan(res.plan);
      setSelectedDayIdx(0);
      setTab(res.plan.plan_scope);
    } catch (err: any) {
      pushToast('error', err?.message || 'Could not load saved plan version.');
    }
  };

  if (loading) {
    return <LoadingSkeleton variant="dashboard" />;
  }

  if (!dash) {
    return (
      <div className="space-y-4">
        <PageHeading title="Nutrition & Meal Planner" description="Eat Comfortably. Stay Nourished." />
        <AlertBox kind="error">{error || 'Unable to load nutrition dashboard.'}</AlertBox>
        <button type="button" onClick={loadAll} className="d360-btn-primary h-11 px-5 text-sm">
          <RefreshCw className="w-4 h-4" /> Retry
        </button>
      </div>
    );
  }

  const safety = dash.profile.safety_summary;
  const activeDaily =
    inspectedPlan && inspectedPlan.plan_scope === 'daily' ? inspectedPlan : dash.active_daily_plan;
  const activeWeekly =
    inspectedPlan && inspectedPlan.plan_scope === 'weekly' ? inspectedPlan : dash.active_weekly_plan;

  const macroChartData =
    activeDaily?.days?.[0]?.meals.map((m) => ({
      slot: SLOT_LABELS[m.meal_slot]?.split(' ')[0] || m.meal_slot,
      Protein: m.nutrition.protein_g,
      Carbs: m.nutrition.carbs_g,
      Fat: m.nutrition.fat_g,
    })) || [];

  const renderPlanHeader = (plan: MealPlanData, onRegenDay?: (idx: number) => void) => {
    const srcInfo = SOURCE_BADGE[plan.generation_source] || SOURCE_BADGE.validated_composer;
    const revInfo = REVIEW_LABEL[plan.review_status] || REVIEW_LABEL.ai_draft;
    return (
      <div className="space-y-3">
        <div className="d360-card-cream p-4 sm:p-5 flex flex-col lg:flex-row lg:items-center justify-between gap-4">
          <div className="space-y-2">
            <div className="flex flex-wrap items-center gap-2">
              <span className={`px-3 py-1 rounded-full text-[11px] font-bold border ${srcInfo.cls}`}>
                {srcInfo.label}
              </span>
              <span className={`px-3 py-1 rounded-full text-[11px] font-bold border ${revInfo.tone}`}>
                {revInfo.label}
              </span>
              <span className="px-2.5 py-1 rounded-full text-[11px] font-bold bg-white border border-warm-border text-charcoal tabular-nums">
                Version {plan.version_number} {plan.is_active ? '(Active)' : '(Archived)'}
              </span>
            </div>
            <p className="text-xs text-muted-grey leading-relaxed">
              Applied texture ceiling: <strong className="text-charcoal">{plan.max_texture_label}</strong> — {plan.texture_rationale}
            </p>
          </div>
          <div className="flex flex-wrap items-center gap-2 shrink-0">
            {inspectedPlan && (
              <button
                type="button"
                onClick={() => setInspectedPlan(null)}
                className="d360-btn-secondary h-10 px-4 text-xs"
              >
                Back to Active
              </button>
            )}
            {plan.plan_scope === 'weekly' && onRegenDay && (
              <button
                type="button"
                disabled={generating}
                onClick={() => onRegenDay(selectedDayIdx)}
                className="d360-btn-mint h-10 px-4 text-xs"
              >
                <RefreshCw className={`w-3.5 h-3.5 ${generating ? 'animate-spin' : ''}`} />
                Regenerate Day {selectedDayIdx + 1}
              </button>
            )}
            <button
              type="button"
              disabled={generating}
              onClick={() => handleRegenerate(plan.id)}
              className="d360-btn-primary h-10 px-4 text-xs"
            >
              <RefreshCw className={`w-3.5 h-3.5 ${generating ? 'animate-spin' : ''}`} />
              New {plan.plan_scope === 'weekly' ? 'Weekly' : 'Daily'} Version
            </button>
          </div>
        </div>
        <p className="text-[11px] text-muted-grey flex items-start gap-1.5 px-1">
          <Info className="w-3.5 h-3.5 shrink-0 mt-0.5 text-deep-teal" aria-hidden="true" />
          <span>{plan.disclaimer}</span>
        </p>
      </div>
    );
  };

  return (
    <div className="space-y-6">
      <PageHeading
        title="Nutrition & Meal Planner"
        description="Eat Comfortably. Stay Nourished. Personalized meal guidance validated against your denture comfort, allergies, and verified food-composition data."
        badge={
          <span className="inline-flex items-center gap-1.5 px-3 py-1 rounded-full text-xs font-bold bg-light-mint text-deep-teal border border-mint-border">
            <ShieldCheck className="w-3.5 h-3.5" aria-hidden="true" />
            {safety.max_texture_label}
          </span>
        }
        actions={
          <div className="flex flex-wrap gap-2">
            <button
              type="button"
              disabled={generating || dash.food_catalog_count === 0}
              onClick={() => handleGenerate('daily')}
              className="d360-btn-primary h-11 px-4 text-sm"
            >
              <Sparkles className="w-4 h-4" aria-hidden="true" />
              {generating ? 'Validating…' : 'Generate Daily Plan'}
            </button>
            <button
              type="button"
              disabled={generating || dash.food_catalog_count === 0}
              onClick={() => handleGenerate('weekly')}
              className="d360-btn-mint h-11 px-4 text-sm"
            >
              <CalendarDays className="w-4 h-4" aria-hidden="true" />
              Generate Weekly Plan
            </button>
          </div>
        }
      />

      {error && (
        <AlertBox kind="error" onDismiss={() => setError(null)}>
          <div className="flex flex-wrap items-center justify-between gap-2">
            <span>{error}</span>
            <button
              type="button"
              onClick={loadAll}
              className="d360-btn-secondary h-8 px-3 text-xs shrink-0"
            >
              <RefreshCw className="w-3.5 h-3.5" aria-hidden="true" />
              Retry
            </button>
          </div>
        </AlertBox>
      )}

      {lastFallbackNotice && (
        <AlertBox kind="info" onDismiss={() => setLastFallbackNotice(null)}>
          <strong>Transparent Source Notice:</strong> Live Gemini AI was unavailable ({lastFallbackNotice}), so your plan was built dynamically from Denture 360&rsquo;s verified food-composition database using our rule-based safety composer.
        </AlertBox>
      )}

      {dash.food_catalog_count === 0 && (
        <AlertBox kind="error">
          The verified food-composition catalog is not loaded in this database yet. Ask your administrator to run the food catalog seed before generating plans.
        </AlertBox>
      )}

      {safety.requires_clinical_review && (
        <div role="note" className="rounded-2xl border border-[#EACDC8] bg-[#FCEEEC] p-4 space-y-1.5 text-sm text-[#7D2B22]">
          <div className="flex items-center gap-2 font-bold">
            <AlertTriangle className="w-4 h-4 shrink-0" aria-hidden="true" />
            Professional Clinical Review Required
          </div>
          <ul className="list-disc list-inside text-xs leading-relaxed space-y-0.5">
            {safety.safety_flags.map((f, i) => (
              <li key={i}>{f.message}</li>
            ))}
          </ul>
        </div>
      )}

      {/* Accessible Tabs (concise labels on narrow mobile + subtle scroll cue) */}
      <div className="relative">
        <div role="tablist" aria-label="Nutrition & Meal Planner sections" className="dcc-tablist pr-6 sm:pr-0">
          {(
            [
              { id: 'overview', label: 'Overview', shortLabel: 'Overview', icon: Utensils },
              { id: 'daily', label: 'Daily Plan', shortLabel: 'Daily', icon: Sparkles },
              { id: 'weekly', label: 'Weekly Plan', shortLabel: 'Weekly', icon: CalendarDays },
              { id: 'profile', label: 'Nutrition Profile', shortLabel: 'Profile', icon: UserCheck },
            ] as const
          ).map((t) => {
            const Icon = t.icon;
            return (
              <button
                key={t.id}
                type="button"
                role="tab"
                aria-selected={tab === t.id}
                onClick={() => setTab(t.id)}
                className="dcc-tab inline-flex items-center gap-1.5 sm:gap-2 px-3 sm:px-4 text-xs sm:text-sm"
              >
                <Icon className="w-3.5 h-3.5 sm:w-4 sm:h-4 shrink-0" aria-hidden="true" />
                <span className="sm:hidden">{t.shortLabel}</span>
                <span className="hidden sm:inline">{t.label}</span>
              </button>
            );
          })}
        </div>
        <div
          aria-hidden="true"
          className="pointer-events-none absolute inset-y-0 right-0 w-7 bg-gradient-to-l from-warm-ivory to-transparent sm:hidden"
        />
      </div>

      {/* TAB 1: OVERVIEW */}
      {tab === 'overview' && (
        <div role="tabpanel" className="space-y-6">
          {/* Hero Summary Surface */}
          <section className="d360-hero-surface rounded-[24px] p-6 sm:p-7 text-white shadow-hero grid grid-cols-1 lg:grid-cols-12 gap-6 items-center">
            <div className="lg:col-span-7 space-y-3">
              <div className="inline-flex items-center gap-2 px-3 py-1 rounded-full bg-white/15 border border-white/20 text-xs font-semibold text-light-mint">
                <Leaf className="w-3.5 h-3.5" aria-hidden="true" />
                {dash.gemini_configured ? 'Gemini AI + Verified Food DB Active' : 'Verified Food-DB Composer Mode'}
              </div>
              <h2 className="font-display text-2xl sm:text-3xl font-bold leading-tight">
                Nourishment tailored for you, {dash.greeting_name}
              </h2>
              <p className="text-sm text-light-mint/90 leading-relaxed max-w-2xl">
                {safety.texture_rationale}
              </p>
              <div className="flex flex-wrap gap-2 pt-1 text-xs">
                <span className="px-3 py-1 rounded-full bg-white/10 border border-white/20 capitalize">
                  {dash.profile.dietary_pattern.replace('_', ' ')}
                  {dash.profile.jain_preference ? ' · Jain' : ''}
                </span>
                <span className="px-3 py-1 rounded-full bg-white/10 border border-white/20">
                  {safety.blocked_allergens.length > 0
                    ? `Blocking: ${safety.blocked_allergens.join(', ')}`
                    : 'No food allergies flagged'}
                </span>
                <span className="px-3 py-1 rounded-full bg-white/10 border border-white/20 tabular-nums">
                  {dash.food_catalog_count} verified reference foods
                </span>
              </div>
            </div>

            <div className="lg:col-span-5 grid grid-cols-2 gap-3 tabular-nums">
              <div className="rounded-2xl bg-white/10 border border-white/20 p-4">
                <p className="text-xs text-light-mint/80">Estimated Daily Plan</p>
                <p className="font-display text-2xl font-bold mt-1">
                  {activeDaily ? `${Math.round(activeDaily.avg_daily_nutrition.calories_kcal)}` : '—'}
                </p>
                <p className="text-[11px] text-light-mint/80 mt-0.5">kcal / day</p>
              </div>
              <div className="rounded-2xl bg-white/10 border border-white/20 p-4">
                <p className="text-xs text-light-mint/80">Reference Target</p>
                <p className="font-display text-2xl font-bold mt-1">
                  {safety.target_calories_kcal ? `${Math.round(safety.target_calories_kcal)}` : 'Set body info'}
                </p>
                <p className="text-[11px] text-light-mint/80 mt-0.5">
                  {safety.target_protein_g ? `${safety.target_protein_g}g protein est.` : 'Mifflin-St Jeor'}
                </p>
              </div>
              <div className="rounded-2xl bg-white/10 border border-white/20 p-4">
                <p className="text-xs text-light-mint/80">Saved Versions</p>
                <p className="font-display text-2xl font-bold mt-1">{dash.total_plan_versions}</p>
                <p className="text-[11px] text-light-mint/80 mt-0.5">History preserved</p>
              </div>
              <div className="rounded-2xl bg-white/10 border border-white/20 p-4">
                <p className="text-xs text-light-mint/80">
                  {dash.gemini_configured ? 'Daily AI Quota' : 'AI Status'}
                </p>
                <p className={`font-display font-bold mt-1 ${dash.gemini_configured ? 'text-2xl' : 'text-xl leading-8'}`}>
                  {dash.gemini_configured ? `${dash.daily_ai_used}/${dash.daily_ai_limit}` : 'Offline mode'}
                </p>
                <p className="text-[11px] text-light-mint/80 mt-0.5">
                  {dash.gemini_configured ? 'Live generations' : 'Verified DB composer'}
                </p>
              </div>
            </div>
          </section>

          {!dash.profile.onboarding_complete && (
            <div className="d360-mint-surface rounded-[18px] border border-mint-border p-5 flex flex-col sm:flex-row sm:items-center justify-between gap-4">
              <div>
                <h3 className="font-display text-base font-bold text-charcoal">
                  Finish your progressive Nutrition Profile
                </h3>
                <p className="text-sm text-muted-grey mt-0.5">
                  Add height, weight, pantry ingredients, and budget so targets and meals match your daily life.
                </p>
              </div>
              <button
                type="button"
                onClick={() => setTab('profile')}
                className="d360-btn-primary h-11 px-5 text-sm shrink-0"
              >
                Open Profile Setup
              </button>
            </div>
          )}

          {/* Dashboard Body Grid */}
          <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
            <div className="lg:col-span-7 space-y-4">
              <div className="flex items-center justify-between">
                <h3 className="font-display text-lg font-bold text-charcoal">Today&rsquo;s Meal Schedule</h3>
                {activeDaily && (
                  <button
                    type="button"
                    onClick={() => setTab('daily')}
                    className="text-xs font-bold text-deep-teal hover:underline"
                  >
                    Full meal details →
                  </button>
                )}
              </div>

              {!activeDaily ? (
                <EmptyState
                  icon={<Utensils className="w-6 h-6" />}
                  title="No daily meal plan generated yet"
                  description="We never show fake placeholder meals. Review your nutrition profile and generate your first safety-validated plan."
                  action={
                    <button
                      type="button"
                      disabled={generating || dash.food_catalog_count === 0}
                      onClick={() => handleGenerate('daily')}
                      className="d360-btn-primary h-11 px-5 text-sm"
                    >
                      <Sparkles className="w-4 h-4" />
                      Generate My First Daily Plan
                    </button>
                  }
                />
              ) : (
                <div className="space-y-3">
                  {activeDaily.days[0]?.meals.map((m) => (
                    <div key={m.id} className="d360-card p-4 flex items-center justify-between gap-4">
                      <div className="min-w-0">
                        <div className="text-[11px] font-bold uppercase tracking-wider text-deep-teal">
                          {SLOT_LABELS[m.meal_slot]}
                        </div>
                        <div className="font-bold text-sm text-charcoal truncate mt-0.5">{m.meal_name}</div>
                        <div className="text-xs text-muted-grey mt-0.5">{m.texture_label} · {m.prep_time_minutes} min</div>
                      </div>
                      <div className="text-right shrink-0 tabular-nums">
                        <div className="font-bold text-sm text-charcoal">{Math.round(m.nutrition.calories_kcal)} kcal</div>
                        <div className="text-[11px] text-muted-grey">{m.nutrition.protein_g}g protein</div>
                      </div>
                    </div>
                  ))}
                </div>
              )}
            </div>

            <div className="lg:col-span-5 space-y-4">
              <h3 className="font-display text-lg font-bold text-charcoal">Macro Breakdown by Meal</h3>
              <div className="d360-card p-5">
                {macroChartData.length === 0 ? (
                  <p className="text-sm text-muted-grey py-12 text-center">
                    Generate a daily plan to visualize estimated protein, carbohydrate, and fat distribution.
                  </p>
                ) : (
                  <div className="h-64 w-full">
                    <ResponsiveContainer width="100%" height="100%">
                      <BarChart data={macroChartData} margin={{ top: 8, right: 8, left: -18, bottom: 0 }}>
                        <CartesianGrid strokeDasharray="3 3" stroke="#E4DFD4" />
                        <XAxis dataKey="slot" tick={{ fontSize: 12, fill: '#526065' }} />
                        <YAxis tick={{ fontSize: 11, fill: '#526065' }} unit="g" />
                        <Tooltip />
                        <Legend wrapperStyle={{ fontSize: 12 }} />
                        <Bar dataKey="Protein" fill="#155E63" radius={[4, 4, 0, 0]} />
                        <Bar dataKey="Carbs" fill="#3D8B78" radius={[4, 4, 0, 0]} />
                        <Bar dataKey="Fat" fill="#C98821" radius={[4, 4, 0, 0]} />
                      </BarChart>
                    </ResponsiveContainer>
                  </div>
                )}
                {safety.target_note && (
                  <p className="text-[11px] text-muted-grey mt-3 leading-relaxed border-t border-warm-border pt-3">
                    {safety.target_note}
                  </p>
                )}
              </div>

              <div className="d360-card-cream p-5 space-y-3">
                <div className="flex items-center justify-between">
                  <h4 className="font-display text-sm font-bold text-charcoal flex items-center gap-2">
                    <History className="w-4 h-4 text-deep-teal" aria-hidden="true" />
                    Recent Plan Versions
                  </h4>
                  <span className="text-xs text-muted-grey tabular-nums">{versions.length} saved</span>
                </div>
                {versions.length === 0 ? (
                  <p className="text-xs text-muted-grey">Previous versions appear here automatically once you generate a plan.</p>
                ) : (
                  <ul className="space-y-2">
                    {versions.slice(0, 4).map((v) => (
                      <li key={v.id}>
                        <button
                          type="button"
                          onClick={() => openVersion(v.id)}
                          className="w-full text-left rounded-xl bg-white border border-warm-border px-3.5 py-2.5 hover:border-deep-teal transition flex items-center justify-between gap-3"
                        >
                          <div className="min-w-0">
                            <div className="text-xs font-bold text-charcoal capitalize">
                              {v.plan_scope} v{v.version_number} {v.is_active ? '· Active' : ''}
                            </div>
                            <div className="text-[11px] text-muted-grey tabular-nums">
                              {formatShortDate(v.plan_date)} · {Math.round(v.avg_daily_calories_kcal)} kcal/day
                            </div>
                          </div>
                          <StatusBadge
                            status={v.review_status === 'needs_clinical_review' ? 'open' : 'active'}
                            label={v.generation_source === 'gemini' ? 'AI' : 'DB Rule'}
                          />
                        </button>
                      </li>
                    ))}
                  </ul>
                )}
              </div>
            </div>
          </div>
        </div>
      )}

      {/* TAB 2: DAILY PLAN */}
      {tab === 'daily' && (
        <div role="tabpanel" className="space-y-5">
          {!activeDaily ? (
            <EmptyState
              icon={<Sparkles className="w-6 h-6" />}
              title="No daily plan yet"
              description="Generate a personalized 5-meal daily plan validated against your denture comfort, allergies, and verified food-composition values."
              action={
                <button
                  type="button"
                  disabled={generating || dash.food_catalog_count === 0}
                  onClick={() => handleGenerate('daily')}
                  className="d360-btn-primary h-11 px-5 text-sm"
                >
                  Generate Daily Plan
                </button>
              }
            />
          ) : (
            <>
              {renderPlanHeader(activeDaily)}
              <div className="space-y-4">
                {activeDaily.days[0]?.meals.map((m, idx) => (
                  <MealDetailCard key={m.id} meal={m} defaultOpen={idx === 0} />
                ))}
              </div>
            </>
          )}
        </div>
      )}

      {/* TAB 3: WEEKLY PLAN */}
      {tab === 'weekly' && (
        <div role="tabpanel" className="space-y-5">
          {!activeWeekly ? (
            <EmptyState
              icon={<CalendarDays className="w-6 h-6" />}
              title="No 7-day meal plan yet"
              description="Create a varied 7-day plan where you can regenerate any individual day while keeping previous versions archived."
              action={
                <button
                  type="button"
                  disabled={generating || dash.food_catalog_count === 0}
                  onClick={() => handleGenerate('weekly')}
                  className="d360-btn-primary h-11 px-5 text-sm"
                >
                  Generate 7-Day Plan
                </button>
              }
            />
          ) : (
            <>
              {renderPlanHeader(activeWeekly, (idx) => handleRegenerate(activeWeekly.id, idx))}

              <div className="grid grid-cols-2 sm:grid-cols-4 lg:grid-cols-7 gap-2.5">
                {activeWeekly.days.map((d) => {
                  const selected = d.day_index === selectedDayIdx;
                  return (
                    <button
                      key={d.day_index}
                      type="button"
                      onClick={() => setSelectedDayIdx(d.day_index)}
                      className={`p-3 rounded-2xl border text-left transition ${
                        selected
                          ? 'bg-deep-teal text-white border-deep-teal shadow-sm'
                          : 'bg-white text-charcoal border-warm-border hover:bg-soft-cream'
                      }`}
                    >
                      <div className={`text-[11px] font-bold uppercase ${selected ? 'text-light-mint' : 'text-muted-grey'}`}>
                        Day {d.day_index + 1}
                      </div>
                      <div className="text-xs font-semibold mt-0.5 tabular-nums">{formatShortDate(d.meal_date)}</div>
                      <div className={`text-xs font-bold mt-2 tabular-nums ${selected ? 'text-white' : 'text-deep-teal'}`}>
                        {Math.round(d.totals.calories_kcal)} kcal
                      </div>
                    </button>
                  );
                })}
              </div>

              {activeWeekly.days[selectedDayIdx] && (
                <div className="space-y-4">
                  <div className="flex flex-wrap items-center justify-between gap-2 px-1">
                    <h3 className="font-display text-lg font-bold text-charcoal">
                      Day {selectedDayIdx + 1} — {formatShortDate(activeWeekly.days[selectedDayIdx].meal_date)}
                    </h3>
                    <div className="inline-flex items-center gap-2 text-xs font-semibold text-deep-teal tabular-nums">
                      <CheckCircle2 className="w-4 h-4" aria-hidden="true" />
                      {Math.round(activeWeekly.days[selectedDayIdx].totals.calories_kcal)} kcal ·{' '}
                      {activeWeekly.days[selectedDayIdx].totals.protein_g}g P ·{' '}
                      {activeWeekly.days[selectedDayIdx].totals.carbs_g}g C ·{' '}
                      {activeWeekly.days[selectedDayIdx].totals.fat_g}g F ·{' '}
                      {activeWeekly.days[selectedDayIdx].totals.fiber_g}g Fibre
                    </div>
                  </div>
                  {activeWeekly.days[selectedDayIdx].meals.map((m, idx) => (
                    <MealDetailCard key={m.id} meal={m} defaultOpen={idx === 0} />
                  ))}
                </div>
              )}
            </>
          )}
        </div>
      )}

      {/* TAB 4: NUTRITION PROFILE */}
      {tab === 'profile' && (
        <div role="tabpanel">
          <NutritionProfileWizard
            profile={dash.profile}
            saving={savingProfile}
            onSave={handleSaveProfile}
          />
        </div>
      )}
    </div>
  );
};
