import React, { useEffect, useState } from 'react';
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
import { apiRequest, formatDateTime, formatShortDate, formatTime12h } from '../lib/api';
import { NavItem, PortalShell } from './PortalShell';
import { AdminVideoManager } from './video/AdminVideoManager';
import { AlertBox, LoadingSkeleton, PageHeading, StatTile, StatusBadge, useToast } from './ui';

type AdminSection = 'overview' | 'doctors' | 'users' | 'links' | 'appointments' | 'content' | 'videos' | 'audit';

const PIE_COLORS = ['#155E63', '#3D8B78', '#D59B38', '#899497', '#B94A3E', '#174C49'];

export const AdminPortal: React.FC = () => {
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
        apiRequest<any[]>('/admin/audit-logs?limit=80'),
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

  const verifyDoctor = async (doctorId: string, status: string) => {
    try {
      await apiRequest('/doctors/verify', {
        method: 'POST',
        body: JSON.stringify({
          doctor_id: doctorId,
          status,
          verification_notes: `Marked ${status} via Admin Portal.`,
        }),
      });
      notify('success', `Doctor status updated to ${status}. Audit entry logged.`);
      await load();
    } catch (err: any) {
      notify('error', err.message);
    }
  };

  const toggleUserActive = async (userId: string, isActive: boolean) => {
    try {
      await apiRequest(`/admin/users/${userId}/status`, {
        method: 'PUT',
        body: JSON.stringify({ is_active: isActive }),
      });
      notify('success', `Account ${isActive ? 'activated' : 'deactivated'}.`);
      await load();
    } catch (err: any) {
      notify('error', err.message);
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

  const navItems: NavItem[] = [
    { id: 'overview', label: 'Analytics', icon: <LayoutDashboard className="w-4 h-4" /> },
    { id: 'doctors', label: 'Doctor Verification', icon: <Stethoscope className="w-4 h-4" />, badge: overview?.pending_doctor_verifications || 0 },
    { id: 'users', label: 'Accounts', icon: <Users className="w-4 h-4" /> },
    { id: 'links', label: 'Consent Links', icon: <HeartHandshake className="w-4 h-4" /> },
    { id: 'appointments', label: 'Appointments', icon: <Calendar className="w-4 h-4" /> },
    { id: 'content', label: 'Education CMS', icon: <BookOpen className="w-4 h-4" /> },
    { id: 'videos', label: 'Video Learning Hub', icon: <PlayCircle className="w-4 h-4" /> },
    { id: 'audit', label: 'Audit Logs', icon: <ShieldCheck className="w-4 h-4" /> },
  ];

  const appointmentPieData = overview
    ? Object.entries(overview.appointments_by_status || {})
        .filter(([, value]: any) => Number(value) > 0)
        .map(([name, value]) => ({ name, value: Number(value) }))
    : [];

  const totalAppointmentsPie = appointmentPieData.reduce((acc, r) => acc + r.value, 0);
  const pendingDoctorsList = doctors.filter((d) => d.verification_status === 'pending');

  return (
    <PortalShell
      portalTitle="Administrator Portal"
      portalTheme="admin"
      navItems={navItems}
      activeId={section}
      onSelect={(id) => {
        setSection(id as AdminSection);
        setFeedback(null);
      }}
      sidebarFooterLabel="Platform Administrator"
      headerActions={
        <span className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-full bg-light-mint border border-mint-border text-xs font-semibold text-deep-teal">
          <Radio className="w-3.5 h-3.5" />
          RFID Mode: Simulated Phase 1
        </span>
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
                description="Live metrics pulled directly from the shared Denture 360 database."
              />

              {/* Asymmetric Command KPI Band */}
              <div className="grid grid-cols-1 md:grid-cols-2 xl:grid-cols-12 gap-4 items-stretch">
                <div className="xl:col-span-5 d360-hero-surface rounded-[22px] p-6 text-white shadow-hero flex flex-col justify-between gap-6">
                  <div className="flex items-start justify-between gap-3">
                    <div>
                      <p className="text-xs font-semibold text-light-mint/[0.85]">Registered Patients & Active Dentures</p>
                      <p className="mt-2 font-display text-4xl font-bold tabular-nums leading-none">
                        {overview.role_counts.patients}
                      </p>
                    </div>
                    <span className="w-11 h-11 rounded-2xl bg-white/[0.14] border border-white/[0.18] flex items-center justify-center shrink-0">
                      <Users className="w-5 h-5 text-light-mint" />
                    </span>
                  </div>

                  <div className="grid grid-cols-3 gap-3 pt-4 border-t border-white/[0.14] text-xs">
                    <div>
                      <span className="text-light-mint/75 block">Active Dentures</span>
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
                  </div>
                </div>

                <div className="xl:col-span-7 grid grid-cols-1 sm:grid-cols-3 gap-4">
                  <StatTile
                    label="Verified Doctors"
                    value={overview.verified_doctors}
                    detail={`${overview.pending_doctor_verifications} pending review`}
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
                    label="Simulated RFID Tags"
                    value={overview.rfid_simulated_devices}
                    detail={`${overview.rfid_detections_total} demo detections`}
                    tone="cream"
                    icon={<Radio className="w-5 h-5" />}
                  />
                </div>
              </div>

              {/* Multi-Chart Analytics Row */}
              <div className="grid grid-cols-1 lg:grid-cols-12 gap-5 items-stretch">
                <div className="lg:col-span-8 d360-card p-6">
                  <h2 className="font-display text-base font-bold text-charcoal">Platform Hygiene Logging (7 Days)</h2>
                  <p className="text-xs text-muted-grey mb-4">Aggregate daily confirmation status across all patients</p>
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
                      <p className="text-xs text-muted-grey">Review dental council credentials before granting clinic access</p>
                    </div>
                    <button
                      type="button"
                      onClick={() => setSection('doctors')}
                      className="text-xs font-bold text-deep-teal hover:underline whitespace-nowrap"
                    >
                      All doctors →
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
                            <td className="whitespace-nowrap space-x-2">
                              {d.verification_status !== 'verified' && (
                                <button type="button" onClick={() => verifyDoctor(d.id, 'verified')} className="d360-btn-primary px-3 py-1 text-xs">
                                  Verify
                                </button>
                              )}
                              {d.verification_status !== 'suspended' && (
                                <button
                                  type="button"
                                  onClick={() => verifyDoctor(d.id, 'suspended')}
                                  className="px-3 py-1 rounded-xl border border-[#EACDC8] bg-[#FCEEEC] text-[#8E352A] text-xs font-semibold"
                                >
                                  Suspend
                                </button>
                              )}
                            </td>
                          </tr>
                        ))}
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
              <PageHeading title="Doctor Verification Queue" description="Verify dental council license numbers before doctors can accept appointments or scan QR credentials." />
              <div tabIndex={0} role="region" aria-label="Doctor verification table" className="dcc-table-region">
                <table className="dcc-table">
                  <thead>
                    <tr><th scope="col">Doctor</th><th scope="col">License</th><th scope="col">Specialization</th><th scope="col">Status</th><th scope="col">Actions</th></tr>
                  </thead>
                  <tbody>
                    {doctors.map((d) => (
                      <tr key={d.id}>
                        <td>
                          <div className="font-bold text-charcoal">{d.full_name}</div>
                          <div className="text-xs text-muted-grey">{d.email}</div>
                        </td>
                        <td className="font-mono text-xs">{d.license_number}</td>
                        <td>{d.qualification} · {d.specialization}</td>
                        <td><StatusBadge status={d.verification_status} dot /></td>
                        <td className="space-x-2 whitespace-nowrap">
                          {d.verification_status !== 'verified' && (
                            <button type="button" onClick={() => verifyDoctor(d.id, 'verified')} className="d360-btn-primary px-3 py-1 text-xs">
                              Verify
                            </button>
                          )}
                          {d.verification_status !== 'suspended' && (
                            <button type="button" onClick={() => verifyDoctor(d.id, 'suspended')} className="px-3 py-1 rounded-xl border border-[#EACDC8] bg-[#FCEEEC] text-[#8E352A] text-xs font-semibold">
                              Suspend
                            </button>
                          )}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>
          )}

          {section === 'users' && (
            <div className="space-y-5">
              <PageHeading title="Platform Accounts" description="Manage patient, doctor, caregiver, and administrator account status." />
              <div tabIndex={0} role="region" aria-label="Accounts directory" className="dcc-table-region">
                <table className="dcc-table">
                  <thead>
                    <tr><th scope="col">Name</th><th scope="col">Role</th><th scope="col">Language</th><th scope="col">Status</th><th scope="col">Action</th></tr>
                  </thead>
                  <tbody>
                    {users.map((u) => (
                      <tr key={u.id}>
                        <td>
                          <div className="font-bold text-charcoal">{u.full_name}</div>
                          <div className="text-xs text-muted-grey">{u.email}</div>
                        </td>
                        <td className="capitalize font-medium">{u.role}</td>
                        <td className="uppercase text-xs">{u.preferred_language}</td>
                        <td><StatusBadge status={u.is_active ? 'active' : 'suspended'} label={u.is_active ? 'Active' : 'Inactive'} dot /></td>
                        <td>
                          <button type="button" onClick={() => toggleUserActive(u.id, !u.is_active)} className="text-xs font-bold text-deep-teal hover:underline">
                            {u.is_active ? 'Deactivate' : 'Activate'}
                          </button>
                        </td>
                      </tr>
                    ))}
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
                  </tbody>
                </table>
              </div>
            </div>
          )}

          {section === 'appointments' && (
            <div className="space-y-5">
              <PageHeading title="All Platform Appointments" description="Operational overview of scheduled visits." />
              <div tabIndex={0} role="region" aria-label="All appointments" className="dcc-table-region">
                <table className="dcc-table">
                  <thead><tr><th scope="col">Date</th><th scope="col">Patient</th><th scope="col">Doctor</th><th scope="col">Reason</th><th scope="col">Status</th></tr></thead>
                  <tbody>
                    {appointments.map((a) => (
                      <tr key={a.id}>
                        <td className="tabular-nums whitespace-nowrap">{formatShortDate(a.appointment_date)} · {formatTime12h(a.slot_time)}</td>
                        <td className="font-semibold">{a.patient_name}</td>
                        <td>{a.doctor_name}</td>
                        <td>{a.reason}</td>
                        <td><StatusBadge status={a.status} dot /></td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>
          )}

          {section === 'content' && (
            <div className="space-y-6">
              <PageHeading title="Educational Content Management" description="Publish multilingual (EN / HI / MR) care guides displayed across the Learning Centre and 3D Denture Studio." />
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
              <PageHeading title="Security & Operational Audit Logs" description="Immutable record of logins, doctor verifications, QR scans/revocations, record updates, and consent changes." />
              <div tabIndex={0} role="region" aria-label="Audit logs" className="dcc-table-region">
                <table className="dcc-table">
                  <thead><tr><th scope="col">Timestamp</th><th scope="col">Actor</th><th scope="col">Action</th><th scope="col">Entity</th><th scope="col">Outcome</th></tr></thead>
                  <tbody>
                    {auditLogs.map((l) => (
                      <tr key={l.id}>
                        <td className="tabular-nums whitespace-nowrap text-xs">{formatDateTime(l.created_at)}</td>
                        <td><span className="font-semibold">{l.actor_name}</span> <span className="text-xs text-muted-grey">({l.actor_role})</span></td>
                        <td className="font-mono text-xs">{l.action}</td>
                        <td className="text-xs">{l.entity_type}</td>
                        <td><StatusBadge status={l.outcome === 'success' ? 'approved' : 'denied'} label={l.outcome} dot /></td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>
          )}
        </>
      )}
    </PortalShell>
  );
};
