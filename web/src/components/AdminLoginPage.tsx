import React, { useState } from 'react';
import { ArrowLeft, Eye, EyeOff, FileCheck2, LockKeyhole, ShieldCheck, UserX } from 'lucide-react';
import { useAuth } from '../context/AuthContext';
import { AlertBox, BrandMark } from './ui';

interface AdminLoginPageProps {
  onSuccess: () => void;
  onBackHome: () => void;
}

export const AdminLoginPage: React.FC<AdminLoginPageProps> = ({ onSuccess, onBackHome }) => {
  const { adminLogin } = useAuth();
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [showPassword, setShowPassword] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    setSubmitting(true);
    try {
      await adminLogin(email.trim(), password);
      setPassword('');
      onSuccess();
    } catch (err: any) {
      setError(err.message || 'Unable to sign in to the Super Admin Portal.');
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="min-h-screen bg-warm-ivory text-charcoal flex flex-col">
      <header className="border-b border-warm-border bg-warm-ivory/95 backdrop-blur-sm">
        <div className="max-w-6xl mx-auto px-5 sm:px-8 h-[68px] flex items-center justify-between gap-4">
          <div className="flex items-center gap-3">
            <BrandMark size={36} />
            <div>
              <span className="font-display font-bold text-base text-charcoal tracking-tight leading-none block">
                Denture 360
              </span>
              <span className="text-[11px] text-muted-grey block mt-0.5">
                Super Admin Operations Console
              </span>
            </div>
          </div>
          <button
            type="button"
            onClick={onBackHome}
            className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-xl border border-warm-border bg-white text-xs font-semibold text-charcoal hover:bg-soft-cream transition"
          >
            <ArrowLeft className="w-3.5 h-3.5" aria-hidden="true" />
            Return to main app
          </button>
        </div>
      </header>

      <main className="flex-1 flex items-center justify-center px-5 py-10 sm:py-14">
        <div className="max-w-5xl w-full grid grid-cols-1 lg:grid-cols-12 gap-6 lg:gap-8 items-stretch">
          {/* Dark Forest Security Narrative */}
          <section className="lg:col-span-6 d360-hero-surface rounded-[28px] p-8 sm:p-10 text-white shadow-hero flex flex-col justify-between gap-8">
            <div className="space-y-4">
              <div className="inline-flex items-center gap-2 px-3 py-1.5 rounded-full bg-white/[0.12] border border-white/[0.18] text-xs font-semibold text-light-mint">
                <ShieldCheck className="w-3.5 h-3.5" aria-hidden="true" />
                Restricted Access · Super Admin Only
              </div>
              <h1 className="font-display text-3xl sm:text-[2.1rem] font-bold leading-tight tracking-tight text-white">
                Platform Governance &amp; Trust Center
              </h1>
              <p className="text-sm text-light-mint/[0.9] leading-relaxed">
                Dedicated console for verifying dental professionals, managing account status,
                monitoring appointment operations, and reviewing immutable security audit logs.
              </p>
            </div>

            <ul className="space-y-3 text-xs text-light-mint/[0.9]">
              <li className="flex items-start gap-3 p-3.5 rounded-2xl bg-dark-forest/[0.48] border border-white/[0.12]">
                <LockKeyhole className="w-4 h-4 text-light-mint shrink-0 mt-0.5" aria-hidden="true" />
                <div>
                  <p className="font-bold text-white">No Public Registration</p>
                  <p className="mt-0.5 text-light-mint/80">
                    Super Admin accounts are provisioned exclusively via protected backend bootstrap.
                  </p>
                </div>
              </li>
              <li className="flex items-start gap-3 p-3.5 rounded-2xl bg-dark-forest/[0.48] border border-white/[0.12]">
                <UserX className="w-4 h-4 text-light-mint shrink-0 mt-0.5" aria-hidden="true" />
                <div>
                  <p className="font-bold text-white">Least-Privilege Patient Privacy</p>
                  <p className="mt-0.5 text-light-mint/80">
                    Admin credentials do not grant unrestricted access to clinical notes, allergies, or medical histories.
                  </p>
                </div>
              </li>
              <li className="flex items-start gap-3 p-3.5 rounded-2xl bg-dark-forest/[0.48] border border-white/[0.12]">
                <FileCheck2 className="w-4 h-4 text-light-mint shrink-0 mt-0.5" aria-hidden="true" />
                <div>
                  <p className="font-bold text-white">Audited Sign-In &amp; Actions</p>
                  <p className="mt-0.5 text-light-mint/80">
                    Every sign-in attempt, verification decision, and account suspension is recorded immutably.
                  </p>
                </div>
              </li>
            </ul>
          </section>

          {/* Dedicated Sign-In Card */}
          <section className="lg:col-span-6 bg-white border border-warm-border rounded-[28px] shadow-elevated p-7 sm:p-10 flex flex-col justify-center">
            <div className="mb-6">
              <p className="text-xs font-bold uppercase tracking-wider text-deep-teal">Administrator Sign-In</p>
              <h2 className="font-display text-2xl font-bold text-charcoal mt-1.5">
                Sign in to Super Admin Portal
              </h2>
              <p className="text-sm text-muted-grey mt-1.5">
                Enter your provisioned Super Admin email and password.
              </p>
            </div>

            {error && (
              <div className="mb-4">
                <AlertBox kind="error" onDismiss={() => setError(null)}>
                  {error}
                </AlertBox>
              </div>
            )}

            <form onSubmit={handleSubmit} className="space-y-4" autoComplete="off">
              <div>
                <label htmlFor="admin-email" className="block text-xs font-semibold text-charcoal mb-1.5">
                  Super Admin email
                </label>
                <input
                  id="admin-email"
                  name="email"
                  type="email"
                  required
                  autoComplete="username"
                  value={email}
                  onChange={(e) => setEmail(e.target.value)}
                  placeholder="Enter Super Admin email"
                  className="d360-input h-12"
                />
              </div>

              <div>
                <label htmlFor="admin-password" className="block text-xs font-semibold text-charcoal mb-1.5">
                  Password
                </label>
                <div className="relative">
                  <input
                    id="admin-password"
                    name="password"
                    type={showPassword ? 'text' : 'password'}
                    required
                    autoComplete="current-password"
                    value={password}
                    onChange={(e) => setPassword(e.target.value)}
                    placeholder="Enter password"
                    className="d360-input h-12 pr-11"
                  />
                  <button
                    type="button"
                    onClick={() => setShowPassword((v) => !v)}
                    aria-label={showPassword ? 'Hide password' : 'Show password'}
                    className="absolute right-3 top-1/2 -translate-y-1/2 p-1.5 rounded-lg text-muted-grey hover:text-charcoal hover:bg-soft-cream transition"
                  >
                    {showPassword ? <EyeOff className="w-4 h-4" /> : <Eye className="w-4 h-4" />}
                  </button>
                </div>
              </div>

              <button
                type="submit"
                disabled={submitting}
                className="d360-btn-primary w-full h-12 text-sm mt-2"
              >
                {submitting ? 'Verifying credentials…' : 'Sign in as Super Admin'}
              </button>
            </form>

            <div className="mt-6 pt-5 border-t border-warm-border flex items-start gap-2.5 text-xs text-muted-grey">
              <ShieldCheck className="w-4 h-4 text-deep-teal shrink-0 mt-0.5" aria-hidden="true" />
              <p className="leading-relaxed">
                Patient, doctor, and caregiver accounts cannot authenticate through this endpoint.
                Role authorization is strictly verified server-side.
              </p>
            </div>
          </section>
        </div>
      </main>
    </div>
  );
};
