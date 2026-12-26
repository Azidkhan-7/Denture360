import React, { useEffect, useState } from 'react';
import {
  LayoutDashboard,
  Bell,
  Calendar,
  Radio,
  Box,
  PlayCircle,
  UserPlus,
  Moon,
  HeartHandshake,
  AlertCircle,
  CheckCircle2,
  Clock,
  HelpCircle,
  Stethoscope,
  Heart,
} from 'lucide-react';
import {
  ResponsiveContainer,
  BarChart,
  Bar,
  XAxis,
  YAxis,
  Tooltip,
  CartesianGrid,
  Legend,
} from 'recharts';
import { apiRequest, formatDateTime, formatShortDate, formatTime12h } from '../lib/api';
import { DentureStudio } from './denture3d/DentureStudio';
import { NavItem, PortalShell } from './PortalShell';
import { RfidTrackingPanel } from './RfidTrackingPanel';
import { VideoLearningHub } from './video/VideoLearningHub';
import {
  AlertBox,
  EmptyState,
  LoadingSkeleton,
  PageHeading,
  StatTile,
  StatusBadge,
  ToggleSwitch,
  useToast,
} from './ui';

type CaregiverSection = 'overview' | 'alerts' | 'appointments' | 'tracking' | 'studio' | 'videos' | 'connect';

export const CaregiverPortal: React.FC = () => {
  const { pushToast } = useToast();
  const [section, setSection] = useState<CaregiverSection>('overview');
  const [data, setData] = useState<any>(null);
  const [lastLocations, setLastLocations] = useState<Record<string, string>>({});
  const [selectedIdx, setSelectedIdx] = useState(0);
  const [loading, setLoading] = useState(true);
  const [feedback, setFeedback] = useState<{ kind: 'success' | 'error'; msg: string } | null>(null);

  const [consentCode, setConsentCode] = useState('');
  const [relLabel, setRelLabel] = useState('Family Caregiver');
  const [consentBasis, setConsentBasis] = useState<'patient_consent' | 'legal_representative'>('patient_consent');

  const notify = (kind: 'success' | 'error', msg: string) => {
    setFeedback({ kind, msg });
    pushToast(kind, msg);
  };

  const load = async () => {
    setLoading(true);
    try {
      const [res, trackers] = await Promise.all([
        apiRequest('/caregivers/dashboard'),
        apiRequest<any[]>('/trackers').catch(() => []),
      ]);
      setData(res);
      const locMap: Record<string, string> = {};
      for (const t of trackers) {
        if (t.patient_id && t.last_detected_location && !locMap[t.patient_id]) {
          locMap[t.patient_id] = t.last_detected_location;
        }
      }
      setLastLocations(locMap);
    } catch (err: any) {
      notify('error', err.message);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    load();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const requestLink = async (e: React.FormEvent) => {
    e.preventDefault();
    setFeedback(null);
    try {
      const res = await apiRequest('/caregivers/link-request', {
        method: 'POST',
        body: JSON.stringify({
          consent_code: consentCode.trim().toUpperCase(),
          relationship_label: relLabel.trim(),
          consent_basis: consentBasis,
        }),
      });
      setConsentCode('');
      notify('success', res.message);
      await load();
    } catch (err: any) {
      notify('error', err.message);
    }
  };

  const togglePref = async (linkId: string, field: string, value: boolean) => {
    try {
      await apiRequest(`/caregivers/links/${linkId}`, {
        method: 'PUT',
        body: JSON.stringify({ [field]: value }),
      });
      pushToast('success', 'Alert preference updated.');
      await load();
    } catch (err: any) {
      notify('error', err.message);
    }
  };

  const authorizedPatients = (data?.patients || []).filter((p: any) => p.authorized);
  const activePatient = authorizedPatients[selectedIdx] || authorizedPatients[0] || null;
  const unreadAlerts = (data?.recent_alerts || []).filter((a: any) => !a.is_read).length;

  const navItems: NavItem[] = [
    { id: 'overview', label: 'Linked Patients', icon: <LayoutDashboard className="w-4 h-4" /> },
    { id: 'alerts', label: 'Care Alerts', icon: <Bell className="w-4 h-4" />, badge: unreadAlerts },
    { id: 'appointments', label: 'Appointments', icon: <Calendar className="w-4 h-4" /> },
    { id: 'tracking', label: 'Find My Denture', icon: <Radio className="w-4 h-4" /> },
    { id: 'studio', label: '3D Care Guide', icon: <Box className="w-4 h-4" /> },
    { id: 'videos', label: 'Video Learning Hub', icon: <PlayCircle className="w-4 h-4" /> },
    { id: 'connect', label: 'Add Patient', icon: <UserPlus className="w-4 h-4" /> },
  ];

  return (
    <PortalShell
      portalTitle="Caregiver Portal"
      portalTheme="caregiver"
      navItems={navItems}
      activeId={section}
      onSelect={(id) => {
        setSection(id as CaregiverSection);
        setFeedback(null);
      }}
      sidebarFooterLabel="Authorized family support"
      sidebarNote={
        <div className="rounded-2xl bg-white/80 border border-warm-border p-3.5 text-xs text-muted-grey leading-relaxed">
          <div className="flex items-center gap-1.5 font-bold text-deep-teal mb-1">
            <Heart className="w-3.5 h-3.5" aria-hidden="true" />
            Caregiver Support
          </div>
          Gentle reminders help build calm daily habits without shaming missed check-ins.
        </div>
      }
      headerActions={
        <button
          type="button"
          onClick={() => setSection('connect')}
          className="d360-btn-primary px-3.5 py-2 text-xs"
        >
          <UserPlus className="w-3.5 h-3.5" />
          Connect via Consent Code
        </button>
      }
    >
      {feedback && (
        <div className="mb-5">
          <AlertBox kind={feedback.kind} onDismiss={() => setFeedback(null)}>{feedback.msg}</AlertBox>
        </div>
      )}

      {loading || !data ? (
        <LoadingSkeleton variant="dashboard" />
      ) : (
        <>
          {section === 'overview' && (
            <div className="space-y-6">
              <PageHeading
                title={
                  activePatient
                    ? `Supporting ${activePatient.patient_name}`
                    : `Supporting ${authorizedPatients.length} authorized patients`
                }
                description="Gentle, consent-based activity monitoring. Unconfirmed steps are never assumed to be missed."
                badge={
                  activePatient?.alzheimers_flag && (
                    <span className="inline-flex items-center px-3 py-1 rounded-full bg-light-mint border border-mint-border text-xs font-semibold text-deep-teal">
                      Memory Support Mode
                    </span>
                  )
                }
              />

              {authorizedPatients.length === 0 ? (
                <EmptyState
                  icon={<HeartHandshake className="w-5 h-5" />}
                  title="No authorized patients linked yet"
                  description="Ask your family member or authorized representative for their Care Consent Code to send a connection request."
                  action={
                    <button type="button" onClick={() => setSection('connect')} className="d360-btn-primary px-5 py-2.5 text-sm">
                      Enter Consent Code
                    </button>
                  }
                />
              ) : (
                <div className="space-y-6">
                  {authorizedPatients.length > 1 && (
                    <div className="flex flex-wrap gap-2">
                      {authorizedPatients.map((p: any, idx: number) => (
                        <button
                          key={p.patient_id}
                          type="button"
                          onClick={() => setSelectedIdx(idx)}
                          className={`px-4 py-2 rounded-xl border text-sm font-semibold transition ${
                            idx === selectedIdx
                              ? 'bg-deep-teal text-white border-deep-teal'
                              : 'bg-white border-warm-border text-charcoal hover:bg-soft-cream'
                          }`}
                        >
                          {p.patient_name}
                          {p.alzheimers_flag && ' · Memory Support'}
                        </button>
                      ))}
                    </div>
                  )}

                  {activePatient && (
                    <>
                      {/* Calm Deep Teal Summary Banner */}
                      <section className="d360-hero-surface rounded-[24px] p-6 sm:p-7 text-white shadow-hero space-y-5">
                        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
                          <div className="flex items-start gap-3.5">
                            <span className="w-11 h-11 rounded-2xl bg-white/[0.14] border border-white/[0.18] flex items-center justify-center shrink-0">
                              <HeartHandshake className="w-5 h-5 text-light-mint" />
                            </span>
                            <div>
                              <h2 className="font-display text-xl sm:text-2xl font-bold leading-snug">
                                {activePatient.today_status_counts.not_confirmed > 0
                                  ? `${activePatient.patient_name.split(' ')[0]} is doing steady — a gentle check-in may help today`
                                  : `${activePatient.patient_name.split(' ')[0]} is calm and on track today`}
                              </h2>
                            </div>
                          </div>
                          <span className="inline-flex items-center gap-1.5 px-3 py-1 rounded-full bg-white/[0.12] border border-white/20 text-xs font-semibold text-light-mint self-start sm:self-center">
                            <span className="w-2 h-2 rounded-full bg-[#8AD4BF]" />
                            Authorized Care View
                          </span>
                        </div>

                        <div className="grid grid-cols-1 md:grid-cols-3 gap-3">
                          <div className="rounded-2xl bg-dark-forest/50 border border-white/[0.12] p-4 flex items-start gap-3">
                            <Moon className="w-5 h-5 text-light-mint shrink-0 mt-0.5" />
                            <div>
                              <p className="text-[11px] font-medium text-light-mint/80">Bedtime Reminder</p>
                              <p className="font-display text-lg font-bold tabular-nums mt-0.5">
                                {formatTime12h(activePatient.bedtime_status.reminder_time)}
                              </p>
                            </div>
                          </div>

                          <div className="rounded-2xl bg-dark-forest/50 border border-white/[0.12] p-4 flex items-start gap-3">
                            <Stethoscope className="w-5 h-5 text-light-mint shrink-0 mt-0.5" />
                            <div className="min-w-0">
                              <p className="text-[11px] font-medium text-light-mint/80">Dentist Instruction Note</p>
                              <p className="text-xs font-medium text-white mt-0.5 line-clamp-2 leading-relaxed">
                                {activePatient.doctor_care_instructions || 'Follow gentle daily brushing and overnight cool-water soaking.'}
                              </p>
                            </div>
                          </div>

                          <div className="rounded-2xl bg-dark-forest/50 border border-white/[0.12] p-4 flex items-start gap-3">
                            <Radio className="w-5 h-5 text-light-mint shrink-0 mt-0.5" />
                            <div className="min-w-0">
                              <p className="text-[11px] font-medium text-light-mint/80">Last Simulated RFID Zone</p>
                              <p className="text-sm font-bold text-white truncate mt-0.5">
                                {lastLocations[activePatient.patient_id] || 'Awaiting detection'}
                              </p>
                            </div>
                          </div>
                        </div>
                      </section>

                      {/* 4 Distinct Non-Shaming Semantic Status Cards */}
                      <div className="grid grid-cols-2 lg:grid-cols-4 gap-4">
                        <StatTile
                          label="Completed Today"
                          value={activePatient.today_status_counts.completed}
                          detail="Confirmed done"
                          tone="mint"
                          icon={<CheckCircle2 className="w-5 h-5" />}
                        />
                        <StatTile
                          label="Not Confirmed"
                          value={activePatient.today_status_counts.not_confirmed}
                          detail="Not necessarily missed"
                          tone="amber"
                          icon={<Clock className="w-5 h-5" />}
                        />
                        <StatTile
                          label="Skipped Gently"
                          value={activePatient.today_status_counts.skipped}
                          detail="Rest & comfort respected"
                          tone="cream"
                          icon={<AlertCircle className="w-5 h-5" />}
                        />
                        <StatTile
                          label="Not Recorded"
                          value={activePatient.today_status_counts.not_recorded}
                          detail="Awaiting check-in"
                          icon={<HelpCircle className="w-5 h-5" />}
                        />
                      </div>

                      <div className="grid grid-cols-1 lg:grid-cols-12 gap-5">
                        {/* Today's Hygiene Routine */}
                        <div className="lg:col-span-7 d360-card p-6">
                          <div className="flex items-center justify-between gap-2 mb-4">
                            <div>
                              <h2 className="font-display text-lg font-bold text-charcoal">Today’s Hygiene Routine</h2>
                              <p className="text-xs text-muted-grey">Supportive daily steps for {activePatient.patient_name}</p>
                            </div>
                            <span className="px-2.5 py-1 rounded-full bg-light-mint border border-mint-border text-xs font-semibold text-deep-teal tabular-nums">
                              {activePatient.today_tasks.length} steps
                            </span>
                          </div>
                          <div className="space-y-2.5">
                            {activePatient.today_tasks.map((t: any) => (
                              <div
                                key={t.task_id}
                                className="p-3.5 rounded-2xl bg-warm-ivory border border-warm-border flex items-center justify-between gap-3"
                              >
                                <div className="min-w-0">
                                  <p className="text-sm font-bold text-charcoal truncate">{t.title}</p>
                                  <p className="text-xs text-muted-grey capitalize tabular-nums mt-0.5">
                                    {t.routine_period} · {formatTime12h(t.scheduled_time)}
                                    {t.notes ? ` · ${t.notes}` : ''}
                                  </p>
                                </div>
                                <StatusBadge status={t.status} dot />
                              </div>
                            ))}
                          </div>
                        </div>

                        {/* Bedtime Status & Notification Toggle Switches */}
                        <div className="lg:col-span-5 space-y-5">
                          <div className="d360-card p-6">
                            <div className="flex items-center justify-between gap-2">
                              <h2 className="font-display text-base font-bold text-charcoal flex items-center gap-2">
                                <Moon className="w-4 h-4 text-deep-teal" />
                                Bedtime Removal Status
                              </h2>
                              <span className="px-2.5 py-0.5 rounded-full bg-light-mint text-deep-teal text-xs font-bold tabular-nums">
                                {formatTime12h(activePatient.bedtime_status.reminder_time)}
                              </span>
                            </div>
                            <dl className="mt-4 grid grid-cols-2 gap-3 text-sm">
                              <div className="p-3 rounded-xl bg-soft-cream/70 border border-warm-border">
                                <dt className="text-[11px] text-muted-grey font-semibold">Sleep Time</dt>
                                <dd className="font-bold tabular-nums mt-0.5">{formatTime12h(activePatient.bedtime_status.bedtime)}</dd>
                              </div>
                              <div className="p-3 rounded-xl bg-soft-cream/70 border border-warm-border">
                                <dt className="text-[11px] text-muted-grey font-semibold">Latest Status</dt>
                                <dd className="mt-1"><StatusBadge status={activePatient.bedtime_status.latest_reminder_status} dot /></dd>
                              </div>
                            </dl>
                          </div>

                          <div className="d360-card p-6 space-y-1">
                            <h3 className="font-display text-base font-bold text-charcoal mb-2">Notification Alert Preferences</h3>
                            <ToggleSwitch
                              checked={Boolean(activePatient.notify_missed_reminders)}
                              onChange={(v) => togglePref(activePatient.link_id, 'notify_missed_reminders', v)}
                              label="Gentle Bedtime Check-in"
                              description="Notify when bedtime reminder remains unconfirmed"
                            />
                            <ToggleSwitch
                              checked={Boolean(activePatient.notify_rfid_alerts)}
                              onChange={(v) => togglePref(activePatient.link_id, 'notify_rfid_alerts', v)}
                              label="RFID Proximity Movement"
                              description="Notify on simulated out-of-range zone events"
                            />
                            <ToggleSwitch
                              checked={Boolean(activePatient.notify_discomfort)}
                              onChange={(v) => togglePref(activePatient.link_id, 'notify_discomfort', v)}
                              label="Discomfort Updates"
                              description="Alert when a new soreness or fit note is submitted"
                            />
                          </div>
                        </div>
                      </div>

                      {/* 7-Day Support Summary */}
                      <div className="d360-card p-6">
                        <h3 className="font-display text-base font-bold text-charcoal">7-Day Support Summary</h3>
                        <p className="text-xs text-muted-grey mb-4">Weekly care consistency in calm, supportive tones</p>
                        <div className="h-[250px]">
                          <ResponsiveContainer width="100%" height="100%">
                            <BarChart data={activePatient.weekly_hygiene}>
                              <CartesianGrid strokeDasharray="3 3" stroke="#EFECE5" vertical={false} />
                              <XAxis dataKey="label" tick={{ fill: '#526065', fontSize: 12 }} axisLine={false} />
                              <YAxis allowDecimals={false} tick={{ fill: '#526065', fontSize: 12 }} axisLine={false} />
                              <Tooltip />
                              <Legend />
                              <Bar isAnimationActive={false} dataKey="completed" name="Completed" stackId="s" fill="#155E63" />
                              <Bar isAnimationActive={false} dataKey="not_confirmed" name="Not confirmed" stackId="s" fill="#3D8B78" />
                              <Bar isAnimationActive={false} dataKey="skipped" name="Skipped" stackId="s" fill="#899497" radius={[5, 5, 0, 0]} />
                            </BarChart>
                          </ResponsiveContainer>
                        </div>
                      </div>
                    </>
                  )}
                </div>
              )}
            </div>
          )}

          {section === 'alerts' && (
            <div className="space-y-5">
              <PageHeading title="Recent Alerts & Check-ins" description="Gentle notifications when a loved one may benefit from a calm check-in." />
              <div className="space-y-3 max-w-3xl">
                {data.recent_alerts.length === 0 ? (
                  <EmptyState icon={<Bell className="w-5 h-5" />} title="All calm" description="No recent alerts require attention." />
                ) : (
                  data.recent_alerts.map((a: any) => (
                    <div key={a.id} className="d360-card p-5">
                      <div className="flex items-start justify-between gap-2">
                        <h3 className="text-sm font-bold text-charcoal">{a.title}</h3>
                        <span className="text-xs text-muted-grey tabular-nums">{formatDateTime(a.created_at)}</span>
                      </div>
                      <p className="mt-1.5 text-sm text-muted-grey leading-relaxed">{a.body}</p>
                    </div>
                  ))
                )}
              </div>
            </div>
          )}

          {section === 'appointments' && (
            <div className="space-y-5">
              <PageHeading title="Upcoming Appointments" description="Scheduled dental visits for authorized patients." />
              <div className="space-y-3 max-w-3xl">
                {authorizedPatients.flatMap((p: any) =>
                  p.upcoming_appointments.map((a: any) => (
                    <div key={a.id} className="d360-card p-5 flex flex-wrap items-center justify-between gap-3">
                      <div>
                        <p className="text-sm font-bold text-charcoal">{p.patient_name} — {a.doctor_name}</p>
                        <p className="text-xs text-muted-grey mt-0.5 tabular-nums">
                          {a.reason} · {formatShortDate(a.appointment_date)} at {formatTime12h(a.slot_time)}
                        </p>
                      </div>
                      <StatusBadge status={a.status} dot />
                    </div>
                  )),
                )}
              </div>
            </div>
          )}

          {section === 'tracking' && (
            <div>
              <PageHeading title="Find My Denture (Proximity View)" description="Simulated Phase 1 proximity detections for linked patients." />
              <RfidTrackingPanel patientId={activePatient?.patient_id} dentures={activePatient?.dentures || []} allowRegister={false} />
            </div>
          )}

          {section === 'studio' && <DentureStudio initialMode="complete" variant="studio" />}

          {section === 'videos' && (
            <VideoLearningHub subtitle="Helpful, admin-reviewed videos to support gentle daily denture care for your loved ones." />
          )}

          {section === 'connect' && (
            <div className="space-y-5">
              <PageHeading title="Connect to a Patient" description="Caregiver access requires explicit patient consent or authorized representative confirmation." />
              <form onSubmit={requestLink} className="max-w-lg d360-card p-6 space-y-4">
                <div>
                  <label htmlFor="cg-code" className="block text-xs font-bold mb-1.5">Patient consent code</label>
                  <input id="cg-code" required placeholder="CARE-XXXXXX" value={consentCode} onChange={(e) => setConsentCode(e.target.value)} className="d360-input h-11 font-mono" />
                </div>
                <div>
                  <label htmlFor="cg-rel" className="block text-xs font-bold mb-1.5">Relationship label</label>
                  <input id="cg-rel" required value={relLabel} onChange={(e) => setRelLabel(e.target.value)} className="d360-input h-11" />
                </div>
                <div>
                  <label htmlFor="cg-basis" className="block text-xs font-bold mb-1.5">Authorization basis</label>
                  <select id="cg-basis" value={consentBasis} onChange={(e) => setConsentBasis(e.target.value as any)} className="d360-input h-11">
                    <option value="patient_consent">Direct patient consent</option>
                    <option value="legal_representative">Legally authorized representative</option>
                  </select>
                </div>
                <button type="submit" className="d360-btn-primary w-full h-12 text-sm">
                  Send Connection Request
                </button>
              </form>
            </div>
          )}
        </>
      )}
    </PortalShell>
  );
};
