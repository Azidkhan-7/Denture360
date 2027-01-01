import React, { useEffect, useMemo, useState } from 'react';
import {
  LayoutDashboard,
  Stethoscope,
  Users,
  Calendar,
  BookOpen,
  PlayCircle,
  ShieldCheck,
  HeartHandshake,
  Plus,
  Radio,
  QrCode,
  Search,
  Lock,
  FileWarning,
  X,
  CheckCircle2,
  Ban,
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
  PieChart,
  Pie,
  Cell,
} from 'recharts';
import { useAuth } from '../context/AuthContext';
import { apiRequest, formatDateTime, formatShortDate, formatTime12h } from '../lib/api';
import { NavItem, PortalShell } from './PortalShell';
import { AdminVideoManager } from './video/AdminVideoManager';
import { AlertBox, LoadingSkeleton, PageHeading, StatTile, StatusBadge, useToast } from './ui';

type AdminSection = 'overview' | 'doctors' | 'users' | 'links' | 'appointments' | 'content' | 'videos' | 'audit';
type DoctorFilter = 'all' | 'pending' | 'documents_requested' | 'verified' | 'rejected' | 'suspended';
type VerifyAction = 'verified' | 'documents_requested' | 'rejected' | 'suspended';

const PIE_COLORS = ['#155E63', '#3D8B78', '#D59B38', '#899497', '#B94A3E', '#174C49'];

const DOCTOR_ACTION_META: Record<VerifyAction, { label: string; title: string; requireNote: boolean; placeholder: string; btnCls: string }> = {
  verified: {
    label: 'Approve',
    title: 'Approve Doctor Verification',
    requireNote: false,
    placeholder: 'Optional note confirming dental council registration check.',
    btnCls: 'd360-btn-primary',
  },
  documents_requested: {
    label: 'Request Docs',
    title: 'Request Additional Documents',
    requireNote: true,
    placeholder: 'Specify which documents are required (e.g., renewed dental council certificate, clinic proof).',
    btnCls: 'bg-[#FBF3E4] border border-[#EBD8B4] text-[#7A4E0D] hover:bg-[#F5E7CC] rounded-xl font-semibold transition',
  },
  rejected: {
    label: 'Reject',
    title: 'Reject Doctor Application',
    requireNote: true,
    placeholder: 'Provide the reason for rejecting this verification request.',
    btnCls: 'bg-[#FCEEEC] border border-[#EACDC8] text-[#8E352A] hover:bg-[#F9E1DD] rounded-xl font-semibold transition',
  },
  suspended: {
    label: 'Suspend',
    title: 'Suspend Verified Doctor',
    requireNote: false,
    placeholder: 'Optional compliance or review reason for suspension.',
    btnCls: 'bg-[#FCEEEC] border border-[#EACDC8] text-[#8E352A] hover:bg-[#F9E1DD] rounded-xl font-semibold transition',
  },
};

export const AdminPortal: React.FC = () => {
  const { user: currentAdmin } = useAuth();
  const { pushToast } = useToast();
  const [section, setSection] = useState<AdminSection>('overview');
  const [overview, setOverview] = useState<any>(null);
  const [users, setUsers] = useState<any[]>([]);
  const [doctors, setDoctors] = useState<any[]>([]);
  const [links, setLinks] = useState<any[]>([]);
  const [appointments, setAppointments] = useState<any[]>([]);
  const [content, setContent] = useState<any[]>([]);
  const [auditLogs, setAuditLogs] = useState<any[]>([]);
  const [loading, setLoading] = useState(true);
  const [feedback, setFeedback] = useState<{ kind: 'success' | 'error'; msg: string } | null>(null);

  // Filters
  const [doctorFilter, setDoctorFilter] = useState<DoctorFilter>('all');
  const [userSearch, setUserSearch] = useState('');
  const [userRoleFilter, setUserRoleFilter] = useState<string>('all');
  const [userStatusFilter, setUserStatusFilter] = useState<string>('all');
  const [apptStatusFilter, setApptStatusFilter] = useState<string>('all');
  const [auditQuery, setAuditQuery] = useState('');
  const [auditOutcome, setAuditOutcome] = useState<string>('all');

  // Modals
  const [verifyModal, setVerifyModal] = useState<{ doctor: any; action: VerifyAction } | null>(null);
  const [verifyNotes, setVerifyNotes] = useState('');
  const [verifyBusy, setVerifyBusy] = useState(false);

  const [statusModal, setStatusModal] = useState<{ user: any; nextActive: boolean } | null>(null);
  const [statusReason, setStatusReason] = useState('');
  const [statusBusy, setStatusBusy] = useState(false);

  const [newEdu, setNewEdu] = useState({
    slug: '',
    category: 'hygiene',
    language: 'en',
    title: '',
    summary: '',
    body: '',
  });

  const notify = (kind: 'success' | 'error', msg: string) => {
    setFeedback({ kind, msg });
    pushToast(kind, msg);
  };

  const load = async () => {
    setLoading(true);
    try {
      const [ov, uList, dList, lList, aList, cList, logList] = await Promise.all([
        apiRequest('/admin/overview'),
        apiRequest<any[]>('/admin/users'),
        apiRequest<any[]>('/doctors'),
        apiRequest<any[]>('/admin/caregiver-links'),
        apiRequest<any[]>('/appointments'),
        apiRequest<any[]>('/admin/content'),
        apiRequest<any[]>('/admin/audit-logs?limit=120'),
      ]);
      setOverview(ov);
      setUsers(uList);
      setDoctors(dList);
      setLinks(lList);
      setAppointments(aList);
      setContent(cList);
      setAuditLogs(logList);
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

  const openVerifyModal = (doctor: any, action: VerifyAction) => {
    setVerifyModal({ doctor, action });
    setVerifyNotes(doctor.verification_notes || '');
  };

  const submitVerifyDoctor = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!verifyModal) return;
    const meta = DOCTOR_ACTION_META[verifyModal.action];
    const cleaned = verifyNotes.trim();
    if (meta.requireNote && cleaned.length < 3) {
      notify('error', 'Please enter a short note explaining this decision.');
      return;
    }
    setVerifyBusy(true);
    try {
      await apiRequest('/doctors/verify', {
        method: 'POST',
        body: JSON.stringify({
          doctor_id: verifyModal.doctor.id,
          status: verifyModal.action,
          verification_notes: cleaned || `Marked ${verifyModal.action.replace(/_/g, ' ')} via Super Admin Portal.`,
        }),
      });
      notify(
        'success',
        `${verifyModal.doctor.full_name} updated to ${verifyModal.action.replace(/_/g, ' ')}. Audit entry logged.`
      );
      setVerifyModal(null);
      setVerifyNotes('');
      await load();
    } catch (err: any) {
      notify('error', err.message);
    } finally {
      setVerifyBusy(false);
    }
  };

  const submitUserStatus = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!statusModal) return;
    setStatusBusy(true);
    try {
      await apiRequest(`/admin/users/${statusModal.user.id}/status`, {
        method: 'PUT',
        body: JSON.stringify({
          is_active: statusModal.nextActive,
          reason: statusReason.trim() || undefined,
        }),
      });
      notify(
        'success',
        `Account ${statusModal.nextActive ? 'activated' : 'suspended'}${
          statusModal.nextActive ? '' : ' and active sessions revoked'
        }.`
      );
      setStatusModal(null);
      setStatusReason('');
      await load();
    } catch (err: any) {
      notify('error', err.message);
    } finally {
      setStatusBusy(false);
    }
  };

  const createEdu = async (e: React.FormEvent) => {
    e.preventDefault();
    try {
      await apiRequest('/admin/content', { method: 'POST', body: JSON.stringify(newEdu) });
      setNewEdu({ slug: '', category: 'hygiene', language: 'en', title: '', summary: '', body: '' });
      notify('success', 'Educational article published.');
      await load();
    } catch (err: any) {
      notify('error', err.message);
    }
  };

  const filteredDoctors = useMemo(() => {
    if (doctorFilter === 'all') return doctors;
    return doctors.filter((d) => d.verification_status === doctorFilter);
  }, [doctors, doctorFilter]);

  const filteredUsers = useMemo(() => {
    const q = userSearch.trim().toLowerCase();
    return users.filter((u) => {
      if (userRoleFilter !== 'all' && u.role !== userRoleFilter) return false;
      if (userStatusFilter === 'active' && !u.is_active) return false;
      if (userStatusFilter === 'inactive' && u.is_active) return false;
      if (!q) return true;
      return (
        (u.full_name || '').toLowerCase().includes(q) ||
        (u.email || '').toLowerCase().includes(q) ||
        (u.admin_code || '').toLowerCase().includes(q) ||
        (u.patient_code || '').toLowerCase().includes(q) ||
        (u.license_number || '').toLowerCase().includes(q)
      );
    });
  }, [users, userSearch, userRoleFilter, userStatusFilter]);

  const filteredAppointments = useMemo(() => {
    if (apptStatusFilter === 'all') return appointments;
    return appointments.filter((a) => a.status === apptStatusFilter);
  }, [appointments, apptStatusFilter]);

  const filteredAuditLogs = useMemo(() => {
    const q = auditQuery.trim().toLowerCase();
    return auditLogs.filter((l) => {
      if (auditOutcome !== 'all' && l.outcome !== auditOutcome) return false;
      if (!q) return true;
      return (
        (l.action || '').toLowerCase().includes(q) ||
        (l.actor_name || '').toLowerCase().includes(q) ||
        (l.entity_type || '').toLowerCase().includes(q)
      );
    });
  }, [auditLogs, auditQuery, auditOutcome]);

  const doctorQueueBadge = (overview?.pending_doctor_verifications || 0) + (overview?.documents_requested_doctors || 0);

  const navItems: NavItem[] = [
    { id: 'overview', label: 'Overview', icon: <LayoutDashboard className="w-4 h-4" /> },
    { id: 'doctors', label: 'Doctor Verification', icon: <Stethoscope className="w-4 h-4" />, badge: doctorQueueBadge },
    { id: 'users', label: 'Accounts', icon: <Users className="w-4 h-4" /> },
    { id: 'links', label: 'Consent Links', icon: <HeartHandshake className="w-4 h-4" /> },
    { id: 'appointments', label: 'Appointments', icon: <Calendar className="w-4 h-4" /> },
    { id: 'content', label: 'Education CMS', icon: <BookOpen className="w-4 h-4" /> },
    { id: 'videos', label: 'Video Learning Hub', icon: <PlayCircle className="w-4 h-4" /> },
    { id: 'audit', label: 'Security & Audit', icon: <ShieldCheck className="w-4 h-4" /> },
  ];

  const appointmentPieData = overview
    ? Object.entries(overview.appointments_by_status || {})
        .filter(([, value]: any) => Number(value) > 0)
        .map(([name, value]) => ({ name, value: Number(value) }))
    : [];

  const totalAppointmentsPie = appointmentPieData.reduce((acc, r) => acc + r.value, 0);
  const pendingDoctorsList = doctors.filter(
    (d) => d.verification_status === 'pending' || d.verification_status === 'documents_requested'
  );

  return (
    <PortalShell
      portalTitle="Super Admin Portal"
      portalTheme="admin"
      navItems={navItems}
      activeId={section}
      onSelect={(id) => {
        setSection(id as AdminSection);
        setFeedback(null);
      }}
      sidebarFooterLabel={currentAdmin?.admin_code ? `SUPER_ADMIN · ${currentAdmin.admin_code}` : 'SUPER_ADMIN'}
      headerActions={
        <div className="flex items-center gap-2">
          {currentAdmin?.admin_code && (
            <span className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-full bg-dark-forest text-white text-xs font-mono font-semibold">
              <ShieldCheck className="w-3.5 h-3.5 text-light-mint" />
              {currentAdmin.admin_code}
            </span>
          )}
          <span className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-full bg-light-mint border border-mint-border text-xs font-semibold text-deep-teal">
            <Radio className="w-3.5 h-3.5" />
            RFID: Simulated
          </span>
        </div>
      }
    >
      {feedback && (
        <div className="mb-5">
          <AlertBox kind={feedback.kind} onDismiss={() => setFeedback(null)}>{feedback.msg}</AlertBox>
        </div>
      )}

      {loading || !overview ? (
        <LoadingSkeleton variant="dashboard" />
      ) : (
        <>
          {section === 'overview' && (
            <div className="space-y-6">
              <PageHeading
                title="Platform Operations Overview"
                description="Live governance metrics pulled directly from the Denture 360 database."
                badge={
                  <span className="inline-flex items-center gap-1.5 px-3 py-1 rounded-full bg-soft-cream border border-warm-border text-xs font-semibold text-charcoal">
                    <Lock className="w-3.5 h-3.5 text-deep-teal" />
                    Least-Privilege Mode
                  </span>
                }
              />

              {/* Privacy Guarantee Strip */}
              <div className="rounded-2xl bg-light-mint/70 border border-mint-border px-4 py-3 flex items-start gap-3 text-xs text-deep-teal">
                <ShieldCheck className="w-4 h-4 shrink-0 mt-0.5" aria-hidden="true" />
                <p className="leading-relaxed">
                  <strong>Privacy boundary active:</strong> Super Admin access covers platform operations, clinician verification, account status, scheduling metadata, and security audit logs. Clinical notes, allergies, medications, and private journals remain restricted to authorized clinicians and patients.
                </p>
              </div>

              {/* Asymmetric Command KPI Band */}
              <div className="grid grid-cols-1 md:grid-cols-2 xl:grid-cols-12 gap-4 items-stretch">
                <div className="xl:col-span-5 d360-hero-surface rounded-[22px] p-6 text-white shadow-hero flex flex-col justify-between gap-6">
                  <div className="flex items-start justify-between gap-3">
                    <div>
                      <p className="text-xs font-semibold text-light-mint/[0.85]">Registered Patients</p>
                      <p className="mt-2 font-display text-4xl font-bold tabular-nums leading-none">
                        {overview.role_counts.patients}
                      </p>
                    </div>
                    <span className="w-11 h-11 rounded-2xl bg-white/[0.14] border border-white/[0.18] flex items-center justify-center shrink-0">
                      <Users className="w-5 h-5 text-light-mint" />
                    </span>
                  </div>

                  <div className="grid grid-cols-4 gap-2 pt-4 border-t border-white/[0.14] text-xs">
                    <div>
                      <span className="text-light-mint/75 block">Dentures</span>
                      <span className="font-display text-lg font-bold tabular-nums">{overview.active_dentures}</span>
                    </div>
                    <div>
                      <span className="text-light-mint/75 block">Doctors</span>
                      <span className="font-display text-lg font-bold tabular-nums">{overview.role_counts.doctors}</span>
                    </div>
                    <div>
                      <span className="text-light-mint/75 block">Caregivers</span>
                      <span className="font-display text-lg font-bold tabular-nums">{overview.role_counts.caregivers}</span>
                    </div>
                    <div>
                      <span className="text-light-mint/75 block">Suspended</span>
                      <span className="font-display text-lg font-bold tabular-nums">{overview.inactive_users || 0}</span>
                    </div>
                  </div>
                </div>

                <div className="xl:col-span-7 grid grid-cols-1 sm:grid-cols-3 gap-4">
                  <StatTile
                    label="Verified Doctors"
                    value={overview.verified_doctors}
                    detail={`${overview.pending_doctor_verifications} pending · ${overview.documents_requested_doctors || 0} docs req`}
                    icon={<Stethoscope className="w-5 h-5" />}
                  />
                  <StatTile
                    label="Caregiver Links"
                    value={overview.caregiver_links_approved}
                    detail={`${overview.qr_scans_total} QR scans logged`}
                    tone="mint"
                    icon={<QrCode className="w-5 h-5" />}
                  />
                  <StatTile
                    label="Open Appointments"
                    value={(overview.appointments_by_status?.requested || 0) + (overview.appointments_by_status?.confirmed || 0)}
                    detail={`${overview.appointments_by_status?.completed || 0} completed`}
                    tone="cream"
                    icon={<Calendar className="w-5 h-5" />}
                  />
                </div>
              </div>

              {/* Multi-Chart Analytics Row */}
              <div className="grid grid-cols-1 lg:grid-cols-12 gap-5 items-stretch">
                <div className="lg:col-span-8 d360-card p-6">
                  <h2 className="font-display text-base font-bold text-charcoal">Platform Hygiene Logging (7 Days)</h2>
                  <p className="text-xs text-muted-grey mb-4">Aggregate daily confirmation counts across patients (de-identified)</p>
                  <div className="h-[270px]">
                    <ResponsiveContainer width="100%" height="100%">
                      <BarChart data={overview.hygiene_series}>
                        <CartesianGrid strokeDasharray="3 3" stroke="#EFECE5" vertical={false} />
                        <XAxis dataKey="label" tick={{ fill: '#526065', fontSize: 12 }} axisLine={false} />
                        <YAxis allowDecimals={false} tick={{ fill: '#526065', fontSize: 12 }} axisLine={false} />
                        <Tooltip contentStyle={{ borderRadius: 12, borderColor: '#E4DFD4', fontSize: 12 }} />
                        <Legend />
                        <Bar isAnimationActive={false} dataKey="completed" name="Completed" stackId="p" fill="#155E63" />
                        <Bar isAnimationActive={false} dataKey="not_confirmed" name="Not confirmed" stackId="p" fill="#3D8B78" />
                        <Bar isAnimationActive={false} dataKey="skipped" name="Skipped" stackId="p" fill="#899497" radius={[5, 5, 0, 0]} />
                      </BarChart>
                    </ResponsiveContainer>
                  </div>
                </div>

                <div className="lg:col-span-4 d360-card p-6 flex flex-col justify-between">
                  <div>
                    <h2 className="font-display text-base font-bold text-charcoal">Appointments by Status</h2>
                    <p className="text-xs text-muted-grey">Current database breakdown</p>
                  </div>

                  {appointmentPieData.length > 0 ? (
                    <>
                      <div className="h-[190px] relative my-2">
                        <ResponsiveContainer width="100%" height="100%">
                          <PieChart>
                            <Pie
                              isAnimationActive={false}
                              data={appointmentPieData}
                              dataKey="value"
                              nameKey="name"
                              innerRadius={54}
                              outerRadius={78}
                              paddingAngle={2}
                            >
                              {appointmentPieData.map((_, i) => (
                                <Cell key={i} fill={PIE_COLORS[i % PIE_COLORS.length]} />
                              ))}
                            </Pie>
                            <Tooltip />
                          </PieChart>
                        </ResponsiveContainer>
                        <div className="pointer-events-none absolute inset-0 flex flex-col items-center justify-center">
                          <span className="font-display text-2xl font-bold text-charcoal tabular-nums">
                            {totalAppointmentsPie}
                          </span>
                          <span className="text-[11px] text-muted-grey">Total</span>
                        </div>
                      </div>
                      <dl className="space-y-1.5 text-xs">
                        {appointmentPieData.map((row, i) => (
                          <div key={row.name} className="flex items-center justify-between py-1">
                            <dt className="inline-flex items-center gap-2 capitalize text-charcoal">
                              <span
                                className="w-2.5 h-2.5 rounded-full shrink-0"
                                style={{ background: PIE_COLORS[i % PIE_COLORS.length] }}
                              />
                              {row.name}
                            </dt>
                            <dd className="font-bold tabular-nums text-charcoal">{row.value}</dd>
                          </div>
                        ))}
                      </dl>
                    </>
                  ) : (
                    <p className="text-xs text-muted-grey py-10 text-center">No appointments logged yet.</p>
                  )}
                </div>
              </div>

              {/* Operational Split: Doctor Verification Queue + Audit Log */}
              <div className="grid grid-cols-1 lg:grid-cols-12 gap-5 items-start">
                <div className="lg:col-span-7 d360-card overflow-hidden">
                  <div className="px-5 py-4 border-b border-warm-border flex items-center justify-between gap-2">
                    <div>
                      <h2 className="font-display text-base font-bold text-charcoal">Doctor Verification Queue</h2>
                      <p className="text-xs text-muted-grey">Review dental council credentials before granting clinical access</p>
                    </div>
                    <button
                      type="button"
                      onClick={() => setSection('doctors')}
                      className="text-xs font-bold text-deep-teal hover:underline whitespace-nowrap"
                    >
                      Manage queue →
                    </button>
                  </div>
                  <div tabIndex={0} role="region" aria-label="Pending doctor queue" className="dcc-table-region border-0 rounded-none">
                    <table className="dcc-table">
                      <thead>
                        <tr><th scope="col">Clinician</th><th scope="col">License</th><th scope="col">Status</th><th scope="col">Actions</th></tr>
                      </thead>
                      <tbody>
                        {(pendingDoctorsList.length > 0 ? pendingDoctorsList : doctors.slice(0, 3)).map((d) => (
                          <tr key={d.id}>
                            <td>
                              <div className="font-bold text-charcoal">{d.full_name}</div>
                              <div className="text-xs text-muted-grey">{d.specialization}</div>
                            </td>
                            <td className="font-mono text-xs whitespace-nowrap">{d.license_number}</td>
                            <td><StatusBadge status={d.verification_status} dot /></td>
                            <td className="whitespace-nowrap space-x-1.5">
                              {d.verification_status !== 'verified' && (
                                <button type="button" onClick={() => openVerifyModal(d, 'verified')} className="d360-btn-primary px-2.5 py-1 text-xs">
                                  Approve
                                </button>
                              )}
                              {d.verification_status === 'pending' && (
                                <button
                                  type="button"
                                  onClick={() => openVerifyModal(d, 'documents_requested')}
                                  className="px-2.5 py-1 rounded-xl border border-[#EBD8B4] bg-[#FBF3E4] text-[#7A4E0D] text-xs font-semibold"
                                >
                                  Docs
                                </button>
                              )}
                            </td>
                          </tr>
                        ))}
                        {doctors.length === 0 && (
                          <tr>
                            <td colSpan={4} className="text-center text-xs text-muted-grey py-6">
                              No doctor registrations found yet.
                            </td>
                          </tr>
                        )}
                      </tbody>
                    </table>
                  </div>
                </div>

                <div className="lg:col-span-5 d360-card p-5 space-y-3">
                  <div className="flex items-center justify-between gap-2">
                    <div>
                      <h2 className="font-display text-base font-bold text-charcoal">Recent Security Audit Log</h2>
                      <p className="text-xs text-muted-grey">Immutable operational event stream</p>
                    </div>
                    <button
                      type="button"
                      onClick={() => setSection('audit')}
                      className="text-xs font-bold text-deep-teal hover:underline"
                    >
                      View all
                    </button>
                  </div>
                  <ul className="divide-y divide-[#F0ECE3]">
                    {auditLogs.slice(0, 5).map((l) => (
                      <li key={l.id} className="py-3 first:pt-1 last:pb-0 flex items-start justify-between gap-3">
                        <div className="min-w-0">
                          <p className="font-mono text-xs font-semibold text-charcoal truncate">{l.action}</p>
                          <p className="text-[11px] text-muted-grey tabular-nums mt-0.5">
                            {formatDateTime(l.created_at)} · {l.actor_name}
                          </p>
                        </div>
                        <StatusBadge status={l.outcome === 'success' ? 'approved' : 'denied'} label={l.outcome} />
                      </li>
                    ))}
                  </ul>
                </div>
              </div>
            </div>
          )}

          {section === 'doctors' && (
            <div className="space-y-5">
              <PageHeading
                title="Doctor Verification Requests"
                description="Approve, reject, suspend, or request additional credentials before clinicians can access patient records or appointments."
              />

              <div className="flex flex-wrap gap-2">
                {(
                  [
                    ['all', 'All'],
                    ['pending', 'Pending'],
                    ['documents_requested', 'Docs Requested'],
                    ['verified', 'Verified'],
                    ['rejected', 'Rejected'],
                    ['suspended', 'Suspended'],
                  ] as Array<[DoctorFilter, string]>
                ).map(([key, label]) => {
                  const count = key === 'all' ? doctors.length : doctors.filter((d) => d.verification_status === key).length;
                  const active = doctorFilter === key;
                  return (
                    <button
                      key={key}
                      type="button"
                      onClick={() => setDoctorFilter(key)}
                      className={`px-3.5 py-2 rounded-xl text-xs font-semibold border transition inline-flex items-center gap-2 ${
                        active
                          ? 'bg-deep-teal text-white border-deep-teal shadow-sm'
                          : 'bg-white text-charcoal border-warm-border hover:bg-soft-cream'
                      }`}
                    >
                      {label}
                      <span className={`px-1.5 py-0.5 rounded-full text-[10px] tabular-nums ${active ? 'bg-white/20 text-white' : 'bg-soft-cream text-muted-grey'}`}>
                        {count}
                      </span>
                    </button>
                  );
                })}
              </div>

              <div tabIndex={0} role="region" aria-label="Doctor verification table" className="dcc-table-region">
                <table className="dcc-table">
                  <thead>
                    <tr>
                      <th scope="col">Doctor</th>
                      <th scope="col">License</th>
                      <th scope="col">Credentials</th>
                      <th scope="col">Status &amp; Notes</th>
                      <th scope="col">Actions</th>
                    </tr>
                  </thead>
                  <tbody>
                    {filteredDoctors.map((d) => (
                      <tr key={d.id}>
                        <td>
                          <div className="font-bold text-charcoal">{d.full_name}</div>
                          <div className="text-xs text-muted-grey">{d.email}</div>
                          {d.clinic_name && <div className="text-[11px] text-subtle-grey mt-0.5">{d.clinic_name}</div>}
                        </td>
                        <td className="font-mono text-xs whitespace-nowrap">{d.license_number}</td>
                        <td>
                          <div className="text-xs font-semibold text-charcoal">{d.qualification}</div>
                          <div className="text-xs text-muted-grey">{d.specialization}</div>
                        </td>
                        <td className="max-w-[240px]">
                          <StatusBadge status={d.verification_status} dot />
                          {d.verification_notes && (
                            <p className="text-[11px] text-muted-grey mt-1 leading-snug line-clamp-2">
                              {d.verification_notes}
                            </p>
                          )}
                        </td>
                        <td className="whitespace-nowrap">
                          <div className="flex flex-wrap gap-1.5">
                            {d.verification_status !== 'verified' && (
                              <button
                                type="button"
                                onClick={() => openVerifyModal(d, 'verified')}
                                className="d360-btn-primary px-2.5 py-1 text-xs inline-flex items-center gap-1"
                              >
                                <CheckCircle2 className="w-3.5 h-3.5" />
                                Approve
                              </button>
                            )}
                            {d.verification_status !== 'documents_requested' && (
                              <button
                                type="button"
                                onClick={() => openVerifyModal(d, 'documents_requested')}
                                className="px-2.5 py-1 rounded-xl border border-[#EBD8B4] bg-[#FBF3E4] text-[#7A4E0D] text-xs font-semibold inline-flex items-center gap-1"
                              >
                                <FileWarning className="w-3.5 h-3.5" />
                                Request Docs
                              </button>
                            )}
                            {d.verification_status !== 'rejected' && d.verification_status !== 'verified' && (
                              <button
                                type="button"
                                onClick={() => openVerifyModal(d, 'rejected')}
                                className="px-2.5 py-1 rounded-xl border border-[#EACDC8] bg-[#FCEEEC] text-[#8E352A] text-xs font-semibold"
                              >
                                Reject
                              </button>
                            )}
                            {d.verification_status === 'verified' && (
                              <button
                                type="button"
                                onClick={() => openVerifyModal(d, 'suspended')}
                                className="px-2.5 py-1 rounded-xl border border-[#EACDC8] bg-[#FCEEEC] text-[#8E352A] text-xs font-semibold inline-flex items-center gap-1"
                              >
                                <Ban className="w-3.5 h-3.5" />
                                Suspend
                              </button>
                            )}
                          </div>
                        </td>
                      </tr>
                    ))}
                    {filteredDoctors.length === 0 && (
                      <tr>
                        <td colSpan={5} className="text-center text-xs text-muted-grey py-8">
                          No doctors match the selected verification filter.
                        </td>
                      </tr>
                    )}
                  </tbody>
                </table>
              </div>
            </div>
          )}

          {section === 'users' && (
            <div className="space-y-5">
              <PageHeading
                title="Platform Accounts"
                description="Manage patient, doctor, caregiver, and Super Admin account status. Role changes are disabled to prevent privilege escalation."
              />

              <div className="d360-card p-4 flex flex-col sm:flex-row gap-3">
                <div className="relative flex-1">
                  <Search className="w-4 h-4 text-muted-grey absolute left-3 top-1/2 -translate-y-1/2" aria-hidden="true" />
                  <input
                    type="search"
                    value={userSearch}
                    onChange={(e) => setUserSearch(e.target.value)}
                    placeholder="Search name, email, patient code, license, or Admin ID…"
                    className="d360-input h-10 pl-9"
                  />
                </div>
                <select
                  value={userRoleFilter}
                  onChange={(e) => setUserRoleFilter(e.target.value)}
                  aria-label="Filter by role"
                  className="d360-input h-10 sm:w-44"
                >
                  <option value="all">All roles</option>
                  <option value="patient">Patients</option>
                  <option value="doctor">Doctors</option>
                  <option value="caregiver">Caregivers</option>
                  <option value="SUPER_ADMIN">Super Admin</option>
                  <option value="admin">Legacy Admin</option>
                </select>
                <select
                  value={userStatusFilter}
                  onChange={(e) => setUserStatusFilter(e.target.value)}
                  aria-label="Filter by status"
                  className="d360-input h-10 sm:w-40"
                >
                  <option value="all">All statuses</option>
                  <option value="active">Active</option>
                  <option value="inactive">Suspended</option>
                </select>
              </div>

              <div tabIndex={0} role="region" aria-label="Accounts directory" className="dcc-table-region">
                <table className="dcc-table">
                  <thead>
                    <tr>
                      <th scope="col">Account</th>
                      <th scope="col">Role &amp; ID</th>
                      <th scope="col">Last Sign-In</th>
                      <th scope="col">Status</th>
                      <th scope="col">Action</th>
                    </tr>
                  </thead>
                  <tbody>
                    {filteredUsers.map((u) => {
                      const isSelf = u.id === currentAdmin?.id;
                      const isSuperAdmin = u.role === 'SUPER_ADMIN';
                      const locked = isSelf || (isSuperAdmin && u.is_active);
                      return (
                        <tr key={u.id}>
                          <td>
                            <div className="font-bold text-charcoal">{u.full_name}</div>
                            <div className="text-xs text-muted-grey">{u.email}</div>
                          </td>
                          <td>
                            <div className="text-xs font-semibold text-charcoal">
                              {u.role === 'SUPER_ADMIN' ? 'SUPER_ADMIN' : <span className="capitalize">{u.role}</span>}
                            </div>
                            <div className="font-mono text-[11px] text-muted-grey">
                              {u.admin_code || u.license_number || u.patient_code || u.preferred_language.toUpperCase()}
                            </div>
                          </td>
                          <td className="text-xs tabular-nums text-muted-grey whitespace-nowrap">
                            {u.last_login_at ? formatDateTime(u.last_login_at) : 'Never'}
                          </td>
                          <td>
                            <StatusBadge status={u.is_active ? 'active' : 'suspended'} label={u.is_active ? 'Active' : 'Suspended'} dot />
                          </td>
                          <td>
                            {locked ? (
                              <span className="inline-flex items-center gap-1 text-[11px] font-semibold text-muted-grey">
                                <Lock className="w-3 h-3" />
                                Protected
                              </span>
                            ) : (
                              <button
                                type="button"
                                onClick={() => {
                                  setStatusModal({ user: u, nextActive: !u.is_active });
                                  setStatusReason('');
                                }}
                                className={`text-xs font-bold hover:underline ${
                                  u.is_active ? 'text-[#8E352A]' : 'text-deep-teal'
                                }`}
                              >
                                {u.is_active ? 'Suspend' : 'Activate'}
                              </button>
                            )}
                          </td>
                        </tr>
                      );
                    })}
                    {filteredUsers.length === 0 && (
                      <tr>
                        <td colSpan={5} className="text-center text-xs text-muted-grey py-8">
                          No accounts match your search or filter.
                        </td>
                      </tr>
                    )}
                  </tbody>
                </table>
              </div>
            </div>
          )}

          {section === 'links' && (
            <div className="space-y-5">
              <PageHeading title="Caregiver Consent Links" description="Every link requires explicit patient consent or authorized legal representative confirmation." />
              <div tabIndex={0} role="region" aria-label="Caregiver links table" className="dcc-table-region">
                <table className="dcc-table">
                  <thead><tr><th scope="col">Caregiver</th><th scope="col">Patient</th><th scope="col">Relationship</th><th scope="col">Basis</th><th scope="col">Status</th></tr></thead>
                  <tbody>
                    {links.map((l) => (
                      <tr key={l.id}>
                        <td className="font-semibold">{l.caregiver_name}</td>
                        <td className="font-semibold">{l.patient_name}</td>
                        <td>{l.relationship_label}</td>
                        <td className="text-xs">{l.consent_basis.replace(/_/g, ' ')}</td>
                        <td><StatusBadge status={l.status} dot /></td>
                      </tr>
                    ))}
                    {links.length === 0 && (
                      <tr><td colSpan={5} className="text-center text-xs text-muted-grey py-8">No caregiver consent links recorded yet.</td></tr>
                    )}
                  </tbody>
                </table>
              </div>
            </div>
          )}

          {section === 'appointments' && (
            <div className="space-y-5">
              <PageHeading
                title="Appointment Monitoring"
                description="Operational scheduling overview. Clinical consultation notes and patient notes are hidden from admin views."
              />
              <div className="flex flex-wrap gap-2">
                {['all', 'requested', 'confirmed', 'completed', 'rescheduled', 'cancelled'].map((st) => (
                  <button
                    key={st}
                    type="button"
                    onClick={() => setApptStatusFilter(st)}
                    className={`px-3 py-1.5 rounded-xl text-xs font-semibold border capitalize transition ${
                      apptStatusFilter === st
                        ? 'bg-deep-teal text-white border-deep-teal'
                        : 'bg-white text-charcoal border-warm-border hover:bg-soft-cream'
                    }`}
                  >
                    {st}
                  </button>
                ))}
              </div>
              <div tabIndex={0} role="region" aria-label="All appointments" className="dcc-table-region">
                <table className="dcc-table">
                  <thead><tr><th scope="col">Date</th><th scope="col">Patient</th><th scope="col">Doctor</th><th scope="col">Reason</th><th scope="col">Status</th></tr></thead>
                  <tbody>
                    {filteredAppointments.map((a) => (
                      <tr key={a.id}>
                        <td className="tabular-nums whitespace-nowrap">{formatShortDate(a.appointment_date)} · {formatTime12h(a.slot_time)}</td>
                        <td className="font-semibold">{a.patient_name}</td>
                        <td>{a.doctor_name}</td>
                        <td>{a.reason}</td>
                        <td><StatusBadge status={a.status} dot /></td>
                      </tr>
                    ))}
                    {filteredAppointments.length === 0 && (
                      <tr><td colSpan={5} className="text-center text-xs text-muted-grey py-8">No appointments match this status filter.</td></tr>
                    )}
                  </tbody>
                </table>
              </div>
            </div>
          )}

          {section === 'content' && (
            <div className="space-y-6">
              <PageHeading title="Educational Content Management" description="Publish multilingual (EN / HI / MR) care guides displayed across the 3D Denture Studio." />
              <form onSubmit={createEdu} className="d360-card p-6 space-y-3">
                <h2 className="font-display text-base font-bold text-charcoal flex items-center gap-2"><Plus className="w-4 h-4 text-deep-teal" /> Add Educational Article</h2>
                <div className="grid grid-cols-1 sm:grid-cols-3 gap-3">
                  <input required placeholder="slug-id" value={newEdu.slug} onChange={(e) => setNewEdu({ ...newEdu, slug: e.target.value })} className="d360-input h-10" />
                  <select value={newEdu.category} onChange={(e) => setNewEdu({ ...newEdu, category: e.target.value })} className="d360-input h-10">
                    <option value="hygiene">Hygiene</option>
                    <option value="storage">Storage</option>
                    <option value="adaptation">Adaptation</option>
                    <option value="rpd_clasp">RPD Clasp</option>
                  </select>
                  <select value={newEdu.language} onChange={(e) => setNewEdu({ ...newEdu, language: e.target.value })} className="d360-input h-10">
                    <option value="en">English</option>
                    <option value="hi">Hindi</option>
                    <option value="mr">Marathi</option>
                  </select>
                </div>
                <input required placeholder="Article title" value={newEdu.title} onChange={(e) => setNewEdu({ ...newEdu, title: e.target.value })} className="d360-input h-10" />
                <input required placeholder="Short summary" value={newEdu.summary} onChange={(e) => setNewEdu({ ...newEdu, summary: e.target.value })} className="d360-input h-10" />
                <textarea required rows={3} placeholder="Educational body text…" value={newEdu.body} onChange={(e) => setNewEdu({ ...newEdu, body: e.target.value })} className="d360-input py-3" />
                <button type="submit" className="d360-btn-primary px-5 py-2.5 text-sm">Publish Article</button>
              </form>

              <div tabIndex={0} role="region" aria-label="Educational articles list" className="dcc-table-region">
                <table className="dcc-table">
                  <thead><tr><th scope="col">Title</th><th scope="col">Category</th><th scope="col">Component</th><th scope="col">Lang</th></tr></thead>
                  <tbody>
                    {content.map((c) => (
                      <tr key={c.id}>
                        <td className="font-semibold text-charcoal">{c.title}</td>
                        <td className="text-xs">{c.category}</td>
                        <td className="font-mono text-xs">{c.component_key || '—'}</td>
                        <td className="uppercase text-xs">{c.language}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>
          )}

          {section === 'videos' && <AdminVideoManager />}

          {section === 'audit' && (
            <div className="space-y-5">
              <PageHeading title="Security & Operational Audit Logs" description="Immutable record of sign-ins, failed logins, doctor verifications, account suspensions, QR scans/revocations, and consent changes." />
              <div className="d360-card p-4 flex flex-col sm:flex-row gap-3">
                <div className="relative flex-1">
                  <Search className="w-4 h-4 text-muted-grey absolute left-3 top-1/2 -translate-y-1/2" aria-hidden="true" />
                  <input
                    type="search"
                    value={auditQuery}
                    onChange={(e) => setAuditQuery(e.target.value)}
                    placeholder="Filter by action, actor, or entity type…"
                    className="d360-input h-10 pl-9"
                  />
                </div>
                <select
                  value={auditOutcome}
                  onChange={(e) => setAuditOutcome(e.target.value)}
                  aria-label="Filter by outcome"
                  className="d360-input h-10 sm:w-40"
                >
                  <option value="all">All outcomes</option>
                  <option value="success">Success</option>
                  <option value="denied">Denied</option>
                </select>
              </div>
              <div tabIndex={0} role="region" aria-label="Audit logs" className="dcc-table-region">
                <table className="dcc-table">
                  <thead><tr><th scope="col">Timestamp</th><th scope="col">Actor</th><th scope="col">Action</th><th scope="col">Entity</th><th scope="col">Outcome</th></tr></thead>
                  <tbody>
                    {filteredAuditLogs.map((l) => (
                      <tr key={l.id}>
                        <td className="tabular-nums whitespace-nowrap text-xs">{formatDateTime(l.created_at)}</td>
                        <td>
                          <span className="font-semibold">{l.actor_name}</span>{' '}
                          <span className="text-xs text-muted-grey">
                            ({l.actor_admin_code ? l.actor_admin_code : l.actor_role})
                          </span>
                        </td>
                        <td className="font-mono text-xs">{l.action}</td>
                        <td className="text-xs">{l.entity_type}</td>
                        <td><StatusBadge status={l.outcome === 'success' ? 'approved' : 'denied'} label={l.outcome} dot /></td>
                      </tr>
                    ))}
                    {filteredAuditLogs.length === 0 && (
                      <tr><td colSpan={5} className="text-center text-xs text-muted-grey py-8">No audit logs match this filter.</td></tr>
                    )}
                  </tbody>
                </table>
              </div>
            </div>
          )}
        </>
      )}

      {/* Doctor Verification Decision Modal */}
      {verifyModal && (
        <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-dark-forest/50 backdrop-blur-[1px]" role="dialog" aria-modal="true">
          <div className="bg-white border border-warm-border rounded-[24px] shadow-elevated max-w-md w-full p-6 space-y-4">
            <div className="flex items-start justify-between gap-3">
              <div>
                <h2 className="font-display text-lg font-bold text-charcoal">
                  {DOCTOR_ACTION_META[verifyModal.action].title}
                </h2>
                <p className="text-xs text-muted-grey mt-0.5">
                  {verifyModal.doctor.full_name} · {verifyModal.doctor.license_number}
                </p>
              </div>
              <button type="button" onClick={() => setVerifyModal(null)} className="p-1.5 rounded-lg text-muted-grey hover:bg-soft-cream" aria-label="Close">
                <X className="w-4 h-4" />
              </button>
            </div>
            <form onSubmit={submitVerifyDoctor} className="space-y-4">
              <div>
                <label htmlFor="verify-notes" className="block text-xs font-semibold text-charcoal mb-1.5">
                  Review notes {DOCTOR_ACTION_META[verifyModal.action].requireNote ? '(required)' : '(optional)'}
                </label>
                <textarea
                  id="verify-notes"
                  rows={3}
                  required={DOCTOR_ACTION_META[verifyModal.action].requireNote}
                  value={verifyNotes}
                  onChange={(e) => setVerifyNotes(e.target.value)}
                  placeholder={DOCTOR_ACTION_META[verifyModal.action].placeholder}
                  className="d360-input py-2.5 text-sm"
                />
              </div>
              <div className="flex justify-end gap-2">
                <button
                  type="button"
                  onClick={() => setVerifyModal(null)}
                  className="px-4 py-2 rounded-xl border border-warm-border text-xs font-semibold text-charcoal hover:bg-soft-cream"
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  disabled={verifyBusy}
                  className={`px-4 py-2 text-xs ${DOCTOR_ACTION_META[verifyModal.action].btnCls}`}
                >
                  {verifyBusy ? 'Saving…' : DOCTOR_ACTION_META[verifyModal.action].label}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}

      {/* Account Status Confirmation Modal */}
      {statusModal && (
        <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-dark-forest/50 backdrop-blur-[1px]" role="dialog" aria-modal="true">
          <div className="bg-white border border-warm-border rounded-[24px] shadow-elevated max-w-md w-full p-6 space-y-4">
            <div className="flex items-start justify-between gap-3">
              <div>
                <h2 className="font-display text-lg font-bold text-charcoal">
                  {statusModal.nextActive ? 'Activate Account' : 'Suspend Account'}
                </h2>
                <p className="text-xs text-muted-grey mt-0.5">
                  {statusModal.user.full_name} ({statusModal.user.email})
                </p>
              </div>
              <button type="button" onClick={() => setStatusModal(null)} className="p-1.5 rounded-lg text-muted-grey hover:bg-soft-cream" aria-label="Close">
                <X className="w-4 h-4" />
              </button>
            </div>
            {!statusModal.nextActive && (
              <p className="text-xs text-[#8E352A] bg-[#FCEEEC] border border-[#EACDC8] rounded-xl p-3">
                Suspending this account immediately revokes all active refresh tokens and blocks further sign-ins.
              </p>
            )}
            <form onSubmit={submitUserStatus} className="space-y-4">
              <div>
                <label htmlFor="status-reason" className="block text-xs font-semibold text-charcoal mb-1.5">
                  Audit reason (optional)
                </label>
                <input
                  id="status-reason"
                  type="text"
                  maxLength={240}
                  value={statusReason}
                  onChange={(e) => setStatusReason(e.target.value)}
                  placeholder="Documented reason recorded in audit logs"
                  className="d360-input h-10 text-sm"
                />
              </div>
              <div className="flex justify-end gap-2">
                <button
                  type="button"
                  onClick={() => setStatusModal(null)}
                  className="px-4 py-2 rounded-xl border border-warm-border text-xs font-semibold text-charcoal hover:bg-soft-cream"
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  disabled={statusBusy}
                  className={`px-4 py-2 rounded-xl text-xs font-semibold ${
                    statusModal.nextActive
                      ? 'd360-btn-primary'
                      : 'bg-[#B94A3E] text-white hover:bg-[#9D3B31]'
                  }`}
                >
                  {statusBusy ? 'Updating…' : statusModal.nextActive ? 'Confirm Activate' : 'Confirm Suspend'}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}
    </PortalShell>
  );
};
