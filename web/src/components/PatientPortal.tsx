import React, { useEffect, useMemo, useState } from 'react';
import {
  Home,
  CheckSquare,
  Moon,
  Calendar,
  QrCode,
  Radio,
  Sun,
  MessageSquareWarning,
  BookOpen,
  PlayCircle,
  History,
  Box,
  Users,
  Volume2,
  Heart,
  Printer,
  Copy,
  Check,
  RefreshCw,
  Stethoscope,
  UserCog,
  Plus,
  BellRing,
  ShieldCheck,
  ArrowRight,
  Clock,
  Sparkles,
  Smile,
  Feather,
  Coffee,
  CloudMoon,
  Activity,
  FileCheck2,
  Award,
  CheckCircle2,
  Droplets,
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
import { QRCodeSVG } from 'qrcode.react';
import { apiRequest, formatDateTime, formatShortDate, formatTime12h } from '../lib/api';
import { DoctorSummary, EducationItem, PatientProfile } from '../types';
import { DentureStudio } from './denture3d/DentureStudio';
import { NavItem, PortalShell } from './PortalShell';
import { RfidTrackingPanel } from './RfidTrackingPanel';
import { VideoLearningHub } from './video/VideoLearningHub';
import {
  AlertBox,
  EmptyState,
  LoadingSkeleton,
  ModalDialog,
  PageHeading,
  ProgressRing,
  StatusBadge,
  ToggleSwitch,
  UserAvatar,
  useToast,
} from './ui';

type PatientSection =
  | 'home'
  | 'hygiene'
  | 'bedtime'
  | 'appointments'
  | 'denture'
  | 'qr'
  | 'rfid'
  | 'positivity'
  | 'discomfort'
  | 'caregivers'
  | 'history'
  | 'videos'
  | 'learn'
  | 'profile';

function computeLocalReminder(hhmm: string, minsBefore: number): string {
  if (!hhmm || !hhmm.includes(':')) return '--:--';
  const [h, m] = hhmm.split(':').map(Number);
  const total = (((h * 60 + m - minsBefore) % 1440) + 1440) % 1440;
  return `${String(Math.floor(total / 60)).padStart(2, '0')}:${String(total % 60).padStart(2, '0')}`;
}

function timeUntilLabel(hhmm?: string | null): string {
  if (!hhmm || !hhmm.includes(':')) return '—';
  const [h, m] = hhmm.split(':').map(Number);
  const now = new Date();
  const target = new Date();
  target.setHours(h, m, 0, 0);
  if (target.getTime() <= now.getTime()) {
    target.setDate(target.getDate() + 1);
  }
  const diffMin = Math.round((target.getTime() - now.getTime()) / 60000);
  const hrs = Math.floor(diffMin / 60);
  const mins = diffMin % 60;
  return `${String(hrs).padStart(2, '0')}h ${String(mins).padStart(2, '0')}m`;
}

function tomorrowIso(): string {
  const d = new Date();
  d.setDate(d.getDate() + 1);
  return d.toISOString().slice(0, 10);
}

const PERIOD_ORDER = ['morning', 'afternoon', 'evening', 'bedtime'] as const;

export const PatientPortal: React.FC = () => {
  const { pushToast } = useToast();
  const [section, setSection] = useState<PatientSection>('home');
  const [profile, setProfile] = useState<PatientProfile | null>(null);
  const [tasksData, setTasksData] = useState<any>(null);
  const [activity7d, setActivity7d] = useState<any>(null);
  const [sleep, setSleep] = useState<any>(null);
  const [reminders, setReminders] = useState<any[]>([]);
  const [appointments, setAppointments] = useState<any[]>([]);
  const [doctors, setDoctors] = useState<DoctorSummary[]>([]);
  const [qrInfo, setQrInfo] = useState<any>(null);
  const [positivity, setPositivity] = useState<any>(null);
  const [history, setHistory] = useState<any[]>([]);
  const [historyFilter, setHistoryFilter] = useState<string>('all');
  const [caregivers, setCaregivers] = useState<any[]>([]);
  const [education, setEducation] = useState<EducationItem[]>([]);
  const [eduLangFilter, setEduLangFilter] = useState<string>('all');
  const [discomfortLogs, setDiscomfortLogs] = useState<any[]>([]);
  const [loading, setLoading] = useState(true);
  const [feedback, setFeedback] = useState<{ kind: 'success' | 'error'; msg: string } | null>(null);

  // Forms
  const [bedtimeForm, setBedtimeForm] = useState({
    bedtime: '22:00',
    reminder_minutes_before: 30,
    voice_language: 'en',
    voice_enabled: true,
    alarm_sound: 'gentle_chime',
  });
  const [posLang, setPosLang] = useState<'en' | 'hi' | 'mr'>('en');
  const [newDenture, setNewDenture] = useState({
    label: '',
    denture_type: 'complete',
    arch: 'both',
    material: 'Heat-cured PMMA acrylic',
    clasp_details: '',
  });
  const [newTaskTitle, setNewTaskTitle] = useState('');
  const [newTaskPeriod, setNewTaskPeriod] = useState<'morning' | 'afternoon' | 'evening' | 'bedtime'>('afternoon');

  const [apptForm, setApptForm] = useState({
    doctor_id: '',
    appointment_date: tomorrowIso(),
    slot_time: '10:00',
    reason: '',
  });
  const [availableSlots, setAvailableSlots] = useState<any[]>([]);
  const [cancelTarget, setCancelTarget] = useState<any | null>(null);
  const [rescheduleTarget, setRescheduleTarget] = useState<any | null>(null);
  const [rescheduleDate, setRescheduleDate] = useState(tomorrowIso());
  const [rescheduleSlot, setRescheduleSlot] = useState('10:00');
  const [rescheduleSlots, setRescheduleSlots] = useState<any[]>([]);
  const [copiedQr, setCopiedQr] = useState(false);
  const [copiedConsent, setCopiedConsent] = useState(false);

  const [discForm, setDiscForm] = useState({
    location: 'Upper gum border',
    symptom_type: 'soreness',
    severity: 2,
    description: '',
  });
  const [profileForm, setProfileForm] = useState<any>({});

  const notify = (kind: 'success' | 'error', msg: string) => {
    setFeedback({ kind, msg });
    pushToast(kind, msg);
  };

  const loadAll = async () => {
    setLoading(true);
    try {
      const p = await apiRequest<PatientProfile>('/patients/me');
      setProfile(p);
      setPosLang(p.preferred_language || 'en');
      setProfileForm({
        full_name: p.full_name,
        phone: p.phone || '',
        preferred_language: p.preferred_language,
        emergency_contact_name: p.emergency_contact_name || '',
        emergency_contact_phone: p.emergency_contact_phone || '',
        emergency_contact_relation: p.emergency_contact_relation || '',
        allergies: p.allergies || '',
        medications: p.medications || '',
        assigned_doctor_id: p.assigned_doctor_id || '',
        memory_support_mode: p.memory_support_mode,
        voice_guidance_enabled: p.voice_guidance_enabled,
      });

      const [t, act, s, r, a, d, q, pos, h, c, edu, disc] = await Promise.all([
        apiRequest('/tasks/today'),
        apiRequest(`/patients/${p.id}/activity?days=7`).catch(() => null),
        apiRequest('/sleep-schedule'),
        apiRequest<any[]>('/reminders'),
        apiRequest<any[]>('/appointments'),
        apiRequest<DoctorSummary[]>('/doctors?verified_only=true'),
        apiRequest('/qr/my-token'),
        apiRequest('/positivity/today'),
        apiRequest<any[]>(`/patients/${p.id}/history`),
        apiRequest<any[]>('/patients/me/caregivers'),
        apiRequest<EducationItem[]>('/education'),
        apiRequest<any[]>(`/patients/${p.id}/discomfort`),
      ]);
      setTasksData(t);
      setActivity7d(act);
      setSleep(s);
      setBedtimeForm({
        bedtime: s.bedtime,
        reminder_minutes_before: s.reminder_minutes_before,
        voice_language: s.voice_language,
        voice_enabled: s.voice_enabled,
        alarm_sound: s.alarm_sound || 'gentle_chime',
      });
      setReminders(r);
      setAppointments(a);
      setDoctors(d);
      if (d.length > 0 && !apptForm.doctor_id) setApptForm((f) => ({ ...f, doctor_id: d[0].id }));
      setQrInfo(q);
      setPositivity(pos);
      setHistory(h);
      setCaregivers(c);
      setEducation(edu);
      setDiscomfortLogs(disc);
    } catch (err: any) {
      notify('error', err.message);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadAll();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  useEffect(() => {
    if (apptForm.doctor_id && apptForm.appointment_date) {
      apiRequest(`/doctors/${apptForm.doctor_id}/slots?date=${apptForm.appointment_date}`)
        .then((res) => {
          const slots = res.slots || [];
          setAvailableSlots(slots);
          const firstOpen = slots.find((s: any) => s.available);
          if (firstOpen) {
            setApptForm((prev) =>
              slots.some((s: any) => s.time === prev.slot_time && s.available)
                ? prev
                : { ...prev, slot_time: firstOpen.time },
            );
          }
        })
        .catch(() => setAvailableSlots([]));
    }
  }, [apptForm.doctor_id, apptForm.appointment_date]);

  useEffect(() => {
    if (rescheduleTarget?.doctor_id && rescheduleDate) {
      apiRequest(`/doctors/${rescheduleTarget.doctor_id}/slots?date=${rescheduleDate}`)
        .then((res) => setRescheduleSlots(res.slots || []))
        .catch(() => setRescheduleSlots([]));
    }
  }, [rescheduleTarget, rescheduleDate]);

  const speakText = (text: string, lang: string) => {
    if (!('speechSynthesis' in window)) {
      pushToast('info', 'Voice playback is not supported in this browser.');
      return;
    }
    window.speechSynthesis.cancel();
    const u = new SpeechSynthesisUtterance(text);
    u.lang = lang === 'hi' ? 'hi-IN' : lang === 'mr' ? 'mr-IN' : 'en-IN';
    u.rate = 0.92;
    window.speechSynthesis.speak(u);
    pushToast('info', 'Playing gentle voice guidance.');
  };

  const toggleTask = async (taskId: string, statusVal: string) => {
    try {
      const res = await apiRequest(`/tasks/${taskId}/complete`, {
        method: 'POST',
        body: JSON.stringify({ status: statusVal }),
      });
      notify('success', res.encouragement);
      const [t, act] = await Promise.all([
        apiRequest('/tasks/today'),
        profile ? apiRequest(`/patients/${profile.id}/activity?days=7`).catch(() => null) : Promise.resolve(null),
      ]);
      setTasksData(t);
      if (act) setActivity7d(act);
    } catch (err: any) {
      notify('error', err.message);
    }
  };

  const addCustomTask = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!newTaskTitle.trim()) return;
    try {
      await apiRequest('/tasks', {
        method: 'POST',
        body: JSON.stringify({
          title: newTaskTitle.trim(),
          instructions: 'Personal daily denture care step added by patient.',
          routine_period: newTaskPeriod,
          scheduled_time:
            newTaskPeriod === 'morning'
              ? '09:00'
              : newTaskPeriod === 'afternoon'
              ? '14:00'
              : newTaskPeriod === 'evening'
              ? '20:00'
              : '21:30',
        }),
      });
      setNewTaskTitle('');
      notify('success', 'Added to your daily checklist.');
      setTasksData(await apiRequest('/tasks/today'));
    } catch (err: any) {
      notify('error', err.message);
    }
  };

  const saveSleepSchedule = async (e: React.FormEvent) => {
    e.preventDefault();
    try {
      const res = await apiRequest('/sleep-schedule', { method: 'PUT', body: JSON.stringify(bedtimeForm) });
      setSleep(res);
      setReminders(await apiRequest<any[]>('/reminders'));
      notify('success', `Bedtime saved! Daily reminder rescheduled for ${formatTime12h(res.calculated_reminder_time)}.`);
    } catch (err: any) {
      notify('error', err.message);
    }
  };

  const actOnReminder = async (id: string, action: 'confirm' | 'snooze' | 'trigger' | 'mark_unconfirmed') => {
    try {
      await apiRequest(`/reminders/${id}/action`, { method: 'POST', body: JSON.stringify({ action }) });
      setReminders(await apiRequest<any[]>('/reminders'));
      notify(
        'success',
        action === 'confirm'
          ? 'Thank you for confirming your bedtime denture routine.'
          : action === 'snooze'
          ? 'Reminder snoozed gently for 10 minutes.'
          : action === 'trigger'
          ? 'Preview alarm triggered and logged to your Notification Centre.'
          : 'Marked as not confirmed — a gentle check-in alert was sent to authorized caregivers.',
      );
    } catch (err: any) {
      notify('error', err.message);
    }
  };

  const bookAppointment = async (e: React.FormEvent) => {
    e.preventDefault();
    setFeedback(null);
    try {
      await apiRequest('/appointments', { method: 'POST', body: JSON.stringify(apptForm) });
      setApptForm({ ...apptForm, reason: '' });
      notify('success', 'Appointment booked successfully.');
      setAppointments(await apiRequest<any[]>('/appointments'));
      const res = await apiRequest(`/doctors/${apptForm.doctor_id}/slots?date=${apptForm.appointment_date}`);
      setAvailableSlots(res.slots || []);
    } catch (err: any) {
      notify('error', err.message);
    }
  };

  const confirmCancelAppointment = async () => {
    if (!cancelTarget) return;
    try {
      await apiRequest(`/appointments/${cancelTarget.id}`, { method: 'DELETE' });
      setCancelTarget(null);
      notify('success', 'Appointment cancelled and time slot released.');
      setAppointments(await apiRequest<any[]>('/appointments'));
    } catch (err: any) {
      notify('error', err.message);
    }
  };

  const submitReschedule = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!rescheduleTarget) return;
    try {
      await apiRequest(`/appointments/${rescheduleTarget.id}`, {
        method: 'PUT',
        body: JSON.stringify({
          appointment_date: rescheduleDate,
          slot_time: rescheduleSlot,
          status: 'rescheduled',
        }),
      });
      setRescheduleTarget(null);
      notify('success', 'Appointment rescheduled successfully.');
      setAppointments(await apiRequest<any[]>('/appointments'));
    } catch (err: any) {
      notify('error', err.message);
    }
  };

  const toggleMemoryMode = async () => {
    if (!profile) return;
    try {
      const updated = await apiRequest<PatientProfile>('/patients/me', {
        method: 'PUT',
        body: JSON.stringify({ memory_support_mode: !profile.memory_support_mode }),
      });
      setProfile(updated);
      pushToast(
        'success',
        updated.memory_support_mode ? 'Simplified memory-support mode enabled.' : 'Standard layout enabled.',
      );
    } catch (err: any) {
      notify('error', err.message);
    }
  };

  const copyValue = async (text: string, onDone: () => void, label: string) => {
    try {
      await navigator.clipboard.writeText(text);
    } catch {
      const ta = document.createElement('textarea');
      ta.value = text;
      document.body.appendChild(ta);
      ta.select();
      document.execCommand('copy');
      document.body.removeChild(ta);
    }
    onDone();
    pushToast('success', `${label} copied to clipboard.`);
    setTimeout(() => {}, 2500);
  };

  const regenerateQr = async () => {
    try {
      const res = await apiRequest('/qr/generate', { method: 'POST', body: JSON.stringify({}) });
      setQrInfo({ ...res, active: true });
      notify('success', 'New secure QR credential issued. Previous tokens were revoked.');
    } catch (err: any) {
      notify('error', err.message);
    }
  };

  const revokeQr = async () => {
    try {
      await apiRequest('/qr/revoke', { method: 'POST', body: JSON.stringify({ reason: 'Revoked by patient' }) });
      setQrInfo({ active: false, token: null });
      notify('success', 'Active QR code revoked. Dentists can no longer scan it.');
    } catch (err: any) {
      notify('error', err.message);
    }
  };

  const handleCaregiverStatus = async (linkId: string, status: 'approved' | 'revoked') => {
    try {
      await apiRequest(`/caregivers/links/${linkId}`, { method: 'PUT', body: JSON.stringify({ status }) });
      setCaregivers(await apiRequest<any[]>('/patients/me/caregivers'));
      notify('success', `Caregiver access ${status}.`);
    } catch (err: any) {
      notify('error', err.message);
    }
  };

  const saveProfile = async (e: React.FormEvent) => {
    e.preventDefault();
    try {
      const payload = { ...profileForm };
      if (!payload.assigned_doctor_id) delete payload.assigned_doctor_id;
      const updated = await apiRequest<PatientProfile>('/patients/me', { method: 'PUT', body: JSON.stringify(payload) });
      setProfile(updated);
      setHistory(await apiRequest<any[]>(`/patients/${updated.id}/history`));
      notify('success', 'Profile updated. A snapshot was preserved in your dental history.');
    } catch (err: any) {
      notify('error', err.message);
    }
  };

  const navItems: NavItem[] = [
    { id: 'home', label: 'Today', icon: <Home className="w-4 h-4" /> },
    { id: 'hygiene', label: 'Hygiene Checklist', icon: <CheckSquare className="w-4 h-4" /> },
    { id: 'bedtime', label: 'Bedtime Alarm', icon: <Moon className="w-4 h-4" /> },
    { id: 'appointments', label: 'Appointments', icon: <Calendar className="w-4 h-4" /> },
    { id: 'denture', label: '3D Denture Studio', icon: <Box className="w-4 h-4" /> },
    { id: 'qr', label: 'My QR Code', icon: <QrCode className="w-4 h-4" /> },
    { id: 'rfid', label: 'Find My Denture', icon: <Radio className="w-4 h-4" /> },
    { id: 'positivity', label: 'Daily Positivity', icon: <Sun className="w-4 h-4" /> },
    { id: 'discomfort', label: 'Report Discomfort', icon: <MessageSquareWarning className="w-4 h-4" /> },
    { id: 'caregivers', label: 'Caregivers', icon: <Users className="w-4 h-4" /> },
    { id: 'history', label: 'Dental History', icon: <History className="w-4 h-4" /> },
    { id: 'videos', label: 'Video Learning Hub', icon: <PlayCircle className="w-4 h-4" /> },
    { id: 'learn', label: 'Learning Centre', icon: <BookOpen className="w-4 h-4" /> },
    { id: 'profile', label: 'My Profile', icon: <UserCog className="w-4 h-4" /> },
  ];

  const todayMsgText = positivity?.today
    ? posLang === 'hi'
      ? positivity.today.message_hi
      : posLang === 'mr'
      ? positivity.today.message_mr
      : positivity.today.message_en
    : '';

  const completionPct = tasksData?.total
    ? Math.round(((tasksData.counts?.completed || 0) / tasksData.total) * 100)
    : 0;
  const upcomingAppt = appointments.find((a) => ['requested', 'confirmed', 'rescheduled'].includes(a.status));
  const latestReminder = reminders[0] || null;
  const primaryDenture = profile?.dentures?.[0] || null;

  const groupedTasks = useMemo(() => {
    const groups: Record<string, any[]> = {};
    for (const t of tasksData?.tasks || []) {
      const key = t.routine_period || 'morning';
      if (!groups[key]) groups[key] = [];
      groups[key].push(t);
    }
    return groups;
  }, [tasksData]);

  const weeklyAvg = useMemo(() => {
    const s = activity7d?.series || [];
    if (!s.length) return null;
    const totalDone = s.reduce((acc: number, row: any) => acc + (row.completed || 0), 0);
    const totalAll = s.reduce(
      (acc: number, row: any) =>
        acc + (row.completed || 0) + (row.skipped || 0) + (row.not_confirmed || 0) + (row.not_recorded || 0),
      0,
    );
    return totalAll > 0 ? Math.round((totalDone / totalAll) * 100) : null;
  }, [activity7d]);

  const hour = new Date().getHours();
  const greetingPrefix = hour < 12 ? 'Good morning' : hour < 17 ? 'Good afternoon' : 'Good evening';

  const filteredEdu = eduLangFilter === 'all' ? education : education.filter((e) => e.language === eduLangFilter);
  const filteredHistory =
    historyFilter === 'all' ? history : history.filter((h) => h.record_type === historyFilter);
  const historyTypes = Array.from(new Set(history.map((h) => h.record_type)));

  const activeMoodChoices = [
    { id: 'peaceful', label: 'Peaceful', icon: Feather },
    { id: 'hopeful', label: 'Hopeful', icon: Sparkles },
    { id: 'comfortable', label: 'Comfortable', icon: Smile },
    { id: 'tired', label: 'Tired', icon: CloudMoon },
    { id: 'tender', label: 'Tender', icon: Coffee },
  ];

  const renderTimeline = (items: any[]) =>
    items.length === 0 ? (
      <EmptyState
        icon={<History className="w-5 h-5" />}
        title="No history entries match"
        description="Your dental fittings, adjustments, and profile snapshots are preserved here permanently."
      />
    ) : (
      <ol className="relative space-y-4 before:absolute before:left-[18px] before:top-3 before:bottom-3 before:w-px before:bg-warm-border">
        {items.map((h) => (
          <li key={h.id} className="relative pl-12">
            <span
              className="absolute left-2 top-3 w-5 h-5 rounded-full bg-light-mint border-2 border-deep-teal flex items-center justify-center"
              aria-hidden="true"
            >
              <span className="w-1.5 h-1.5 rounded-full bg-deep-teal" />
            </span>
            <div className="d360-card p-4 sm:p-5">
              <div className="flex flex-col sm:flex-row sm:items-start justify-between gap-2">
                <div className="min-w-0">
                  <h3 className="text-sm sm:text-base font-bold text-charcoal">{h.title}</h3>
                  <p className="text-xs text-muted-grey mt-0.5 capitalize">
                    {(h.record_type || 'record').replace(/_/g, ' ')} · Recorded by {h.recorded_by_name || 'Care Team'}
                  </p>
                </div>
                <span className="text-xs font-medium text-muted-grey bg-soft-cream px-2.5 py-1 rounded-full tabular-nums whitespace-nowrap shrink-0 self-start">
                  {formatDateTime(h.recorded_at)}
                </span>
              </div>
              <p className="mt-2 text-sm text-charcoal/[0.85] leading-relaxed">{h.description}</p>
            </div>
          </li>
        ))}
      </ol>
    );

  return (
    <PortalShell
      portalTitle="Patient Companion"
      portalTheme="patient"
      navItems={navItems}
      activeId={section}
      onSelect={(id) => {
        setSection(id as PatientSection);
        setFeedback(null);
      }}
      extraClassName={profile?.memory_support_mode ? 'alz-mode' : ''}
      sidebarFooterLabel={primaryDenture ? primaryDenture.label : `ID: ${profile?.patient_code || 'Patient'}`}
      headerActions={
        profile && (
          <button
            type="button"
            onClick={toggleMemoryMode}
            className={`px-3.5 py-2 rounded-xl border text-xs font-semibold transition ${
              profile.memory_support_mode
                ? 'bg-deep-teal text-white border-deep-teal'
                : 'bg-white border-warm-border text-charcoal hover:bg-soft-cream'
            }`}
          >
            {profile.memory_support_mode ? 'Simplified Mode: On' : 'Simplified Mode'}
          </button>
        )
      }
    >
      {feedback && (
        <div className="mb-5">
          <AlertBox kind={feedback.kind} onDismiss={() => setFeedback(null)}>{feedback.msg}</AlertBox>
        </div>
      )}

      {loading || !profile ? (
        <LoadingSkeleton variant="dashboard" />
      ) : (
        <>
          {/* 1. PATIENT DASHBOARD — Deep Teal Hero + Live 3D Denture Studio */}
          {section === 'home' && (
            <div className="space-y-6">
              <section className="d360-hero-surface rounded-[28px] p-6 sm:p-8 text-white shadow-hero grid grid-cols-1 lg:grid-cols-12 gap-7 items-center">
                <div className="lg:col-span-7 space-y-5">
                  <div className="flex flex-wrap items-center gap-2">
                    <span className="inline-flex items-center px-3 py-1 rounded-full bg-white/[0.12] border border-white/[0.18] text-xs font-medium text-light-mint">
                      {new Date().toLocaleDateString('en-IN', {
                        weekday: 'long',
                        day: 'numeric',
                        month: 'long',
                        year: 'numeric',
                      })}
                    </span>
                    <button
                      type="button"
                      onClick={toggleMemoryMode}
                      className={`inline-flex items-center gap-1.5 px-3 py-1 rounded-full text-xs font-semibold transition ${
                        profile.memory_support_mode
                          ? 'bg-light-mint text-dark-forest'
                          : 'bg-white/[0.12] border border-white/20 text-white hover:bg-white/20'
                      }`}
                    >
                      <Sparkles className="w-3.5 h-3.5" aria-hidden="true" />
                      {profile.memory_support_mode ? 'Memory Support: On' : 'Enable Memory Support'}
                    </button>
                    {primaryDenture && (
                      <span className="inline-flex items-center gap-1.5 px-3 py-1 rounded-full bg-dark-forest/[0.55] border border-white/15 text-xs font-medium text-light-mint">
                        <span className="w-2 h-2 rounded-full bg-[#8AD4BF]" aria-hidden="true" />
                        {primaryDenture.label}
                      </span>
                    )}
                  </div>

                  <div>
                    <h1 className="font-display text-3xl sm:text-4xl font-bold tracking-tight leading-tight text-white">
                      {greetingPrefix}, {profile.full_name.split(' ')[0]}
                    </h1>
                    <p className="mt-2 text-base text-light-mint/[0.92] leading-relaxed max-w-xl">
                      {completionPct >= 100
                        ? 'Every step in your daily denture routine is complete. Well done today.'
                        : 'Your gentle smile routine is steady today. Take each step calmly at your own pace.'}
                    </p>
                  </div>

                  {/* Care Progress Surface inside Hero */}
                  <div className="rounded-2xl bg-dark-forest/50 border border-white/[0.14] p-4 sm:p-5 flex flex-col sm:flex-row sm:items-center gap-4">
                    <ProgressRing percent={completionPct} size={82} strokeWidth={8} />
                    <div className="flex-1 min-w-0">
                      <div className="flex flex-wrap items-baseline justify-between gap-2">
                        <h2 className="font-display text-base font-bold text-white">Today’s Care Progress</h2>
                        <span className="text-xs font-semibold text-light-mint tabular-nums">
                          {tasksData?.counts?.completed || 0} of {tasksData?.total || 0} steps completed
                        </span>
                      </div>
                      <div
                        className="mt-2.5 h-2.5 rounded-full bg-white/15 overflow-hidden"
                        role="progressbar"
                        aria-valuenow={completionPct}
                        aria-valuemin={0}
                        aria-valuemax={100}
                      >
                        <div
                          className="h-full rounded-full bg-[#8AD4BF] transition-all duration-500"
                          style={{ width: `${completionPct}%` }}
                        />
                      </div>
                      <div className="mt-3 flex flex-wrap items-center justify-between gap-2">
                        <span className="text-xs text-light-mint/[0.85]">
                          Gentle brushing, soaking, and nightly tissue rest.
                        </span>
                        <button
                          type="button"
                          onClick={() => setSection('hygiene')}
                          className="inline-flex items-center gap-1 text-xs font-bold text-white hover:text-light-mint"
                        >
                          Open checklist <ArrowRight className="w-3.5 h-3.5" />
                        </button>
                      </div>
                    </div>
                  </div>

                  {/* Next Appointment + Next Bedtime Alarm compact pair */}
                  <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                    <button
                      type="button"
                      onClick={() => setSection('appointments')}
                      className="rounded-2xl bg-white/10 hover:bg-white/[0.16] border border-white/[0.14] p-4 text-left flex items-start gap-3 transition"
                    >
                      <span className="w-10 h-10 rounded-xl bg-white/[0.14] text-light-mint flex items-center justify-center shrink-0">
                        <Calendar className="w-5 h-5" aria-hidden="true" />
                      </span>
                      <div className="min-w-0">
                        <p className="text-[11px] font-semibold text-light-mint/80 uppercase tracking-wide">
                          Next Appointment
                        </p>
                        <p className="text-sm font-bold text-white truncate mt-0.5">
                          {upcomingAppt ? upcomingAppt.doctor_name : profile.assigned_doctor?.full_name || 'Book a dentist'}
                        </p>
                        <p className="text-xs text-light-mint/[0.85] tabular-nums mt-0.5">
                          {upcomingAppt
                            ? `${formatShortDate(upcomingAppt.appointment_date)}, ${formatTime12h(upcomingAppt.slot_time)}`
                            : 'No upcoming visit scheduled'}
                        </p>
                      </div>
                    </button>

                    <button
                      type="button"
                      onClick={() => setSection('bedtime')}
                      className="rounded-2xl bg-white/10 hover:bg-white/[0.16] border border-white/[0.14] p-4 text-left flex items-start gap-3 transition"
                    >
                      <span className="w-10 h-10 rounded-xl bg-white/[0.14] text-light-mint flex items-center justify-center shrink-0">
                        <Moon className="w-5 h-5" aria-hidden="true" />
                      </span>
                      <div className="min-w-0">
                        <p className="text-[11px] font-semibold text-light-mint/80 uppercase tracking-wide">
                          Next Bedtime Alarm
                        </p>
                        <p className="text-sm font-bold text-white tabular-nums mt-0.5">
                          {formatTime12h(sleep?.calculated_reminder_time)}
                        </p>
                        <p className="text-xs text-light-mint/[0.85] mt-0.5">
                          {sleep?.reminder_minutes_before}m before {formatTime12h(sleep?.bedtime)} sleep time
                        </p>
                      </div>
                    </button>
                  </div>
                </div>

                {/* Live Interactive 3D Denture Centerpiece */}
                <div className="lg:col-span-5">
                  <DentureStudio
                    variant="hero"
                    initialMode={primaryDenture?.denture_type === 'rpd' ? 'rpd' : 'complete'}
                    onOpenFullStudio={() => setSection('denture')}
                  />
                </div>
              </section>

              {/* Soft Mint Daily Dose of Positivity Strip */}
              {positivity?.today && (
                <section className="d360-mint-surface rounded-[20px] border border-mint-border p-5 sm:px-6 flex flex-col lg:flex-row lg:items-center justify-between gap-4 shadow-card">
                  <div className="flex items-start gap-4 min-w-0">
                    <span className="w-11 h-11 rounded-2xl bg-deep-teal text-white flex items-center justify-center shrink-0">
                      <Sun className="w-5 h-5" aria-hidden="true" />
                    </span>
                    <div className="min-w-0">
                      <p className="text-xs font-bold text-deep-teal">Daily Dose of Positivity</p>
                      <p className="mt-1 font-display text-lg font-medium text-charcoal leading-snug">
                        “{todayMsgText}”
                      </p>
                    </div>
                  </div>
                  <div className="flex flex-wrap items-center gap-2.5 shrink-0">
                    <div className="inline-flex p-0.5 rounded-xl bg-white border border-mint-border">
                      {(['en', 'hi', 'mr'] as const).map((l) => (
                        <button
                          key={l}
                          type="button"
                          onClick={() => setPosLang(l)}
                          className={`px-3 py-1.5 rounded-lg text-xs font-bold transition ${
                            posLang === l ? 'bg-deep-teal text-white' : 'text-muted-grey hover:text-charcoal'
                          }`}
                        >
                          {l.toUpperCase()}
                        </button>
                      ))}
                    </div>
                    <button
                      type="button"
                      onClick={() => speakText(todayMsgText, posLang)}
                      className="d360-btn-primary px-4 py-2.5 text-sm"
                    >
                      <Volume2 className="w-4 h-4" />
                      Listen Aloud
                    </button>
                  </div>
                </section>
              )}

              {/* Asymmetric Bento Analytics + Bedtime Countdown */}
              <section className="grid grid-cols-1 lg:grid-cols-12 gap-5 items-stretch">
                <div className="lg:col-span-7 d360-card p-6 flex flex-col justify-between gap-4">
                  <div className="flex flex-wrap items-start justify-between gap-3">
                    <div>
                      <h2 className="font-display text-lg font-bold text-charcoal">Weekly Hygiene Completion</h2>
                      <p className="text-xs text-muted-grey mt-0.5">
                        7-day care consistency from your logged checklist
                      </p>
                    </div>
                    {weeklyAvg !== null && (
                      <span className="inline-flex items-center gap-1.5 px-3 py-1 rounded-full bg-light-mint border border-mint-border text-xs font-bold text-deep-teal tabular-nums">
                        <Activity className="w-3.5 h-3.5" />
                        {weeklyAvg}% Weekly Avg
                      </span>
                    )}
                  </div>

                  {activity7d?.series?.length > 0 ? (
                    <div className="h-[220px] w-full">
                      <ResponsiveContainer width="100%" height="100%">
                        <BarChart data={activity7d.series} barSize={24}>
                          <CartesianGrid strokeDasharray="3 3" stroke="#EFECE5" vertical={false} />
                          <XAxis dataKey="label" tick={{ fill: '#526065', fontSize: 12 }} axisLine={false} tickLine={false} />
                          <YAxis allowDecimals={false} tick={{ fill: '#526065', fontSize: 12 }} axisLine={false} tickLine={false} />
                          <Tooltip contentStyle={{ borderRadius: 12, borderColor: '#E4DFD4', fontSize: 12 }} />
                          <Legend wrapperStyle={{ fontSize: 12 }} />
                          <Bar isAnimationActive={false} dataKey="completed" name="Completed" stackId="a" fill="#155E63" radius={[0, 0, 0, 0]} />
                          <Bar isAnimationActive={false} dataKey="not_confirmed" name="Not confirmed" stackId="a" fill="#D59B38" />
                          <Bar isAnimationActive={false} dataKey="skipped" name="Skipped" stackId="a" fill="#899497" radius={[6, 6, 0, 0]} />
                        </BarChart>
                      </ResponsiveContainer>
                    </div>
                  ) : (
                    <div className="rounded-xl bg-soft-cream/70 border border-warm-border p-8 text-center text-sm text-muted-grey">
                      Complete a checklist step today to begin tracking your 7-day consistency chart.
                    </div>
                  )}

                  <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-1.5 pt-2 border-t border-[#F0ECE3] text-xs">
                    <span className="text-muted-grey">Morning rinse, gentle brushing, soaking & nightly rest</span>
                    <button
                      type="button"
                      onClick={() => setSection('hygiene')}
                      className="font-bold text-deep-teal hover:underline whitespace-nowrap self-start sm:self-auto"
                    >
                      Open routine →
                    </button>
                  </div>
                </div>

                {/* Bedtime Removal Countdown Card */}
                <div className="lg:col-span-5 d360-card p-6 flex flex-col justify-between gap-5">
                  <div className="flex items-start justify-between gap-2">
                    <div className="flex items-center gap-3">
                      <span className="w-10 h-10 rounded-xl bg-light-mint text-deep-teal flex items-center justify-center shrink-0">
                        <Moon className="w-5 h-5" />
                      </span>
                      <div>
                        <h2 className="font-display text-lg font-bold text-charcoal leading-tight">Bedtime Removal</h2>
                        <p className="text-xs text-muted-grey tabular-nums">
                          Scheduled for {formatTime12h(sleep?.calculated_reminder_time)}
                        </p>
                      </div>
                    </div>
                    <StatusBadge status={latestReminder?.status || 'scheduled'} dot />
                  </div>

                  <div className="rounded-2xl bg-soft-cream border border-warm-border p-5 text-center space-y-1.5">
                    <p className="text-[11px] font-bold uppercase tracking-wider text-muted-grey">
                      Time Remaining
                    </p>
                    <p className="font-display text-3xl sm:text-4xl font-bold text-dark-forest tabular-nums">
                      {timeUntilLabel(sleep?.calculated_reminder_time)}
                    </p>
                    <p className="text-xs text-charcoal/80 leading-relaxed max-w-xs mx-auto pt-1">
                      {sleep?.active_message || 'Remove dentures before sleep and soak in cool clean water.'}
                    </p>
                  </div>

                  <div className="grid grid-cols-2 gap-2.5">
                    <button
                      type="button"
                      onClick={() =>
                        latestReminder ? actOnReminder(latestReminder.id, 'confirm') : setSection('bedtime')
                      }
                      className="d360-btn-primary h-11 text-sm"
                    >
                      <CheckCircle2 className="w-4 h-4" />
                      Confirm
                    </button>
                    <button
                      type="button"
                      onClick={() =>
                        latestReminder ? actOnReminder(latestReminder.id, 'trigger') : setSection('bedtime')
                      }
                      className="d360-btn-secondary h-11 text-sm"
                    >
                      <BellRing className="w-4 h-4" />
                      Test Alert
                    </button>
                  </div>
                </div>
              </section>

              {/* Warm Cream Quick Action Strip */}
              <section className="d360-card-cream p-4 sm:p-5">
                <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-3">
                  {[
                    { id: 'qr', title: 'My QR Card', desc: 'Clinic check-in pass', icon: QrCode, tone: 'bg-light-mint text-deep-teal' },
                    { id: 'rfid', title: 'Find My Denture', desc: 'Simulated Phase 1 RFID', icon: Radio, tone: 'bg-light-mint text-emerald' },
                    { id: 'discomfort', title: 'Report Discomfort', desc: 'Alert your dentist', icon: MessageSquareWarning, tone: 'bg-[#FCEEEC] text-[#8E352A]' },
                    { id: 'appointments', title: 'Book Visit', desc: 'Schedule check-up', icon: Calendar, tone: 'bg-[#FBF3E4] text-[#7D5210]' },
                  ].map((q) => {
                    const Icon = q.icon;
                    return (
                      <button
                        key={q.id}
                        type="button"
                        onClick={() => setSection(q.id as PatientSection)}
                        className="rounded-2xl bg-white border border-warm-border hover:border-deep-teal p-4 text-left flex items-center gap-3.5 shadow-sm transition-all active:scale-[0.985]"
                      >
                        <span className={`w-11 h-11 rounded-xl flex items-center justify-center shrink-0 ${q.tone}`}>
                          <Icon className="w-5 h-5" aria-hidden="true" />
                        </span>
                        <div className="min-w-0">
                          <div className="text-sm font-bold text-charcoal leading-tight">{q.title}</div>
                          <div className="text-xs text-muted-grey mt-0.5 truncate">{q.desc}</div>
                        </div>
                      </button>
                    );
                  })}
                </div>
              </section>
            </div>
          )}

          {/* 2. DENTURE CARE & HYGIENE MANAGEMENT */}
          {section === 'hygiene' && (
            <div className="space-y-6">
              <div className="d360-hero-surface rounded-[24px] p-6 sm:p-7 text-white shadow-hero flex flex-col md:flex-row md:items-center justify-between gap-5">
                <div className="flex items-center gap-5">
                  <ProgressRing percent={completionPct} size={92} strokeWidth={9} />
                  <div>
                    <h1 className="font-display text-2xl sm:text-3xl font-bold tracking-tight">
                      Daily Hygiene Routine
                    </h1>
                    <p className="text-sm text-light-mint/[0.92] mt-1 tabular-nums">
                      {tasksData?.counts?.completed || 0} of {tasksData?.total || 0} steps done today — take things calmly, every gentle step counts.
                    </p>
                  </div>
                </div>
                <button
                  type="button"
                  onClick={() => {
                    const nextPending = (tasksData?.tasks || []).find((t: any) => t.status !== 'completed');
                    speakText(
                      nextPending
                        ? `Next gentle step: ${nextPending.title}. ${nextPending.instructions}`
                        : 'All denture hygiene steps are complete for today. Well done.',
                      profile.preferred_language,
                    );
                  }}
                  className="inline-flex items-center justify-center gap-2 px-5 py-3 rounded-xl bg-white text-deep-teal font-bold text-sm hover:bg-light-mint transition shrink-0"
                >
                  <Volume2 className="w-4 h-4" />
                  Read Next Step
                </button>
              </div>

              <div className="grid grid-cols-1 lg:grid-cols-12 gap-6 items-start">
                <div className="lg:col-span-8 space-y-5">
                  {PERIOD_ORDER.filter((p) => groupedTasks[p]?.length).map((period) => (
                    <div key={period} className="space-y-3">
                      <h2 className="font-display text-base font-bold text-charcoal capitalize flex items-center gap-2">
                        <span className="w-2.5 h-2.5 rounded-full bg-deep-teal" aria-hidden="true" />
                        {period} routine
                      </h2>
                      {groupedTasks[period].map((t: any) => (
                        <div
                          key={t.id}
                          className={`rounded-[18px] border p-5 flex flex-col sm:flex-row sm:items-center justify-between gap-4 transition ${
                            t.status === 'completed'
                              ? 'bg-light-mint/[0.55] border-mint-border'
                              : 'bg-white border-warm-border shadow-card'
                          }`}
                        >
                          <div className="min-w-0">
                            <div className="flex flex-wrap items-center gap-2">
                              <h3 className="text-base font-bold text-charcoal">{t.title}</h3>
                              <StatusBadge status={t.status} dot />
                            </div>
                            <p className="mt-1.5 text-sm text-muted-grey leading-relaxed">{t.instructions}</p>
                            <span className="inline-flex items-center gap-1 mt-2 text-xs font-semibold text-deep-teal bg-soft-cream px-2.5 py-0.5 rounded-full tabular-nums">
                              <Clock className="w-3 h-3" /> {formatTime12h(t.scheduled_time)}
                            </span>
                          </div>
                          <div className="flex flex-wrap gap-2 shrink-0">
                            <button
                              type="button"
                              onClick={() => toggleTask(t.id, 'completed')}
                              className="d360-btn-primary px-4 py-2.5 text-sm"
                            >
                              <CheckCircle2 className="w-4 h-4" />
                              Mark Done
                            </button>
                            <button
                              type="button"
                              onClick={() => toggleTask(t.id, 'skipped')}
                              className="d360-btn-secondary px-3.5 py-2.5 text-sm text-muted-grey"
                            >
                              Skip gently
                            </button>
                          </div>
                        </div>
                      ))}
                    </div>
                  ))}
                </div>

                {/* Contextual Right Rail */}
                <aside className="lg:col-span-4 space-y-5">
                  <div className="d360-card p-5">
                    <h2 className="font-display text-base font-bold text-charcoal mb-3">7-Day Consistency</h2>
                    {activity7d?.series?.length > 0 ? (
                      <div className="h-[200px]">
                        <ResponsiveContainer width="100%" height="100%">
                          <BarChart data={activity7d.series}>
                            <CartesianGrid strokeDasharray="3 3" stroke="#EFECE5" vertical={false} />
                            <XAxis dataKey="label" tick={{ fill: '#526065', fontSize: 11 }} axisLine={false} />
                            <YAxis allowDecimals={false} tick={{ fill: '#526065', fontSize: 11 }} axisLine={false} />
                            <Tooltip />
                            <Bar isAnimationActive={false} dataKey="completed" name="Completed" stackId="a" fill="#155E63" />
                            <Bar isAnimationActive={false} dataKey="not_confirmed" name="Unconfirmed" stackId="a" fill="#D59B38" />
                            <Bar isAnimationActive={false} dataKey="skipped" name="Skipped" stackId="a" fill="#899497" radius={[4, 4, 0, 0]} />
                          </BarChart>
                        </ResponsiveContainer>
                      </div>
                    ) : (
                      <p className="text-xs text-muted-grey">Logged steps will appear here across the week.</p>
                    )}
                  </div>

                  <form onSubmit={addCustomTask} className="d360-card-cream p-5 space-y-3">
                    <h2 className="font-display text-sm font-bold text-charcoal flex items-center gap-2">
                      <Plus className="w-4 h-4 text-deep-teal" />
                      Add Personal Care Reminder
                    </h2>
                    <input
                      required
                      placeholder="e.g. Rinse after afternoon tea"
                      value={newTaskTitle}
                      onChange={(e) => setNewTaskTitle(e.target.value)}
                      className="d360-input h-11"
                    />
                    <select
                      value={newTaskPeriod}
                      onChange={(e) => setNewTaskPeriod(e.target.value as any)}
                      className="d360-input h-11"
                    >
                      <option value="morning">Morning</option>
                      <option value="afternoon">Afternoon</option>
                      <option value="evening">Evening</option>
                      <option value="bedtime">Bedtime</option>
                    </select>
                    <button type="submit" className="d360-btn-primary w-full h-11 text-sm">
                      Add Care Step
                    </button>
                  </form>

                  <div className="rounded-[18px] bg-light-mint/70 border border-mint-border p-4 flex items-start gap-3 text-xs text-charcoal leading-relaxed">
                    <Droplets className="w-4 h-4 text-deep-teal mt-0.5 shrink-0" />
                    <span>
                      <strong>Gentle Tip:</strong> Always brush dentures over a folded towel or basin filled with cool water so accidental slips never chip the acrylic base.
                    </span>
                  </div>
                </aside>
              </div>
            </div>
          )}

          {/* 3. BEDTIME REMINDER INTERFACE */}
          {section === 'bedtime' && sleep && (
            <div className="space-y-6">
              <PageHeading
                title="Bedtime Reminder"
                description="Choose your usual sleep time and when you would like a calm, voice-assisted denture-removal alarm."
                badge={<StatusBadge status={latestReminder?.status || 'scheduled'} label="Armed for Tonight" dot />}
              />

              {/* Dark Forest Evening Hero */}
              <div className="d360-forest-surface rounded-[26px] p-6 sm:p-8 text-white shadow-hero grid grid-cols-1 lg:grid-cols-12 gap-6 items-center">
                <div className="lg:col-span-5 space-y-2">
                  <span className="inline-flex items-center gap-1.5 px-3 py-1 rounded-full bg-white/[0.12] text-xs font-medium text-light-mint">
                    <Moon className="w-3.5 h-3.5" /> Evening Denture Care
                  </span>
                  <div className="font-display text-5xl sm:text-6xl font-bold tracking-tight tabular-nums leading-none pt-1">
                    {formatTime12h(sleep.calculated_reminder_time)}
                  </div>
                  <p className="text-sm text-light-mint/90 pt-1">
                    {sleep.reminder_minutes_before} minutes before your {formatTime12h(sleep.bedtime)} bedtime
                  </p>
                </div>

                <div className="lg:col-span-7 space-y-4">
                  <div className="rounded-2xl bg-white/10 border border-white/[0.14] p-5">
                    <p className="text-xs font-semibold text-[#8AD4BF] mb-1.5 flex items-center gap-1.5">
                      <Stethoscope className="w-3.5 h-3.5" />
                      {sleep.is_doctor_instruction
                        ? 'Personalized Dentist Instruction (Priority)'
                        : 'Active Evening Reminder Message'}
                    </p>
                    <p className="text-base text-white leading-relaxed">“{sleep.active_message}”</p>
                  </div>
                  <div className="flex flex-wrap gap-3">
                    <button
                      type="button"
                      onClick={() => speakText(sleep.active_message, bedtimeForm.voice_language)}
                      className="inline-flex items-center gap-2 px-5 py-3 rounded-xl bg-light-mint text-dark-forest font-bold text-sm hover:bg-white transition"
                    >
                      <Volume2 className="w-4 h-4" />
                      Listen Aloud (Voice)
                    </button>
                    {latestReminder && (
                      <button
                        type="button"
                        onClick={() => actOnReminder(latestReminder.id, 'trigger')}
                        className="inline-flex items-center gap-2 px-5 py-3 rounded-xl border border-white/25 bg-white/10 text-white font-semibold text-sm hover:bg-white/20 transition"
                      >
                        <BellRing className="w-4 h-4" />
                        Test Gentle Alarm
                      </button>
                    )}
                  </div>
                </div>
              </div>

              <div className="grid grid-cols-1 lg:grid-cols-12 gap-6 items-start">
                <form onSubmit={saveSleepSchedule} className="lg:col-span-6 d360-card p-6 space-y-5">
                  <div>
                    <h2 className="font-display text-lg font-bold text-charcoal">Customize Schedule</h2>
                    <p className="text-xs text-muted-grey mt-0.5">Adjust your evening reminder to match your natural rest rhythm.</p>
                  </div>

                  <div>
                    <label htmlFor="bt-time" className="block text-xs font-bold text-charcoal mb-1.5">
                      Your usual sleep time
                    </label>
                    <input
                      id="bt-time"
                      type="time"
                      required
                      value={bedtimeForm.bedtime}
                      onChange={(e) => setBedtimeForm({ ...bedtimeForm, bedtime: e.target.value })}
                      className="h-14 px-4 rounded-xl border border-warm-border bg-warm-ivory text-2xl font-display font-bold tabular-nums focus:border-deep-teal"
                    />
                  </div>

                  <fieldset>
                    <legend className="text-xs font-bold text-charcoal mb-2">Remind me before bedtime</legend>
                    <div className="grid grid-cols-3 gap-3">
                      {[15, 30, 45].map((m) => (
                        <button
                          key={m}
                          type="button"
                          onClick={() => setBedtimeForm({ ...bedtimeForm, reminder_minutes_before: m })}
                          className={`p-3.5 rounded-2xl border text-left transition ${
                            bedtimeForm.reminder_minutes_before === m
                              ? 'bg-light-mint border-deep-teal text-deep-teal shadow-sm'
                              : 'bg-warm-ivory border-warm-border text-charcoal hover:bg-soft-cream'
                          }`}
                        >
                          <div className="text-base font-bold tabular-nums">{m} min</div>
                          <div className="text-xs text-muted-grey tabular-nums mt-0.5">
                            {formatTime12h(computeLocalReminder(bedtimeForm.bedtime, m))}
                          </div>
                        </button>
                      ))}
                    </div>
                  </fieldset>

                  <fieldset>
                    <legend className="text-xs font-bold text-charcoal mb-2">Voice & reminder language</legend>
                    <div className="flex flex-wrap gap-2">
                      {(
                        [
                          ['en', 'English'],
                          ['hi', 'हिन्दी'],
                          ['mr', 'मराठी'],
                        ] as const
                      ).map(([code, lbl]) => (
                        <button
                          key={code}
                          type="button"
                          onClick={() => setBedtimeForm({ ...bedtimeForm, voice_language: code })}
                          className={`px-4 py-2 rounded-full text-sm font-semibold border transition ${
                            bedtimeForm.voice_language === code
                              ? 'bg-deep-teal border-deep-teal text-white'
                              : 'bg-warm-ivory border-warm-border text-charcoal hover:bg-soft-cream'
                          }`}
                        >
                          {lbl}
                        </button>
                      ))}
                    </div>
                  </fieldset>

                  <fieldset>
                    <legend className="text-xs font-bold text-charcoal mb-2">Gentle alarm tone</legend>
                    <div className="grid grid-cols-3 gap-2.5">
                      {[
                        ['gentle_chime', 'Gentle Chime'],
                        ['calm_bell', 'Calm Bell'],
                        ['soft_harp', 'Soft Harp'],
                      ].map(([id, lbl]) => (
                        <button
                          key={id}
                          type="button"
                          onClick={() => setBedtimeForm({ ...bedtimeForm, alarm_sound: id })}
                          className={`px-3 py-2.5 rounded-xl border text-xs font-semibold transition ${
                            bedtimeForm.alarm_sound === id
                              ? 'bg-light-mint border-deep-teal text-deep-teal'
                              : 'bg-warm-ivory border-warm-border text-charcoal hover:bg-soft-cream'
                          }`}
                        >
                          {lbl}
                        </button>
                      ))}
                    </div>
                  </fieldset>

                  <div className="rounded-xl bg-soft-cream/75 border border-warm-border px-4 py-2">
                    <ToggleSwitch
                      checked={bedtimeForm.voice_enabled}
                      onChange={(v) => setBedtimeForm({ ...bedtimeForm, voice_enabled: v })}
                      label="Voice Guidance"
                      description="Speak reminder message aloud with multilingual voice guidance"
                    />
                  </div>

                  <button type="submit" className="d360-btn-primary w-full h-12 text-sm">
                    Save & Reschedule Bedtime Alarm
                  </button>
                </form>

                <div className="lg:col-span-6 space-y-5">
                  <div className="d360-card p-6 space-y-4">
                    <h2 className="font-display text-lg font-bold text-charcoal">Reminder History & Actions</h2>
                    <div className="space-y-3">
                      {reminders.slice(0, 6).map((r) => (
                        <div key={r.id} className="p-4 rounded-2xl border border-warm-border bg-warm-ivory/75">
                          <div className="flex items-center justify-between gap-2">
                            <span className="text-sm font-bold text-charcoal">{r.title}</span>
                            <StatusBadge status={r.status} dot />
                          </div>
                          <p className="text-xs text-muted-grey tabular-nums mt-0.5">{formatDateTime(r.scheduled_for)}</p>
                          {(r.status === 'scheduled' || r.status === 'triggered' || r.status === 'snoozed') && (
                            <div className="mt-3 flex flex-wrap gap-2">
                              <button type="button" onClick={() => actOnReminder(r.id, 'confirm')} className="d360-btn-primary px-3.5 py-2 text-xs">
                                Confirm Done
                              </button>
                              <button type="button" onClick={() => actOnReminder(r.id, 'snooze')} className="d360-btn-secondary px-3 py-2 text-xs">
                                Snooze 10m
                              </button>
                              <button type="button" onClick={() => actOnReminder(r.id, 'trigger')} className="d360-btn-mint px-3 py-2 text-xs">
                                <BellRing className="w-3.5 h-3.5" /> Test Alert
                              </button>
                              <button
                                type="button"
                                onClick={() => actOnReminder(r.id, 'mark_unconfirmed')}
                                className="px-3 py-2 rounded-xl border border-[#EBD8B4] bg-[#FBF6EC] text-[#6B4A14] text-xs font-semibold hover:bg-[#F4E9D2]"
                              >
                                Mark Unconfirmed
                              </button>
                            </div>
                          )}
                        </div>
                      ))}
                    </div>
                  </div>
                  <div className="rounded-2xl bg-light-mint/[0.65] border border-mint-border p-4 text-xs text-charcoal leading-relaxed">
                    <strong>Family Peace of Mind:</strong> {sleep.native_alarm_note}
                  </div>
                </div>
              </div>
            </div>
          )}

          {/* 4. APPOINTMENT BOOKING */}
          {section === 'appointments' && (
            <div className="space-y-6">
              <PageHeading
                title="Appointments"
                description="Choose a verified prosthodontist, select an open slot, and manage upcoming or past clinic visits."
              />

              <form onSubmit={bookAppointment} className="grid grid-cols-1 lg:grid-cols-12 gap-5 items-stretch">
                {/* Verified Dentist Cards */}
                <div className="lg:col-span-5 space-y-3">
                  <h2 className="font-display text-sm font-bold text-charcoal">Choose Verified Dentist</h2>
                  {doctors.map((d) => {
                    const selected = apptForm.doctor_id === d.id;
                    return (
                      <button
                        key={d.id}
                        type="button"
                        onClick={() => setApptForm({ ...apptForm, doctor_id: d.id })}
                        className={`w-full text-left rounded-[18px] p-4 border transition-all flex items-start gap-3.5 ${
                          selected
                            ? 'bg-light-mint/[0.65] border-deep-teal shadow-card ring-1 ring-deep-teal/20'
                            : 'bg-white border-warm-border hover:border-[#CFC7B8]'
                        }`}
                      >
                        <UserAvatar name={d.full_name} size="md" tone={selected ? 'teal' : 'cream'} />
                        <div className="min-w-0 flex-1">
                          <div className="flex flex-wrap items-center justify-between gap-2">
                            <span className="font-bold text-sm text-charcoal">{d.full_name}</span>
                            <StatusBadge status="verified" />
                          </div>
                          <p className="text-xs text-deep-teal font-semibold mt-0.5">{d.qualification} · {d.specialization}</p>
                          <p className="text-xs text-muted-grey mt-1">
                            {d.clinic_name || 'Dental Care Clinic'} · {d.years_experience} yrs exp
                            {d.consultation_fee ? ` · ₹${d.consultation_fee}` : ''}
                          </p>
                        </div>
                      </button>
                    );
                  })}
                </div>

                {/* Slot Picker & Booking Form */}
                <div className="lg:col-span-7 d360-card p-6 space-y-5 flex flex-col justify-between">
                  <div className="space-y-4">
                    <h2 className="font-display text-base font-bold text-charcoal">Select Date & Time Slot</h2>
                    <div>
                      <label htmlFor="ap-date" className="block text-xs font-bold text-charcoal mb-1.5">
                        Preferred date
                      </label>
                      <input
                        id="ap-date"
                        type="date"
                        required
                        value={apptForm.appointment_date}
                        onChange={(e) => setApptForm({ ...apptForm, appointment_date: e.target.value })}
                        className="d360-input h-11 max-w-xs"
                      />
                    </div>

                    <div>
                      <span className="block text-xs font-bold text-charcoal mb-2">Available clinic slots</span>
                      <div className="grid grid-cols-3 sm:grid-cols-4 gap-2">
                        {(availableSlots.length > 0
                          ? availableSlots
                          : ['09:30', '10:00', '10:30', '11:00', '11:30', '15:30', '16:00', '16:30'].map((time) => ({
                              time,
                              available: true,
                            }))
                        ).map((s: any) => {
                          const active = apptForm.slot_time === s.time && s.available;
                          return (
                            <button
                              key={s.time}
                              type="button"
                              disabled={!s.available}
                              onClick={() => setApptForm({ ...apptForm, slot_time: s.time })}
                              className={`py-2.5 px-2 rounded-xl border text-xs font-semibold tabular-nums transition ${
                                !s.available
                                  ? 'bg-soft-cream/50 border-warm-border text-subtle-grey line-through cursor-not-allowed'
                                  : active
                                  ? 'bg-deep-teal border-deep-teal text-white shadow-sm'
                                  : 'bg-warm-ivory border-warm-border text-charcoal hover:border-deep-teal'
                              }`}
                            >
                              {formatTime12h(s.time)}
                            </button>
                          );
                        })}
                      </div>
                    </div>

                    <div>
                      <label htmlFor="ap-reason" className="block text-xs font-bold text-charcoal mb-1.5">
                        Reason for visit
                      </label>
                      <input
                        id="ap-reason"
                        required
                        placeholder="e.g. Routine complete denture fit check"
                        value={apptForm.reason}
                        onChange={(e) => setApptForm({ ...apptForm, reason: e.target.value })}
                        className="d360-input h-11"
                      />
                    </div>
                  </div>

                  <button type="submit" className="d360-btn-primary w-full h-12 text-sm">
                    <Calendar className="w-4 h-4" />
                    Confirm & Book Appointment
                  </button>
                </div>
              </form>

              <div className="d360-card overflow-hidden">
                <div className="px-5 py-4 border-b border-warm-border">
                  <h2 className="font-display text-base font-bold text-charcoal">My Upcoming & Past Visits</h2>
                </div>
                <div tabIndex={0} role="region" aria-label="My appointments" className="dcc-table-region border-0 rounded-none">
                  <table className="dcc-table">
                    <thead>
                      <tr>
                        <th scope="col">Date & Time</th>
                        <th scope="col">Dentist</th>
                        <th scope="col">Reason</th>
                        <th scope="col">Status</th>
                        <th scope="col">Actions</th>
                      </tr>
                    </thead>
                    <tbody>
                      {appointments.map((a) => (
                        <tr key={a.id}>
                          <td className="tabular-nums whitespace-nowrap font-medium">
                            {formatShortDate(a.appointment_date)} · {formatTime12h(a.slot_time)}
                          </td>
                          <td>
                            <span className="inline-flex items-center gap-1.5 font-semibold text-charcoal">
                              <Stethoscope className="w-3.5 h-3.5 text-deep-teal" />
                              {a.doctor_name}
                            </span>
                          </td>
                          <td>{a.reason}</td>
                          <td><StatusBadge status={a.status} dot /></td>
                          <td className="whitespace-nowrap space-x-3">
                            {['requested', 'confirmed', 'rescheduled'].includes(a.status) && (
                              <>
                                <button
                                  type="button"
                                  onClick={() => {
                                    setRescheduleTarget(a);
                                    setRescheduleDate(a.appointment_date);
                                    setRescheduleSlot(a.slot_time);
                                  }}
                                  className="text-xs font-bold text-deep-teal hover:underline"
                                >
                                  Reschedule
                                </button>
                                <button
                                  type="button"
                                  onClick={() => setCancelTarget(a)}
                                  className="text-xs font-bold text-[#8E352A] hover:underline"
                                >
                                  Cancel
                                </button>
                              </>
                            )}
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              </div>

              <ModalDialog open={Boolean(cancelTarget)} onClose={() => setCancelTarget(null)} title="Cancel Appointment?">
                <p className="text-sm text-muted-grey leading-relaxed">
                  Are you sure you want to cancel your appointment on{' '}
                  <strong>{formatShortDate(cancelTarget?.appointment_date)}</strong> at{' '}
                  <strong>{formatTime12h(cancelTarget?.slot_time)}</strong>? The time slot will be released immediately.
                </p>
                <div className="mt-6 flex justify-end gap-2.5">
                  <button type="button" autoFocus onClick={() => setCancelTarget(null)} className="d360-btn-secondary px-4 py-2 text-sm">
                    Keep visit
                  </button>
                  <button
                    type="button"
                    onClick={confirmCancelAppointment}
                    className="px-4 py-2 rounded-xl bg-[#8E352A] hover:bg-[#742A21] text-white text-sm font-semibold"
                  >
                    Cancel Appointment
                  </button>
                </div>
              </ModalDialog>

              <ModalDialog open={Boolean(rescheduleTarget)} onClose={() => setRescheduleTarget(null)} title="Reschedule Appointment">
                <form onSubmit={submitReschedule} className="space-y-4">
                  <div>
                    <label htmlFor="rs-date" className="block text-xs font-bold mb-1.5">New date</label>
                    <input
                      id="rs-date"
                      type="date"
                      required
                      value={rescheduleDate}
                      onChange={(e) => setRescheduleDate(e.target.value)}
                      className="d360-input h-11"
                    />
                  </div>
                  <div>
                    <label htmlFor="rs-slot" className="block text-xs font-bold mb-1.5">New time slot</label>
                    <select
                      id="rs-slot"
                      value={rescheduleSlot}
                      onChange={(e) => setRescheduleSlot(e.target.value)}
                      className="d360-input h-11"
                    >
                      {(rescheduleSlots.length > 0
                        ? rescheduleSlots
                        : ['09:30', '10:00', '10:30', '11:00', '11:30', '12:00', '15:30', '16:00', '16:30', '17:00'].map((time) => ({
                            time,
                            available: true,
                          }))
                      ).map((s: any) => (
                        <option key={s.time} value={s.time} disabled={!s.available && s.time !== rescheduleTarget?.slot_time}>
                          {formatTime12h(s.time)} {!s.available && s.time !== rescheduleTarget?.slot_time ? '(Booked)' : ''}
                        </option>
                      ))}
                    </select>
                  </div>
                  <div className="flex justify-end gap-2.5 pt-2">
                    <button type="button" onClick={() => setRescheduleTarget(null)} className="d360-btn-secondary px-4 py-2 text-sm">
                      Close
                    </button>
                    <button type="submit" className="d360-btn-primary px-4 py-2 text-sm">
                      Save New Time
                    </button>
                  </div>
                </form>
              </ModalDialog>
            </div>
          )}

          {/* 5. 3D DENTURE STUDIO & REGISTRY */}
          {section === 'denture' && (
            <div className="space-y-6">
              <DentureStudio
                initialMode={primaryDenture?.denture_type === 'rpd' ? 'rpd' : 'complete'}
                variant="studio"
              />

              <div className="grid grid-cols-1 lg:grid-cols-12 gap-5 items-start">
                <div className="lg:col-span-7 grid grid-cols-1 sm:grid-cols-2 gap-4">
                  {profile.dentures.map((d) => (
                    <div key={d.id} className="d360-card p-5 space-y-2">
                      <div className="flex items-start justify-between gap-2">
                        <div>
                          <h3 className="font-display font-bold text-charcoal">{d.label}</h3>
                          <p className="text-xs font-mono text-muted-grey mt-0.5">{d.denture_code}</p>
                        </div>
                        <StatusBadge status={d.status} dot />
                      </div>
                      <p className="text-sm font-semibold text-deep-teal pt-1">
                        {d.denture_type === 'rpd' ? 'Removable Partial (RPD)' : 'Complete Denture'} · {d.arch} arch
                      </p>
                      <p className="text-xs text-muted-grey">Material: {d.material || '—'}</p>
                      {d.clasp_details && <p className="text-xs text-muted-grey">Clasps: {d.clasp_details}</p>}
                    </div>
                  ))}
                </div>

                <form
                  onSubmit={async (e) => {
                    e.preventDefault();
                    try {
                      await apiRequest('/patients/me/dentures', { method: 'POST', body: JSON.stringify(newDenture) });
                      setNewDenture({ label: '', denture_type: 'complete', arch: 'both', material: 'Heat-cured PMMA acrylic', clasp_details: '' });
                      notify('success', 'Denture registered and added to your history.');
                      await loadAll();
                    } catch (err: any) {
                      notify('error', err.message);
                    }
                  }}
                  className="lg:col-span-5 d360-card-cream p-5 space-y-3"
                >
                  <h3 className="font-display text-base font-bold text-charcoal flex items-center gap-2">
                    <Plus className="w-4 h-4 text-deep-teal" />
                    Register Another Denture
                  </h3>
                  <input
                    required
                    placeholder="Label (e.g. Upper Partial RPD)"
                    value={newDenture.label}
                    onChange={(e) => setNewDenture({ ...newDenture, label: e.target.value })}
                    className="d360-input h-10"
                  />
                  <div className="grid grid-cols-2 gap-2.5">
                    <select
                      value={newDenture.denture_type}
                      onChange={(e) => setNewDenture({ ...newDenture, denture_type: e.target.value })}
                      className="d360-input h-10"
                    >
                      <option value="complete">Complete Denture</option>
                      <option value="rpd">Partial (RPD)</option>
                    </select>
                    <select
                      value={newDenture.arch}
                      onChange={(e) => setNewDenture({ ...newDenture, arch: e.target.value })}
                      className="d360-input h-10"
                    >
                      <option value="both">Upper & Lower</option>
                      <option value="upper">Upper</option>
                      <option value="lower">Lower</option>
                    </select>
                  </div>
                  <button type="submit" className="d360-btn-primary w-full h-10 text-sm">
                    Add Denture Record
                  </button>
                </form>
              </div>
            </div>
          )}

          {/* 6. QR PATIENT IDENTIFICATION */}
          {section === 'qr' && (
            <div className="space-y-6">
              <PageHeading
                title="My Identification QR Card"
                description="Show or print this credential during clinic visits. Zero medical records are stored inside the QR code itself."
              />

              <div className="grid grid-cols-1 lg:grid-cols-12 gap-6 items-start">
                <div className="lg:col-span-6 space-y-4">
                  <div className="bg-white border border-warm-border rounded-[24px] overflow-hidden shadow-elevated qr-print-card">
                    <div className="d360-forest-surface px-6 py-4 text-white flex items-center justify-between">
                      <div>
                        <p className="font-display font-bold text-base">Denture 360</p>
                        <p className="text-[11px] text-light-mint/80">Patient Identification Credential</p>
                      </div>
                      <span className="text-xs font-mono bg-white/[0.12] px-2.5 py-1 rounded-full">
                        {profile.patient_code}
                      </span>
                    </div>

                    <div className="p-6 text-center space-y-4">
                      <div>
                        <h2 className="font-display text-xl font-bold text-charcoal">{profile.full_name}</h2>
                        <p className="text-xs text-muted-grey mt-0.5">
                          {primaryDenture ? primaryDenture.label : 'Registered Patient'}
                        </p>
                      </div>

                      {qrInfo?.active && qrInfo?.token ? (
                        <>
                          <div className="inline-flex p-5 bg-white border-2 border-light-mint rounded-2xl shadow-sm">
                            <QRCodeSVG value={qrInfo.token} size={200} fgColor="#155E63" level="M" />
                          </div>
                          <p className="text-xs font-mono break-all text-muted-grey bg-soft-cream border border-warm-border px-3.5 py-2.5 rounded-xl">
                            {qrInfo.token}
                          </p>
                          <div className="flex flex-wrap items-center justify-center gap-2 text-xs text-muted-grey">
                            <span className="inline-flex items-center gap-1 px-2.5 py-1 rounded-full bg-light-mint border border-mint-border text-deep-teal font-semibold">
                              <ShieldCheck className="w-3.5 h-3.5" /> Zero PHI Embedded
                            </span>
                            <span>Expires {formatShortDate(qrInfo.expires_at)}</span>
                          </div>
                          {profile.emergency_contact_phone && (
                            <div className="rounded-xl bg-light-mint/[0.65] border border-mint-border px-4 py-2.5 text-xs text-charcoal">
                              Emergency Contact: <strong>{profile.emergency_contact_name}</strong> ({profile.emergency_contact_phone})
                            </div>
                          )}
                        </>
                      ) : (
                        <div className="py-6 space-y-3">
                          <p className="text-sm text-muted-grey">No active QR code. Generate a secure credential anytime.</p>
                          <button type="button" onClick={regenerateQr} className="d360-btn-primary px-5 py-2.5 text-sm">
                            Generate Secure QR
                          </button>
                        </div>
                      )}
                    </div>
                  </div>

                  {qrInfo?.active && qrInfo?.token && (
                    <div className="grid grid-cols-2 sm:grid-cols-4 gap-2.5">
                      <button
                        type="button"
                        onClick={() =>
                          copyValue(
                            qrInfo.token,
                            () => {
                              setCopiedQr(true);
                              setTimeout(() => setCopiedQr(false), 2500);
                            },
                            'Opaque QR token',
                          )
                        }
                        className="d360-btn-secondary py-2.5 px-3 text-xs"
                      >
                        {copiedQr ? <Check className="w-3.5 h-3.5 text-deep-teal" /> : <Copy className="w-3.5 h-3.5" />}
                        {copiedQr ? 'Copied' : 'Copy Token'}
                      </button>
                      <button type="button" onClick={() => window.print()} className="d360-btn-secondary py-2.5 px-3 text-xs">
                        <Printer className="w-3.5 h-3.5" /> Print Card
                      </button>
                      <button type="button" onClick={regenerateQr} className="d360-btn-primary py-2.5 px-3 text-xs">
                        <RefreshCw className="w-3.5 h-3.5" /> Regenerate
                      </button>
                      <button
                        type="button"
                        onClick={revokeQr}
                        className="py-2.5 px-3 rounded-xl border border-[#EACDC8] bg-[#FCEEEC] text-[#8E352A] text-xs font-semibold hover:bg-[#f7deda]"
                      >
                        Revoke
                      </button>
                    </div>
                  )}
                </div>

                <div className="lg:col-span-6 space-y-4">
                  <div className="d360-card-cream p-6 space-y-4">
                    <h2 className="font-display text-lg font-bold text-charcoal">How Your Secure QR Works</h2>
                    {[
                      {
                        icon: QrCode,
                        title: 'Show card to verified dentist',
                        desc: 'Your card contains only an opaque random lookup token — anyone photographing it sees zero health records.',
                      },
                      {
                        icon: ShieldCheck,
                        title: 'Server verifies license & role',
                        desc: 'Every scan verifies that the clinician is an authenticated, administrator-verified dentist assigned to you (or records an audited emergency override).',
                      },
                      {
                        icon: FileCheck2,
                        title: 'Every access is logged',
                        desc: 'You can revoke or regenerate your token in one tap at any time; prior tokens stop working immediately.',
                      },
                    ].map((step) => {
                      const Icon = step.icon;
                      return (
                        <div key={step.title} className="flex items-start gap-3.5 p-3.5 rounded-2xl bg-white border border-warm-border">
                          <span className="w-9 h-9 rounded-xl bg-light-mint text-deep-teal flex items-center justify-center shrink-0">
                            <Icon className="w-4 h-4" />
                          </span>
                          <div>
                            <h3 className="text-sm font-bold text-charcoal">{step.title}</h3>
                            <p className="text-xs text-muted-grey mt-0.5 leading-relaxed">{step.desc}</p>
                          </div>
                        </div>
                      );
                    })}
                  </div>
                </div>
              </div>
            </div>
          )}

          {/* 7. FIND MY DENTURE */}
          {section === 'rfid' && (
            <div>
              <PageHeading
                title="Find My Denture"
                description="Indoor proximity-zone tracking paired to your registered denture."
              />
              <RfidTrackingPanel patientId={profile.id} dentures={profile.dentures} />
            </div>
          )}

          {/* 8. DAILY DOSE OF POSITIVITY */}
          {section === 'positivity' && positivity?.today && (
            <div className="space-y-6">
              <PageHeading
                title="Daily Dose of Positivity"
                description="A quiet, uplifting reflection every day in English, Hindi, and Marathi."
              />

              <div className="relative overflow-hidden rounded-[28px] d360-mint-surface border border-mint-border p-8 sm:p-12 text-center shadow-card max-w-3xl">
                <svg
                  className="pointer-events-none absolute -right-10 -bottom-10 w-56 h-56"
                  style={{ color: 'rgba(21, 94, 99, 0.11)' }}
                  viewBox="0 0 200 200"
                  fill="none"
                  aria-hidden="true"
                >
                  <circle cx="120" cy="120" r="82" stroke="currentColor" strokeWidth="1.5" />
                  <circle cx="120" cy="120" r="56" stroke="currentColor" strokeWidth="1.2" />
                  <path d="M40 160C70 110 110 70 175 45" stroke="currentColor" strokeWidth="1.4" strokeLinecap="round" />
                </svg>

                <div className="relative z-10 space-y-6">
                  <div className="inline-flex p-1 rounded-full bg-white border border-mint-border shadow-sm">
                    {(['en', 'hi', 'mr'] as const).map((l) => (
                      <button
                        key={l}
                        type="button"
                        onClick={() => setPosLang(l)}
                        className={`px-4 py-1.5 rounded-full text-xs font-bold transition ${
                          posLang === l ? 'bg-deep-teal text-white' : 'text-charcoal hover:bg-soft-cream'
                        }`}
                      >
                        {l === 'en' ? 'English' : l === 'hi' ? 'हिन्दी' : 'मराठी'}
                      </button>
                    ))}
                  </div>

                  <p className="font-display text-2xl sm:text-3xl font-semibold text-charcoal leading-[1.3] max-w-2xl mx-auto">
                    “{todayMsgText}”
                  </p>

                  <p className="text-xs font-medium text-deep-teal/80">
                    {new Date().toLocaleDateString('en-IN', { weekday: 'long', day: 'numeric', month: 'long' })}
                  </p>

                  <div className="flex flex-wrap justify-center gap-3 pt-1">
                    <button
                      type="button"
                      onClick={() => speakText(todayMsgText, posLang)}
                      className="d360-btn-primary px-6 py-3 text-sm"
                    >
                      <Volume2 className="w-4 h-4" /> Listen Aloud
                    </button>
                    <button
                      type="button"
                      onClick={async () => {
                        await apiRequest(`/positivity/${positivity.today.id}/favorite`, { method: 'POST' });
                        setPositivity(await apiRequest('/positivity/today'));
                        pushToast('success', positivity.today.is_favorite ? 'Removed from saved reflections.' : 'Saved to your favourites.');
                      }}
                      className="d360-btn-secondary px-5 py-3 text-sm text-deep-teal border-mint-border"
                    >
                      <Heart className={`w-4 h-4 ${positivity.today.is_favorite ? 'fill-deep-teal' : ''}`} />
                      {positivity.today.is_favorite ? 'Saved' : 'Save Favourite'}
                    </button>
                  </div>
                </div>
              </div>

              <div className="d360-card-cream p-6 max-w-3xl space-y-3">
                <h2 className="font-display text-base font-bold text-charcoal">How are you feeling today? (optional)</h2>
                <div className="flex flex-wrap gap-2.5">
                  {activeMoodChoices.map((m) => {
                    const Icon = m.icon;
                    return (
                      <button
                        key={m.id}
                        type="button"
                        onClick={async () => {
                          await apiRequest('/positivity/mood', { method: 'POST', body: JSON.stringify({ mood: m.id }) });
                          notify('success', `Mood recorded gently as ${m.label.toLowerCase()}.`);
                        }}
                        className="inline-flex items-center gap-2 px-4 py-2.5 rounded-full bg-white border border-warm-border hover:border-deep-teal hover:bg-light-mint/50 text-sm font-semibold text-charcoal transition"
                      >
                        <Icon className="w-4 h-4 text-deep-teal" aria-hidden="true" />
                        {m.label}
                      </button>
                    );
                  })}
                </div>
              </div>

              <div className="d360-hero-surface rounded-[20px] p-5 text-white max-w-3xl flex items-start gap-3.5">
                <Award className="w-5 h-5 text-light-mint shrink-0 mt-0.5" />
                <p className="text-sm text-light-mint/[0.92] leading-relaxed">
                  Adjusting to new complete or partial dentures takes patience. Reading aloud for a few minutes and enjoying softer foods first builds steady comfort day by day.
                </p>
              </div>
            </div>
          )}

          {/* 9. REPORT DISCOMFORT */}
          {section === 'discomfort' && (
            <div className="space-y-6">
              <PageHeading
                title="Report Denture Discomfort"
                description="Let your dentist know about soreness, rubbing, or looseness so adjustments can be planned promptly."
              />
              <div className="grid grid-cols-1 lg:grid-cols-12 gap-6 items-start">
                <form
                  onSubmit={async (e) => {
                    e.preventDefault();
                    try {
                      await apiRequest(`/patients/${profile.id}/discomfort`, {
                        method: 'POST',
                        body: JSON.stringify(discForm),
                      });
                      setDiscForm({ ...discForm, description: '' });
                      notify('success', 'Comfort update sent to your assigned dentist and authorized caregivers.');
                      setDiscomfortLogs(await apiRequest<any[]>(`/patients/${profile.id}/discomfort`));
                    } catch (err: any) {
                      notify('error', err.message);
                    }
                  }}
                  className="lg:col-span-5 d360-card p-6 space-y-4"
                >
                  <div>
                    <label htmlFor="dc-loc" className="block text-xs font-bold text-charcoal mb-1.5">Area of discomfort</label>
                    <input
                      id="dc-loc"
                      required
                      placeholder="e.g. upper left clasp"
                      value={discForm.location}
                      onChange={(e) => setDiscForm({ ...discForm, location: e.target.value })}
                      className="d360-input h-11"
                    />
                  </div>
                  <div>
                    <label htmlFor="dc-type" className="block text-xs font-bold text-charcoal mb-1.5">Type of discomfort</label>
                    <select
                      id="dc-type"
                      value={discForm.symptom_type}
                      onChange={(e) => setDiscForm({ ...discForm, symptom_type: e.target.value })}
                      className="d360-input h-11"
                    >
                      <option value="soreness">Soreness</option>
                      <option value="rubbing">Rubbing / clasp tightness</option>
                      <option value="loose_fit">Loose fit</option>
                      <option value="ulcer">Spot irritation</option>
                    </select>
                  </div>
                  <fieldset>
                    <legend className="text-xs font-bold text-charcoal mb-1.5">Severity (1 mild – 5 strong)</legend>
                    <div className="grid grid-cols-5 gap-2">
                      {[1, 2, 3, 4, 5].map((n) => (
                        <button
                          key={n}
                          type="button"
                          onClick={() => setDiscForm({ ...discForm, severity: n })}
                          className={`h-11 rounded-xl border text-sm font-bold tabular-nums transition ${
                            discForm.severity === n
                              ? n >= 4
                                ? 'bg-[#8E352A] border-[#8E352A] text-white'
                                : 'bg-deep-teal border-deep-teal text-white'
                              : 'bg-warm-ivory border-warm-border text-charcoal hover:bg-soft-cream'
                          }`}
                        >
                          {n}
                        </button>
                      ))}
                    </div>
                  </fieldset>
                  <div>
                    <label htmlFor="dc-desc" className="block text-xs font-bold text-charcoal mb-1.5">Details</label>
                    <textarea
                      id="dc-desc"
                      required
                      rows={3}
                      placeholder="Describe when it feels uncomfortable…"
                      value={discForm.description}
                      onChange={(e) => setDiscForm({ ...discForm, description: e.target.value })}
                      className="d360-input py-3"
                    />
                  </div>
                  <button type="submit" className="d360-btn-primary w-full h-12 text-sm">
                    Submit Comfort Report
                  </button>
                </form>

                <div className="lg:col-span-7 space-y-3">
                  <h2 className="font-display text-base font-bold text-charcoal">Submitted Reports</h2>
                  {discomfortLogs.length === 0 ? (
                    <EmptyState
                      icon={<Smile className="w-5 h-5" />}
                      title="No discomfort reports logged"
                      description="If anything feels tender, tight, or loose, share a quick note on the left."
                    />
                  ) : (
                    discomfortLogs.map((d) => (
                      <div key={d.id} className="d360-card p-5 space-y-2">
                        <div className="flex flex-wrap items-center justify-between gap-2">
                          <div className="flex flex-wrap items-center gap-2">
                            <strong className="text-sm font-bold text-charcoal capitalize">
                              {d.symptom_type.replace(/_/g, ' ')} — {d.location}
                            </strong>
                            <span className="text-xs font-semibold text-muted-grey tabular-nums">
                              Severity {d.severity}/5
                            </span>
                          </div>
                          <StatusBadge status={d.status} dot />
                        </div>
                        <p className="text-sm text-muted-grey leading-relaxed">{d.description}</p>
                        {d.doctor_response && (
                          <div className="text-xs bg-light-mint/70 border border-mint-border text-deep-teal p-3 rounded-xl leading-relaxed">
                            <strong>Dentist guidance:</strong> {d.doctor_response}
                          </div>
                        )}
                      </div>
                    ))
                  )}
                </div>
              </div>
            </div>
          )}

          {/* 10. CAREGIVERS & CONSENT */}
          {section === 'caregivers' && (
            <div className="space-y-6">
              <PageHeading
                title="Caregivers & Consent"
                description="Share your private Care Consent Code only with trusted family members or authorized representatives."
              />
              <div className="d360-hero-surface rounded-[22px] p-6 text-white flex flex-col sm:flex-row sm:items-center justify-between gap-4 shadow-hero max-w-2xl">
                <div>
                  <p className="text-xs font-semibold text-light-mint/[0.85]">Your Care Consent Code</p>
                  <p className="mt-1 font-mono text-3xl font-bold tracking-wider">{profile.consent_code}</p>
                </div>
                <button
                  type="button"
                  onClick={() =>
                    copyValue(
                      profile.consent_code || '',
                      () => {
                        setCopiedConsent(true);
                        setTimeout(() => setCopiedConsent(false), 2500);
                      },
                      'Consent code',
                    )
                  }
                  className="inline-flex items-center gap-2 px-4 py-2.5 rounded-xl bg-white text-deep-teal font-bold text-sm hover:bg-light-mint transition shrink-0"
                >
                  {copiedConsent ? <Check className="w-4 h-4" /> : <Copy className="w-4 h-4" />}
                  {copiedConsent ? 'Copied' : 'Copy Code'}
                </button>
              </div>

              <div className="space-y-3 max-w-3xl">
                {caregivers.length === 0 ? (
                  <EmptyState
                    icon={<Users className="w-5 h-5" />}
                    title="No caregivers connected yet"
                    description="Share your Care Consent Code with a family member so they can send a connection request."
                  />
                ) : (
                  caregivers.map((c) => (
                    <div key={c.id} className="d360-card p-5 flex flex-wrap items-center justify-between gap-4">
                      <div className="flex items-center gap-3.5">
                        <UserAvatar name={c.full_name} size="md" tone="cream" />
                        <div>
                          <p className="font-bold text-charcoal">{c.full_name}</p>
                          <p className="text-xs text-muted-grey">{c.relationship_label} · {c.email}</p>
                        </div>
                      </div>
                      <div className="flex items-center gap-2.5">
                        <StatusBadge status={c.status} dot />
                        {c.status === 'pending' && (
                          <button
                            type="button"
                            onClick={() => handleCaregiverStatus(c.id, 'approved')}
                            className="d360-btn-primary px-3.5 py-2 text-xs"
                          >
                            Approve
                          </button>
                        )}
                        {c.status === 'approved' && (
                          <button
                            type="button"
                            onClick={() => handleCaregiverStatus(c.id, 'revoked')}
                            className="px-3.5 py-2 rounded-xl border border-[#EACDC8] bg-[#FCEEEC] text-[#8E352A] text-xs font-semibold"
                          >
                            Revoke
                          </button>
                        )}
                      </div>
                    </div>
                  ))
                )}
              </div>
            </div>
          )}

          {/* 11. DENTAL HISTORY */}
          {section === 'history' && (
            <div className="space-y-5">
              <PageHeading
                title="Dental History"
                description="Complete chronological record of fittings, adjustments, reviews, and profile updates — prior entries are never overwritten."
              />
              {historyTypes.length > 0 && (
                <div className="flex flex-wrap gap-2">
                  {['all', ...historyTypes].map((t) => (
                    <button
                      key={t}
                      type="button"
                      onClick={() => setHistoryFilter(t)}
                      className={`px-3.5 py-1.5 rounded-full text-xs font-semibold capitalize border transition ${
                        historyFilter === t
                          ? 'bg-deep-teal text-white border-deep-teal'
                          : 'bg-white border-warm-border text-charcoal hover:bg-soft-cream'
                      }`}
                    >
                      {t.replace(/_/g, ' ')}
                    </button>
                  ))}
                </div>
              )}
              {renderTimeline(filteredHistory)}
            </div>
          )}

          {/* 12. VIDEO LEARNING HUB */}
          {section === 'videos' && <VideoLearningHub />}

          {/* 13. LEARNING CENTRE */}
          {section === 'learn' && (
            <div className="space-y-6">
              <PageHeading
                title="Learning Centre"
                description="Educational denture care guides in English, Hindi, and Marathi — always follow your dentist’s advice first."
              />
              <div className="flex flex-wrap gap-2">
                {(['all', 'en', 'hi', 'mr'] as const).map((l) => (
                  <button
                    key={l}
                    type="button"
                    onClick={() => setEduLangFilter(l)}
                    className={`px-3.5 py-1.5 rounded-full text-xs font-semibold border transition ${
                      eduLangFilter === l
                        ? 'bg-deep-teal text-white border-deep-teal'
                        : 'bg-white border-warm-border text-charcoal hover:bg-soft-cream'
                    }`}
                  >
                    {l === 'all' ? 'All languages' : l === 'en' ? 'English' : l === 'hi' ? 'हिन्दी' : 'मराठी'}
                  </button>
                ))}
              </div>
              <div className="grid grid-cols-1 md:grid-cols-2 gap-5">
                {filteredEdu.map((e) => (
                  <article key={e.id} className="d360-card p-6 flex flex-col justify-between gap-3">
                    <div>
                      <div className="flex items-center justify-between gap-2 mb-2">
                        <span className="text-xs font-bold text-deep-teal bg-light-mint border border-mint-border px-2.5 py-0.5 rounded-full capitalize">
                          {e.category.replace('_', ' ')}
                        </span>
                        <span className="text-xs uppercase font-medium text-muted-grey tabular-nums">
                          {e.language} · {e.reading_minutes} min
                        </span>
                      </div>
                      <h2 className="font-display text-lg font-bold text-charcoal leading-snug">{e.title}</h2>
                      <p className="text-sm text-muted-grey mt-2 leading-relaxed">{e.body}</p>
                    </div>
                  </article>
                ))}
              </div>
            </div>
          )}

          {/* 13. PATIENT PROFILE & DENTAL HISTORY */}
          {section === 'profile' && (
            <div className="space-y-6">
              <div className="d360-hero-surface rounded-[24px] p-6 sm:p-7 text-white shadow-hero flex flex-col sm:flex-row sm:items-center justify-between gap-4">
                <div className="flex items-center gap-4">
                  <UserAvatar name={profile.full_name} size="lg" tone="mint" />
                  <div>
                    <h1 className="font-display text-2xl font-bold tracking-tight">{profile.full_name}</h1>
                    <p className="text-xs text-light-mint/90 mt-1 flex flex-wrap items-center gap-2">
                      <span className="font-mono bg-white/[0.12] px-2 py-0.5 rounded-full">{profile.patient_code}</span>
                      <span className="uppercase">{profile.preferred_language}</span>
                      {profile.assigned_doctor && <span>· {profile.assigned_doctor.full_name}</span>}
                    </p>
                  </div>
                </div>
                <button
                  type="button"
                  onClick={toggleMemoryMode}
                  className="px-4 py-2.5 rounded-xl bg-white/[0.14] border border-white/20 text-xs font-bold text-white hover:bg-white/[0.22] transition shrink-0"
                >
                  {profile.memory_support_mode ? 'Memory Support: On' : 'Memory Support: Off'}
                </button>
              </div>

              <div className="grid grid-cols-1 lg:grid-cols-12 gap-6 items-start">
                <form onSubmit={saveProfile} className="lg:col-span-6 d360-card p-6 space-y-4">
                  <h2 className="font-display text-lg font-bold text-charcoal">Profile & Care Preferences</h2>
                  <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
                    <div>
                      <label htmlFor="pf-name" className="block text-xs font-bold mb-1">Full name</label>
                      <input id="pf-name" value={profileForm.full_name || ''} onChange={(e) => setProfileForm({ ...profileForm, full_name: e.target.value })} className="d360-input h-11" />
                    </div>
                    <div>
                      <label htmlFor="pf-phone" className="block text-xs font-bold mb-1">Phone</label>
                      <input id="pf-phone" value={profileForm.phone || ''} onChange={(e) => setProfileForm({ ...profileForm, phone: e.target.value })} className="d360-input h-11" />
                    </div>
                    <div>
                      <label htmlFor="pf-lang" className="block text-xs font-bold mb-1">Preferred language</label>
                      <select id="pf-lang" value={profileForm.preferred_language || 'en'} onChange={(e) => setProfileForm({ ...profileForm, preferred_language: e.target.value })} className="d360-input h-11">
                        <option value="en">English</option>
                        <option value="hi">हिन्दी (Hindi)</option>
                        <option value="mr">मराठी (Marathi)</option>
                      </select>
                    </div>
                    <div>
                      <label htmlFor="pf-doc" className="block text-xs font-bold mb-1">Assigned verified dentist</label>
                      <select id="pf-doc" value={profileForm.assigned_doctor_id || ''} onChange={(e) => setProfileForm({ ...profileForm, assigned_doctor_id: e.target.value })} className="d360-input h-11">
                        <option value="">None selected</option>
                        {doctors.map((d) => <option key={d.id} value={d.id}>{d.full_name}</option>)}
                      </select>
                    </div>
                    <div>
                      <label htmlFor="pf-ec-name" className="block text-xs font-bold mb-1">Emergency contact</label>
                      <input id="pf-ec-name" value={profileForm.emergency_contact_name || ''} onChange={(e) => setProfileForm({ ...profileForm, emergency_contact_name: e.target.value })} className="d360-input h-11" />
                    </div>
                    <div>
                      <label htmlFor="pf-ec-phone" className="block text-xs font-bold mb-1">Emergency phone</label>
                      <input id="pf-ec-phone" value={profileForm.emergency_contact_phone || ''} onChange={(e) => setProfileForm({ ...profileForm, emergency_contact_phone: e.target.value })} className="d360-input h-11" />
                    </div>
                    <div className="sm:col-span-2">
                      <label htmlFor="pf-allergy" className="block text-xs font-bold mb-1">Allergies</label>
                      <input id="pf-allergy" value={profileForm.allergies || ''} onChange={(e) => setProfileForm({ ...profileForm, allergies: e.target.value })} className="d360-input h-11" />
                    </div>
                    <div className="sm:col-span-2">
                      <label htmlFor="pf-meds" className="block text-xs font-bold mb-1">Medications</label>
                      <input id="pf-meds" value={profileForm.medications || ''} onChange={(e) => setProfileForm({ ...profileForm, medications: e.target.value })} className="d360-input h-11" />
                    </div>
                  </div>
                  <div className="rounded-xl bg-soft-cream/75 border border-warm-border px-4 py-2">
                    <ToggleSwitch
                      checked={Boolean(profileForm.memory_support_mode)}
                      onChange={(v) => setProfileForm({ ...profileForm, memory_support_mode: v })}
                      label="Alzheimer’s / Memory-Support Mode"
                      description="Larger readable typography and bigger tap targets across every screen"
                    />
                  </div>
                  <button type="submit" className="d360-btn-primary w-full h-12 text-sm">
                    Save Profile Changes
                  </button>
                  <p className="text-xs text-muted-grey text-center">
                    Updates preserve your prior dental history automatically.
                  </p>
                </form>

                <div className="lg:col-span-6 space-y-4">
                  <div className="flex items-center justify-between">
                    <h2 className="font-display text-lg font-bold text-charcoal">Immutable Dental History</h2>
                    <button
                      type="button"
                      onClick={() => setSection('history')}
                      className="text-xs font-bold text-deep-teal hover:underline"
                    >
                      Full view →
                    </button>
                  </div>
                  {renderTimeline(history.slice(0, 6))}
                </div>
              </div>
            </div>
          )}
        </>
      )}
    </PortalShell>
  );
};
