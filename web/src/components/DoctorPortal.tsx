import React, { useEffect, useState } from 'react';
import {
  LayoutDashboard,
  Users,
  QrCode,
  Calendar,
  History,
  BarChart3,
  MessageSquareWarning,
  Radio,
  FileText,
  Settings,
  Box,
  PlayCircle,
  Search,
  CheckCircle2,
  Clock,
  ShieldCheck,
  AlertCircle,
  Plus,
  ArrowRight,
  Phone,
  Stethoscope,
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
import { apiRequest, formatDateTime, formatShortDate, formatTime12h } from '../lib/api';
import { DoctorSummary, PatientProfile } from '../types';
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
  StatTile,
  StatusBadge,
  UserAvatar,
  useToast,
} from './ui';

type DoctorSection =
  | 'overview'
  | 'patients'
  | 'qr'
  | 'appointments'
  | 'history'
  | 'reports'
  | 'discomfort'
  | 'tracking'
  | 'notes'
  | 'studio'
  | 'videos'
  | 'settings';

type PatientTab = 'overview' | 'history' | 'denture' | 'activity' | 'appointments' | 'notes' | 'tracking';

const DAY_NAMES = ['Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat', 'Sun'];

export const DoctorPortal: React.FC = () => {
  const { pushToast } = useToast();
  const [section, setSection] = useState<DoctorSection>('overview');
  const [summary, setSummary] = useState<any>(null);
  const [patients, setPatients] = useState<any[]>([]);
  const [appointments, setAppointments] = useState<any[]>([]);
  const [apptFilter, setApptFilter] = useState<string>('all');
  const [discomfort, setDiscomfort] = useState<any[]>([]);
  const [searchQ, setSearchQ] = useState('');
  const [loading, setLoading] = useState(true);
  const [feedback, setFeedback] = useState<{ kind: 'success' | 'error' | 'info'; msg: string } | null>(null);

  // Selected Patient Detail State
  const [selectedPatientId, setSelectedPatientId] = useState<string | null>(null);
  const [patientDetail, setPatientDetail] = useState<PatientProfile | null>(null);
  const [patientTab, setPatientTab] = useState<PatientTab>('overview');
  const [patientHistory, setPatientHistory] = useState<any[]>([]);
  const [patientActivity, setPatientActivity] = useState<any>(null);
  const [patientNotes, setPatientNotes] = useState<any[]>([]);
  const [patientAppts, setPatientAppts] = useState<any[]>([]);
  const [instrDraft, setInstrDraft] = useState('');

  // QR Scanner State
  const [qrInput, setQrInput] = useState('');
  const [qrEmergency, setQrEmergency] = useState(false);
  const [qrReason, setQrReason] = useState('');
  const [qrResult, setQrResult] = useState<any>(null);
  const [qrLogs, setQrLogs] = useState<any[]>([]);

  // Clinical Note Form
  const [notePatientId, setNotePatientId] = useState('');
  const [noteTitle, setNoteTitle] = useState('');
  const [noteBody, setNoteBody] = useState('');
  const [noteOverride, setNoteOverride] = useState('');
  const [selectedNotesList, setSelectedNotesList] = useState<any[]>([]);

  // Discomfort review modal
  const [reviewItem, setReviewItem] = useState<any | null>(null);
  const [reviewResponse, setReviewResponse] = useState('');
  const [reviewStatus, setReviewStatus] = useState<'reviewed' | 'resolved'>('reviewed');

  // Appointment completion & reschedule modals
  const [editingAppt, setEditingAppt] = useState<any | null>(null);
  const [consultNotes, setConsultNotes] = useState('');
  const [followUpDate, setFollowUpDate] = useState('');
  const [rescheduleAppt, setRescheduleAppt] = useState<any | null>(null);
  const [reschedDate, setReschedDate] = useState('');
  const [reschedSlot, setReschedSlot] = useState('10:00');

  // Profile & availability settings
  const [docForm, setDocForm] = useState<Partial<DoctorSummary>>({});
  const [availSlots, setAvailSlots] = useState<
    Array<{ day_of_week: number; start_time: string; end_time: string; slot_duration_minutes: number; is_active: boolean }>
  >([]);

  const notify = (kind: 'success' | 'error' | 'info', msg: string) => {
    setFeedback({ kind, msg });
    pushToast(kind, msg);
  };

  const loadCore = async () => {
    setLoading(true);
    try {
      const sum = await apiRequest('/doctors/dashboard/summary');
      setSummary(sum);
      setDocForm({
        full_name: sum.doctor.full_name,
        phone: sum.doctor.phone || '',
        qualification: sum.doctor.qualification,
        specialization: sum.doctor.specialization,
        clinic_name: sum.doctor.clinic_name || '',
        clinic_address: sum.doctor.clinic_address || '',
        bio: sum.doctor.bio || '',
        years_experience: sum.doctor.years_experience,
        consultation_fee: sum.doctor.consultation_fee || 0,
      });
      setAvailSlots(
        (sum.doctor.availability || []).map((a: any) => ({
          day_of_week: a.day_of_week,
          start_time: a.start_time,
          end_time: a.end_time,
          slot_duration_minutes: a.slot_duration_minutes,
          is_active: a.is_active,
        })),
      );
      const [pList, aList, dList, qLogs] = await Promise.all([
        apiRequest<any[]>(`/doctors/${sum.doctor.id}/patients`),
        apiRequest<any[]>('/appointments'),
        apiRequest<any[]>('/doctors/me/discomfort-reports'),
        apiRequest<any[]>('/qr/access-logs'),
      ]);
      setPatients(pList);
      setAppointments(aList);
      setDiscomfort(dList);
      setQrLogs(qLogs);
      if (pList.length > 0 && !notePatientId) setNotePatientId(pList[0].id);
    } catch (err: any) {
      notify('error', err.message);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadCore();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  useEffect(() => {
    if (notePatientId && section === 'notes') {
      apiRequest<any[]>(`/doctors/patients/${notePatientId}/clinical-notes`)
        .then(setSelectedNotesList)
        .catch(() => setSelectedNotesList([]));
    }
  }, [notePatientId, section]);

  const openPatientDetail = async (id: string, tab: PatientTab = 'overview') => {
    setSelectedPatientId(id);
    setPatientTab(tab);
    setSection('patients');
    try {
      const [detail, hist, act, notes, appts] = await Promise.all([
        apiRequest<PatientProfile>(`/patients/${id}`),
        apiRequest<any[]>(`/patients/${id}/history`),
        apiRequest<any>(`/patients/${id}/activity?days=14`),
        apiRequest<any[]>(`/doctors/patients/${id}/clinical-notes`),
        apiRequest<any[]>(`/appointments?patient_id=${id}`),
      ]);
      setPatientDetail(detail);
      setInstrDraft(detail.doctor_care_instructions || '');
      setPatientHistory(hist);
      setPatientActivity(act);
      setPatientNotes(notes);
      setPatientAppts(appts);
    } catch (err: any) {
      notify('error', err.message);
    }
  };

  const savePatientInstructions = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!patientDetail || !instrDraft.trim()) return;
    try {
      await apiRequest(`/doctors/patients/${patientDetail.id}/instructions`, {
        method: 'PUT',
        body: JSON.stringify({ doctor_care_instructions: instrDraft.trim(), update_bedtime_override: true }),
      });
      notify('success', 'Personalized instructions saved and synced to the patient’s bedtime alarm.');
      await openPatientDetail(patientDetail.id, 'overview');
    } catch (err: any) {
      notify('error', err.message);
    }
  };

  const handleQrScan = async (e: React.FormEvent) => {
    e.preventDefault();
    setFeedback(null);
    setQrResult(null);
    try {
      const res = await apiRequest('/qr/scan', {
        method: 'POST',
        body: JSON.stringify({
          token: qrInput.trim(),
          emergency_override: qrEmergency,
          reason: qrReason.trim() || undefined,
        }),
      });
      setQrResult(res);
      notify('success', `Access granted (${res.access_mode.replace(/_/g, ' ')}). Audit entry recorded.`);
      setQrLogs(await apiRequest<any[]>('/qr/access-logs'));
    } catch (err: any) {
      notify('error', err.message);
    }
  };

  const handleCreateNote = async (e: React.FormEvent) => {
    e.preventDefault();
    setFeedback(null);
    try {
      await apiRequest('/doctors/clinical-notes', {
        method: 'POST',
        body: JSON.stringify({
          patient_id: notePatientId,
          title: noteTitle.trim(),
          body: noteBody.trim(),
          care_instruction_override: noteOverride.trim() || undefined,
        }),
      });
      setNoteTitle('');
      setNoteBody('');
      setNoteOverride('');
      notify('success', 'Clinical note saved to patient record.');
      setSelectedNotesList(await apiRequest<any[]>(`/doctors/patients/${notePatientId}/clinical-notes`));
      if (selectedPatientId === notePatientId) {
        await openPatientDetail(notePatientId, 'notes');
      }
      await loadCore();
    } catch (err: any) {
      notify('error', err.message);
    }
  };

  const handleReviewDiscomfort = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!reviewItem) return;
    try {
      await apiRequest(`/doctors/discomfort/${reviewItem.id}/review`, {
        method: 'PUT',
        body: JSON.stringify({ status: reviewStatus, doctor_response: reviewResponse }),
      });
      setReviewItem(null);
      setReviewResponse('');
      notify('success', 'Discomfort review saved and patient notified.');
      await loadCore();
    } catch (err: any) {
      notify('error', err.message);
    }
  };

  const handleAppointmentUpdate = async (
    id: string,
    statusVal: string,
    notes?: string,
    followUp?: string,
    newDate?: string,
    newSlot?: string,
  ) => {
    try {
      await apiRequest(`/appointments/${id}`, {
        method: 'PUT',
        body: JSON.stringify({
          status: statusVal,
          consultation_notes: notes || undefined,
          follow_up_date: followUp || undefined,
          appointment_date: newDate || undefined,
          slot_time: newSlot || undefined,
        }),
      });
      setEditingAppt(null);
      setRescheduleAppt(null);
      setConsultNotes('');
      setFollowUpDate('');
      notify('success', `Appointment updated to ${statusVal}.`);
      await loadCore();
    } catch (err: any) {
      notify('error', err.message);
    }
  };

  const handleSaveProfile = async (e: React.FormEvent) => {
    e.preventDefault();
    try {
      await apiRequest('/doctors/me', { method: 'PUT', body: JSON.stringify(docForm) });
      notify('success', 'Doctor profile updated.');
      await loadCore();
    } catch (err: any) {
      notify('error', err.message);
    }
  };

  const handleSaveAvailability = async () => {
    try {
      await apiRequest('/doctors/me/availability', { method: 'PUT', body: JSON.stringify(availSlots) });
      notify('success', 'Availability windows saved.');
      await loadCore();
    } catch (err: any) {
      notify('error', err.message);
    }
  };

  const filteredPatients = patients.filter(
    (p) =>
      p.full_name.toLowerCase().includes(searchQ.toLowerCase()) ||
      p.patient_code.toLowerCase().includes(searchQ.toLowerCase()),
  );
  const filteredAppointments =
    apptFilter === 'all' ? appointments : appointments.filter((a) => a.status === apptFilter);

  const openDiscomfortCount = discomfort.filter((d) => d.status === 'open').length;
  const openDiscomfortList = discomfort.filter((d) => d.status !== 'resolved').slice(0, 4);

  const navItems: NavItem[] = [
    { id: 'overview', label: 'Overview', icon: <LayoutDashboard className="w-4 h-4" /> },
    { id: 'patients', label: 'My Patients', icon: <Users className="w-4 h-4" /> },
    { id: 'qr', label: 'QR Scanner', icon: <QrCode className="w-4 h-4" /> },
    { id: 'appointments', label: 'Appointments', icon: <Calendar className="w-4 h-4" />, badge: summary?.metrics?.pending_requests || 0 },
    { id: 'history', label: 'Patient History', icon: <History className="w-4 h-4" /> },
    { id: 'reports', label: 'Hygiene Reports', icon: <BarChart3 className="w-4 h-4" /> },
    { id: 'discomfort', label: 'Discomfort Reports', icon: <MessageSquareWarning className="w-4 h-4" />, badge: openDiscomfortCount },
    { id: 'tracking', label: 'Denture Tracking', icon: <Radio className="w-4 h-4" /> },
    { id: 'notes', label: 'Clinical Notes', icon: <FileText className="w-4 h-4" /> },
    { id: 'studio', label: '3D Denture Studio', icon: <Box className="w-4 h-4" /> },
    { id: 'videos', label: 'Video Learning Hub', icon: <PlayCircle className="w-4 h-4" /> },
    { id: 'settings', label: 'Settings', icon: <Settings className="w-4 h-4" /> },
  ];

  return (
    <PortalShell
      portalTitle="Doctor Portal"
      portalTheme="doctor"
      navItems={navItems}
      activeId={section}
      onSelect={(id) => {
        setSection(id as DoctorSection);
        setFeedback(null);
      }}
      sidebarFooterLabel={summary?.doctor?.specialization || 'Clinical Practitioner'}
      headerExtra={
        <div className="relative w-full">
          <Search className="w-4 h-4 text-subtle-grey absolute left-3 top-3" aria-hidden="true" />
          <input
            type="search"
            aria-label="Search patients"
            value={searchQ}
            onChange={(e) => {
              setSearchQ(e.target.value);
              if (section !== 'patients' && e.target.value.trim()) {
                setSelectedPatientId(null);
                setPatientDetail(null);
                setSection('patients');
              }
            }}
            placeholder="Search patient name or ID code…"
            className="w-full h-10 pl-9 pr-3 rounded-xl border border-warm-border bg-white text-sm"
          />
        </div>
      }
      headerActions={
        summary && (
          <>
            <span className="hidden xl:inline-flex items-center gap-1.5 px-3 py-1 rounded-full bg-light-mint border border-mint-border text-xs font-semibold text-deep-teal">
              <ShieldCheck className="w-3.5 h-3.5" />
              {summary.doctor.verification_status === 'verified' ? 'Verified License' : summary.doctor.verification_status}
            </span>
            <button
              type="button"
              onClick={() => setSection('qr')}
              className="d360-btn-primary px-4 py-2 text-xs"
            >
              <QrCode className="w-3.5 h-3.5" />
              Scan Patient QR
            </button>
          </>
        )
      }
    >
      {feedback && (
        <div className="mb-5">
          <AlertBox kind={feedback.kind} onDismiss={() => setFeedback(null)}>{feedback.msg}</AlertBox>
        </div>
      )}

      {loading || !summary ? (
        <LoadingSkeleton variant="dashboard" />
      ) : (
        <>
          {summary.doctor.verification_status !== 'verified' && (
            <div className="mb-5">
              <AlertBox kind="info">
                <strong>Verification pending:</strong> Your dental license ({summary.doctor.license_number}) is currently{' '}
                <strong>{summary.doctor.verification_status}</strong>. An administrator must verify your profile before you can accept appointments or scan patient QR credentials.
              </AlertBox>
            </div>
          )}

          {/* 1. CLINICAL OVERVIEW */}
          {section === 'overview' && (
            <div className="space-y-6">
              <PageHeading
                title="Prosthodontic Practice Summary"
                description={`${summary.doctor.full_name} · ${summary.doctor.specialization} · ${summary.doctor.clinic_name || 'Clinical Practice'}`}
                badge={<StatusBadge status={summary.doctor.verification_status} label={summary.doctor.verification_status === 'verified' ? 'Verified Practice' : summary.doctor.verification_status} dot />}
                actions={
                  <span className="inline-flex items-center gap-1.5 text-xs font-medium text-muted-grey bg-soft-cream border border-warm-border px-3 py-1.5 rounded-full">
                    <Clock className="w-3.5 h-3.5 text-deep-teal" />
                    {new Date().toLocaleDateString('en-IN', { weekday: 'long', day: 'numeric', month: 'short' })}
                  </span>
                }
              />

              {/* Hairline-Divided Clinical Metric Strip (distinct from Patient bento) */}
              <section className="d360-card overflow-hidden grid grid-cols-1 sm:grid-cols-2 xl:grid-cols-4 divide-y sm:divide-y-0 sm:divide-x divide-warm-border">
                <div className="p-5 flex items-start justify-between gap-3">
                  <div>
                    <p className="text-xs font-semibold text-muted-grey">Assigned Patients</p>
                    <p className="mt-2 font-display text-3xl font-bold text-charcoal tabular-nums">
                      {summary.metrics.assigned_patients}
                    </p>
                    <p className="mt-1.5 text-xs text-deep-teal font-medium">
                      {summary.metrics.memory_support_patients} memory-support active
                    </p>
                  </div>
                  <span className="w-10 h-10 rounded-xl bg-light-mint text-deep-teal flex items-center justify-center shrink-0">
                    <Users className="w-5 h-5" />
                  </span>
                </div>

                <div className="p-5 flex items-start justify-between gap-3">
                  <div>
                    <p className="text-xs font-semibold text-muted-grey">Today’s Appointments</p>
                    <p className="mt-2 font-display text-3xl font-bold text-charcoal tabular-nums">
                      {summary.metrics.today_appointments}
                    </p>
                    <p className="mt-1.5 text-xs text-muted-grey">
                      {summary.metrics.pending_requests} awaiting confirmation
                    </p>
                  </div>
                  <span className="w-10 h-10 rounded-xl bg-soft-cream text-deep-teal flex items-center justify-center shrink-0">
                    <Calendar className="w-5 h-5" />
                  </span>
                </div>

                <div className={`p-5 flex items-start justify-between gap-3 ${summary.metrics.open_discomfort_reports > 0 ? 'bg-[#FCEEEC]/55' : ''}`}>
                  <div>
                    <p className="text-xs font-semibold text-muted-grey">Open Discomfort Reports</p>
                    <p className={`mt-2 font-display text-3xl font-bold tabular-nums ${summary.metrics.open_discomfort_reports > 0 ? 'text-[#8E352A]' : 'text-charcoal'}`}>
                      {summary.metrics.open_discomfort_reports}
                    </p>
                    <p className="mt-1.5 text-xs text-muted-grey">Sorted by patient severity</p>
                  </div>
                  <span className="w-10 h-10 rounded-xl bg-[#FCEEEC] text-[#8E352A] flex items-center justify-center shrink-0">
                    <AlertCircle className="w-5 h-5" />
                  </span>
                </div>

                <div className="p-5 flex items-start justify-between gap-3">
                  <div>
                    <p className="text-xs font-semibold text-muted-grey">Pending Follow-Ups</p>
                    <p className="mt-2 font-display text-3xl font-bold text-charcoal tabular-nums">
                      {summary.metrics.pending_follow_ups}
                    </p>
                    <p className="mt-1.5 text-xs text-muted-grey">Upcoming check-in visits</p>
                  </div>
                  <span className="w-10 h-10 rounded-xl bg-light-mint text-emerald flex items-center justify-center shrink-0">
                    <CheckCircle2 className="w-5 h-5" />
                  </span>
                </div>
              </section>

              {/* Hygiene Activity Chart + Dark Forest Chairside Queue */}
              <div className="grid grid-cols-1 lg:grid-cols-12 gap-5 items-stretch">
                <div className="lg:col-span-7 d360-card p-6 flex flex-col justify-between">
                  <div>
                    <h2 className="font-display text-lg font-bold text-charcoal">7-Day Patient Hygiene Activity</h2>
                    <p className="text-xs text-muted-grey mt-0.5 mb-4">
                      Distinguishes completed, unconfirmed, and skipped entries across assigned patients.
                    </p>
                  </div>
                  <div className="h-[270px]">
                    <ResponsiveContainer width="100%" height="100%">
                      <BarChart data={summary.hygiene_trend}>
                        <CartesianGrid strokeDasharray="3 3" stroke="#EFECE5" vertical={false} />
                        <XAxis dataKey="label" tick={{ fill: '#526065', fontSize: 12 }} axisLine={false} tickLine={false} />
                        <YAxis tick={{ fill: '#526065', fontSize: 12 }} allowDecimals={false} axisLine={false} tickLine={false} />
                        <Tooltip contentStyle={{ borderRadius: 12, borderColor: '#E4DFD4', fontSize: 12 }} />
                        <Legend wrapperStyle={{ fontSize: 12 }} />
                        <Bar isAnimationActive={false} dataKey="completed" name="Completed" stackId="h" fill="#155E63" />
                        <Bar isAnimationActive={false} dataKey="not_confirmed" name="Not confirmed" stackId="h" fill="#3D8B78" />
                        <Bar isAnimationActive={false} dataKey="skipped" name="Skipped" stackId="h" fill="#899497" radius={[5, 5, 0, 0]} />
                      </BarChart>
                    </ResponsiveContainer>
                  </div>
                </div>

                {/* Dark Forest Today's Schedule Chairside Queue */}
                <div className="lg:col-span-5 d360-forest-surface rounded-[20px] p-6 text-white shadow-elevated flex flex-col justify-between gap-4">
                  <div className="flex items-start justify-between gap-2">
                    <div>
                      <h2 className="font-display text-lg font-bold text-white">Today’s Schedule</h2>
                      <p className="text-xs text-light-mint/75 mt-0.5">Prosthodontic chairside queue</p>
                    </div>
                    <span className="px-2.5 py-1 rounded-full bg-white/[0.12] text-[11px] font-semibold text-light-mint tabular-nums">
                      {summary.today_appointments.length} visits
                    </span>
                  </div>

                  {summary.today_appointments.length === 0 ? (
                    <div className="rounded-2xl bg-white/[0.08] border border-white/10 p-6 text-center text-sm text-light-mint/[0.85] my-auto">
                      No visits scheduled for today. Check upcoming appointments anytime.
                    </div>
                  ) : (
                    <ul className="divide-y divide-white/12 flex-1">
                      {summary.today_appointments.map((a: any) => (
                        <li key={a.id} className="py-3.5 first:pt-1 flex items-start justify-between gap-3">
                          <div className="min-w-0">
                            <p className="text-[11px] font-semibold text-[#8AD4BF] tabular-nums">
                              {formatTime12h(a.slot_time)}
                            </p>
                            <p className="text-sm font-bold text-white truncate mt-0.5">{a.patient_name}</p>
                            <p className="text-xs text-light-mint/[0.78] truncate">{a.reason}</p>
                          </div>
                          <div className="flex items-center gap-1.5 shrink-0 pt-1">
                            {a.status === 'requested' && (
                              <button
                                type="button"
                                onClick={() => handleAppointmentUpdate(a.id, 'confirmed')}
                                className="px-2.5 py-1 rounded-lg bg-light-mint text-dark-forest text-[11px] font-bold hover:bg-white transition"
                              >
                                Confirm
                              </button>
                            )}
                            <button
                              type="button"
                              onClick={() => openPatientDetail(a.patient_id, 'overview')}
                              className="px-2.5 py-1 rounded-lg border border-white/25 text-white text-[11px] font-semibold hover:bg-white/[0.12] transition"
                            >
                              Open
                            </button>
                          </div>
                        </li>
                      ))}
                    </ul>
                  )}

                  <button
                    type="button"
                    onClick={() => setSection('appointments')}
                    className="inline-flex items-center justify-center gap-1.5 py-2.5 rounded-xl bg-white/10 hover:bg-white/[0.16] border border-white/15 text-xs font-semibold text-white transition"
                  >
                    Manage full schedule <ArrowRight className="w-3.5 h-3.5" />
                  </button>
                </div>
              </div>

              {/* Priority Discomfort Triage + Recent Record Updates */}
              <div className="grid grid-cols-1 lg:grid-cols-12 gap-5">
                <div className="lg:col-span-6 d360-card p-6">
                  <div className="flex items-center justify-between gap-2 mb-4">
                    <div>
                      <h2 className="font-display text-base font-bold text-charcoal">Priority Discomfort Triage</h2>
                      <p className="text-xs text-muted-grey">Patient-reported fit or mucosal irritation alerts</p>
                    </div>
                    <button
                      type="button"
                      onClick={() => setSection('discomfort')}
                      className="text-xs font-bold text-deep-teal hover:underline"
                    >
                      View all ({discomfort.length})
                    </button>
                  </div>
                  {openDiscomfortList.length === 0 ? (
                    <p className="text-sm text-muted-grey py-6 text-center">No open discomfort reports right now.</p>
                  ) : (
                    <ul className="divide-y divide-[#F0ECE3]">
                      {openDiscomfortList.map((d) => (
                        <li key={d.id} className="py-3.5 first:pt-0 last:pb-0 flex items-start justify-between gap-3">
                          <div className="min-w-0">
                            <div className="flex flex-wrap items-center gap-2">
                              <span
                                className={`text-[11px] font-bold px-2 py-0.5 rounded-full ${
                                  d.severity >= 4
                                    ? 'bg-[#FCEEEC] text-[#8E352A] border border-[#EACDC8]'
                                    : 'bg-[#FBF3E4] text-[#7A4E0D] border border-[#EBD8B4]'
                                }`}
                              >
                                Severity {d.severity}/5
                              </span>
                              <span className="text-sm font-bold text-charcoal">{d.patient_name}</span>
                            </div>
                            <p className="text-xs text-muted-grey mt-1 leading-relaxed">
                              <strong className="capitalize text-charcoal/[0.85]">{d.symptom_type.replace(/_/g, ' ')}</strong> — {d.location}. {d.description}
                            </p>
                          </div>
                          <button
                            type="button"
                            onClick={() => {
                              setReviewItem(d);
                              setReviewResponse(d.doctor_response || '');
                            }}
                            className="d360-btn-primary px-3 py-1.5 text-xs shrink-0"
                          >
                            Review
                          </button>
                        </li>
                      ))}
                    </ul>
                  )}
                </div>

                <div className="lg:col-span-6 d360-card p-6">
                  <div className="flex items-center justify-between gap-2 mb-4">
                    <div>
                      <h2 className="font-display text-base font-bold text-charcoal">Recent Patient Record Updates</h2>
                      <p className="text-xs text-muted-grey">Immutable clinical history feed</p>
                    </div>
                    <button
                      type="button"
                      onClick={() => setSection('history')}
                      className="text-xs font-bold text-deep-teal hover:underline"
                    >
                      All patients
                    </button>
                  </div>
                  <ol className="relative space-y-4 before:absolute before:left-[7px] before:top-2 before:bottom-2 before:w-px before:bg-warm-border">
                    {summary.recent_activity.map((ev: any) => (
                      <li key={ev.id} className="relative pl-6">
                        <span className="absolute left-0.5 top-1.5 w-3 h-3 rounded-full bg-deep-teal ring-4 ring-white" aria-hidden="true" />
                        <div className="flex flex-wrap items-baseline justify-between gap-2">
                          <button
                            type="button"
                            onClick={() => openPatientDetail(ev.patient_id, 'history')}
                            className="text-sm font-bold text-deep-teal hover:underline text-left"
                          >
                            {ev.patient_name}
                          </button>
                          <span className="text-[11px] text-muted-grey tabular-nums">{formatDateTime(ev.recorded_at)}</span>
                        </div>
                        <p className="text-xs text-charcoal/[0.85] mt-0.5">{ev.title}</p>
                      </li>
                    ))}
                  </ol>
                </div>
              </div>
            </div>
          )}

          {/* 2. MY PATIENTS & 7-TAB DETAIL RECORD */}
          {section === 'patients' && (
            <div>
              {selectedPatientId && patientDetail ? (
                <div className="space-y-5">
                  <button
                    type="button"
                    onClick={() => {
                      setSelectedPatientId(null);
                      setPatientDetail(null);
                    }}
                    className="inline-flex items-center gap-1 text-sm font-semibold text-deep-teal hover:underline"
                  >
                    ← Back to assigned patients
                  </button>

                  {/* Deep Teal Patient Banner Header */}
                  <div className="d360-hero-surface rounded-[24px] p-6 text-white shadow-hero flex flex-col md:flex-row md:items-center justify-between gap-4">
                    <div className="flex items-center gap-4">
                      <UserAvatar name={patientDetail.full_name} size="lg" tone="mint" />
                      <div>
                        <div className="flex flex-wrap items-center gap-2">
                          <h1 className="font-display text-2xl font-bold tracking-tight">{patientDetail.full_name}</h1>
                          <span className="px-2.5 py-0.5 rounded-full bg-white/15 text-[11px] font-mono">
                            {patientDetail.patient_code}
                          </span>
                        </div>
                        <div className="mt-1.5 flex flex-wrap items-center gap-2 text-xs text-light-mint/90">
                          <span className="uppercase">{patientDetail.preferred_language}</span>
                          {patientDetail.alzheimers_flag && (
                            <span className="px-2.5 py-0.5 rounded-full bg-light-mint text-dark-forest font-semibold">
                              Memory Support Profile
                            </span>
                          )}
                          <span className="px-2.5 py-0.5 rounded-full bg-dark-forest/60 border border-white/15">
                            {patientDetail.assigned_doctor_id === summary.doctor.id ? 'Assigned Patient' : 'QR Authorized'}
                          </span>
                        </div>
                      </div>
                    </div>

                    {patientDetail.emergency_contact_phone && (
                      <div className="rounded-2xl bg-white/[0.12] border border-white/[0.16] px-4 py-3 text-xs shrink-0">
                        <p className="text-light-mint/80 font-semibold">Emergency Contact</p>
                        <p className="text-white font-bold mt-0.5">{patientDetail.emergency_contact_name || 'Family'}</p>
                        <p className="text-light-mint tabular-nums inline-flex items-center gap-1 mt-0.5">
                          <Phone className="w-3 h-3" /> {patientDetail.emergency_contact_phone}
                        </p>
                      </div>
                    )}
                  </div>

                  <div className="dcc-tablist" role="tablist" aria-label="Patient record tabs">
                    {(
                      [
                        ['overview', 'Overview'],
                        ['history', 'Dental History'],
                        ['denture', 'Denture Details'],
                        ['activity', 'Activity'],
                        ['appointments', 'Appointments'],
                        ['notes', 'Clinical Notes'],
                        ['tracking', 'Tracking'],
                      ] as Array<[PatientTab, string]>
                    ).map(([id, label]) => (
                      <button
                        key={id}
                        type="button"
                        role="tab"
                        aria-selected={patientTab === id}
                        onClick={() => setPatientTab(id)}
                        className="dcc-tab"
                      >
                        {label}
                      </button>
                    ))}
                  </div>

                  {patientTab === 'overview' && (
                    <div className="grid grid-cols-1 lg:grid-cols-12 gap-5">
                      <div className="lg:col-span-7 d360-card p-6 space-y-4">
                        <h3 className="font-display text-base font-bold text-charcoal">Clinical Summary</h3>
                        <dl className="grid grid-cols-1 sm:grid-cols-2 gap-4 text-sm">
                          <div className="p-3.5 rounded-xl bg-warm-ivory border border-warm-border">
                            <dt className="text-xs text-muted-grey">Phone</dt>
                            <dd className="font-semibold tabular-nums mt-0.5">{patientDetail.phone || '—'}</dd>
                          </div>
                          <div className="p-3.5 rounded-xl bg-warm-ivory border border-warm-border">
                            <dt className="text-xs text-muted-grey">Date of Birth</dt>
                            <dd className="font-semibold tabular-nums mt-0.5">{formatShortDate(patientDetail.date_of_birth)}</dd>
                          </div>
                          <div className="p-3.5 rounded-xl bg-[#FCEEEC]/60 border border-[#EACDC8]">
                            <dt className="text-xs text-[#8E352A] font-semibold">Allergies</dt>
                            <dd className="font-semibold text-charcoal mt-0.5">{patientDetail.allergies || 'None recorded'}</dd>
                          </div>
                          <div className="p-3.5 rounded-xl bg-light-mint/[0.55] border border-mint-border">
                            <dt className="text-xs text-deep-teal font-semibold">Medications</dt>
                            <dd className="font-semibold text-charcoal mt-0.5">{patientDetail.medications || 'None recorded'}</dd>
                          </div>
                        </dl>
                        {patientDetail.dentures[0] && (
                          <div className="p-4 rounded-xl bg-soft-cream/75 border border-warm-border flex flex-wrap items-center justify-between gap-3">
                            <div>
                              <p className="text-xs text-muted-grey font-semibold">Active Prosthesis</p>
                              <p className="text-sm font-bold text-charcoal">{patientDetail.dentures[0].label}</p>
                            </div>
                            <button
                              type="button"
                              onClick={() => setPatientTab('denture')}
                              className="d360-btn-mint px-3.5 py-2 text-xs"
                            >
                              Open 3D Explorer
                            </button>
                          </div>
                        )}
                      </div>

                      <form onSubmit={savePatientInstructions} className="lg:col-span-5 d360-card-cream p-6 space-y-3">
                        <h3 className="font-display text-base font-bold text-charcoal">
                          Personalized Dentist Care Instructions
                        </h3>
                        <p className="text-xs text-muted-grey leading-relaxed">
                          Overrides the generic bedtime denture-removal alarm message on the patient’s device.
                        </p>
                        <textarea
                          rows={5}
                          value={instrDraft}
                          onChange={(e) => setInstrDraft(e.target.value)}
                          placeholder="Enter personalized denture removal and soaking instructions…"
                          className="d360-input py-3"
                        />
                        <button type="submit" className="d360-btn-primary w-full h-11 text-sm">
                          Update & Sync Instructions
                        </button>
                      </form>
                    </div>
                  )}

                  {patientTab === 'history' && (
                    <div className="space-y-3">
                      {patientHistory.map((h) => (
                        <div key={h.id} className="d360-card p-5">
                          <div className="flex flex-wrap items-center justify-between gap-2">
                            <h4 className="text-sm font-bold text-charcoal">{h.title}</h4>
                            <span className="text-xs text-muted-grey bg-soft-cream px-2.5 py-0.5 rounded-full tabular-nums">
                              {formatDateTime(h.recorded_at)}
                            </span>
                          </div>
                          <p className="mt-1.5 text-sm text-muted-grey">{h.description}</p>
                          <p className="mt-2 text-xs text-subtle-grey">
                            Recorded by {h.recorded_by_name} ({h.recorded_by_role}) · {h.record_type}
                          </p>
                        </div>
                      ))}
                    </div>
                  )}

                  {patientTab === 'denture' && (
                    <div className="space-y-5">
                      <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                        {patientDetail.dentures.map((d) => (
                          <div key={d.id} className="d360-card p-5 space-y-2">
                            <div className="flex items-start justify-between gap-2">
                              <div>
                                <h4 className="font-display font-bold text-charcoal">{d.label}</h4>
                                <p className="text-xs text-muted-grey font-mono">{d.denture_code}</p>
                              </div>
                              <StatusBadge status={d.status} dot />
                            </div>
                            <p className="text-sm text-deep-teal font-semibold">
                              {d.denture_type === 'rpd' ? 'Removable Partial Denture (RPD)' : 'Complete Denture'} ({d.arch})
                            </p>
                            <p className="text-sm text-muted-grey">Material: {d.material || '—'}</p>
                            {d.clasp_details && <p className="text-sm text-muted-grey">Clasps: {d.clasp_details}</p>}
                            <p className="text-xs text-muted-grey tabular-nums">
                              Fitted: {formatShortDate(d.fitting_date)} · Replacement due: {formatShortDate(d.replacement_due_date)}
                            </p>
                          </div>
                        ))}
                      </div>
                      <DentureStudio
                        key={patientDetail.id}
                        variant="compact"
                        initialMode={patientDetail.dentures[0]?.denture_type === 'rpd' ? 'rpd' : 'complete'}
                      />
                    </div>
                  )}

                  {patientTab === 'activity' && patientActivity && (
                    <div className="space-y-5">
                      <div className="grid grid-cols-2 sm:grid-cols-4 gap-4">
                        <StatTile label="Completed (14d)" value={patientActivity.totals.completed} tone="mint" icon={<CheckCircle2 className="w-5 h-5" />} />
                        <StatTile label="Not confirmed" value={patientActivity.totals.not_confirmed} tone="amber" icon={<Clock className="w-5 h-5" />} />
                        <StatTile label="Skipped" value={patientActivity.totals.skipped} tone="cream" icon={<AlertCircle className="w-5 h-5" />} />
                        <StatTile label="Not recorded" value={patientActivity.totals.not_recorded} icon={<FileText className="w-5 h-5" />} />
                      </div>
                      <div className="d360-card p-5 h-[290px]">
                        <ResponsiveContainer width="100%" height="100%">
                          <BarChart data={patientActivity.series}>
                            <CartesianGrid strokeDasharray="3 3" stroke="#EFECE5" vertical={false} />
                            <XAxis dataKey="label" tick={{ fill: '#526065', fontSize: 11 }} />
                            <YAxis allowDecimals={false} tick={{ fill: '#526065', fontSize: 11 }} />
                            <Tooltip />
                            <Legend />
                            <Bar isAnimationActive={false} dataKey="completed" name="Completed" stackId="a" fill="#155E63" />
                            <Bar isAnimationActive={false} dataKey="not_confirmed" name="Not confirmed" stackId="a" fill="#D59B38" />
                            <Bar isAnimationActive={false} dataKey="skipped" name="Skipped" stackId="a" fill="#899497" />
                          </BarChart>
                        </ResponsiveContainer>
                      </div>
                    </div>
                  )}

                  {patientTab === 'appointments' && (
                    <div tabIndex={0} role="region" aria-label="Patient appointments" className="dcc-table-region">
                      <table className="dcc-table">
                        <thead><tr><th scope="col">Date</th><th scope="col">Time</th><th scope="col">Reason</th><th scope="col">Status</th></tr></thead>
                        <tbody>
                          {patientAppts.map((a) => (
                            <tr key={a.id}>
                              <td className="tabular-nums">{formatShortDate(a.appointment_date)}</td>
                              <td className="tabular-nums">{formatTime12h(a.slot_time)}</td>
                              <td>{a.reason}</td>
                              <td><StatusBadge status={a.status} dot /></td>
                            </tr>
                          ))}
                        </tbody>
                      </table>
                    </div>
                  )}

                  {patientTab === 'notes' && (
                    <div className="space-y-4">
                      <div className="flex justify-end">
                        <button
                          type="button"
                          onClick={() => {
                            setNotePatientId(patientDetail.id);
                            setSection('notes');
                          }}
                          className="d360-btn-primary px-4 py-2 text-xs"
                        >
                          <Plus className="w-3.5 h-3.5" /> Add Clinical Note
                        </button>
                      </div>
                      {patientNotes.map((n) => (
                        <div key={n.id} className="d360-card p-5">
                          <div className="flex justify-between gap-2">
                            <h4 className="font-bold text-sm text-charcoal">{n.title}</h4>
                            <span className="text-xs text-muted-grey tabular-nums">{formatDateTime(n.created_at)}</span>
                          </div>
                          <p className="mt-1.5 text-sm text-muted-grey">{n.body}</p>
                          {n.care_instruction_override && (
                            <p className="mt-2.5 text-xs bg-light-mint/[0.65] border border-mint-border text-deep-teal px-3 py-2 rounded-xl">
                              <strong>Bedtime reminder override:</strong> {n.care_instruction_override}
                            </p>
                          )}
                        </div>
                      ))}
                    </div>
                  )}

                  {patientTab === 'tracking' && (
                    <RfidTrackingPanel patientId={patientDetail.id} dentures={patientDetail.dentures} />
                  )}
                </div>
              ) : (
                <div className="space-y-5">
                  <PageHeading
                    title="My Patients"
                    description="Only patients explicitly assigned to you or authorized via a valid QR scan appear here."
                  />
                  <div className="relative max-w-md">
                    <Search className="w-4 h-4 text-subtle-grey absolute left-3.5 top-3.5" aria-hidden="true" />
                    <input
                      type="search"
                      value={searchQ}
                      onChange={(e) => setSearchQ(e.target.value)}
                      placeholder="Filter by patient name or ID code…"
                      className="d360-input h-11 pl-10"
                    />
                  </div>
                  <div tabIndex={0} role="region" aria-label="Assigned patients table" className="dcc-table-region">
                    <table className="dcc-table">
                      <thead>
                        <tr>
                          <th scope="col">Patient</th>
                          <th scope="col">Access</th>
                          <th scope="col">Denture Type</th>
                          <th scope="col">Tasks Today</th>
                          <th scope="col">Open Discomfort</th>
                          <th scope="col">Action</th>
                        </tr>
                      </thead>
                      <tbody>
                        {filteredPatients.map((p) => (
                          <tr key={p.id}>
                            <td>
                              <div className="flex items-center gap-3">
                                <UserAvatar name={p.full_name} size="sm" tone="mint" />
                                <div>
                                  <div className="font-bold text-charcoal">{p.full_name}</div>
                                  <div className="text-xs text-muted-grey font-mono">{p.patient_code}</div>
                                </div>
                              </div>
                            </td>
                            <td>
                              <div className="flex flex-wrap items-center gap-1.5">
                                <StatusBadge status={p.access_type === 'assigned' ? 'active' : 'near'} label={p.access_type.replace('_', ' ')} dot />
                                {p.alzheimers_flag && (
                                  <span className="text-[11px] font-semibold px-2 py-0.5 rounded-full bg-soft-cream border border-warm-border text-deep-teal">
                                    Memory Mode
                                  </span>
                                )}
                              </div>
                            </td>
                            <td className="uppercase text-xs font-semibold text-charcoal">{p.denture_types.join(', ') || '—'}</td>
                            <td className="tabular-nums font-semibold">{p.completed_tasks_today}</td>
                            <td className="tabular-nums font-semibold">{p.open_discomfort_count}</td>
                            <td>
                              <button
                                type="button"
                                onClick={() => openPatientDetail(p.id, 'overview')}
                                className="d360-btn-mint px-3 py-1.5 text-xs"
                              >
                                Open record
                              </button>
                            </td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                </div>
              )}
            </div>
          )}

          {/* 3. QR SCANNER */}
          {section === 'qr' && (
            <div className="space-y-6">
              <PageHeading
                title="QR Patient Identification Scanner"
                description="Verify an opaque patient QR credential (dcc:qr:...). Zero medical data lives inside the QR — permissions are enforced server-side on every scan."
              />
              <div className="grid grid-cols-1 lg:grid-cols-12 gap-6 items-start">
                <form onSubmit={handleQrScan} className="lg:col-span-5 d360-card p-6 space-y-4">
                  <div className="flex items-center gap-2.5 text-sm font-bold text-charcoal">
                    <span className="w-9 h-9 rounded-xl bg-light-mint text-deep-teal flex items-center justify-center">
                      <ShieldCheck className="w-5 h-5" />
                    </span>
                    Verify & Open Authorized Record
                  </div>
                  <div>
                    <label htmlFor="qr-token-in" className="block text-xs font-bold text-charcoal mb-1.5">
                      Scanned QR Token
                    </label>
                    <input
                      id="qr-token-in"
                      type="text"
                      required
                      placeholder="dcc:qr:..."
                      value={qrInput}
                      onChange={(e) => setQrInput(e.target.value)}
                      className="d360-input h-11 font-mono text-xs"
                    />
                  </div>
                  <label className="flex items-start gap-2.5 text-xs text-charcoal p-3.5 rounded-xl bg-soft-cream/75 border border-warm-border cursor-pointer">
                    <input
                      type="checkbox"
                      checked={qrEmergency}
                      onChange={(e) => setQrEmergency(e.target.checked)}
                      className="mt-0.5 accent-deep-teal"
                    />
                    <span>Request documented emergency lookup (required only if unassigned; patient will be notified).</span>
                  </label>
                  {qrEmergency && (
                    <div>
                      <label htmlFor="qr-reason" className="block text-xs font-bold text-charcoal mb-1.5">
                        Clinical emergency reason (min. 8 characters)
                      </label>
                      <textarea
                        id="qr-reason"
                        rows={2}
                        required
                        value={qrReason}
                        onChange={(e) => setQrReason(e.target.value)}
                        className="d360-input py-2.5"
                      />
                    </div>
                  )}
                  <div className="flex gap-2.5">
                    <button type="submit" className="d360-btn-primary flex-1 h-11 text-sm">
                      Validate Token
                    </button>
                    <button
                      type="button"
                      onClick={() => {
                        setQrInput('');
                        setQrResult(null);
                      }}
                      className="d360-btn-secondary px-4 h-11 text-sm"
                    >
                      Clear
                    </button>
                  </div>
                </form>

                <div className="lg:col-span-7 space-y-5">
                  {qrResult ? (
                    <div className="d360-card border-deep-teal p-6 space-y-4">
                      <div className="flex items-start justify-between gap-2">
                        <div>
                          <h3 className="font-display text-xl font-bold text-charcoal">{qrResult.data.patient.full_name}</h3>
                          <p className="text-xs text-muted-grey font-mono">{qrResult.data.patient.patient_code}</p>
                        </div>
                        <StatusBadge status="verified" label={qrResult.access_mode.replace(/_/g, ' ')} dot />
                      </div>
                      <div className="grid grid-cols-1 sm:grid-cols-2 gap-3 text-sm bg-soft-cream/[0.65] p-4 rounded-xl border border-warm-border">
                        <div><strong className="text-xs text-muted-grey block">Allergies</strong>{qrResult.data.patient.allergies || 'None'}</div>
                        <div>
                          <strong className="text-xs text-muted-grey block">Authorized Caregivers</strong>
                          {qrResult.data.caregivers.length > 0
                            ? qrResult.data.caregivers.map((c: any) => `${c.full_name} (${c.phone || '—'})`).join(', ')
                            : 'None linked'}
                        </div>
                        <div>
                          <strong className="text-xs text-muted-grey block">7-day hygiene</strong>
                          {qrResult.data.recent_hygiene_summary.last_7_days.completed} completed ·{' '}
                          {qrResult.data.recent_hygiene_summary.last_7_days.not_confirmed} unconfirmed
                        </div>
                        <div>
                          <strong className="text-xs text-muted-grey block">Active dentures</strong>
                          {qrResult.data.dentures.map((d: any) => d.label).join(', ') || 'None'}
                        </div>
                        <div className="sm:col-span-2">
                          <strong className="text-xs text-muted-grey block">Dentist Instructions</strong>
                          {qrResult.data.patient.doctor_care_instructions || '—'}
                        </div>
                      </div>
                      <button
                        type="button"
                        onClick={() => openPatientDetail(qrResult.data.patient.id, 'overview')}
                        className="d360-btn-primary px-4 py-2.5 text-xs"
                      >
                        Open full 7-tab patient record
                      </button>
                    </div>
                  ) : (
                    <EmptyState
                      icon={<QrCode className="w-5 h-5" />}
                      title="Ready to scan"
                      description="Paste a patient’s opaque dcc:qr:... token to verify authorized record access and log the audit entry."
                    />
                  )}

                  <div className="d360-card overflow-hidden">
                    <div className="px-5 py-4 border-b border-warm-border">
                      <h3 className="font-display text-sm font-bold text-charcoal">Recent QR Access Logs</h3>
                    </div>
                    <div tabIndex={0} role="region" aria-label="QR access logs" className="dcc-table-region border-0 rounded-none">
                      <table className="dcc-table">
                        <thead><tr><th scope="col">Time</th><th scope="col">Patient</th><th scope="col">Mode</th><th scope="col">Outcome</th></tr></thead>
                        <tbody>
                          {qrLogs.map((l) => (
                            <tr key={l.id}>
                              <td className="tabular-nums whitespace-nowrap text-xs">{formatDateTime(l.accessed_at)}</td>
                              <td className="font-semibold">{l.patient_name}</td>
                              <td className="text-xs">{l.access_mode.replace(/_/g, ' ')}</td>
                              <td><StatusBadge status={l.access_granted ? 'approved' : 'denied'} label={l.access_granted ? 'Granted' : 'Denied'} dot /></td>
                            </tr>
                          ))}
                        </tbody>
                      </table>
                    </div>
                  </div>
                </div>
              </div>
            </div>
          )}

          {/* 4. APPOINTMENTS */}
          {section === 'appointments' && (
            <div className="space-y-5">
              <PageHeading title="Appointments" description="Confirm, reschedule, cancel, or complete visits with consultation notes and follow-ups." />
              <div className="flex flex-wrap gap-2">
                {['all', 'requested', 'confirmed', 'rescheduled', 'completed', 'cancelled'].map((f) => (
                  <button
                    key={f}
                    type="button"
                    onClick={() => setApptFilter(f)}
                    className={`px-3.5 py-1.5 rounded-full text-xs font-semibold capitalize border transition ${
                      apptFilter === f ? 'bg-deep-teal text-white border-deep-teal' : 'bg-white border-warm-border text-charcoal hover:bg-soft-cream'
                    }`}
                  >
                    {f}
                  </button>
                ))}
              </div>

              <div tabIndex={0} role="region" aria-label="Doctor appointments" className="dcc-table-region">
                <table className="dcc-table">
                  <thead>
                    <tr><th scope="col">Date & Time</th><th scope="col">Patient</th><th scope="col">Reason</th><th scope="col">Status</th><th scope="col">Actions</th></tr>
                  </thead>
                  <tbody>
                    {filteredAppointments.map((a) => (
                      <tr key={a.id}>
                        <td className="tabular-nums whitespace-nowrap">
                          <div className="font-semibold">{formatShortDate(a.appointment_date)}</div>
                          <div className="text-xs text-muted-grey">{formatTime12h(a.slot_time)}</div>
                        </td>
                        <td>
                          <button type="button" onClick={() => openPatientDetail(a.patient_id)} className="font-bold text-deep-teal hover:underline">
                            {a.patient_name}
                          </button>
                        </td>
                        <td>
                          <div>{a.reason}</div>
                          {a.consultation_notes && <div className="text-xs text-muted-grey mt-0.5">{a.consultation_notes}</div>}
                        </td>
                        <td><StatusBadge status={a.status} dot /></td>
                        <td className="whitespace-nowrap space-x-2.5">
                          {a.status === 'requested' && (
                            <button type="button" onClick={() => handleAppointmentUpdate(a.id, 'confirmed')} className="text-xs font-bold text-deep-teal hover:underline">Confirm</button>
                          )}
                          {a.status !== 'completed' && a.status !== 'cancelled' && (
                            <>
                              <button
                                type="button"
                                onClick={() => {
                                  setEditingAppt(a);
                                  setConsultNotes(a.consultation_notes || '');
                                  setFollowUpDate(a.follow_up_date || '');
                                }}
                                className="text-xs font-bold text-emerald hover:underline"
                              >
                                Complete
                              </button>
                              <button
                                type="button"
                                onClick={() => {
                                  setRescheduleAppt(a);
                                  setReschedDate(a.appointment_date);
                                  setReschedSlot(a.slot_time);
                                }}
                                className="text-xs font-bold text-deep-teal hover:underline"
                              >
                                Reschedule
                              </button>
                              <button
                                type="button"
                                onClick={() => handleAppointmentUpdate(a.id, 'cancelled')}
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

              <ModalDialog open={Boolean(editingAppt)} onClose={() => setEditingAppt(null)} title="Complete Appointment & Consultation Note">
                {editingAppt && (
                  <form
                    onSubmit={(e) => {
                      e.preventDefault();
                      handleAppointmentUpdate(editingAppt.id, 'completed', consultNotes, followUpDate);
                    }}
                    className="space-y-4"
                  >
                    <p className="text-sm text-muted-grey">Recording visit outcome for <strong>{editingAppt.patient_name}</strong> ({formatShortDate(editingAppt.appointment_date)}).</p>
                    <div>
                      <label htmlFor="consult-notes" className="block text-xs font-bold mb-1">Consultation notes</label>
                      <textarea id="consult-notes" required rows={4} value={consultNotes} onChange={(e) => setConsultNotes(e.target.value)} className="d360-input py-3" />
                    </div>
                    <div>
                      <label htmlFor="followup-date" className="block text-xs font-bold mb-1">Next follow-up date (optional)</label>
                      <input id="followup-date" type="date" value={followUpDate} onChange={(e) => setFollowUpDate(e.target.value)} className="d360-input h-10" />
                    </div>
                    <div className="flex justify-end gap-2">
                      <button type="button" onClick={() => setEditingAppt(null)} className="d360-btn-secondary px-4 py-2 text-sm">Cancel</button>
                      <button type="submit" className="d360-btn-primary px-4 py-2 text-sm">Mark Completed</button>
                    </div>
                  </form>
                )}
              </ModalDialog>

              <ModalDialog open={Boolean(rescheduleAppt)} onClose={() => setRescheduleAppt(null)} title="Reschedule Patient Visit">
                {rescheduleAppt && (
                  <form
                    onSubmit={(e) => {
                      e.preventDefault();
                      handleAppointmentUpdate(rescheduleAppt.id, 'rescheduled', undefined, undefined, reschedDate, reschedSlot);
                    }}
                    className="space-y-4"
                  >
                    <input type="date" required value={reschedDate} onChange={(e) => setReschedDate(e.target.value)} className="d360-input h-11" />
                    <select value={reschedSlot} onChange={(e) => setReschedSlot(e.target.value)} className="d360-input h-11">
                      {['09:30', '10:00', '10:30', '11:00', '11:30', '12:00', '15:30', '16:00', '16:30', '17:00'].map((t) => (
                        <option key={t} value={t}>{formatTime12h(t)}</option>
                      ))}
                    </select>
                    <div className="flex justify-end gap-2">
                      <button type="button" onClick={() => setRescheduleAppt(null)} className="d360-btn-secondary px-4 py-2 text-sm">Close</button>
                      <button type="submit" className="d360-btn-primary px-4 py-2 text-sm">Save New Slot</button>
                    </div>
                  </form>
                )}
              </ModalDialog>
            </div>
          )}

          {/* 5. PATIENT HISTORY */}
          {section === 'history' && (
            <div>
              <PageHeading title="Patient Dental History" description="Select any assigned patient to inspect immutable fittings, adjustments, and adaptation records." />
              <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
                {patients.map((p) => (
                  <button
                    key={p.id}
                    type="button"
                    onClick={() => openPatientDetail(p.id, 'history')}
                    className="d360-card p-5 text-left hover:border-deep-teal transition flex items-start gap-3.5"
                  >
                    <UserAvatar name={p.full_name} size="md" tone="cream" />
                    <div className="min-w-0">
                      <h3 className="font-display font-bold text-charcoal truncate">{p.full_name}</h3>
                      <p className="text-xs font-mono text-muted-grey mt-0.5">{p.patient_code}</p>
                      <p className="mt-3 text-xs text-deep-teal font-bold">View immutable timeline →</p>
                    </div>
                  </button>
                ))}
              </div>
            </div>
          )}

          {/* 6. HYGIENE REPORTS */}
          {section === 'reports' && (
            <div>
              <PageHeading title="Hygiene Activity Reports" description="Weekly hygiene adherence across assigned patients. Unconfirmed tasks are distinguished from skipped entries." />
              <div className="d360-card p-6 h-[380px]">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={summary.hygiene_trend}>
                    <CartesianGrid strokeDasharray="3 3" stroke="#EFECE5" vertical={false} />
                    <XAxis dataKey="label" tick={{ fill: '#526065', fontSize: 12 }} />
                    <YAxis allowDecimals={false} tick={{ fill: '#526065', fontSize: 12 }} />
                    <Tooltip />
                    <Legend />
                    <Bar isAnimationActive={false} dataKey="completed" name="Completed" fill="#155E63" radius={[4, 4, 0, 0]} />
                    <Bar isAnimationActive={false} dataKey="not_confirmed" name="Not confirmed" fill="#D59B38" radius={[4, 4, 0, 0]} />
                    <Bar isAnimationActive={false} dataKey="skipped" name="Skipped" fill="#899497" radius={[4, 4, 0, 0]} />
                    <Bar isAnimationActive={false} dataKey="not_recorded" name="Not recorded" fill="#CFC9BC" radius={[4, 4, 0, 0]} />
                  </BarChart>
                </ResponsiveContainer>
              </div>
            </div>
          )}

          {/* 7. DISCOMFORT REPORTS */}
          {section === 'discomfort' && (
            <div>
              <PageHeading title="Discomfort Reports" description="Review patient-reported soreness, rubbing, or clasp tightness and respond directly." />
              {discomfort.length === 0 ? (
                <EmptyState icon={<CheckCircle2 className="w-5 h-5" />} title="No discomfort reports" description="Your patients have not reported any denture discomfort." />
              ) : (
                <div className="space-y-3">
                  {discomfort.map((d) => (
                    <div key={d.id} className="d360-card p-5 flex flex-col sm:flex-row sm:items-start justify-between gap-4">
                      <div>
                        <div className="flex flex-wrap items-center gap-2">
                          <h3 className="text-sm font-bold text-charcoal">{d.patient_name}</h3>
                          <StatusBadge status={d.status} dot />
                          <span className="text-xs font-bold text-deep-teal tabular-nums">Severity {d.severity}/5</span>
                        </div>
                        <p className="mt-1 text-sm font-semibold text-charcoal capitalize">{d.symptom_type.replace(/_/g, ' ')} — {d.location}</p>
                        <p className="mt-1 text-sm text-muted-grey">{d.description}</p>
                        {d.doctor_response && (
                          <p className="mt-2.5 text-xs bg-light-mint/[0.65] border border-mint-border text-deep-teal px-3 py-2 rounded-xl">
                            <strong>Your response:</strong> {d.doctor_response}
                          </p>
                        )}
                      </div>
                      {d.status !== 'resolved' && (
                        <button
                          type="button"
                          onClick={() => {
                            setReviewItem(d);
                            setReviewResponse(d.doctor_response || '');
                          }}
                          className="d360-btn-primary px-4 py-2 text-xs shrink-0"
                        >
                          Respond
                        </button>
                      )}
                    </div>
                  ))}
                </div>
              )}

              <ModalDialog open={Boolean(reviewItem)} onClose={() => setReviewItem(null)} title="Respond to Discomfort Report">
                {reviewItem && (
                  <form onSubmit={handleReviewDiscomfort} className="space-y-4">
                    <div>
                      <label htmlFor="rev-status" className="block text-xs font-bold mb-1">Status</label>
                      <select id="rev-status" value={reviewStatus} onChange={(e) => setReviewStatus(e.target.value as any)} className="d360-input h-11">
                        <option value="reviewed">Reviewed (monitoring)</option>
                        <option value="resolved">Resolved</option>
                      </select>
                    </div>
                    <div>
                      <label htmlFor="rev-text" className="block text-xs font-bold mb-1">Clinical guidance for patient</label>
                      <textarea id="rev-text" required rows={4} value={reviewResponse} onChange={(e) => setReviewResponse(e.target.value)} className="d360-input py-3" />
                    </div>
                    <button type="submit" className="d360-btn-primary w-full h-11 text-sm">Save Response & Notify Patient</button>
                  </form>
                )}
              </ModalDialog>
            </div>
          )}

          {/* 8. DENTURE TRACKING */}
          {section === 'tracking' && (
            <div>
              <PageHeading title="Denture Tracking (RFID)" description="Inspect simulated Phase 1 proximity detections across assigned patients." />
              <RfidTrackingPanel allowRegister={false} />
            </div>
          )}

          {/* 9. CLINICAL NOTES */}
          {section === 'notes' && (
            <div className="space-y-6">
              <PageHeading title="Clinical Notes & Care Overrides" description="Add timestamped notes and optional bedtime instruction overrides synced directly to the patient’s alarm." />
              <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
                <form onSubmit={handleCreateNote} className="lg:col-span-6 d360-card p-6 space-y-4 h-fit">
                  <div>
                    <label htmlFor="note-pat" className="block text-xs font-bold mb-1">Patient</label>
                    <select id="note-pat" required value={notePatientId} onChange={(e) => setNotePatientId(e.target.value)} className="d360-input h-11">
                      {patients.map((p) => <option key={p.id} value={p.id}>{p.full_name} ({p.patient_code})</option>)}
                    </select>
                  </div>
                  <div>
                    <label htmlFor="note-title" className="block text-xs font-bold mb-1">Title</label>
                    <input id="note-title" required value={noteTitle} onChange={(e) => setNoteTitle(e.target.value)} className="d360-input h-11" />
                  </div>
                  <div>
                    <label htmlFor="note-body" className="block text-xs font-bold mb-1">Consultation / observation note</label>
                    <textarea id="note-body" required rows={4} value={noteBody} onChange={(e) => setNoteBody(e.target.value)} className="d360-input py-3" />
                  </div>
                  <div>
                    <label htmlFor="note-override" className="block text-xs font-bold mb-1">Personalized bedtime reminder override (optional)</label>
                    <textarea id="note-override" rows={2} placeholder="Takes precedence over generic bedtime reminder text…" value={noteOverride} onChange={(e) => setNoteOverride(e.target.value)} className="d360-input py-2.5" />
                  </div>
                  <button type="submit" className="d360-btn-primary px-5 py-2.5 text-sm">
                    <Plus className="w-4 h-4" /> Save Clinical Note
                  </button>
                </form>

                <div className="lg:col-span-6 space-y-3">
                  <h2 className="font-display text-sm font-bold text-charcoal">Recent Notes for Selected Patient</h2>
                  {selectedNotesList.length === 0 ? (
                    <EmptyState icon={<FileText className="w-5 h-5" />} title="No notes yet" description="Notes recorded for this patient appear here immediately after saving." />
                  ) : (
                    selectedNotesList.map((n) => (
                      <div key={n.id} className="d360-card p-5">
                        <div className="flex justify-between gap-2">
                          <h3 className="text-sm font-bold text-charcoal">{n.title}</h3>
                          <span className="text-xs text-muted-grey tabular-nums">{formatDateTime(n.created_at)}</span>
                        </div>
                        <p className="mt-1.5 text-sm text-muted-grey">{n.body}</p>
                        {n.care_instruction_override && (
                          <p className="mt-2.5 text-xs bg-light-mint/[0.65] border border-mint-border text-deep-teal px-3 py-2 rounded-xl">
                            <strong>Bedtime override:</strong> {n.care_instruction_override}
                          </p>
                        )}
                      </div>
                    ))
                  )}
                </div>
              </div>
            </div>
          )}

          {/* 10. 3D DENTURE STUDIO */}
          {section === 'studio' && <DentureStudio initialMode="rpd" variant="studio" />}

          {/* 10b. VIDEO LEARNING HUB (Read-only for Doctors) */}
          {section === 'videos' && (
            <VideoLearningHub subtitle="Review curated patient education videos available across Denture 360. Video curation is managed by platform administrators." />
          )}

          {/* 11. SETTINGS & AVAILABILITY */}
          {section === 'settings' && (
            <div className="space-y-6">
              <PageHeading
                title="Professional Profile & Clinic Hours"
                description={`License: ${summary.doctor.license_number} · Status: ${summary.doctor.verification_status}`}
              />
              <div className="grid grid-cols-1 lg:grid-cols-12 gap-6 items-start">
                <form onSubmit={handleSaveProfile} className="lg:col-span-6 d360-card p-6 space-y-4">
                  <h2 className="font-display text-base font-bold text-charcoal flex items-center gap-2">
                    <Stethoscope className="w-4 h-4 text-deep-teal" /> Practitioner Profile
                  </h2>
                  <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
                    <div>
                      <label htmlFor="df-name" className="block text-xs font-bold mb-1">Full name</label>
                      <input id="df-name" value={docForm.full_name || ''} onChange={(e) => setDocForm({ ...docForm, full_name: e.target.value })} className="d360-input h-10" />
                    </div>
                    <div>
                      <label htmlFor="df-phone" className="block text-xs font-bold mb-1">Phone</label>
                      <input id="df-phone" value={docForm.phone || ''} onChange={(e) => setDocForm({ ...docForm, phone: e.target.value })} className="d360-input h-10" />
                    </div>
                    <div>
                      <label htmlFor="df-qual" className="block text-xs font-bold mb-1">Qualification</label>
                      <input id="df-qual" value={docForm.qualification || ''} onChange={(e) => setDocForm({ ...docForm, qualification: e.target.value })} className="d360-input h-10" />
                    </div>
                    <div>
                      <label htmlFor="df-spec" className="block text-xs font-bold mb-1">Specialization</label>
                      <input id="df-spec" value={docForm.specialization || ''} onChange={(e) => setDocForm({ ...docForm, specialization: e.target.value })} className="d360-input h-10" />
                    </div>
                    <div className="sm:col-span-2">
                      <label htmlFor="df-clinic" className="block text-xs font-bold mb-1">Clinic name</label>
                      <input id="df-clinic" value={docForm.clinic_name || ''} onChange={(e) => setDocForm({ ...docForm, clinic_name: e.target.value })} className="d360-input h-10" />
                    </div>
                    <div className="sm:col-span-2">
                      <label htmlFor="df-addr" className="block text-xs font-bold mb-1">Clinic address</label>
                      <textarea id="df-addr" rows={2} value={docForm.clinic_address || ''} onChange={(e) => setDocForm({ ...docForm, clinic_address: e.target.value })} className="d360-input py-2.5" />
                    </div>
                  </div>
                  <button type="submit" className="d360-btn-primary px-5 py-2.5 text-sm">Save Profile</button>
                </form>

                <div className="lg:col-span-6 d360-card-cream p-6 space-y-4">
                  <div className="flex items-center justify-between">
                    <h2 className="font-display text-base font-bold text-charcoal">Availability Windows</h2>
                    <button
                      type="button"
                      onClick={() =>
                        setAvailSlots((prev) => [
                          ...prev,
                          { day_of_week: 0, start_time: '09:30', end_time: '12:30', slot_duration_minutes: 30, is_active: true },
                        ])
                      }
                      className="text-xs font-bold text-deep-teal hover:underline"
                    >
                      + Add window
                    </button>
                  </div>
                  <div className="space-y-2.5">
                    {availSlots.map((s, idx) => (
                      <div key={idx} className="grid grid-cols-2 sm:grid-cols-5 gap-2 items-center bg-white p-2.5 rounded-xl border border-warm-border">
                        <select value={s.day_of_week} onChange={(e) => setAvailSlots((prev) => prev.map((x, i) => (i === idx ? { ...x, day_of_week: Number(e.target.value) } : x)))} className="h-9 px-2 rounded-lg border border-warm-border text-xs">
                          {DAY_NAMES.map((d, di) => <option key={d} value={di}>{d}</option>)}
                        </select>
                        <input type="time" value={s.start_time} onChange={(e) => setAvailSlots((prev) => prev.map((x, i) => (i === idx ? { ...x, start_time: e.target.value } : x)))} className="h-9 px-2 rounded-lg border border-warm-border text-xs" />
                        <input type="time" value={s.end_time} onChange={(e) => setAvailSlots((prev) => prev.map((x, i) => (i === idx ? { ...x, end_time: e.target.value } : x)))} className="h-9 px-2 rounded-lg border border-warm-border text-xs" />
                        <span className="text-xs text-muted-grey tabular-nums">{s.slot_duration_minutes}m slots</span>
                        <button type="button" onClick={() => setAvailSlots((prev) => prev.filter((_, i) => i !== idx))} className="text-xs font-bold text-[#8E352A] hover:underline justify-self-start sm:justify-self-end">
                          Remove
                        </button>
                      </div>
                    ))}
                  </div>
                  <button type="button" onClick={handleSaveAvailability} className="d360-btn-primary px-4 py-2 text-xs">
                    Save Availability
                  </button>
                </div>
              </div>
            </div>
          )}
        </>
      )}
    </PortalShell>
  );
};
