import React, { useCallback, useEffect, useState } from 'react';
import {
  Sparkles,
  RefreshCw,
  Heart,
  Volume2,
  CheckCircle2,
  BookOpenText,
  Smile,
  Meh,
  Frown,
  CloudRain,
  SunMedium,
  Flame,
  Pencil,
  Trash2,
  Plus,
  ShieldCheck,
  Calendar,
  Award,
  Clock,
  Lock,
  AlertCircle,
} from 'lucide-react';
import {
  ResponsiveContainer,
  BarChart,
  Bar,
  XAxis,
  YAxis,
  Tooltip,
  CartesianGrid,
} from 'recharts';
import { apiRequest, formatDateTime, formatShortDate } from '../../lib/api';
import {
  GratitudeSession,
  PositivityDashboard,
  PositivityGeneratedItem,
  PositivityLang,
  PositivityMood,
  PositivityPreference,
  PositivityProgress,
} from '../../types';
import { EmptyState, LoadingSkeleton, PageHeading, useToast } from '../ui';

type HubTab = 'today' | 'journal' | 'mood' | 'progress';

const LANG_OPTIONS: { code: PositivityLang; label: string }[] = [
  { code: 'en', label: 'English' },
  { code: 'hi', label: 'हिन्दी' },
  { code: 'mr', label: 'मराठी' },
];

const MOOD_OPTIONS: { id: PositivityMood; label: string; icon: React.ComponentType<{ className?: string }> }[] = [
  { id: 'very_happy', label: 'Very Happy', icon: SunMedium },
  { id: 'happy', label: 'Happy', icon: Smile },
  { id: 'okay', label: 'Okay', icon: Meh },
  { id: 'low', label: 'Low', icon: Frown },
  { id: 'stressed', label: 'Stressed', icon: CloudRain },
];

const MOOD_LABELS: Record<string, string> = {
  very_happy: 'Very Happy',
  happy: 'Happy',
  okay: 'Okay',
  low: 'Low',
  stressed: 'Stressed',
  peaceful: 'Peaceful',
  hopeful: 'Hopeful',
  comfortable: 'Comfortable',
  tired: 'Tired',
  tender: 'Tender',
};

const PREFERENCE_OPTIONS: { id: PositivityPreference; label: string }[] = [
  { id: 'encouragement', label: 'Encouragement' },
  { id: 'self_care', label: 'Self-Care' },
  { id: 'confidence', label: 'Confidence' },
  { id: 'denture_adjustment', label: 'Denture Comfort' },
];

function speakText(text: string, lang: PositivityLang) {
  if (typeof window === 'undefined' || !('speechSynthesis' in window) || !text) return;
  try {
    window.speechSynthesis.cancel();
    const utt = new SpeechSynthesisUtterance(text);
    utt.lang = lang === 'hi' ? 'hi-IN' : lang === 'mr' ? 'mr-IN' : 'en-IN';
    utt.rate = 0.9;
    window.speechSynthesis.speak(utt);
  } catch {
    // speech synthesis unsupported or blocked
  }
}

function todayIso(): string {
  return new Date().toISOString().slice(0, 10);
}

interface DailyPositivityHubProps {
  initialLanguage?: PositivityLang;
  onThoughtUpdated?: (text: string) => void;
}

export const DailyPositivityHub: React.FC<DailyPositivityHubProps> = ({
  initialLanguage = 'en',
  onThoughtUpdated,
}) => {
  const { pushToast } = useToast();
  const [tab, setTab] = useState<HubTab>('today');
  const [language, setLanguage] = useState<PositivityLang>(initialLanguage);
  const [preference, setPreference] = useState<PositivityPreference>('encouragement');
  const [dashboard, setDashboard] = useState<PositivityDashboard | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const [refreshingType, setRefreshingType] = useState<string | null>(null);
  const [completingId, setCompletingId] = useState<string | null>(null);

  // Mood state
  const [moodDays, setMoodDays] = useState<7 | 30>(7);
  const [moodData, setMoodData] = useState<{ total: number; distribution: { mood: string; count: number }[]; entries: any[] } | null>(null);
  const [selectedMood, setSelectedMood] = useState<PositivityMood | null>(null);
  const [moodNote, setMoodNote] = useState('');
  const [savingMood, setSavingMood] = useState(false);
  const [moodSafetyNotice, setMoodSafetyNotice] = useState<string | null>(null);

  // Journal state
  const [journalDate, setJournalDate] = useState<string>(todayIso());
  const [journalFilterDate, setJournalFilterDate] = useState<string>('');
  const [journalSessions, setJournalSessions] = useState<GratitudeSession[]>([]);
  const [journalInputs, setJournalInputs] = useState<string[]>(['', '', '']);
  const [savingJournal, setSavingJournal] = useState(false);
  const [editingEntryId, setEditingEntryId] = useState<string | null>(null);
  const [editingText, setEditingText] = useState('');

  // Saved & Progress state
  const [favorites, setFavorites] = useState<PositivityGeneratedItem[]>([]);
  const [completedChallenges, setCompletedChallenges] = useState<PositivityGeneratedItem[]>([]);
  const [historyItems, setHistoryItems] = useState<PositivityGeneratedItem[]>([]);
  const [progress, setProgress] = useState<PositivityProgress | null>(null);

  const loadDashboard = useCallback(async (lang: PositivityLang) => {
    setLoading(true);
    setError(null);
    try {
      const res = await apiRequest<PositivityDashboard>(`/daily-positivity/dashboard?language=${lang}`);
      setDashboard(res);
      setProgress(res.progress);
      if (res.today_thought?.content_text && onThoughtUpdated) {
        onThoughtUpdated(res.today_thought.content_text);
      }
    } catch (err: any) {
      setError(err.message || 'Unable to load Daily Positivity right now.');
    } finally {
      setLoading(false);
    }
  }, [onThoughtUpdated]);

  const loadJournal = useCallback(async (dateFilter = '') => {
    try {
      const qs = dateFilter ? `?session_date=${encodeURIComponent(dateFilter)}` : '';
      const res = await apiRequest<GratitudeSession[]>(`/daily-positivity/journal${qs}`);
      setJournalSessions(res);
    } catch (err: any) {
      pushToast('error', err.message || 'Unable to load gratitude journal.');
    }
  }, [pushToast]);

  const loadMoods = useCallback(async (days: 7 | 30) => {
    try {
      const res = await apiRequest<any>(`/daily-positivity/moods?days=${days}`);
      setMoodData(res);
    } catch (err: any) {
      pushToast('error', err.message || 'Unable to load mood history.');
    }
  }, [pushToast]);

  const loadProgressTab = useCallback(async () => {
    try {
      const [favs, done, hist, prog] = await Promise.all([
        apiRequest<PositivityGeneratedItem[]>('/daily-positivity/favorites'),
        apiRequest<PositivityGeneratedItem[]>('/daily-positivity/challenges/completed'),
        apiRequest<PositivityGeneratedItem[]>('/daily-positivity/history?limit=20'),
        apiRequest<PositivityProgress>('/daily-positivity/progress'),
      ]);
      setFavorites(favs);
      setCompletedChallenges(done);
      setHistoryItems(hist);
      setProgress(prog);
    } catch (err: any) {
      pushToast('error', err.message || 'Unable to load progress details.');
    }
  }, [pushToast]);

  useEffect(() => {
    loadDashboard(language);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [language]);

  useEffect(() => {
    if (tab === 'journal') loadJournal(journalFilterDate);
    if (tab === 'mood') loadMoods(moodDays);
    if (tab === 'progress') loadProgressTab();
  }, [tab, journalFilterDate, moodDays, loadJournal, loadMoods, loadProgressTab]);

  const handleGenerate = async (contentType: 'thought' | 'challenge' | 'gratitude_prompt' | 'affirmation') => {
    setRefreshingType(contentType);
    try {
      const res = await apiRequest<{
        item: PositivityGeneratedItem;
        daily_refresh_used: number;
        daily_refresh_limit: number;
      }>('/daily-positivity/generate', {
        method: 'POST',
        body: JSON.stringify({
          content_type: contentType,
          language,
          mood: selectedMood || (dashboard?.latest_mood?.mood && ['very_happy', 'happy', 'okay', 'low', 'stressed'].includes(dashboard.latest_mood.mood) ? dashboard.latest_mood.mood : undefined),
          preference,
          refresh: true,
        }),
      });
      setDashboard((prev) => {
        if (!prev) return prev;
        const next = {
          ...prev,
          daily_refresh_used: res.daily_refresh_used,
          daily_refresh_limit: res.daily_refresh_limit,
        };
        if (contentType === 'thought') next.today_thought = res.item;
        if (contentType === 'challenge') next.today_challenge = res.item;
        if (contentType === 'gratitude_prompt') next.gratitude_prompt = res.item;
        if (contentType === 'affirmation') next.today_affirmation = res.item;
        return next;
      });
      if (contentType === 'thought' && onThoughtUpdated) {
        onThoughtUpdated(res.item.content_text);
      }
      pushToast('success', res.item.source === 'gemini' ? 'Fresh reflection created.' : 'Showing a gentle curated reflection.');
    } catch (err: any) {
      pushToast('error', err.message || 'Could not generate a new reflection right now.');
    } finally {
      setRefreshingType(null);
    }
  };

  const handleToggleFavorite = async (item: PositivityGeneratedItem) => {
    try {
      const res = await apiRequest<{ id: string; is_favorite: boolean }>(
        `/daily-positivity/thoughts/${item.id}/favorite`,
        { method: 'POST' },
      );
      setDashboard((prev) => {
        if (!prev) return prev;
        const patch = (it: PositivityGeneratedItem) => (it.id === item.id ? { ...it, is_favorite: res.is_favorite } : it);
        return {
          ...prev,
          today_thought: patch(prev.today_thought),
          today_affirmation: patch(prev.today_affirmation),
        };
      });
      pushToast('success', res.is_favorite ? 'Saved to your favourites.' : 'Removed from favourites.');
      if (tab === 'progress') loadProgressTab();
      else loadDashboard(language);
    } catch (err: any) {
      pushToast('error', err.message || 'Unable to update favourite.');
    }
  };

  const handleCompleteChallenge = async (item: PositivityGeneratedItem) => {
    setCompletingId(item.id);
    try {
      const res = await apiRequest<{ id: string; is_completed: boolean; already_completed: boolean; completed_at: string }>(
        `/daily-positivity/challenges/${item.id}/complete`,
        { method: 'POST' },
      );
      setDashboard((prev) =>
        prev
          ? {
              ...prev,
              today_challenge: {
                ...prev.today_challenge,
                is_completed: true,
                completed_at: res.completed_at,
              },
            }
          : prev,
      );
      pushToast(
        'success',
        res.already_completed ? 'Already marked complete — well done!' : 'Challenge completed! Lovely steady care.',
      );
      const prog = await apiRequest<PositivityProgress>('/daily-positivity/progress');
      setProgress(prog);
      if (tab === 'progress') loadProgressTab();
    } catch (err: any) {
      pushToast('error', err.message || 'Could not record completion.');
    } finally {
      setCompletingId(null);
    }
  };

  const handleLogMood = async (mood: PositivityMood, includeNote = false) => {
    setSavingMood(true);
    setMoodSafetyNotice(null);
    try {
      const res = await apiRequest<any>('/daily-positivity/moods', {
        method: 'POST',
        body: JSON.stringify({
          mood,
          note: includeNote && moodNote.trim() ? moodNote.trim() : undefined,
        }),
      });
      setSelectedMood(mood);
      if (includeNote) setMoodNote('');
      if (res.safety_notice) setMoodSafetyNotice(res.safety_notice);
      setDashboard((prev) =>
        prev ? { ...prev, latest_mood: res } : prev,
      );
      pushToast('success', `Reflection recorded as ${MOOD_LABELS[mood]}.`);
      const prog = await apiRequest<PositivityProgress>('/daily-positivity/progress');
      setProgress(prog);
      if (tab === 'mood') loadMoods(moodDays);
    } catch (err: any) {
      pushToast('error', err.message || 'Could not save mood reflection.');
    } finally {
      setSavingMood(false);
    }
  };

  const handleSaveJournal = async (e: React.FormEvent) => {
    e.preventDefault();
    const cleaned = journalInputs.map((s) => s.trim()).filter(Boolean);
    if (!cleaned.length) {
      pushToast('error', 'Write at least one thing you are grateful for.');
      return;
    }
    setSavingJournal(true);
    try {
      await apiRequest('/daily-positivity/journal', {
        method: 'POST',
        body: JSON.stringify({
          session_date: journalDate,
          prompt_text: dashboard?.gratitude_prompt?.content_text || undefined,
          entries: cleaned,
        }),
      });
      setJournalInputs(['', '', '']);
      pushToast('success', 'Saved privately to your gratitude journal.');
      await loadJournal(journalFilterDate);
      const prog = await apiRequest<PositivityProgress>('/daily-positivity/progress');
      setProgress(prog);
    } catch (err: any) {
      pushToast('error', err.message || 'Could not save gratitude entries.');
    } finally {
      setSavingJournal(false);
    }
  };

  const handleSaveEditEntry = async (entryId: string) => {
    if (!editingText.trim()) return;
    try {
      await apiRequest(`/daily-positivity/journal/${entryId}`, {
        method: 'PUT',
        body: JSON.stringify({ entry_text: editingText.trim() }),
      });
      setEditingEntryId(null);
      setEditingText('');
      pushToast('success', 'Journal entry updated.');
      loadJournal(journalFilterDate);
    } catch (err: any) {
      pushToast('error', err.message || 'Could not update entry.');
    }
  };

  const handleDeleteEntry = async (entryId: string) => {
    try {
      await apiRequest(`/daily-positivity/journal/${entryId}`, { method: 'DELETE' });
      pushToast('success', 'Journal entry removed.');
      await loadJournal(journalFilterDate);
      const prog = await apiRequest<PositivityProgress>('/daily-positivity/progress');
      setProgress(prog);
    } catch (err: any) {
      pushToast('error', err.message || 'Could not remove entry.');
    }
  };

  if (loading && !dashboard) {
    return (
      <div className="space-y-6">
        <PageHeading
          title="Daily Positivity"
          description="Your calm, private space for daily encouragement, small wins, and quiet reflection."
        />
        <LoadingSkeleton lines={4} />
      </div>
    );
  }

  if (error || !dashboard) {
    return (
      <div className="space-y-6">
        <PageHeading
          title="Daily Positivity"
          description="Your calm, private space for daily encouragement, small wins, and quiet reflection."
        />
        <div className="d360-card p-8 text-center space-y-4">
          <AlertCircle className="w-8 h-8 text-[#8E352A] mx-auto" />
          <p className="text-sm text-charcoal">{error || 'Unable to load Daily Positivity.'}</p>
          <button type="button" onClick={() => loadDashboard(language)} className="d360-btn-primary px-5 py-2.5 text-sm">
            Try Again
          </button>
        </div>
      </div>
    );
  }

  const currentStats = progress || dashboard.progress;

  return (
    <div className="space-y-6">
      {/* Header + Language Selector */}
      <div className="flex flex-col md:flex-row md:items-end justify-between gap-4">
        <PageHeading
          title={`Welcome, ${dashboard.greeting_name}`}
          description="A calm, personal space for encouragement, gentle daily challenges, mood reflection, and private gratitude journaling."
        />
        <div className="flex flex-wrap items-center gap-2">
          <div className="inline-flex p-1 rounded-full bg-white border border-warm-border shadow-sm" role="group" aria-label="Language selection">
            {LANG_OPTIONS.map((opt) => (
              <button
                key={opt.code}
                type="button"
                onClick={() => setLanguage(opt.code)}
                className={`px-3.5 py-1.5 rounded-full text-xs font-bold transition ${
                  language === opt.code ? 'bg-deep-teal text-white' : 'text-charcoal hover:bg-soft-cream'
                }`}
              >
                {opt.label}
              </button>
            ))}
          </div>
        </div>
      </div>

      {/* Sub-navigation tabs */}
      <div className="flex flex-wrap gap-2 border-b border-warm-border pb-3">
        {[
          { id: 'today' as HubTab, label: 'Today', icon: Sparkles },
          { id: 'journal' as HubTab, label: 'Gratitude Journal', icon: BookOpenText },
          { id: 'mood' as HubTab, label: 'Mood Check-in', icon: Smile },
          { id: 'progress' as HubTab, label: 'Saved & Progress', icon: Award },
        ].map((t) => {
          const Icon = t.icon;
          const active = tab === t.id;
          return (
            <button
              key={t.id}
              type="button"
              onClick={() => setTab(t.id)}
              className={`inline-flex items-center gap-2 px-4 py-2 rounded-xl text-sm font-semibold transition ${
                active
                  ? 'bg-deep-teal text-white shadow-sm'
                  : 'bg-white border border-warm-border text-charcoal hover:bg-light-mint/50'
              }`}
            >
              <Icon className="w-4 h-4" aria-hidden="true" />
              {t.label}
            </button>
          );
        })}
      </div>

      {/* TAB 1: TODAY */}
      {tab === 'today' && (
        <div className="space-y-6">
          {/* Calm Featured Thought of the Moment */}
          <section className="rounded-[26px] d360-mint-surface border border-mint-border p-7 sm:p-10 shadow-card space-y-6">
            <div className="flex flex-wrap items-center justify-between gap-3">
              <span className="inline-flex items-center gap-2 px-3 py-1 rounded-full bg-white border border-mint-border text-xs font-bold text-deep-teal">
                <Sparkles className="w-3.5 h-3.5" aria-hidden="true" />
                Thought of the Moment
              </span>
              <span className="text-xs text-muted-grey tabular-nums">
                {new Date().toLocaleDateString('en-IN', { weekday: 'long', day: 'numeric', month: 'long' })}
              </span>
            </div>

            <p className="font-display text-2xl sm:text-3xl font-semibold text-charcoal leading-[1.32] max-w-3xl">
              “{dashboard.today_thought.content_text}”
            </p>

            {/* Theme Preference Selector */}
            <div className="flex flex-wrap items-center gap-2">
              <span className="text-xs font-semibold text-muted-grey mr-1">Focus:</span>
              {PREFERENCE_OPTIONS.map((p) => (
                <button
                  key={p.id}
                  type="button"
                  onClick={() => setPreference(p.id)}
                  className={`px-3 py-1 rounded-full text-xs font-semibold border transition ${
                    preference === p.id
                      ? 'bg-dark-forest text-white border-dark-forest'
                      : 'bg-white/80 border-mint-border text-charcoal hover:bg-white'
                  }`}
                >
                  {p.label}
                </button>
              ))}
            </div>

            <div className="flex flex-wrap items-center gap-3 pt-1">
              <button
                type="button"
                onClick={() => speakText(dashboard.today_thought.content_text, language)}
                className="d360-btn-primary px-5 py-2.5 text-sm"
              >
                <Volume2 className="w-4 h-4" /> Listen Aloud
              </button>
              <button
                type="button"
                onClick={() => handleToggleFavorite(dashboard.today_thought)}
                className="d360-btn-secondary px-5 py-2.5 text-sm text-deep-teal border-mint-border"
              >
                <Heart className={`w-4 h-4 ${dashboard.today_thought.is_favorite ? 'fill-deep-teal' : ''}`} />
                {dashboard.today_thought.is_favorite ? 'Saved' : 'Save Favourite'}
              </button>
              <button
                type="button"
                disabled={refreshingType === 'thought'}
                onClick={() => handleGenerate('thought')}
                className="d360-btn-secondary px-4 py-2.5 text-sm"
              >
                <RefreshCw className={`w-4 h-4 ${refreshingType === 'thought' ? 'animate-spin' : ''}`} />
                Another Thought
              </button>
            </div>
          </section>

          {/* Two Balanced Columns: Challenge + Quick Mood / Affirmation */}
          <div className="grid grid-cols-1 lg:grid-cols-12 gap-6 items-start">
            {/* Daily Positive Challenge */}
            <section className="lg:col-span-7 d360-card p-6 sm:p-7 space-y-4">
              <div className="flex items-start justify-between gap-3">
                <div>
                  <span className="text-xs font-bold uppercase tracking-wide text-emerald">Today’s Gentle Challenge</span>
                  <h2 className="font-display text-xl font-bold text-charcoal mt-1">
                    {dashboard.today_challenge.challenge_title || 'A Small Step Today'}
                  </h2>
                </div>
                {dashboard.today_challenge.challenge_category && (
                  <span className="px-2.5 py-1 rounded-full bg-soft-cream border border-warm-border text-[11px] font-semibold capitalize text-charcoal shrink-0">
                    {dashboard.today_challenge.challenge_category.replace('_', ' ')}
                  </span>
                )}
              </div>

              <p className="text-sm sm:text-base text-muted-grey leading-relaxed">
                {dashboard.today_challenge.content_text}
              </p>

              <div className="flex flex-wrap items-center gap-3 pt-2">
                {dashboard.today_challenge.is_completed ? (
                  <span className="inline-flex items-center gap-2 px-4 py-2.5 rounded-xl bg-light-mint border border-mint-border text-sm font-bold text-deep-teal">
                    <CheckCircle2 className="w-4 h-4" />
                    Completed today
                  </span>
                ) : (
                  <button
                    type="button"
                    disabled={completingId === dashboard.today_challenge.id}
                    onClick={() => handleCompleteChallenge(dashboard.today_challenge)}
                    className="d360-btn-primary px-5 py-2.5 text-sm"
                  >
                    <CheckCircle2 className="w-4 h-4" />
                    Mark Completed
                  </button>
                )}
                <button
                  type="button"
                  disabled={refreshingType === 'challenge'}
                  onClick={() => handleGenerate('challenge')}
                  className="d360-btn-secondary px-4 py-2.5 text-sm"
                >
                  <RefreshCw className={`w-4 h-4 ${refreshingType === 'challenge' ? 'animate-spin' : ''}`} />
                  Another Challenge
                </button>
              </div>
            </section>

            {/* Encouraging Affirmation + Gratitude Shortcut */}
            <section className="lg:col-span-5 d360-card-cream p-6 space-y-4">
              <div className="flex items-center justify-between gap-2">
                <span className="text-xs font-bold text-deep-teal">Quiet Affirmation</span>
                <button
                  type="button"
                  disabled={refreshingType === 'affirmation'}
                  onClick={() => handleGenerate('affirmation')}
                  aria-label="Refresh affirmation"
                  className="text-xs font-semibold text-deep-teal hover:underline inline-flex items-center gap-1"
                >
                  <RefreshCw className={`w-3.5 h-3.5 ${refreshingType === 'affirmation' ? 'animate-spin' : ''}`} />
                  New
                </button>
              </div>
              <p className="font-display text-lg font-medium text-charcoal leading-snug">
                “{dashboard.today_affirmation.content_text}”
              </p>
              <div className="pt-2 border-t border-warm-border flex flex-wrap items-center justify-between gap-2">
                <button
                  type="button"
                  onClick={() => handleToggleFavorite(dashboard.today_affirmation)}
                  className="inline-flex items-center gap-1.5 text-xs font-semibold text-deep-teal hover:underline"
                >
                  <Heart className={`w-3.5 h-3.5 ${dashboard.today_affirmation.is_favorite ? 'fill-deep-teal' : ''}`} />
                  {dashboard.today_affirmation.is_favorite ? 'Saved' : 'Save affirmation'}
                </button>
                <button
                  type="button"
                  onClick={() => setTab('journal')}
                  className="d360-btn-mint px-3.5 py-2 text-xs font-bold"
                >
                  <BookOpenText className="w-3.5 h-3.5" />
                  Open Gratitude Journal
                </button>
              </div>
            </section>
          </div>

          {/* Mood Quick Check-in + Compact Progress Strip */}
          <div className="grid grid-cols-1 lg:grid-cols-12 gap-6 items-start">
            <section className="lg:col-span-7 d360-card p-6 space-y-4">
              <div className="flex items-center justify-between gap-2">
                <h2 className="font-display text-base font-bold text-charcoal">How are you feeling today?</h2>
                <button type="button" onClick={() => setTab('mood')} className="text-xs font-semibold text-deep-teal hover:underline">
                  View history
                </button>
              </div>
              <div className="flex flex-wrap gap-2.5">
                {MOOD_OPTIONS.map((m) => {
                  const Icon = m.icon;
                  const active = (selectedMood || dashboard.latest_mood?.mood) === m.id;
                  return (
                    <button
                      key={m.id}
                      type="button"
                      disabled={savingMood}
                      onClick={() => handleLogMood(m.id, false)}
                      className={`inline-flex items-center gap-2 px-4 py-2.5 rounded-full text-sm font-semibold border transition ${
                        active
                          ? 'bg-deep-teal text-white border-deep-teal'
                          : 'bg-white border-warm-border text-charcoal hover:border-deep-teal hover:bg-light-mint/40'
                      }`}
                    >
                      <Icon className="w-4 h-4" aria-hidden="true" />
                      {m.label}
                    </button>
                  );
                })}
              </div>
              <p className="text-[11px] text-muted-grey flex items-center gap-1.5">
                <Lock className="w-3.5 h-3.5 shrink-0" />
                Private reflection only — never shared automatically with doctors or caregivers.
              </p>
            </section>

            {/* Personal Progress Snapshot */}
            <section className="lg:col-span-5 d360-hero-surface rounded-[22px] p-6 text-white space-y-4">
              <div className="flex items-center justify-between">
                <h2 className="font-display text-base font-bold text-white">Your Progress</h2>
                <button type="button" onClick={() => setTab('progress')} className="text-xs font-semibold text-light-mint hover:underline">
                  Details
                </button>
              </div>
              <div className="grid grid-cols-3 gap-3 text-center">
                <div className="rounded-xl bg-white/[0.1] p-3">
                  <div className="font-display text-2xl font-bold tabular-nums">{currentStats.completed_challenges}</div>
                  <div className="text-[11px] text-light-mint/90 mt-0.5">Challenges</div>
                </div>
                <div className="rounded-xl bg-white/[0.1] p-3">
                  <div className="font-display text-2xl font-bold tabular-nums">{currentStats.journal_entries}</div>
                  <div className="text-[11px] text-light-mint/90 mt-0.5">Journal Notes</div>
                </div>
                <div className="rounded-xl bg-white/[0.1] p-3">
                  <div className="font-display text-2xl font-bold tabular-nums flex items-center justify-center gap-1">
                    <Flame className="w-4 h-4 text-light-mint" />
                    {currentStats.current_streak_days}
                  </div>
                  <div className="text-[11px] text-light-mint/90 mt-0.5">Active Days</div>
                </div>
              </div>
              <p className="text-xs text-light-mint/85">
                Every gentle check-in counts — rest whenever you need and return anytime.
              </p>
            </section>
          </div>

          {/* Saved Favourite Thoughts Preview */}
          {dashboard.saved_preview.length > 0 && (
            <section className="space-y-3">
              <div className="flex items-center justify-between">
                <h2 className="font-display text-base font-bold text-charcoal">Saved Favourite Thoughts</h2>
                <button type="button" onClick={() => setTab('progress')} className="text-xs font-semibold text-deep-teal hover:underline">
                  See all ({currentStats.saved_thoughts})
                </button>
              </div>
              <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                {dashboard.saved_preview.slice(0, 2).map((fav) => (
                  <article key={fav.id} className="d360-card p-5 space-y-2">
                    <p className="font-display text-base font-medium text-charcoal leading-snug">“{fav.content_text}”</p>
                    <p className="text-[11px] text-muted-grey capitalize">{fav.content_type.replace('_', ' ')} · {formatShortDate(fav.created_at)}</p>
                  </article>
                ))}
              </div>
            </section>
          )}
        </div>
      )}

      {/* TAB 2: GRATITUDE JOURNAL */}
      {tab === 'journal' && (
        <div className="grid grid-cols-1 lg:grid-cols-12 gap-6 items-start">
          <form onSubmit={handleSaveJournal} className="lg:col-span-5 d360-card p-6 space-y-4">
            <div className="space-y-1">
              <div className="flex items-center justify-between gap-2">
                <h2 className="font-display text-lg font-bold text-charcoal">Private Gratitude Journal</h2>
                <span className="inline-flex items-center gap-1 text-[11px] font-semibold text-deep-teal bg-light-mint px-2.5 py-0.5 rounded-full">
                  <Lock className="w-3 h-3" /> Private
                </span>
              </div>
              <p className="text-xs text-muted-grey">
                Only you can see these reflections. They are never sent to Gemini, doctors, or caregivers.
              </p>
            </div>

            <div className="rounded-xl d360-mint-surface border border-mint-border p-4 space-y-2">
              <div className="flex items-center justify-between gap-2">
                <span className="text-[11px] font-bold text-deep-teal uppercase tracking-wide">Reflection Prompt</span>
                <button
                  type="button"
                  disabled={refreshingType === 'gratitude_prompt'}
                  onClick={() => handleGenerate('gratitude_prompt')}
                  className="text-xs font-semibold text-deep-teal hover:underline inline-flex items-center gap-1"
                >
                  <RefreshCw className={`w-3 h-3 ${refreshingType === 'gratitude_prompt' ? 'animate-spin' : ''}`} />
                  New prompt
                </button>
              </div>
              <p className="text-sm font-medium text-charcoal leading-relaxed">
                {dashboard.gratitude_prompt.content_text}
              </p>
            </div>

            <div>
              <label htmlFor="journal-date" className="block text-xs font-bold text-charcoal mb-1">Session Date</label>
              <input
                id="journal-date"
                type="date"
                value={journalDate}
                onChange={(e) => setJournalDate(e.target.value)}
                className="d360-input h-11"
              />
            </div>

            <div className="space-y-3">
              {[0, 1, 2].map((idx) => (
                <div key={idx}>
                  <label htmlFor={`gratitude-${idx}`} className="block text-xs font-semibold text-muted-grey mb-1">
                    Gratitude Note {idx + 1} {idx > 0 ? '(optional)' : ''}
                  </label>
                  <textarea
                    id={`gratitude-${idx}`}
                    rows={2}
                    maxLength={800}
                    value={journalInputs[idx]}
                    onChange={(e) =>
                      setJournalInputs((prev) => prev.map((val, i) => (i === idx ? e.target.value : val)))
                    }
                    placeholder="Something small that brought calm or warmth today..."
                    className="d360-input py-2.5 text-sm resize-none"
                  />
                </div>
              ))}
            </div>

            <button type="submit" disabled={savingJournal} className="d360-btn-primary w-full py-3 text-sm">
              <Plus className="w-4 h-4" />
              {savingJournal ? 'Saving...' : 'Save Journal Session'}
            </button>
          </form>

          <section className="lg:col-span-7 space-y-4">
            <div className="flex flex-wrap items-center justify-between gap-3">
              <h2 className="font-display text-lg font-bold text-charcoal">Journal Timeline</h2>
              <div className="flex items-center gap-2">
                <input
                  type="date"
                  aria-label="Filter journal by date"
                  value={journalFilterDate}
                  onChange={(e) => setJournalFilterDate(e.target.value)}
                  className="d360-input h-9 text-xs py-1"
                />
                {journalFilterDate && (
                  <button
                    type="button"
                    onClick={() => setJournalFilterDate('')}
                    className="text-xs font-semibold text-deep-teal hover:underline"
                  >
                    Clear
                  </button>
                )}
              </div>
            </div>

            {journalSessions.length === 0 ? (
              <EmptyState
                icon={<BookOpenText className="w-5 h-5" />}
                title="No journal entries yet"
                description="Write one to three small moments you appreciate today. Every entry stays completely private to your account."
              />
            ) : (
              <div className="space-y-4">
                {journalSessions.map((session) => (
                  <article key={session.session_date} className="d360-card p-5 space-y-3">
                    <div className="flex items-center gap-2 text-xs font-bold text-deep-teal">
                      <Calendar className="w-3.5 h-3.5" />
                      {formatShortDate(session.session_date)}
                      <span className="text-muted-grey font-medium">({session.entries.length}/3 entries)</span>
                    </div>
                    <div className="space-y-2.5">
                      {session.entries.map((entry) => (
                        <div key={entry.id} className="rounded-xl bg-warm-ivory border border-warm-border p-3.5">
                          {editingEntryId === entry.id ? (
                            <div className="space-y-2">
                              <textarea
                                rows={2}
                                maxLength={800}
                                value={editingText}
                                onChange={(e) => setEditingText(e.target.value)}
                                className="d360-input text-sm py-2"
                              />
                              <div className="flex gap-2">
                                <button
                                  type="button"
                                  onClick={() => handleSaveEditEntry(entry.id)}
                                  className="d360-btn-primary px-3 py-1.5 text-xs"
                                >
                                  Save
                                </button>
                                <button
                                  type="button"
                                  onClick={() => {
                                    setEditingEntryId(null);
                                    setEditingText('');
                                  }}
                                  className="d360-btn-secondary px-3 py-1.5 text-xs"
                                >
                                  Cancel
                                </button>
                              </div>
                            </div>
                          ) : (
                            <div className="flex items-start justify-between gap-3">
                              <div className="min-w-0">
                                <p className="text-sm text-charcoal leading-relaxed whitespace-pre-wrap">{entry.entry_text}</p>
                                <p className="text-[11px] text-muted-grey mt-1 tabular-nums">
                                  Updated {formatDateTime(entry.updated_at)}
                                </p>
                              </div>
                              <div className="flex items-center gap-1.5 shrink-0">
                                <button
                                  type="button"
                                  aria-label="Edit journal entry"
                                  onClick={() => {
                                    setEditingEntryId(entry.id);
                                    setEditingText(entry.entry_text);
                                  }}
                                  className="p-1.5 rounded-lg border border-warm-border bg-white text-charcoal hover:bg-soft-cream"
                                >
                                  <Pencil className="w-3.5 h-3.5" />
                                </button>
                                <button
                                  type="button"
                                  aria-label="Delete journal entry"
                                  onClick={() => handleDeleteEntry(entry.id)}
                                  className="p-1.5 rounded-lg border border-[#EACDC8] bg-[#FCEEEC] text-[#8E352A] hover:bg-[#f7deda]"
                                >
                                  <Trash2 className="w-3.5 h-3.5" />
                                </button>
                              </div>
                            </div>
                          )}
                        </div>
                      ))}
                    </div>
                  </article>
                ))}
              </div>
            )}
          </section>
        </div>
      )}

      {/* TAB 3: MOOD CHECK-IN */}
      {tab === 'mood' && (
        <div className="space-y-6">
          <div className="grid grid-cols-1 lg:grid-cols-12 gap-6 items-start">
            <section className="lg:col-span-6 d360-card p-6 space-y-4">
              <div className="space-y-1">
                <h2 className="font-display text-lg font-bold text-charcoal">Mood Reflection Check-in</h2>
                <p className="text-xs text-muted-grey">
                  For personal reflection only — does not diagnose any condition and stays private to your account.
                </p>
              </div>
              <div className="flex flex-wrap gap-2.5">
                {MOOD_OPTIONS.map((m) => {
                  const Icon = m.icon;
                  const active = selectedMood === m.id;
                  return (
                    <button
                      key={m.id}
                      type="button"
                      onClick={() => setSelectedMood(m.id)}
                      className={`inline-flex items-center gap-2 px-4 py-2.5 rounded-full text-sm font-semibold border transition ${
                        active
                          ? 'bg-deep-teal text-white border-deep-teal'
                          : 'bg-white border-warm-border text-charcoal hover:border-deep-teal'
                      }`}
                    >
                      <Icon className="w-4 h-4" />
                      {m.label}
                    </button>
                  );
                })}
              </div>
              <div>
                <label htmlFor="mood-note" className="block text-xs font-bold text-charcoal mb-1">
                  Optional personal note (private)
                </label>
                <textarea
                  id="mood-note"
                  rows={3}
                  maxLength={300}
                  value={moodNote}
                  onChange={(e) => setMoodNote(e.target.value)}
                  placeholder="Add a brief reflection if you would like..."
                  className="d360-input py-2.5 text-sm resize-none"
                />
              </div>
              <button
                type="button"
                disabled={savingMood || !selectedMood}
                onClick={() => selectedMood && handleLogMood(selectedMood, true)}
                className="d360-btn-primary px-6 py-3 text-sm disabled:opacity-50"
              >
                {savingMood ? 'Saving...' : 'Save Mood Check-in'}
              </button>
              {moodSafetyNotice && (
                <div className="rounded-xl bg-[#FBF6EC] border border-[#EBD8B4] p-4 text-xs text-[#6A4811] flex items-start gap-2.5">
                  <ShieldCheck className="w-4 h-4 shrink-0 mt-0.5" />
                  <span>{moodSafetyNotice}</span>
                </div>
              )}
            </section>

            <section className="lg:col-span-6 d360-card p-6 space-y-4">
              <div className="flex items-center justify-between gap-2">
                <h2 className="font-display text-lg font-bold text-charcoal">Mood Overview</h2>
                <div className="inline-flex p-0.5 rounded-xl bg-soft-cream border border-warm-border">
                  {([7, 30] as const).map((d) => (
                    <button
                      key={d}
                      type="button"
                      onClick={() => setMoodDays(d)}
                      className={`px-3 py-1 rounded-lg text-xs font-bold transition ${
                        moodDays === d ? 'bg-deep-teal text-white' : 'text-charcoal'
                      }`}
                    >
                      {d} Days
                    </button>
                  ))}
                </div>
              </div>
              {moodData && moodData.total > 0 ? (
                <div className="h-[220px] w-full">
                  <ResponsiveContainer width="100%" height="100%">
                    <BarChart data={moodData.distribution.map((d) => ({ ...d, label: MOOD_LABELS[d.mood] || d.mood }))}>
                      <CartesianGrid strokeDasharray="3 3" stroke="#E5E1D8" vertical={false} />
                      <XAxis dataKey="label" tick={{ fill: '#253238', fontSize: 11 }} axisLine={false} tickLine={false} />
                      <YAxis allowDecimals={false} tick={{ fill: '#899497', fontSize: 11 }} axisLine={false} tickLine={false} />
                      <Tooltip />
                      <Bar dataKey="count" fill="#155E63" radius={[8, 8, 0, 0]} isAnimationActive={false} />
                    </BarChart>
                  </ResponsiveContainer>
                </div>
              ) : (
                <EmptyState
                  icon={<Smile className="w-5 h-5" />}
                  title="No mood check-ins recorded yet"
                  description="Select how you feel today to start your gentle reflection history."
                />
              )}
            </section>
          </div>

          {moodData && moodData.entries.length > 0 && (
            <section className="space-y-3">
              <h2 className="font-display text-base font-bold text-charcoal">Recent Check-ins</h2>
              <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
                {moodData.entries.slice(0, 12).map((entry) => (
                  <article key={entry.id} className="d360-card p-4 space-y-1.5">
                    <div className="flex items-center justify-between gap-2">
                      <span className="px-2.5 py-0.5 rounded-full bg-light-mint border border-mint-border text-xs font-bold text-deep-teal">
                        {MOOD_LABELS[entry.mood] || entry.mood}
                      </span>
                      <span className="text-[11px] text-muted-grey tabular-nums">{formatShortDate(entry.log_date)}</span>
                    </div>
                    {entry.note && <p className="text-xs text-charcoal leading-relaxed pt-1">{entry.note}</p>}
                  </article>
                ))}
              </div>
            </section>
          )}
        </div>
      )}

      {/* TAB 4: SAVED & PROGRESS */}
      {tab === 'progress' && (
        <div className="space-y-6">
          <div className="grid grid-cols-2 md:grid-cols-4 gap-4">
            {[
              { label: 'Completed Challenges', value: currentStats.completed_challenges, tone: 'bg-light-mint border-mint-border' },
              { label: 'Journal Entries', value: currentStats.journal_entries, tone: 'bg-white border-warm-border' },
              { label: 'Saved Thoughts', value: currentStats.saved_thoughts, tone: 'bg-soft-cream border-warm-border' },
              { label: 'Active Streak (Days)', value: currentStats.current_streak_days, tone: 'bg-white border-warm-border' },
            ].map((stat) => (
              <div key={stat.label} className={`rounded-2xl border p-5 shadow-card ${stat.tone}`}>
                <div className="font-display text-3xl font-bold text-charcoal tabular-nums">{stat.value}</div>
                <div className="text-xs font-medium text-muted-grey mt-1">{stat.label}</div>
              </div>
            ))}
          </div>

          <div className="grid grid-cols-1 lg:grid-cols-2 gap-6 items-start">
            <section className="space-y-3">
              <h2 className="font-display text-base font-bold text-charcoal">Saved Favourite Thoughts</h2>
              {favorites.length === 0 ? (
                <EmptyState
                  icon={<Heart className="w-5 h-5" />}
                  title="No saved thoughts yet"
                  description="Tap Save Favourite on any thought or affirmation to revisit it here."
                />
              ) : (
                <div className="space-y-3">
                  {favorites.map((fav) => (
                    <article key={fav.id} className="d360-card p-5 flex items-start justify-between gap-3">
                      <div>
                        <p className="font-display text-base font-medium text-charcoal leading-snug">“{fav.content_text}”</p>
                        <p className="text-[11px] text-muted-grey mt-1 capitalize">
                          {fav.content_type.replace('_', ' ')} · {fav.language.toUpperCase()} · {formatShortDate(fav.created_at)}
                        </p>
                      </div>
                      <button
                        type="button"
                        onClick={() => handleToggleFavorite(fav)}
                        aria-label="Remove from saved thoughts"
                        className="p-2 rounded-lg text-deep-teal hover:bg-light-mint"
                      >
                        <Heart className="w-4 h-4 fill-deep-teal" />
                      </button>
                    </article>
                  ))}
                </div>
              )}
            </section>

            <section className="space-y-3">
              <h2 className="font-display text-base font-bold text-charcoal">Completed Challenges</h2>
              {completedChallenges.length === 0 ? (
                <EmptyState
                  icon={<CheckCircle2 className="w-5 h-5" />}
                  title="No completed challenges yet"
                  description="Complete a small, gentle daily challenge whenever you feel ready."
                />
              ) : (
                <div className="space-y-3">
                  {completedChallenges.map((c) => (
                    <article key={c.id} className="d360-card p-5 space-y-1.5">
                      <div className="flex items-center justify-between gap-2">
                        <h3 className="font-bold text-sm text-charcoal">{c.challenge_title || 'Daily Challenge'}</h3>
                        <span className="inline-flex items-center gap-1 text-[11px] font-bold text-emerald">
                          <CheckCircle2 className="w-3.5 h-3.5" /> Done
                        </span>
                      </div>
                      <p className="text-xs text-muted-grey leading-relaxed">{c.content_text}</p>
                      {c.completed_at && (
                        <p className="text-[11px] text-subtle-grey flex items-center gap-1 tabular-nums">
                          <Clock className="w-3 h-3" /> {formatDateTime(c.completed_at)}
                        </p>
                      )}
                    </article>
                  ))}
                </div>
              )}
            </section>
          </div>

          {historyItems.length > 0 && (
            <section className="space-y-3">
              <h2 className="font-display text-base font-bold text-charcoal">Recent Reflections History</h2>
              <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
                {historyItems.slice(0, 8).map((h) => (
                  <div key={h.id} className="rounded-xl bg-white border border-warm-border p-4 text-xs space-y-1">
                    <div className="flex items-center justify-between text-[11px] text-muted-grey">
                      <span className="font-bold text-deep-teal capitalize">{h.content_type.replace('_', ' ')}</span>
                      <span className="tabular-nums">{formatShortDate(h.created_at)}</span>
                    </div>
                    <p className="text-charcoal leading-relaxed">{h.content_text}</p>
                  </div>
                ))}
              </div>
            </section>
          )}
        </div>
      )}

      {/* Subtle Non-Clinical Disclaimer */}
      <footer className="rounded-2xl bg-soft-cream border border-warm-border px-5 py-3.5 flex items-center gap-3 text-xs text-muted-grey">
        <ShieldCheck className="w-4 h-4 text-deep-teal shrink-0" />
        <span>
          <strong className="text-charcoal">Wellness Note:</strong> {dashboard.disclaimer}
        </span>
      </footer>
    </div>
  );
};
