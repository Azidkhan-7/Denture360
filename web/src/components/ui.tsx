import React, { createContext, useCallback, useContext, useEffect, useRef, useState } from 'react';
import { X, AlertCircle, CheckCircle2, Info, Radio } from 'lucide-react';

export const BrandMark: React.FC<{ size?: number; variant?: 'default' | 'inverted' }> = ({
  size = 36,
  variant = 'default',
}) => {
  const bg = variant === 'inverted' ? '#E7F3EF' : '#155E63';
  const tooth = variant === 'inverted' ? '#174C49' : '#FAFAF7';
  const arc = variant === 'inverted' ? '#3D8B78' : '#7BC4B1';
  const smile = variant === 'inverted' ? '#155E63' : '#3D8B78';
  return (
    <svg
      width={size}
      height={size}
      viewBox="0 0 40 40"
      fill="none"
      aria-hidden="true"
      className="shrink-0"
    >
      <rect width="40" height="40" rx="11" fill={bg} />
      <circle
        cx="20"
        cy="20"
        r="13.5"
        stroke={arc}
        strokeWidth="1.6"
        strokeDasharray="62 18"
        strokeLinecap="round"
        opacity="0.7"
      />
      <path
        d="M13.6 17.8C13.6 14.1 16.3 11.4 20 11.4C23.7 11.4 26.4 14.1 26.4 17.8C26.4 21.8 24.4 27.2 22.1 27.2C20.9 27.2 20.8 23.7 20 23.7C19.2 23.7 19.1 27.2 17.9 27.2C15.6 27.2 13.6 21.8 13.6 17.8Z"
        fill={tooth}
      />
      <path
        d="M15.8 18.2C17.2 19.7 18.6 20.3 20 20.3C21.4 20.3 22.8 19.7 24.2 18.2"
        stroke={smile}
        strokeWidth="1.7"
        strokeLinecap="round"
      />
    </svg>
  );
};

export const UserAvatar: React.FC<{
  name?: string | null;
  size?: 'sm' | 'md' | 'lg';
  tone?: 'teal' | 'mint' | 'forest' | 'cream';
}> = ({ name, size = 'md', tone = 'mint' }) => {
  const initials = (name || 'U')
    .replace(/^Dr\.\s*/i, '')
    .split(/\s+/)
    .filter(Boolean)
    .slice(0, 2)
    .map((p) => p[0]?.toUpperCase())
    .join('');

  const dims =
    size === 'sm' ? 'w-8 h-8 text-xs' : size === 'lg' ? 'w-14 h-14 text-lg' : 'w-10 h-10 text-sm';

  const palette =
    tone === 'forest'
      ? 'bg-dark-forest text-white border border-emerald/40'
      : tone === 'teal'
      ? 'bg-deep-teal text-white'
      : tone === 'cream'
      ? 'bg-soft-cream text-charcoal border border-warm-border'
      : 'bg-light-mint text-deep-teal border border-mint-border';

  return (
    <span
      aria-hidden="true"
      className={`${dims} ${palette} inline-flex items-center justify-center rounded-full font-display font-bold shrink-0 select-none`}
    >
      {initials || 'D'}
    </span>
  );
};

export const StatusBadge: React.FC<{ status: string; label?: string; dot?: boolean }> = ({
  status,
  label,
  dot = false,
}) => {
  const s = status.toLowerCase();
  let cls = 'bg-soft-cream text-charcoal border border-warm-border';
  let dotCls = 'bg-subtle-grey';
  if (['verified', 'completed', 'confirmed', 'approved', 'connected', 'active', 'resolved', 'immediate', 'assigned'].includes(s)) {
    cls = 'bg-light-mint text-deep-teal border border-mint-border';
    dotCls = 'bg-emerald';
  } else if (['pending', 'documents_requested', 'requested', 'rescheduled', 'not_confirmed', 'snoozed', 'reviewed', 'near', 'standby', 'paired', 'scheduled', 'triggered'].includes(s)) {
    cls = 'bg-[#FBF3E4] text-[#7A4E0D] border border-[#EBD8B4]';
    dotCls = 'bg-[#C98821]';
  } else if (['cancelled', 'rejected', 'suspended', 'revoked', 'out_of_range', 'open', 'denied', 'disconnected'].includes(s)) {
    cls = 'bg-[#FCEEEC] text-[#8E352A] border border-[#EACDC8]';
    dotCls = 'bg-[#B94A3E]';
  } else if (['not_recorded'].includes(s)) {
    cls = 'bg-warm-ivory text-muted-grey border border-warm-border';
    dotCls = 'bg-subtle-grey';
  }
  const text = label || status.replace(/_/g, ' ');
  return (
    <span className={`inline-flex items-center gap-1.5 px-2.5 py-0.5 rounded-full text-xs font-semibold capitalize whitespace-nowrap ${cls}`}>
      {dot && <span className={`w-1.5 h-1.5 rounded-full shrink-0 ${dotCls}`} aria-hidden="true" />}
      {text}
    </span>
  );
};

export const ProgressRing: React.FC<{
  percent: number;
  size?: number;
  strokeWidth?: number;
  trackColor?: string;
  progressColor?: string;
  textColor?: string;
  label?: string;
}> = ({
  percent,
  size = 84,
  strokeWidth = 8,
  trackColor = 'rgba(255,255,255,0.2)',
  progressColor = '#8AD4BF',
  textColor = '#FFFFFF',
  label,
}) => {
  const clamped = Math.max(0, Math.min(100, percent));
  const r = (size - strokeWidth) / 2;
  const circ = 2 * Math.PI * r;
  const offset = circ - (clamped / 100) * circ;
  return (
    <div className="relative inline-flex items-center justify-center shrink-0" style={{ width: size, height: size }}>
      <svg width={size} height={size} viewBox={`0 0 ${size} ${size}`} className="-rotate-90" aria-hidden="true">
        <circle cx={size / 2} cy={size / 2} r={r} fill="none" stroke={trackColor} strokeWidth={strokeWidth} />
        <circle
          cx={size / 2}
          cy={size / 2}
          r={r}
          fill="none"
          stroke={progressColor}
          strokeWidth={strokeWidth}
          strokeLinecap="round"
          strokeDasharray={circ}
          strokeDashoffset={offset}
          style={{ transition: 'stroke-dashoffset 600ms cubic-bezier(0.16, 1, 0.3, 1)' }}
        />
      </svg>
      <div className="absolute inset-0 flex flex-col items-center justify-center text-center">
        <span className="font-display font-bold tabular-nums leading-none" style={{ color: textColor, fontSize: size >= 80 ? '1.15rem' : '0.92rem' }}>
          {clamped}%
        </span>
        {label && (
          <span className="text-[10px] font-medium mt-0.5 leading-none opacity-85" style={{ color: textColor }}>
            {label}
          </span>
        )}
      </div>
    </div>
  );
};

export const SimulatedNoticeBanner: React.FC<{ compact?: boolean }> = ({ compact = false }) => (
  <div
    role="note"
    className={`flex items-start gap-3 rounded-2xl border border-[#EBD8B4] bg-[#FBF6EC] text-[#6A4811] ${
      compact ? 'px-3.5 py-2.5 text-xs' : 'px-4 py-3.5 text-sm'
    }`}
  >
    <div className="w-8 h-8 rounded-xl bg-[#F4E7C9] text-[#7D5210] flex items-center justify-center shrink-0 mt-0.5">
      <Radio className="w-4 h-4" aria-hidden="true" />
    </div>
    <span className="leading-relaxed">
      <strong className="font-semibold text-[#5A3B09]">Simulated Phase 1 RFID Data — Proximity Only.</strong>{' '}
      Tag detections and reader stations shown here are demo records architected for Phase 2 ESP32 hardware. RFID provides{' '}
      <strong>indoor proximity-zone detection only</strong>, not GPS location.
    </span>
  </div>
);

export const SampleDataNotice: React.FC<{ tone?: 'light' | 'dark' }> = ({ tone = 'light' }) => (
  <span
    className={`inline-flex items-center gap-1.5 rounded-full px-2.5 py-0.5 text-[11px] font-semibold whitespace-nowrap ${
      tone === 'dark'
        ? 'bg-white/[0.12] border border-white/20 text-light-mint'
        : 'bg-soft-cream border border-warm-border text-muted-grey'
    }`}
  >
    <span className={`w-1.5 h-1.5 rounded-full ${tone === 'dark' ? 'bg-[#8AD4BF]' : 'bg-emerald'}`} aria-hidden="true" />
    Sample Demo Data
  </span>
);

export const AlertBox: React.FC<{
  kind?: 'error' | 'success' | 'info';
  onDismiss?: () => void;
  children: React.ReactNode;
}> = ({ kind = 'info', onDismiss, children }) => {
  const styles =
    kind === 'error'
      ? 'bg-[#FCEEEC] border-[#EACDC8] text-[#7D2B22]'
      : kind === 'success'
      ? 'bg-light-mint border-mint-border text-deep-teal'
      : 'bg-soft-cream border-warm-border text-charcoal';
  const Icon = kind === 'error' ? AlertCircle : kind === 'success' ? CheckCircle2 : Info;
  return (
    <div
      role={kind === 'error' ? 'alert' : 'status'}
      className={`flex items-start gap-2.5 rounded-xl border px-4 py-3 text-sm ${styles}`}
    >
      <Icon className="w-4 h-4 mt-0.5 shrink-0" aria-hidden="true" />
      <div className="min-w-0 flex-1 leading-relaxed">{children}</div>
      {onDismiss && (
        <button
          type="button"
          onClick={onDismiss}
          aria-label="Dismiss message"
          className="p-0.5 rounded-md opacity-70 hover:opacity-100 shrink-0"
        >
          <X className="w-4 h-4" />
        </button>
      )}
    </div>
  );
};

export const StatTile: React.FC<{
  label: string;
  value: string | number;
  detail?: string;
  icon: React.ReactNode;
  tone?: 'default' | 'teal' | 'forest' | 'mint' | 'cream' | 'amber' | 'coral';
}> = ({ label, value, detail, icon, tone = 'default' }) => {
  const cardCls =
    tone === 'teal'
      ? 'd360-hero-surface text-white border border-deep-teal shadow-hero'
      : tone === 'forest'
      ? 'd360-forest-surface text-white border border-dark-forest shadow-elevated'
      : tone === 'mint'
      ? 'bg-light-mint border border-mint-border text-charcoal shadow-card'
      : tone === 'cream'
      ? 'bg-soft-cream border border-warm-border text-charcoal shadow-card'
      : tone === 'amber'
      ? 'bg-[#FBF6EC] border border-[#EBD8B4] text-charcoal shadow-card'
      : tone === 'coral'
      ? 'bg-[#FCEEEC] border border-[#EACDC8] text-charcoal shadow-card'
      : 'bg-white border border-warm-border text-charcoal shadow-card';

  const isDark = tone === 'teal' || tone === 'forest';
  const labelCls = isDark ? 'text-light-mint/90' : 'text-muted-grey';
  const valCls = isDark ? 'text-white' : tone === 'coral' ? 'text-[#8E352A]' : 'text-charcoal';
  const iconCls = isDark
    ? 'bg-white/15 text-light-mint border border-white/15'
    : tone === 'mint'
    ? 'bg-white text-deep-teal border border-mint-border'
    : tone === 'cream'
    ? 'bg-white text-deep-teal border border-warm-border'
    : tone === 'amber'
    ? 'bg-[#F4E7C9] text-[#7D5210]'
    : tone === 'coral'
    ? 'bg-[#F7DDD8] text-[#8E352A]'
    : 'bg-light-mint text-deep-teal';

  return (
    <div className={`${cardCls} rounded-[18px] p-5 flex items-start justify-between gap-4 transition-shadow duration-200 hover:shadow-elevated`}>
      <div className="min-w-0">
        <p className={`text-xs font-semibold ${labelCls}`}>{label}</p>
        <p className={`mt-2 font-display text-3xl font-bold tracking-tight tabular-nums leading-none ${valCls}`}>
          {value}
        </p>
        {detail && <p className={`mt-2 text-xs leading-snug ${labelCls}`}>{detail}</p>}
      </div>
      <div className={`w-10 h-10 rounded-xl flex items-center justify-center shrink-0 ${iconCls}`}>
        {icon}
      </div>
    </div>
  );
};

export const ToggleSwitch: React.FC<{
  checked: boolean;
  onChange: (next: boolean) => void;
  label: string;
  description?: string;
}> = ({ checked, onChange, label, description }) => (
  <button
    type="button"
    role="switch"
    aria-checked={checked}
    onClick={() => onChange(!checked)}
    className="w-full flex items-center justify-between gap-4 py-2 text-left rounded-xl hover:bg-soft-cream/50 px-2 -mx-2 transition-colors"
  >
    <div className="min-w-0">
      <div className="text-sm font-semibold text-charcoal leading-snug">{label}</div>
      {description && <div className="text-xs text-muted-grey mt-0.5 leading-snug">{description}</div>}
    </div>
    <span className="d360-switch" data-checked={checked ? 'true' : 'false'} aria-hidden="true">
      <span className="d360-switch-thumb" />
    </span>
  </button>
);

export const EmptyState: React.FC<{
  icon: React.ReactNode;
  title: string;
  description: string;
  action?: React.ReactNode;
}> = ({ icon, title, description, action }) => (
  <div className="rounded-[18px] border border-dashed border-[#CFC7B8] bg-soft-cream/40 p-8 sm:p-10 text-center">
    <div className="mx-auto w-12 h-12 rounded-2xl bg-white border border-warm-border text-deep-teal flex items-center justify-center shadow-sm">
      {icon}
    </div>
    <h3 className="mt-4 text-base font-bold text-charcoal">{title}</h3>
    <p className="mt-1.5 text-sm text-muted-grey max-w-md mx-auto leading-relaxed">{description}</p>
    {action && <div className="mt-5">{action}</div>}
  </div>
);

export const ModalDialog: React.FC<{
  open: boolean;
  onClose: () => void;
  title: string;
  children: React.ReactNode;
}> = ({ open, onClose, title, children }) => {
  const ref = useRef<HTMLDialogElement>(null);
  const titleId = React.useId();

  useEffect(() => {
    const el = ref.current;
    if (!el) return;
    if (open && !el.open) {
      el.showModal();
    } else if (!open && el.open) {
      el.close();
    }
  }, [open]);

  return (
    <dialog
      ref={ref}
      aria-labelledby={titleId}
      onClose={() => {
        if (ref.current) ref.current.returnValue = '';
        onClose();
      }}
      onClick={(e) => {
        const el = ref.current;
        if (!el) return;
        const r = el.getBoundingClientRect();
        if (
          e.target === el &&
          (e.clientX < r.left || e.clientX > r.right || e.clientY < r.top || e.clientY > r.bottom)
        ) {
          onClose();
        }
      }}
    >
      <div className="flex items-center justify-between px-6 py-4 border-b border-warm-border bg-soft-cream/[0.65]">
        <h2 id={titleId} className="font-display text-lg font-bold text-charcoal">
          {title}
        </h2>
        <button
          type="button"
          onClick={onClose}
          aria-label="Close dialog"
          className="p-1.5 rounded-xl text-muted-grey hover:bg-white hover:text-charcoal transition"
        >
          <X className="w-5 h-5" />
        </button>
      </div>
      <div className="p-6 max-h-[80vh] overflow-y-auto">{children}</div>
    </dialog>
  );
};

export const PageHeading: React.FC<{
  title: string;
  description?: string;
  actions?: React.ReactNode;
  badge?: React.ReactNode;
}> = ({ title, description, actions, badge }) => (
  <div className="flex flex-col sm:flex-row sm:items-end justify-between gap-4 mb-6">
    <div className="min-w-0">
      <div className="flex flex-wrap items-center gap-2.5">
        <h1 className="font-display text-2xl sm:text-[1.7rem] font-bold text-charcoal tracking-tight leading-tight">
          {title}
        </h1>
        {badge}
      </div>
      {description && <p className="mt-1.5 text-sm text-muted-grey max-w-2xl leading-relaxed">{description}</p>}
    </div>
    {actions && <div className="flex flex-wrap items-center gap-2.5 shrink-0">{actions}</div>}
  </div>
);

export const LoadingSkeleton: React.FC<{ lines?: number; variant?: 'list' | 'dashboard' }> = ({
  lines = 4,
  variant = 'list',
}) => {
  if (variant === 'dashboard') {
    return (
      <div className="space-y-5 animate-pulse" aria-label="Loading workspace">
        <div className="h-52 rounded-[24px] bg-light-mint/70 border border-mint-border/50" />
        <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
          <div className="h-28 rounded-[18px] bg-soft-cream" />
          <div className="h-28 rounded-[18px] bg-soft-cream" />
          <div className="h-28 rounded-[18px] bg-soft-cream" />
        </div>
        <div className="grid grid-cols-1 lg:grid-cols-12 gap-5">
          <div className="lg:col-span-7 h-64 rounded-[18px] bg-white border border-warm-border" />
          <div className="lg:col-span-5 h-64 rounded-[18px] bg-soft-cream/70" />
        </div>
      </div>
    );
  }
  return (
    <div className="space-y-3 animate-pulse" aria-label="Loading content">
      {Array.from({ length: lines }).map((_, idx) => (
        <div key={idx} className="h-14 rounded-2xl bg-soft-cream/[0.85] border border-warm-border/60" />
      ))}
    </div>
  );
};

/* Toast Notification System */
interface ToastEntry {
  id: number;
  kind: 'success' | 'error' | 'info';
  message: string;
}

interface ToastContextValue {
  pushToast: (kind: 'success' | 'error' | 'info', message: string) => void;
}

const ToastContext = createContext<ToastContextValue>({ pushToast: () => {} });

export const ToastProvider: React.FC<{ children: React.ReactNode }> = ({ children }) => {
  const [toasts, setToasts] = useState<ToastEntry[]>([]);
  const nextId = useRef(1);

  const dismiss = useCallback((id: number) => {
    setToasts((prev) => prev.filter((t) => t.id !== id));
  }, []);

  const pushToast = useCallback((kind: 'success' | 'error' | 'info', message: string) => {
    const id = nextId.current++;
    setToasts((prev) => [...prev.slice(-3), { id, kind, message }]);
    window.setTimeout(() => {
      setToasts((prev) => prev.filter((t) => t.id !== id));
    }, 4200);
  }, []);

  return (
    <ToastContext.Provider value={{ pushToast }}>
      {children}
      <div
        aria-live="polite"
        className="fixed bottom-4 right-4 z-[80] flex flex-col gap-2 w-[min(24rem,calc(100vw-2rem))] pointer-events-none"
      >
        {toasts.map((t) => {
          const Icon = t.kind === 'error' ? AlertCircle : t.kind === 'success' ? CheckCircle2 : Info;
          const styles =
            t.kind === 'error'
              ? 'bg-[#7D2B22] text-white border-[#61211A]'
              : t.kind === 'success'
              ? 'bg-dark-forest text-white border-emerald/40'
              : 'bg-charcoal text-white border-white/10';
          return (
            <div
              key={t.id}
              role={t.kind === 'error' ? 'alert' : 'status'}
              className={`d360-toast pointer-events-auto flex items-start gap-2.5 rounded-2xl border px-4 py-3 text-sm shadow-elevated ${styles}`}
            >
              <Icon className="w-4 h-4 mt-0.5 shrink-0 text-light-mint" aria-hidden="true" />
              <span className="flex-1 leading-snug">{t.message}</span>
              <button
                type="button"
                onClick={() => dismiss(t.id)}
                aria-label="Dismiss notification"
                className="p-0.5 opacity-75 hover:opacity-100 shrink-0"
              >
                <X className="w-4 h-4" />
              </button>
            </div>
          );
        })}
      </div>
    </ToastContext.Provider>
  );
};

export function useToast(): ToastContextValue {
  return useContext(ToastContext);
}
