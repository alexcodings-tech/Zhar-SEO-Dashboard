import React from 'react';
import {
  AlertTriangle,
  Award,
  BookOpen,
  Briefcase,
  CheckCircle2,
  CreditCard,
  FileText,
  Home,
  Info,
  Layout as LayoutIcon,
  Mail,
  MapPin,
  Megaphone,
  Monitor,
  Search,
  Share2,
  Shield,
  ShoppingBag,
  ShoppingCart,
  Target,
  TrendingUp,
  Users,
  Wrench,
  X,
  XCircle,
} from 'lucide-react';
import type { ToastMessage } from '../../context/WorkspaceContext';

/* --- Pastel KPI Tile matching ZHAR reference screenshots --- */
export function KpiCard({
  icon,
  label,
  value,
  subtext,
  tint = 'purple',
}: {
  icon: React.ReactNode;
  label: string;
  value: React.ReactNode;
  subtext?: React.ReactNode;
  tint?: 'purple' | 'green' | 'amber' | 'blue' | 'red';
}) {
  const styles = {
    purple: { bg: 'bg-[#F3EFFE]', iconBg: 'bg-[#E7DFFE] text-[#6D3BF0]' },
    green: { bg: 'bg-[#ECFDF3]', iconBg: 'bg-[#D1FADF] text-[#16A34A]' },
    amber: { bg: 'bg-[#FFF6EB]', iconBg: 'bg-[#FDE8CA] text-[#EA580C]' },
    blue: { bg: 'bg-[#EFF6FF]', iconBg: 'bg-[#DBEAFE] text-[#2563EB]' },
    red: { bg: 'bg-[#FEF2F2]', iconBg: 'bg-[#FEE2E2] text-[#DC2626]' },
  }[tint];

  return (
    <div className={`${styles.bg} rounded-2xl p-3.5 border border-slate-200/40 transition-all hover:shadow-card h-full`}>
      <div className="flex items-start gap-2.5">
        <div className={`w-9 h-9 rounded-xl flex items-center justify-center shrink-0 ${styles.iconBg}`}>
          {icon}
        </div>
        <div className="min-w-0 flex-1">
          <div className="text-[11px] font-semibold text-slate-600 leading-tight">{label}</div>
          <div className="text-xl xl:text-2xl font-extrabold text-slate-900 leading-tight mt-0.5">{value}</div>
          {subtext && <div className="text-[11px] text-slate-500 mt-0.5 leading-snug">{subtext}</div>}
        </div>
      </div>
    </div>
  );
}

/* --- Semicircle SEO Health Score Gauge (Screenshot 1) --- */
export function ScoreGauge({ score, label = 'Excellent' }: { score: number; label?: string }) {
  const clamped = Math.max(0, Math.min(100, score));
  const r = 74;
  const circumference = Math.PI * r;
  const offset = circumference - (clamped / 100) * circumference;
  const stroke = clamped >= 90 ? '#16A34A' : clamped >= 75 ? '#22C55E' : clamped >= 50 ? '#F59E0B' : '#EF4444';
  const badgeCls =
    clamped >= 90
      ? 'bg-emerald-100 text-emerald-700'
      : clamped >= 75
      ? 'bg-green-100 text-green-700'
      : clamped >= 50
      ? 'bg-amber-100 text-amber-700'
      : 'bg-red-100 text-red-700';

  return (
    <div className="flex flex-col items-center">
      <div className="relative w-52 h-28 flex items-end justify-center">
        <svg viewBox="0 0 180 100" className="w-full h-full overflow-visible">
          <path
            d="M 16 90 A 74 74 0 0 1 164 90"
            fill="none"
            stroke="#E5E7EB"
            strokeWidth="16"
            strokeLinecap="round"
          />
          <path
            d="M 16 90 A 74 74 0 0 1 164 90"
            fill="none"
            stroke={stroke}
            strokeWidth="16"
            strokeLinecap="round"
            strokeDasharray={circumference}
            strokeDashoffset={offset}
            className="transition-all duration-700 ease-out"
          />
        </svg>
        <div className="absolute bottom-1 text-center">
          <span className="text-4xl font-extrabold text-slate-900">{clamped}</span>
          <span className="text-base font-medium text-slate-400"> / 100</span>
        </div>
      </div>
      <span className={`mt-2 px-3 py-0.5 rounded-full text-xs font-semibold ${badgeCls}`}>{label}</span>
    </div>
  );
}

/* --- Full Circular Score Ring (Screenshots 3 & 6) --- */
export function ScoreRing({ score, size = 104, strokeWidth = 10 }: { score: number; size?: number; strokeWidth?: number }) {
  const clamped = Math.max(0, Math.min(100, score));
  const r = (size - strokeWidth) / 2;
  const c = 2 * Math.PI * r;
  const offset = c - (clamped / 100) * c;
  const color = clamped >= 90 ? '#16A34A' : clamped >= 75 ? '#22C55E' : clamped >= 50 ? '#F59E0B' : '#EF4444';

  return (
    <div className="relative inline-flex items-center justify-center shrink-0" style={{ width: size, height: size }}>
      <svg width={size} height={size} className="-rotate-90">
        <circle cx={size / 2} cy={size / 2} r={r} fill="none" stroke="#E5E7EB" strokeWidth={strokeWidth} />
        <circle
          cx={size / 2}
          cy={size / 2}
          r={r}
          fill="none"
          stroke={color}
          strokeWidth={strokeWidth}
          strokeLinecap="round"
          strokeDasharray={c}
          strokeDashoffset={offset}
          className="transition-all duration-500"
        />
      </svg>
      <div className="absolute text-center leading-tight">
        <div className="text-2xl font-extrabold text-slate-900">{clamped}</div>
        <div className="text-[11px] font-medium text-slate-400">/ 100</div>
      </div>
    </div>
  );
}

/* --- Status / Severity Badge --- */
export function StatusBadge({ status, icon }: { status: string; icon?: React.ReactNode }) {
  const norm = status.toLowerCase();
  let cls = 'bg-slate-100 text-slate-600 border border-slate-200/80';
  if (['disconnected', 'disabled', 'inactive', 'paused', 'unverified'].some((k) => norm.includes(k))) {
    cls = 'bg-slate-100 text-slate-600 border border-slate-200/80';
  } else if (['critical', 'failed', 'error', 'rejected', 'danger', 'invalid', 'expired'].some((k) => norm.includes(k))) {
    cls = 'bg-red-50 text-red-700 border border-red-200/70';
  } else if (['warning', 'pending', 'draft', 'needs', 'not indexed', 'sandbox'].some((k) => norm.includes(k))) {
    cls = 'bg-amber-50 text-amber-700 border border-amber-200/70';
  } else if (['default', 'info', 'queued', 'publishing', 'rolled back', 'noindex', 'excluded'].some((k) => norm.includes(k))) {
    cls = 'bg-indigo-50 text-indigo-700 border border-indigo-200/70';
  } else if (['active', 'published', 'custom', 'connected', 'verified', 'completed', 'approved', 'index', 'live', 'valid', 'excellent'].some((k) => norm.includes(k))) {
    cls = 'bg-emerald-50 text-emerald-700 border border-emerald-200/70';
  }
  return (
    <span className={`inline-flex items-center gap-1 rounded-full px-2.5 py-0.5 text-xs font-semibold whitespace-nowrap ${cls}`}>
      {icon}
      {status}
    </span>
  );
}

/* --- Length Pill (e.g. 56 / 60, 152 / 160) --- */
export function LengthPill({ len, min, max }: { len: number; min: number; max: number }) {
  const good = len >= min && len <= max;
  const warn = len > 0 && !good && len <= max + 12;
  const cls = good
    ? 'bg-emerald-50 text-emerald-700'
    : warn
    ? 'bg-amber-50 text-amber-700'
    : 'bg-red-50 text-red-700';
  return <span className={`inline-block rounded-full px-2.5 py-0.5 text-xs font-semibold ${cls}`}>{len} / {max}</span>;
}

/* --- Page Row Icon --- */
export function PageIcon({ name, className = 'w-4 h-4' }: { name: string; className?: string }) {
  const map: Record<string, React.ReactNode> = {
    home: <Home className={className} />,
    'shopping-cart': <ShoppingCart className={className} />,
    monitor: <Monitor className={className} />,
    megaphone: <Megaphone className={className} />,
    search: <Search className={className} />,
    target: <Target className={className} />,
    share: <Share2 className={className} />,
    users: <Users className={className} />,
    mail: <Mail className={className} />,
    award: <Award className={className} />,
    wrench: <Wrench className={className} />,
    'map-pin': <MapPin className={className} />,
    'trending-up': <TrendingUp className={className} />,
    bag: <ShoppingBag className={className} />,
    'file-text': <FileText className={className} />,
    layout: <LayoutIcon className={className} />,
    book: <BookOpen className={className} />,
    'credit-card': <CreditCard className={className} />,
    briefcase: <Briefcase className={className} />,
    shield: <Shield className={className} />,
  };
  return <>{map[name] || <FileText className={className} />}</>;
}

/* --- Dark Line-Numbered Code Editor (Schema & Robots & XML) --- */
export function CodeEditor({
  value,
  onChange,
  readOnly = false,
  dark = true,
  rows = 14,
  placeholder = '',
}: {
  value: string;
  onChange?: (val: string) => void;
  readOnly?: boolean;
  dark?: boolean;
  rows?: number;
  placeholder?: string;
}) {
  const lines = (value || '').split('\n');
  const lineNums = Array.from({ length: Math.max(lines.length, rows) }, (_, i) => i + 1);

  return (
    <div
      className={`rounded-xl border overflow-hidden font-mono text-xs flex ${
        dark
          ? 'bg-[#0F172A] border-slate-800 text-emerald-300'
          : 'bg-slate-50 border-slate-200 text-slate-800'
      }`}
    >
      <div
        className={`select-none py-3 px-3 text-right border-r leading-6 shrink-0 ${
          dark ? 'bg-[#0B1222] border-slate-800 text-slate-500' : 'bg-slate-100 border-slate-200 text-slate-400'
        }`}
      >
        {lineNums.map((n) => (
          <div key={n}>{n}</div>
        ))}
      </div>
      <textarea
        value={value}
        onChange={(e) => onChange?.(e.target.value)}
        readOnly={readOnly}
        spellCheck={false}
        rows={Math.max(lines.length + 1, rows)}
        placeholder={placeholder}
        className={`flex-1 w-full resize-none p-3 leading-6 focus:outline-none bg-transparent ${
          dark ? 'text-emerald-300 placeholder:text-slate-600' : 'text-slate-800 placeholder:text-slate-400'
        }`}
      />
    </div>
  );
}

/* --- Side-by-side Diff Viewer for Approval Center & History --- */
export function DiffViewer({
  previous,
  proposed,
}: {
  previous: Record<string, any>;
  proposed: Record<string, any>;
}) {
  const keys = Array.from(new Set([...Object.keys(previous || {}), ...Object.keys(proposed || {})]));
  if (keys.length === 0) {
    return <div className="text-xs text-slate-500 italic">No structured field diff available.</div>;
  }
  return (
    <div className="space-y-2.5">
      {keys.map((k) => {
        const oldVal = previous?.[k];
        const newVal = proposed?.[k];
        const changed = JSON.stringify(oldVal) !== JSON.stringify(newVal);
        if (!changed && keys.length > 4) return null;
        return (
          <div key={k} className="rounded-xl border border-slate-200 overflow-hidden">
            <div className="bg-slate-50 px-3 py-1.5 text-[11px] font-bold uppercase tracking-wide text-slate-600 border-b border-slate-200">
              {k.replace(/_/g, ' ')}
            </div>
            <div className="grid grid-cols-1 md:grid-cols-2 divide-y md:divide-y-0 md:divide-x divide-slate-200 text-xs">
              <div className="p-2.5 bg-red-50/40">
                <div className="text-[10px] font-semibold uppercase text-red-600 mb-0.5">Previous value</div>
                <div className="text-slate-700 break-words font-mono text-[11px]">
                  {oldVal !== undefined && oldVal !== '' ? (typeof oldVal === 'object' ? JSON.stringify(oldVal) : String(oldVal)) : '—'}
                </div>
              </div>
              <div className="p-2.5 bg-emerald-50/50">
                <div className="text-[10px] font-semibold uppercase text-emerald-700 mb-0.5">Proposed value</div>
                <div className="text-slate-900 break-words font-mono text-[11px] font-medium">
                  {newVal !== undefined && newVal !== '' ? (typeof newVal === 'object' ? JSON.stringify(newVal) : String(newVal)) : '—'}
                </div>
              </div>
            </div>
          </div>
        );
      })}
    </div>
  );
}

/* --- Modal --- */
export function Modal({
  open,
  title,
  subtitle,
  onClose,
  children,
  maxWidth = 'max-w-lg',
}: {
  open: boolean;
  title: string;
  subtitle?: string;
  onClose: () => void;
  children: React.ReactNode;
  maxWidth?: string;
}) {
  if (!open) return null;
  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-950/50 backdrop-blur-[2px] p-4">
      <div className={`bg-white rounded-2xl border border-slate-200 shadow-2xl w-full ${maxWidth} max-h-[90vh] flex flex-col`}>
        <div className="flex items-start justify-between px-6 py-4 border-b border-slate-100">
          <div>
            <h3 className="text-lg font-bold text-slate-900">{title}</h3>
            {subtitle && <p className="text-xs text-slate-500 mt-0.5">{subtitle}</p>}
          </div>
          <button
            onClick={onClose}
            className="p-1.5 rounded-lg text-slate-400 hover:bg-slate-100 hover:text-slate-700 transition-colors"
          >
            <X className="w-5 h-5" />
          </button>
        </div>
        <div className="p-6 overflow-y-auto">{children}</div>
      </div>
    </div>
  );
}

/* --- Loading & Empty States --- */
export function LoadingState({ label = 'Loading workspace data...' }: { label?: string }) {
  return (
    <div className="zhar-card p-12 flex flex-col items-center justify-center gap-3 text-slate-500">
      <div className="w-8 h-8 rounded-full border-2 border-brand-200 border-t-brand-600 animate-spin" />
      <p className="text-sm font-medium">{label}</p>
    </div>
  );
}

export function EmptyState({
  icon,
  title,
  description,
  action,
}: {
  icon: React.ReactNode;
  title: string;
  description: string;
  action?: React.ReactNode;
}) {
  return (
    <div className="zhar-card p-10 flex flex-col items-center justify-center text-center gap-3">
      <div className="w-12 h-12 rounded-2xl bg-brand-50 text-brand-600 flex items-center justify-center">{icon}</div>
      <div className="font-bold text-slate-900">{title}</div>
      <p className="text-sm text-slate-500 max-w-md">{description}</p>
      {action && <div className="mt-2">{action}</div>}
    </div>
  );
}

/* --- Toast Notifications --- */
export function ToastContainer({
  toasts,
  onDismiss,
}: {
  toasts: ToastMessage[];
  onDismiss: (id: number) => void;
}) {
  if (!toasts.length) return null;
  return (
    <div className="fixed bottom-5 right-5 z-[60] flex flex-col gap-2 max-w-sm w-full pointer-events-none">
      {toasts.map((t) => {
        const icon =
          t.type === 'success' ? (
            <CheckCircle2 className="w-4 h-4 text-emerald-600 shrink-0" />
          ) : t.type === 'error' ? (
            <XCircle className="w-4 h-4 text-red-600 shrink-0" />
          ) : t.type === 'warning' ? (
            <AlertTriangle className="w-4 h-4 text-amber-600 shrink-0" />
          ) : (
            <Info className="w-4 h-4 text-indigo-600 shrink-0" />
          );
        const border =
          t.type === 'success'
            ? 'border-emerald-200'
            : t.type === 'error'
            ? 'border-red-200'
            : t.type === 'warning'
            ? 'border-amber-200'
            : 'border-indigo-200';
        return (
          <div
            key={t.id}
            className={`pointer-events-auto flex items-start gap-2.5 rounded-xl border ${border} bg-white px-4 py-3 shadow-lg text-sm text-slate-800`}
          >
            {icon}
            <span className="flex-1 font-medium leading-snug">{t.text}</span>
            <button onClick={() => onDismiss(t.id)} className="text-slate-400 hover:text-slate-700">
              <X className="w-4 h-4" />
            </button>
          </div>
        );
      })}
    </div>
  );
}
