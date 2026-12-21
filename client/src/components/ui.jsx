import { motion, animate, useInView, AnimatePresence } from 'framer-motion';
import { useCallback, useEffect, useRef, useState } from 'react';
import { Link } from 'react-router-dom';
import {
  AlertTriangle, ArrowUpRight, Check, CheckCircle2, Copy, Info, LockKeyhole,
  ShieldAlert, X, XCircle,
} from 'lucide-react';

/** Animated shield core used in the logo, login and page headers. */
export function ShieldMark({ size = 36, className = '', glow = true }) {
  return (
    <span style={{ width: size, height: size }} className={`relative inline-flex shrink-0 items-center justify-center ${className}`}>
      {glow && <span aria-hidden className="absolute inset-0 rounded-2xl bg-teal/25 blur-md pulse-glow" />}
      <svg viewBox="0 0 48 48" width={size} height={size} fill="none" aria-hidden="true" className="relative drop-shadow-[0_6px_12px_rgba(229,87,47,.35)]">
        <defs>
          <linearGradient id="ag-shield" x1="0" y1="0" x2="1" y2="1">
            <stop offset="0" stopColor="#F2B441" /><stop offset=".45" stopColor="#E5572F" /><stop offset="1" stopColor="#B66A3C" />
          </linearGradient>
        </defs>
        <path d="M24 3 L42 10 V25 C42 36 34 43 24 46 C14 43 6 36 6 25 V10 Z" fill="url(#ag-shield)" />
        <path d="M24 8 L37 13 V25 C37 33 31 39 24 41 C17 39 11 33 11 25 V13 Z" stroke="#2DD4BF" strokeOpacity=".7" strokeWidth="1.5" />
        <path d="M17 24 L22 29 L32 18" stroke="#fff" strokeWidth="3.2" strokeLinecap="round" strokeLinejoin="round" />
      </svg>
    </span>
  );
}

export function Logo({ size = 36 }) {
  return (<span className="flex items-center gap-2 shrink-0"><ShieldMark size={size} />
    <span className="font-title text-title-lg tracking-tight">AIGuard</span></span>);
}

/** Ambient warm lighting + subtle grid. Decorative only, never covers content. */
export function Ambient({ className = '' }) {
  return (
    <div aria-hidden className={`pointer-events-none absolute inset-0 overflow-hidden ${className}`}>
      <span className="drift-a absolute -right-20 -top-24 h-64 w-64 rounded-full bg-coral/15 blur-3xl" />
      <span className="drift-b absolute -bottom-24 left-1/4 h-56 w-56 rounded-full bg-teal/10 blur-3xl" />
      <span className="absolute inset-0 opacity-[.4] [background-image:linear-gradient(rgba(226,164,112,.05)_1px,transparent_1px),linear-gradient(90deg,rgba(226,164,112,.05)_1px,transparent_1px)] [background-size:36px_36px]" />
    </div>
  );
}

/** Small animated bar chart for dashboards and reports. */
export function MetricBar({ values = [], tone = '#E5572F', className = '' }) {
  const max = Math.max(1, ...values);
  return (
    <div className={`flex h-10 items-end gap-1 ${className}`} aria-hidden="true">
      {values.map((v, i) => (
        <motion.span key={i} className="meter-in min-w-[3px] flex-1 rounded-t-full"
          style={{ height: `${Math.max(8, (v / max) * 100)}%`, background: `linear-gradient(180deg, ${tone}, rgba(182,106,60,.35))` }}
          transition={{ delay: i * .06, duration: .6 }} />
      ))}
    </div>
  );
}

export const ROLE_LABEL = {
  admin: 'Security Admin', analyst: 'GRC Analyst', approver: 'Human Approver',
  platform_admin: 'Platform Admin', company_admin: 'Company Admin', employee: 'Employee', evaluator: 'Evaluator',
};
export const ROLE_CHIP = {
  admin: 'bg-[#FFEDE8] text-[#C4421B] dark:bg-[#3B1409] dark:text-[#FFB199]',
  analyst: 'bg-[#D6F7F1] text-[#0F766E] dark:bg-[#063B36] dark:text-[#5EEAD4]',
  approver: 'bg-[#FDF1D9] text-[#9A5B10] dark:bg-[#3A2A0C] dark:text-[#FCD34D]',
  platform_admin: 'bg-[#FFEDE8] text-[#C4421B] dark:bg-[#3B1409] dark:text-[#FFB199]',
  company_admin: 'bg-[#FFEDE8] text-[#C4421B] dark:bg-[#3B1409] dark:text-[#FFB199]',
  employee: 'bg-[#DCFCE7] text-[#15803D] dark:bg-[#0D2A19] dark:text-[#86EFAC]',
  evaluator: 'bg-[#FDF1D9] text-[#9A5B10] dark:bg-[#3A2A0C] dark:text-[#FCD34D]',
};
export const ROLE_LINE = {
  admin: 'You can configure agents, tools and policies — every change is audited.',
  analyst: 'Read-only investigation: search decisions, verify evidence and export scoped reports.',
  approver: 'You review the exact sensitive actions waiting for a human decision.',
  platform_admin: 'You manage the platform, all companies and system health.',
  company_admin: 'You configure this workspace, integrations, team and agent policies.',
  employee: 'You submit tasks and review your own execution history.',
  evaluator: 'You test the platform in an isolated workspace with real evidence.',
};

export function DecisionBadge({ d }) {
  const pill = {
    ALLOW: 'bg-success-container text-on-success-container',
    DENY: 'bg-light-error-container text-light-on-error-container dark:bg-dark-error-container dark:text-dark-on-error-container',
    REQUIRE_APPROVAL: 'bg-warning-container text-on-warning-container dark:bg-dark-surface-container-high dark:text-warning-container',
  }[d] || 'bg-light-surface-container text-light-on-surface-variant';
  const dot = { ALLOW: 'bg-success', DENY: 'bg-light-error dark:bg-dark-error', REQUIRE_APPROVAL: 'bg-warning' }[d] || 'bg-light-outline';
  const label = d === 'REQUIRE_APPROVAL' ? 'Needs approval' : d === 'ALLOW' ? 'Allowed' : d === 'DENY' ? 'Blocked' : d;
  return <span className={`chip ${pill} !px-2.5 !py-1`}><span className={`w-1.5 h-1.5 rounded-full ${dot} ${d !== 'ALLOW' ? 'animate-pulse' : ''}`} />{label}</span>;
}

export function StatusPill({ s }) {
  const map = {
    succeeded: 'bg-success-container text-on-success-container',
    denied: 'bg-light-error-container text-light-on-error-container dark:bg-dark-error-container dark:text-dark-on-error-container',
    failed: 'bg-light-error-container text-light-on-error-container dark:bg-dark-error-container dark:text-dark-on-error-container',
    awaiting_approval: 'bg-warning-container text-on-warning-container',
    pending: 'bg-warning-container text-on-warning-container',
    active: 'bg-success-container text-on-success-container',
    disabled: 'bg-light-surface-container text-light-on-surface-variant dark:bg-dark-surface-container dark:text-dark-on-surface-variant',
    consumed: 'bg-success-container text-on-success-container',
    rejected: 'bg-light-error-container text-light-on-error-container dark:bg-dark-error-container dark:text-dark-on-error-container',
    invalidated: 'bg-light-error-container text-light-on-error-container dark:bg-dark-error-container dark:text-dark-on-error-container',
    expired: 'bg-light-surface-container text-light-on-surface-variant dark:bg-dark-surface-container dark:text-dark-on-surface-variant',
    requested: 'bg-light-surface-container text-light-on-surface-variant dark:bg-dark-surface-container dark:text-dark-on-surface-variant',
  };
  return <span className={`chip ${map[s] || 'bg-light-surface-container text-light-on-surface-variant dark:bg-dark-surface-container dark:text-dark-on-surface-variant'}`}>{String(s || 'unknown').replaceAll('_', ' ')}</span>;
}

export const fadeUp = { initial: { opacity: 0, y: 14 }, animate: { opacity: 1, y: 0 } };

export function CountUp({ value = 0, className = '', immediate = false }) {
  const ref = useRef(null); const inView = useInView(ref, { once: true, margin: '-20px' });
  const target = Number(value) || 0;
  // Initial render shows the authoritative value immediately — never an
  // intermediate animation frame (which looked like stale/wrong statistics).
  const [n, setN] = useState(target);
  const previous = useRef(target);
  useEffect(() => {
    if (previous.current === target) { setN(target); return undefined; }
    if (!immediate && !inView) { setN(target); previous.current = target; return undefined; }
    const from = previous.current;
    previous.current = target;
    const c = animate(from, target, { duration: 0.6, ease: [0.22, 1, 0.36, 1], onUpdate: (v) => setN(Math.round(v)) });
    const settle = setTimeout(() => setN(target), 700);
    return () => { c.stop(); clearTimeout(settle); };
  }, [inView, target, immediate]);
  return <span ref={ref} className={className}>{n.toLocaleString()}</span>;
}

export function Page({ children }) {
  return (
    <motion.main initial={{ opacity: 0, y: 10 }} animate={{ opacity: 1, y: 0 }} exit={{ opacity: 0, y: -6 }}
      transition={{ duration: .32, ease: [0.22, 1, 0.36, 1] }}
      className="relative flex min-w-0 flex-1 flex-col gap-gutter-lg">
      <Ambient />
      <div className="relative flex min-w-0 flex-1 flex-col gap-gutter-lg">{children}</div>
    </motion.main>
  );
}
export function Loading({ text = 'Loading from AIGuard…' }) {
  return <div className="card p-card-pad flex items-center gap-3 text-light-on-surface-variant dark:text-dark-on-surface-variant"><span className="w-5 h-5 rounded-full border-2 border-light-primary border-t-transparent animate-spin" />{text}</div>;
}
export function ErrorBox({ e, onRetry, title = "We couldn't load this screen" }) {
  const message = String(e?.message || e || 'Something unexpected happened.');
  return (
    <div role="alert" className="card p-card-pad flex flex-col gap-3 text-light-error dark:text-dark-error">
      <div className="flex items-start gap-3">
        <XCircle size={20} className="mt-0.5 shrink-0" />
        <div className="min-w-0">
          <p className="font-label text-label-lg">{title}</p>
          <p className="mt-0.5 break-words text-body-sm">{message}</p>
          <p className="mt-1 text-label-sm opacity-80">Your data is safe. This is usually a short connection hiccup — try again, or refresh the page if it keeps happening.</p>
        </div>
      </div>
      {onRetry && (
        <div>
          <button type="button" onClick={onRetry} className="inline-flex items-center gap-1.5 rounded-full border border-current px-3.5 py-1.5 text-label-md font-label transition hover:opacity-80">
            <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true"><path d="M21 12a9 9 0 1 1-2.64-6.36" /><path d="M21 3v6h-6" /></svg>
            Try again
          </button>
        </div>
      )}
    </div>
  );
}
export function Empty({ title = 'Nothing here yet', sub = '', icon: Icon = Info, action }) {
  return <div className="card p-card-pad text-center py-12">
    <span className="mx-auto flex h-12 w-12 items-center justify-center rounded-2xl bg-light-surface-container text-light-on-surface-variant dark:bg-dark-surface-container dark:text-dark-on-surface-variant"><Icon size={22} /></span>
    <p className="mt-3 font-title text-title-md">{title}</p>
    {sub && <p className="text-body-sm text-light-on-surface-variant dark:text-dark-on-surface-variant mt-1 max-w-md mx-auto">{sub}</p>}
    {action && <div className="mt-4 flex justify-center">{action}</div>}
  </div>;
}

export function HatchProgress({ pct = 26 }) {
  return (<div className="relative w-full h-3.5 rounded-full bg-light-surface-container dark:bg-dark-surface-container overflow-hidden">
    <svg className="absolute inset-0 w-full h-full text-light-outline-variant dark:text-dark-outline-variant" aria-hidden="true"><defs><pattern id="limit-hatch" width="8" height="8" patternTransform="rotate(45 0 0)" patternUnits="userSpaceOnUse"><line x1="0" y1="0" x2="0" y2="8" stroke="currentColor" strokeWidth="2" /></pattern></defs><rect width="100%" height="100%" fill="url(#limit-hatch)" /></svg>
    <motion.div initial={{ width: 0 }} animate={{ width: pct + '%' }} transition={{ duration: .9, ease: 'easeOut' }} className="relative h-full rounded-full bg-light-primary" /></div>);
}

// Small animated sparkline used inside stat cards.
export function Sparkline({ values = [], stroke = '#C4421B', id = 'spark' }) {
  const vals = values.length > 1 ? values : [0, 0];
  const max = Math.max(...vals, 1);
  const min = Math.min(...vals, 0);
  const pts = vals.map((v, i) => {
    const x = (i / (vals.length - 1)) * 100;
    const y = 28 - ((v - min) / Math.max(1, max - min)) * 22;
    return `${x.toFixed(1)} ${y.toFixed(1)}`;
  });
  const line = `M${pts.join(' L')}`;
  return (
    <svg viewBox="0 0 100 32" className="h-8 w-full overflow-visible" aria-hidden="true" preserveAspectRatio="none">
      <defs>
        <linearGradient id={id} x1="0" y1="0" x2="0" y2="1">
          <stop offset="0" stopColor={stroke} stopOpacity=".26" />
          <stop offset="1" stopColor={stroke} stopOpacity="0" />
        </linearGradient>
      </defs>
      <path d={`${line} L100 32 L0 32 Z`} fill={`url(#${id})`} />
      <motion.path d={line} fill="none" stroke={stroke} strokeWidth="2" strokeLinecap="round" strokeLinejoin="round"
        initial={{ pathLength: 0, opacity: 0 }} animate={{ pathLength: 1, opacity: 1 }} transition={{ duration: 1.2, ease: 'easeOut' }} />
    </svg>
  );
}

const TONES = {
  coral: {
    icon: 'bg-gradient-to-br from-[#F1754C] to-[#B93713] text-white shadow-[0_12px_26px_-12px_rgba(196,66,27,.7)]',
    chip: 'bg-[#FFEDE8] text-[#C4421B] dark:bg-[#3B1409] dark:text-[#FFB199]',
    glow: 'bg-[#FFD9CC] dark:bg-[#7C2D12]', line: '#C4421B',
  },
  teal: {
    icon: 'bg-gradient-to-br from-[#5EEAD4] to-[#0F766E] text-[#04211E] shadow-[0_12px_26px_-12px_rgba(13,148,136,.65)]',
    chip: 'bg-[#D6F7F1] text-[#0F766E] dark:bg-[#063B36] dark:text-[#5EEAD4]',
    glow: 'bg-[#A7F3E5] dark:bg-[#0B4A44]', line: '#14B8A6',
  },
  green: {
    icon: 'bg-gradient-to-br from-[#4ADE80] to-[#15803D] text-white shadow-[0_12px_26px_-12px_rgba(21,128,61,.55)]',
    chip: 'bg-[#DCFCE7] text-[#15803D] dark:bg-[#0D2A19] dark:text-[#86EFAC]',
    glow: 'bg-[#C9F7D8] dark:bg-[#0D3A20]', line: '#15803D',
  },
  copper: {
    icon: 'bg-gradient-to-br from-[#F2B441] to-[#A9541C] text-[#2A1206] shadow-[0_12px_26px_-12px_rgba(182,106,60,.65)]',
    chip: 'bg-[#FDF1D9] text-[#9A5B10] dark:bg-[#3A2A0C] dark:text-[#FCD34D]',
    glow: 'bg-[#FDE7BA] dark:bg-[#4A3309]', line: '#D97706',
  },
  amber: {
    icon: 'bg-gradient-to-br from-[#FBBF24] to-[#B45309] text-white shadow-[0_12px_26px_-12px_rgba(180,83,9,.55)]',
    chip: 'bg-[#FEF9C3] text-[#A16207] dark:bg-[#33270A] dark:text-[#FDE047]',
    glow: 'bg-[#FEF3C7] dark:bg-[#4A380D]', line: '#D97706',
  },
  red: {
    icon: 'bg-gradient-to-br from-[#F87171] to-[#991B1B] text-white shadow-[0_12px_26px_-12px_rgba(153,27,27,.55)]',
    chip: 'bg-[#FEE2E2] text-[#B91C1C] dark:bg-[#3A1010] dark:text-[#FCA5A5]',
    glow: 'bg-[#FECACA] dark:bg-[#5B1A1A]', line: '#DC2626',
  },
};
export function tone(name) { return TONES[name] || TONES.coral; }
export const TONE_CHIP = Object.fromEntries(Object.entries(TONES).map(([k, v]) => [k, v.chip]));

/** Page hero shared by every console screen. */
export function PageHeader({ icon: Icon, title, subtitle, chips = [], actions, toneName = 'coral' }) {
  const t = tone(toneName);
  return (
    <motion.section {...fadeUp} className="relative overflow-hidden rounded-2xl border border-light-outline-variant bg-gradient-to-br from-[#FFF7F2] via-white to-[#FDF3E3] shadow-[0_24px_70px_-46px_rgba(196,66,27,.4)] dark:border-[#5A3524]/60 dark:from-[#211A16] dark:via-[#171516] dark:to-[#10201D]">
      <div aria-hidden className={`pointer-events-none absolute -right-16 -top-20 h-56 w-56 rounded-full ${t.glow} opacity-50 blur-3xl drift-a`} />
      <div aria-hidden className="pointer-events-none absolute -bottom-24 left-1/3 h-48 w-48 rounded-full bg-[#A7F3E5] opacity-40 blur-3xl dark:bg-[#0B4A44] dark:opacity-25" />
      <div aria-hidden className="pointer-events-none absolute inset-0 opacity-30 [background-image:linear-gradient(rgba(226,164,112,.07)_1px,transparent_1px),linear-gradient(90deg,rgba(226,164,112,.07)_1px,transparent_1px)] [background-size:32px_32px]" />
      <div aria-hidden className="pointer-events-none absolute right-6 top-1/2 hidden h-36 w-36 -translate-y-1/2 opacity-50 lg:block">
        <span className="absolute inset-0 rounded-full border border-teal/35 spin-slow" />
        <span className="absolute inset-3 rounded-full border border-dashed border-coral/40 flow-dash" />
        <span className="absolute inset-7 rounded-full border border-gold/30 ring-pulse" />
      </div>
      <div className="relative flex flex-col gap-5 p-5 sm:p-6 md:flex-row md:items-center md:justify-between">
        <div className="flex min-w-0 items-start gap-4">
          <span className={`flex h-12 w-12 shrink-0 items-center justify-center rounded-2xl sm:h-14 sm:w-14 ${t.icon}`}><Icon size={24} /></span>
          <div className="min-w-0">
            {chips.length > 0 && <div className="mb-2 flex flex-wrap items-center gap-1.5">{chips}</div>}
            <h1 className="font-display text-[26px] font-semibold leading-[1.1] tracking-[-.6px] text-light-on-surface dark:text-dark-on-surface sm:text-[32px]">{title}</h1>
            {subtitle && <p className="mt-1.5 max-w-2xl text-body-md text-light-on-surface-variant dark:text-dark-on-surface-variant">{subtitle}</p>}
          </div>
        </div>
        {actions && <div className="flex shrink-0 flex-wrap items-center gap-2">{actions}</div>}
      </div>
    </motion.section>
  );
}

/** Reusable card with a header and body. */
export function Panel({ icon: Icon, title, subtitle, actions, children, className = '', bodyClass = 'p-5', delay = 0, as = 'article' }) {
  const Comp = motion[as] || motion.article;
  return (
    <Comp {...fadeUp} transition={{ delay }} className={`card flex flex-col overflow-hidden ${className}`}>
      {(title || actions) && (
        <header className="flex flex-wrap items-start justify-between gap-3 border-b border-light-outline-variant px-5 py-3.5 dark:border-dark-outline-variant">
          <div className="flex min-w-0 items-start gap-2.5">
            {Icon && <span className="mt-0.5 flex h-8 w-8 shrink-0 items-center justify-center rounded-xl bg-light-surface-container text-light-primary dark:bg-dark-surface-container dark:text-dark-primary"><Icon size={16} /></span>}
            <div>
              <h2 className="font-title text-title-md">{title}</h2>
              {subtitle && <p className="mt-0.5 text-body-sm text-light-on-surface-variant dark:text-dark-on-surface-variant">{subtitle}</p>}
            </div>
          </div>
          {actions && <div className="flex flex-wrap items-center gap-2">{actions}</div>}
        </header>
      )}
      <div className={bodyClass}>{children}</div>
    </Comp>
  );
}

export function StatCard({ icon: Icon, label, value, sub, meta, spark, toneName = 'coral', to, delay = 0, suffix }) {
  const t = tone(toneName);
  // CountUp only makes sense for numeric values. A textual value (for example an
  // agent name on the "Best agent" card) must be shown as-is, not coerced to 0.
  const numericValue = typeof value === 'number' || (typeof value === 'string' && value.trim() !== '' && Number.isFinite(Number(value)));
  const inner = (
    <>
      <span aria-hidden className="pointer-events-none absolute -right-10 -top-10 h-28 w-28 rounded-full opacity-[.13] blur-2xl" style={{ background: t.line }} />
      <span className="flex items-start justify-between gap-2">
        <span className={`flex h-10 w-10 items-center justify-center rounded-2xl sm:h-11 sm:w-11 ${t.chip}`}><Icon size={19} /></span>
        {meta && <span className="chip bg-light-surface-container-low text-light-on-surface-variant dark:bg-dark-surface-container dark:text-dark-on-surface-variant">{meta}</span>}
      </span>
      <span className="font-display text-[28px] font-semibold leading-none tabular-nums text-light-on-surface dark:text-dark-on-surface sm:text-[32px]">{numericValue ? <CountUp value={value} immediate /> : (value ?? '—')}{suffix}</span>
      <span>
        <span className="block font-label text-label-lg text-light-on-surface dark:text-dark-on-surface">{label}</span>
        {sub && <span className="mt-0.5 block text-body-sm text-light-on-surface-variant dark:text-dark-on-surface-variant">{sub}</span>}
      </span>
      {spark && <span className="mt-auto block pt-1"><Sparkline values={spark} stroke={t.line} id={`spark-${label.replace(/\W+/g, '-')}`} /></span>}
      {to && <ArrowUpRight size={15} className="absolute bottom-5 right-4 text-light-on-surface-variant opacity-0 transition group-hover:opacity-100 dark:text-dark-on-surface-variant" />}
    </>
  );
  if (to) return <Link to={to} className="card card-shine group relative flex h-full flex-col gap-3 overflow-hidden p-5 transition duration-300 hover:-translate-y-1 hover:border-coral/50 hover:shadow-[0_26px_60px_-34px_rgba(229,87,47,.8)]">{inner}</Link>;
  return <motion.div {...fadeUp} transition={{ delay }} whileHover={{ y: -3 }} className="card card-shine group relative flex h-full flex-col gap-3 overflow-hidden p-5 transition duration-300 hover:border-coral/40">{inner}</motion.div>;
}

export function PillTabs({ items, value, onChange, className = '' }) {
  return (
    <div className={`flex items-center gap-1 overflow-x-auto rounded-full border border-light-outline-variant bg-light-surface-container-low p-1 dark:border-dark-outline-variant dark:bg-dark-surface-container-low ${className}`}>
      {items.map(([key, label, count]) => (
        <button key={key} onClick={() => onChange(key)} aria-pressed={value === key}
          className={`whitespace-nowrap rounded-full px-3 py-1.5 font-label text-label-md transition ${value === key ? 'bg-light-secondary text-light-on-secondary shadow-sm dark:bg-dark-secondary dark:text-dark-on-secondary' : 'text-light-on-surface-variant hover:bg-light-surface-container dark:text-dark-on-surface-variant dark:hover:bg-dark-surface-container'}`}>
          {label}{count !== undefined && <span className="ml-1 tabular-nums opacity-60">{count}</span>}
        </button>
      ))}
    </div>
  );
}

export function SearchInput({ value, onChange, placeholder = 'Search…', className = '' }) {
  return (
    <label className={`relative flex items-center ${className}`}>
      <svg className="absolute left-3 h-4 w-4 text-light-on-surface-variant dark:text-dark-on-surface-variant" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2"><circle cx="11" cy="11" r="7" /><path d="m20 20-3.5-3.5" strokeLinecap="round" /></svg>
      <input value={value} onChange={(e) => onChange(e.target.value)} placeholder={placeholder}
        className="w-full rounded-full border border-light-outline-variant bg-light-surface-container-low py-2 pl-9 pr-4 text-body-sm focus:outline-none focus:ring-2 focus:ring-light-primary dark:border-dark-outline-variant dark:bg-dark-surface-container-low sm:w-60" />
    </label>
  );
}

export function Modal({ open, onClose, title, subtitle, children, footer, wide = false }) {
  useEffect(() => {
    if (!open) return undefined;
    const onKey = (e) => { if (e.key === 'Escape') onClose?.(); };
    document.addEventListener('keydown', onKey);
    const prev = document.body.style.overflow; document.body.style.overflow = 'hidden';
    return () => { document.removeEventListener('keydown', onKey); document.body.style.overflow = prev; };
  }, [open, onClose]);
  return (
    <AnimatePresence>
      {open && (
        <motion.div initial={{ opacity: 0 }} animate={{ opacity: 1 }} exit={{ opacity: 0 }} className="fixed inset-0 z-[80] flex items-end justify-center bg-charcoal/55 p-3 backdrop-blur-sm sm:items-center sm:p-6" onClick={onClose}>
          <motion.div role="dialog" aria-modal="true" aria-label={title} initial={{ y: 24, opacity: 0, scale: .98 }} animate={{ y: 0, opacity: 1, scale: 1 }} exit={{ y: 18, opacity: 0, scale: .98 }} transition={{ type: 'spring', stiffness: 320, damping: 30 }}
            onClick={(e) => e.stopPropagation()} className={`card flex max-h-[92vh] w-full flex-col overflow-hidden ${wide ? 'max-w-2xl' : 'max-w-lg'}`}>
            <header className="flex items-start justify-between gap-3 border-b border-light-outline-variant px-5 py-4 dark:border-dark-outline-variant">
              <div><h2 className="font-title text-title-lg">{title}</h2>{subtitle && <p className="mt-0.5 text-body-sm text-light-on-surface-variant dark:text-dark-on-surface-variant">{subtitle}</p>}</div>
              <button onClick={onClose} aria-label="Close dialog" className="flex h-8 w-8 shrink-0 items-center justify-center rounded-full text-light-on-surface-variant hover:bg-light-surface-container dark:hover:bg-dark-surface-container"><X size={18} /></button>
            </header>
            <div className="overflow-y-auto px-5 py-4">{children}</div>
            {footer && <footer className="flex flex-wrap justify-end gap-2 border-t border-light-outline-variant px-5 py-3.5 dark:border-dark-outline-variant">{footer}</footer>}
          </motion.div>
        </motion.div>
      )}
    </AnimatePresence>
  );
}

export function Field({ label, hint, children, className = '' }) {
  return <label className={`flex flex-col gap-1.5 ${className}`}><span className="font-label text-label-md text-light-on-surface dark:text-dark-on-surface">{label}</span>{children}{hint && <span className="text-label-sm text-light-on-surface-variant dark:text-dark-on-surface-variant">{hint}</span>}</label>;
}

export function Switch({ checked, onChange, label, disabled = false }) {
  return (
    <button type="button" role="switch" aria-checked={!!checked} aria-label={label} disabled={disabled} onClick={() => onChange?.(!checked)}
      className={`relative inline-flex h-6 w-11 shrink-0 items-center rounded-full transition ${checked ? 'bg-[#15803D]' : 'bg-light-surface-container-high dark:bg-dark-surface-container-high'} ${disabled ? 'cursor-not-allowed opacity-50' : ''}`}>
      <span className={`absolute h-5 w-5 rounded-full bg-white shadow transition-transform ${checked ? 'translate-x-[22px]' : 'translate-x-0.5'}`} />
    </button>
  );
}

const NOTICE_STYLES = {
  success: ['bg-[#F0FDF4] text-[#166534] border-[#BBF7D0] dark:bg-[#0B2214] dark:text-[#86EFAC] dark:border-[#14532D]', CheckCircle2],
  error: ['bg-[#FEF2F2] text-[#991B1B] border-[#FECACA] dark:bg-[#2A0E0E] dark:text-[#FCA5A5] dark:border-[#7F1D1D]', XCircle],
  warning: ['bg-[#FFFBEB] text-[#92400E] border-[#FDE68A] dark:bg-[#2A2008] dark:text-[#FDE047] dark:border-[#713F12]', AlertTriangle],
  info: ['bg-[#E8FAF6] text-[#0F766E] border-[#A7F3E5] dark:bg-[#063B36] dark:text-[#5EEAD4] dark:border-[#115E57]', Info],
};
export function Notice({ toneName = 'info', children, onClose, className = '' }) {
  const [cls, Icon] = NOTICE_STYLES[toneName] || NOTICE_STYLES.info;
  return <div role={toneName === 'error' ? 'alert' : 'status'} className={`flex items-start gap-2.5 rounded-xl border px-3.5 py-2.5 text-body-sm ${cls} ${className}`}>
    <Icon size={16} className="mt-0.5 shrink-0" />
    <div className="min-w-0 flex-1">{children}</div>
    {onClose && <button onClick={onClose} aria-label="Dismiss" className="shrink-0 opacity-60 hover:opacity-100"><X size={14} /></button>}
  </div>;
}

export function RoleNotice({ role, children }) {
  if (!children) return null;
  return <Notice toneName={role === 'approver' ? 'warning' : role === 'analyst' ? 'info' : 'success'}>{children}</Notice>;
}

export function DetailRow({ label, children, mono = false }) {
  return (
    <div className="flex flex-col gap-0.5 border-b border-light-outline-variant py-2 last:border-0 dark:border-dark-outline-variant sm:flex-row sm:items-baseline sm:gap-3">
      <span className="w-40 shrink-0 text-label-sm uppercase tracking-wide text-light-on-surface-variant dark:text-dark-on-surface-variant">{label}</span>
      <span className={`min-w-0 break-words text-body-md ${mono ? 'font-mono text-[12px]' : ''}`}>{children ?? '—'}</span>
    </div>
  );
}

export function CopyButton({ text, label = 'Copy', className = '' }) {
  const [done, setDone] = useState(false);
  const copy = async () => {
    try { await navigator.clipboard.writeText(String(text ?? '')); setDone(true); setTimeout(() => setDone(false), 1600); } catch { setDone(false); }
  };
  return <button type="button" onClick={copy} className={`inline-flex items-center gap-1 rounded-full border border-light-outline-variant px-2 py-1 text-label-sm text-light-on-surface-variant transition hover:border-light-primary hover:text-light-primary dark:border-dark-outline-variant dark:text-dark-on-surface-variant ${className}`}>
    {done ? <Check size={12} /> : <Copy size={12} />}{done ? 'Copied' : label}
  </button>;
}

export function ExpiryCountdown({ iso, status = 'pending' }) {
  const [nowMs, setNowMs] = useState(Date.now());
  useEffect(() => { const t = setInterval(() => setNowMs(Date.now()), 1000); return () => clearInterval(t); }, []);
  if (status !== 'pending') return <span className="font-label text-label-md text-light-on-surface-variant dark:text-dark-on-surface-variant">—</span>;
  const ms = new Date(iso).getTime() - nowMs;
  if (ms <= 0) return <span className="font-label text-label-md text-light-error dark:text-dark-error">Expired</span>;
  const m = Math.floor(ms / 60000); const s = Math.floor((ms % 60000) / 1000);
  return <span className={`font-label text-label-md tabular-nums ${m < 5 ? 'text-light-error dark:text-dark-error' : 'text-[#A16207] dark:text-[#FCD34D]'}`}>{m}m {String(s).padStart(2, '0')}s left</span>;
}

export function AccessDenied({ roles = 'admin', backTo = '/app' }) {
  return <Page>
    <div className="card mx-auto mt-8 flex max-w-xl flex-col items-center gap-3 px-6 py-14 text-center">
      <span className="flex h-14 w-14 items-center justify-center rounded-2xl bg-[#FEE2E2] text-[#B91C1C] dark:bg-[#3A1010] dark:text-[#FCA5A5]"><ShieldAlert size={26} /></span>
      <h1 className="font-display text-[26px] font-semibold tracking-[-.4px]">This page is outside your role</h1>
      <p className="text-body-md text-light-on-surface-variant dark:text-dark-on-surface-variant">Your role cannot open this screen. Server-side RBAC enforces the same boundary even if the URL is typed directly. Required role: <b className="font-mono text-[12px]">{roles}</b>.</p>
      <Link to={backTo} className="btn-dark mt-2"><LockKeyhole size={16} />Back to overview</Link>
    </div>
  </Page>;
}

export function useLoad(fn, deps = [], refreshMs = 0) {
  const [data, setData] = useState(null); const [err, setErr] = useState(null); const [loading, setLoading] = useState(true);
  // Keep the latest loader in a ref so polling always uses the current closure.
  const fnRef = useRef(fn); fnRef.current = fn;
  const hasDataRef = useRef(false);
  const reload = useCallback(() => {
    if (!hasDataRef.current) setLoading(true);
    Promise.resolve()
      .then(() => fnRef.current())
      .then((d) => { hasDataRef.current = true; setData(d); setErr(null); })
      .catch(setErr)
      .finally(() => setLoading(false));
  }, []);
  useEffect(reload, deps); // eslint-disable-line react-hooks/exhaustive-deps
  // Optional background refresh when a caller explicitly passes refreshMs > 0.
  useEffect(() => { if (!refreshMs || refreshMs <= 0) return undefined; const t = setInterval(reload, refreshMs); return () => clearInterval(t); }, [refreshMs, reload]);
  return { data, err, loading, reload, setData };
}
