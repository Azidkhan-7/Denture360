import React, { useState } from 'react';
import {
  ArrowRight,
  Clock,
  HeartHandshake,
  QrCode,
  Radio,
  ShieldCheck,
  Stethoscope,
  UserCheck,
  Users,
  Sparkles,
} from 'lucide-react';
import { useAuth } from '../context/AuthContext';
import { apiRequest } from '../lib/api';
import { DentureStudio } from './denture3d/DentureStudio';
import { AlertBox, BrandMark } from './ui';

type AuthMode = 'login' | 'register' | 'forgot';

const DEMO_ACCOUNTS = [
  { role: 'Doctor (Verified)', name: 'Dr. Ananya Rao', email: 'dr.ananya@denturecare.demo', icon: Stethoscope },
  { role: 'Caregiver', name: 'Meera Deshmukh', email: 'meera@denturecare.demo', icon: HeartHandshake },
  { role: 'Patient (Memory Mode)', name: 'Ramesh Deshmukh', email: 'ramesh@denturecare.demo', icon: UserCheck },
  { role: 'Administrator', name: 'Kavita Joshi', email: 'admin@denturecare.demo', icon: ShieldCheck },
];

export const AuthLandingPage: React.FC = () => {
  const { login, register } = useAuth();
  const [mode, setMode] = useState<AuthMode>('login');
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [fullName, setFullName] = useState('');
  const [phone, setPhone] = useState('');
  const [role, setRole] = useState<'patient' | 'doctor' | 'caregiver'>('patient');
  const [language, setLanguage] = useState<'en' | 'hi' | 'mr'>('en');
  const [licenseNumber, setLicenseNumber] = useState('');
  const [qualification, setQualification] = useState('BDS, MDS');
  const [specialization, setSpecialization] = useState('Prosthodontics & Denture Care');
  const [clinicName, setClinicName] = useState('');
  const [alzFlag, setAlzFlag] = useState(false);

  const [error, setError] = useState<string | null>(null);
  const [info, setInfo] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    setInfo(null);
    setSubmitting(true);
    try {
      if (mode === 'login') {
        await login(email.trim(), password);
      } else if (mode === 'register') {
        await register({
          email: email.trim(),
          password,
          full_name: fullName.trim(),
          phone: phone.trim() || undefined,
          role,
          preferred_language: language,
          license_number: role === 'doctor' ? licenseNumber.trim() : undefined,
          qualification: role === 'doctor' ? qualification.trim() : undefined,
          specialization: role === 'doctor' ? specialization.trim() : undefined,
          clinic_name: role === 'doctor' ? clinicName.trim() : undefined,
          alzheimers_flag: role === 'patient' ? alzFlag : false,
        });
      } else {
        const res = await apiRequest<{ message: string }>('/auth/forgot-password', {
          method: 'POST',
          body: JSON.stringify({ email: email.trim() }),
        });
        setInfo(res.message);
      }
    } catch (err: any) {
      setError(err.message || 'Unable to complete request.');
    } finally {
      setSubmitting(false);
    }
  };

  const fillDemo = (demoEmail: string) => {
    setMode('login');
    setEmail(demoEmail);
    setPassword('DemoCare#2026');
    setError(null);
  };

  return (
    <div className="min-h-screen bg-warm-ivory text-charcoal flex flex-col">
      <header className="border-b border-warm-border bg-warm-ivory/95 backdrop-blur-sm sticky top-0 z-20">
        <div className="max-w-7xl mx-auto px-5 sm:px-8 h-[68px] flex items-center justify-between gap-4">
          <div className="flex items-center gap-3">
            <BrandMark size={38} />
            <div>
              <span className="font-display font-bold text-lg text-charcoal tracking-tight leading-none block">
                Denture 360
              </span>
              <span className="text-[11px] text-muted-grey hidden sm:block mt-0.5">
                Care for your smile. Support for your journey.
              </span>
            </div>
          </div>
          <a
            href="#interactive-anatomy"
            className="d360-btn-mint px-4 py-2 text-xs sm:text-sm"
          >
            Explore 3D Studio
            <ArrowRight className="w-4 h-4" />
          </a>
        </div>
      </header>

      <main className="flex-1">
        {/* Elevated Split Hero + Authentication Workspace */}
        <section className="max-w-7xl mx-auto px-5 sm:px-8 py-8 lg:py-12 grid grid-cols-1 lg:grid-cols-12 gap-8 lg:gap-10 items-stretch">
          {/* Deep Teal Brand Narrative Panel */}
          <div className="lg:col-span-7 d360-hero-surface rounded-[28px] p-7 sm:p-10 text-white shadow-hero flex flex-col justify-between gap-8">
            <div className="space-y-5">
              <div className="inline-flex items-center gap-2 px-3 py-1.5 rounded-full bg-white/[0.12] border border-white/[0.18] text-xs font-semibold text-light-mint">
                <Sparkles className="w-3.5 h-3.5" aria-hidden="true" />
                Connected Prosthodontic Care Ecosystem
              </div>
              <h1 className="font-display text-3xl sm:text-4xl lg:text-[2.7rem] font-bold leading-[1.12] tracking-tight text-white">
                Care for your smile.
                <br />
                Support for your journey.
              </h1>
              <p className="text-base text-light-mint/[0.92] leading-relaxed max-w-xl">
                Denture 360 unites complete and removable partial denture patients, family caregivers,
                verified dentists, and clinic operations — crafted with dignity for senior adults and
                memory-support care.
              </p>
            </div>

            <div className="grid grid-cols-1 sm:grid-cols-2 gap-3.5">
              {[
                {
                  icon: Clock,
                  title: 'Bedtime Removal Alarms',
                  desc: 'Voice-assisted reminders in English, Hindi, or Marathi timed before sleep.',
                },
                {
                  icon: QrCode,
                  title: 'Zero-PHI QR Credential',
                  desc: 'Opaque patient token verified server-side on every dentist scan.',
                },
                {
                  icon: Users,
                  title: 'Consent-First Caregivers',
                  desc: 'Non-judgmental monitoring separating unconfirmed from skipped tasks.',
                },
                {
                  icon: Radio,
                  title: 'RFID-Ready Proximity',
                  desc: 'Simulated Phase 1 zone tracking architected for ESP32 readers.',
                },
              ].map((p) => {
                const Icon = p.icon;
                return (
                  <div
                    key={p.title}
                    className="rounded-2xl bg-dark-forest/[0.45] border border-white/[0.12] p-4 flex items-start gap-3"
                  >
                    <span className="w-9 h-9 rounded-xl bg-white/[0.12] text-light-mint flex items-center justify-center shrink-0">
                      <Icon className="w-4 h-4" aria-hidden="true" />
                    </span>
                    <div>
                      <h2 className="text-sm font-bold text-white leading-snug">{p.title}</h2>
                      <p className="mt-1 text-xs text-light-mint/[0.85] leading-relaxed">{p.desc}</p>
                    </div>
                  </div>
                );
              })}
            </div>
          </div>

          {/* Auth Card Column */}
          <div className="lg:col-span-5 bg-white border border-warm-border rounded-[28px] shadow-elevated p-6 sm:p-8 flex flex-col justify-between">
            <div>
              <div className="flex border-b border-warm-border mb-5" role="tablist" aria-label="Authentication mode">
                <button
                  type="button"
                  role="tab"
                  aria-selected={mode === 'login'}
                  onClick={() => {
                    setMode('login');
                    setError(null);
                    setInfo(null);
                  }}
                  className="dcc-tab flex-1 text-center"
                >
                  Sign in
                </button>
                <button
                  type="button"
                  role="tab"
                  aria-selected={mode === 'register'}
                  onClick={() => {
                    setMode('register');
                    setError(null);
                    setInfo(null);
                  }}
                  className="dcc-tab flex-1 text-center"
                >
                  Create account
                </button>
              </div>

              {error && (
                <div className="mb-4">
                  <AlertBox kind="error" onDismiss={() => setError(null)}>{error}</AlertBox>
                </div>
              )}
              {info && (
                <div className="mb-4">
                  <AlertBox kind="success" onDismiss={() => setInfo(null)}>{info}</AlertBox>
                </div>
              )}

              <form onSubmit={handleSubmit} className="space-y-4">
                {mode === 'register' && (
                  <>
                    <fieldset>
                      <legend className="text-xs font-semibold text-charcoal mb-1.5">Account role</legend>
                      <div className="grid grid-cols-3 gap-2">
                        {(['patient', 'doctor', 'caregiver'] as const).map((r) => (
                          <button
                            key={r}
                            type="button"
                            onClick={() => setRole(r)}
                            className={`py-2.5 px-2 rounded-xl border text-xs font-semibold capitalize transition ${
                              role === r
                                ? 'bg-light-mint border-deep-teal text-deep-teal'
                                : 'bg-warm-ivory border-warm-border text-muted-grey hover:text-charcoal'
                            }`}
                          >
                            {r}
                          </button>
                        ))}
                      </div>
                    </fieldset>

                    <div>
                      <label htmlFor="reg-name" className="block text-xs font-semibold text-charcoal mb-1">
                        Full name
                      </label>
                      <input
                        id="reg-name"
                        type="text"
                        required
                        autoComplete="name"
                        value={fullName}
                        onChange={(e) => setFullName(e.target.value)}
                        className="d360-input h-11"
                      />
                    </div>
                  </>
                )}

                <div>
                  <label htmlFor="auth-email" className="block text-xs font-semibold text-charcoal mb-1">
                    Email address
                  </label>
                  <input
                    id="auth-email"
                    type="email"
                    required
                    autoComplete="email"
                    value={email}
                    onChange={(e) => setEmail(e.target.value)}
                    placeholder="name@example.com"
                    className="d360-input h-11"
                  />
                </div>

                {mode !== 'forgot' && (
                  <div>
                    <div className="flex items-center justify-between mb-1">
                      <label htmlFor="auth-password" className="block text-xs font-semibold text-charcoal">
                        Password
                      </label>
                      {mode === 'login' && (
                        <button
                          type="button"
                          onClick={() => {
                            setMode('forgot');
                            setError(null);
                          }}
                          className="text-xs font-semibold text-deep-teal hover:underline"
                        >
                          Forgot password?
                        </button>
                      )}
                    </div>
                    <input
                      id="auth-password"
                      type="password"
                      required
                      minLength={mode === 'register' ? 8 : 1}
                      autoComplete={mode === 'login' ? 'current-password' : 'new-password'}
                      value={password}
                      onChange={(e) => setPassword(e.target.value)}
                      className="d360-input h-11"
                    />
                  </div>
                )}

                {mode === 'register' && (
                  <>
                    <div className="grid grid-cols-2 gap-3">
                      <div>
                        <label htmlFor="reg-phone" className="block text-xs font-semibold text-charcoal mb-1">
                          Phone number
                        </label>
                        <input
                          id="reg-phone"
                          type="tel"
                          autoComplete="tel"
                          value={phone}
                          onChange={(e) => setPhone(e.target.value)}
                          className="d360-input h-11"
                        />
                      </div>
                      <div>
                        <label htmlFor="reg-lang" className="block text-xs font-semibold text-charcoal mb-1">
                          Language
                        </label>
                        <select
                          id="reg-lang"
                          value={language}
                          onChange={(e) => setLanguage(e.target.value as 'en' | 'hi' | 'mr')}
                          className="d360-input h-11"
                        >
                          <option value="en">English</option>
                          <option value="hi">हिन्दी (Hindi)</option>
                          <option value="mr">मराठी (Marathi)</option>
                        </select>
                      </div>
                    </div>

                    {role === 'patient' && (
                      <label className="flex items-start gap-2.5 p-3.5 rounded-xl bg-light-mint/60 border border-mint-border cursor-pointer">
                        <input
                          type="checkbox"
                          checked={alzFlag}
                          onChange={(e) => setAlzFlag(e.target.checked)}
                          className="mt-0.5 accent-deep-teal"
                        />
                        <span className="text-xs text-charcoal leading-relaxed">
                          Enable simplified Alzheimer’s / memory-support interface (larger text, voice guidance, calm layout).
                        </span>
                      </label>
                    )}

                    {role === 'doctor' && (
                      <div className="space-y-3 p-4 rounded-xl bg-soft-cream/75 border border-warm-border">
                        <div>
                          <label htmlFor="doc-lic" className="block text-xs font-semibold text-charcoal mb-1">
                            Dental council license number
                          </label>
                          <input
                            id="doc-lic"
                            type="text"
                            required
                            value={licenseNumber}
                            onChange={(e) => setLicenseNumber(e.target.value)}
                            placeholder="e.g. MDC-2024-12345"
                            className="d360-input h-10"
                          />
                        </div>
                        <div className="grid grid-cols-2 gap-2.5">
                          <div>
                            <label htmlFor="doc-qual" className="block text-xs font-semibold text-charcoal mb-1">
                              Qualification
                            </label>
                            <input
                              id="doc-qual"
                              type="text"
                              value={qualification}
                              onChange={(e) => setQualification(e.target.value)}
                              className="d360-input h-10"
                            />
                          </div>
                          <div>
                            <label htmlFor="doc-spec" className="block text-xs font-semibold text-charcoal mb-1">
                              Specialization
                            </label>
                            <input
                              id="doc-spec"
                              type="text"
                              value={specialization}
                              onChange={(e) => setSpecialization(e.target.value)}
                              className="d360-input h-10"
                            />
                          </div>
                        </div>
                        <div>
                          <label htmlFor="doc-clinic" className="block text-xs font-semibold text-charcoal mb-1">
                            Clinic name
                          </label>
                          <input
                            id="doc-clinic"
                            type="text"
                            value={clinicName}
                            onChange={(e) => setClinicName(e.target.value)}
                            className="d360-input h-10"
                          />
                        </div>
                        <p className="text-[11px] text-muted-grey leading-relaxed">
                          Doctor accounts require administrator verification before accepting appointments or scanning QR codes.
                        </p>
                      </div>
                    )}
                  </>
                )}

                <button
                  type="submit"
                  disabled={submitting}
                  className="d360-btn-primary w-full h-12 text-sm"
                >
                  {submitting
                    ? 'Please wait…'
                    : mode === 'login'
                    ? 'Sign in to Denture 360'
                    : mode === 'register'
                    ? 'Create account'
                    : 'Request reset link'}
                </button>

                {mode === 'forgot' && (
                  <button
                    type="button"
                    onClick={() => setMode('login')}
                    className="w-full text-xs font-semibold text-muted-grey hover:text-charcoal"
                  >
                    Back to sign in
                  </button>
                )}
              </form>
            </div>

            {/* Sample demo account shortcuts */}
            <div className="mt-6 pt-5 border-t border-warm-border">
              <div className="flex flex-wrap items-center justify-between gap-2 mb-3">
                <p className="text-xs font-bold text-charcoal">Sample Demo Accounts</p>
                <span className="text-[11px] font-mono bg-soft-cream border border-warm-border px-2 py-0.5 rounded-md text-muted-grey">
                  DemoCare#2026
                </span>
              </div>
              <div className="grid grid-cols-1 sm:grid-cols-2 gap-2">
                {DEMO_ACCOUNTS.map((acc) => {
                  const Icon = acc.icon;
                  return (
                    <button
                      key={acc.email}
                      type="button"
                      onClick={() => fillDemo(acc.email)}
                      className="flex items-center gap-2.5 p-2.5 rounded-xl border border-warm-border bg-warm-ivory hover:bg-light-mint hover:border-mint-border text-left transition active:scale-[0.985]"
                    >
                      <span className="w-8 h-8 rounded-lg bg-white border border-warm-border text-deep-teal flex items-center justify-center shrink-0">
                        <Icon className="w-4 h-4" aria-hidden="true" />
                      </span>
                      <div className="min-w-0">
                        <div className="text-xs font-bold text-charcoal truncate">{acc.role}</div>
                        <div className="text-[11px] text-muted-grey truncate">{acc.name}</div>
                      </div>
                    </button>
                  );
                })}
              </div>
            </div>
          </div>
        </section>

        {/* Live Interactive 3D Denture Studio Showcase */}
        <section id="interactive-anatomy" className="border-t border-warm-border bg-soft-cream/[0.55] py-12">
          <div className="max-w-7xl mx-auto px-5 sm:px-8">
            <DentureStudio initialMode="rpd" variant="studio" />
          </div>
        </section>
      </main>

      <footer className="border-t border-warm-border bg-dark-forest text-light-mint/[0.85] py-6 px-5 sm:px-8">
        <div className="max-w-7xl mx-auto flex flex-col sm:flex-row items-center justify-between gap-2 text-xs">
          <div className="flex items-center gap-2 font-semibold text-white">
            <BrandMark size={24} variant="inverted" />
            Denture 360 · Phase 1 Prototype
          </div>
          <span>Educational guidance only — never a substitute for professional dental diagnosis.</span>
        </div>
      </footer>
    </div>
  );
};
