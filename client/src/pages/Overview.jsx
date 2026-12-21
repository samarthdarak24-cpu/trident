import { useMemo, useState } from 'react';
import { Link } from 'react-router-dom';
import { motion } from 'framer-motion';
import {
  ShieldCheck, CheckCircle2, Ban, Hourglass, ArrowRight, ArrowUpRight, Search,
  ChevronRight, Eye, Bot, Sparkles, FlaskConical, Scale, ScrollText, FileBarChart,
  CalendarDays, Activity, Clock3, SearchX, Wrench,
} from 'lucide-react';
import { api, fmtDate } from '../lib/api';
import { useAuth } from '../context/AuthContext';
import { Page, Loading, ErrorBox, DecisionBadge, useLoad, fadeUp, CountUp } from '../components/ui';

const ROLE_LINE = {
  admin: 'You manage the agents, tools and policies behind it.',
  analyst: 'Read-only view — investigate any decision and export evidence.',
  approver: 'Sensitive actions wait for your decision before they run.',
};
const ROLE_CHIP = { admin: 'Security Admin', analyst: 'GRC Analyst', approver: 'Approver' };
const FILTERS = [['ALL', 'All'], ['ALLOW', 'Allowed'], ['DENY', 'Blocked'], ['REQUIRE_APPROVAL', 'Needs approval']];
const STEPS = [
  { n: 1, icon: Bot, title: 'An agent asks', desc: 'A bot requests a tool, like reading a ticket or exporting records.', wrap: 'bg-[#FFF3EE] dark:bg-[#2A1610]', chip: 'bg-[#FFE1D6] text-[#C4421B] dark:bg-[#3B1409] dark:text-[#FFB199]' },
  { n: 2, icon: ShieldCheck, title: 'AIGuard checks', desc: 'Your policies run server-side — agent, tool, arguments and risk.', wrap: 'bg-[#F0FAFF] dark:bg-[#0E1E26]', chip: 'bg-[#DDF4FB] text-[#0F766E] dark:bg-[#0B2F3B] dark:text-[#77D1FF]' },
  { n: 3, icon: CheckCircle2, title: 'You get a decision', desc: 'Allowed, blocked, or paused for a human. Nothing slips through.', wrap: 'bg-[#F2FBF5] dark:bg-[#0E2016]', chip: 'bg-[#DCFCE7] text-[#15803D] dark:bg-[#0D2A19] dark:text-[#86EFAC]' },
];
const AGENT_TONES = [
  'bg-[#FFEDE8] text-[#C4421B] dark:bg-[#3B1409] dark:text-[#FFB199]',
  'bg-[#DDF4FB] text-[#0F766E] dark:bg-[#0B2F3B] dark:text-[#77D1FF]',
  'bg-[#FDF1D9] text-[#9A5B10] dark:bg-[#3A2A0C] dark:text-[#FCD34D]',
  'bg-[#DCFCE7] text-[#15803D] dark:bg-[#0D2A19] dark:text-[#86EFAC]',
];
const QUICK_BY_ROLE = {
  admin: [
    { to: '/app/gateway', icon: FlaskConical, title: 'Test an action', desc: 'Run a safe demo through the gateway.', chip: 'bg-[#FFEDE8] text-[#C4421B] dark:bg-[#3B1409] dark:text-[#FFB199]' },
    { to: '/app/policies', icon: Scale, title: 'Review policies', desc: 'See the rules behind every decision.', chip: 'bg-[#DDF4FB] text-[#0F766E] dark:bg-[#0B2F3B] dark:text-[#77D1FF]' },
    { to: '/app/audit', icon: ScrollText, title: 'Audit trail', desc: 'Verify the tamper-evident log.', chip: 'bg-[#FDF1D9] text-[#9A5B10] dark:bg-[#3A2A0C] dark:text-[#FCD34D]' },
    { to: '/app/reports', icon: FileBarChart, title: 'Export report', desc: 'Download evidence as JSON or CSV.', chip: 'bg-[#DCFCE7] text-[#15803D] dark:bg-[#0D2A19] dark:text-[#86EFAC]' },
  ],
  analyst: [
    { to: '/app/audit', icon: ScrollText, title: 'Verify audit chain', desc: 'Inspect & verify tamper-evident logs.', chip: 'bg-[#FDF1D9] text-[#9A5B10] dark:bg-[#3A2A0C] dark:text-[#FCD34D]' },
    { to: '/app/tests', icon: FlaskConical, title: 'Security Test Lab', desc: 'Run 13 automated security scenarios.', chip: 'bg-[#FFEDE8] text-[#C4421B] dark:bg-[#3B1409] dark:text-[#FFB199]' },
    { to: '/app/reports', icon: FileBarChart, title: 'Export evidence', desc: 'Download compliance JSON or CSV.', chip: 'bg-[#DCFCE7] text-[#15803D] dark:bg-[#0D2A19] dark:text-[#86EFAC]' },
    { to: '/app/policies', icon: Scale, title: 'Inspect policies', desc: 'Review active rules (read-only).', chip: 'bg-[#DDF4FB] text-[#0F766E] dark:bg-[#0B2F3B] dark:text-[#77D1FF]' },
  ],
  approver: [
    { to: '/app/approvals', icon: Hourglass, title: 'Review approvals', desc: 'Approve or reject paused actions.', chip: 'bg-[#FDF1D9] text-[#9A5B10] dark:bg-[#3A2A0C] dark:text-[#FCD34D]' },
    { to: '/app/audit', icon: ScrollText, title: 'Decision history', desc: 'Inspect past approval audit events.', chip: 'bg-[#DCFCE7] text-[#15803D] dark:bg-[#0D2A19] dark:text-[#86EFAC]' },
    { to: '/app/policies', icon: Scale, title: 'View policies', desc: 'Check why actions pause for review.', chip: 'bg-[#DDF4FB] text-[#0F766E] dark:bg-[#0B2F3B] dark:text-[#77D1FF]' },
    { to: '/app/agents', icon: Bot, title: 'View AI agents', desc: 'See which agents request tools.', chip: 'bg-[#FFEDE8] text-[#C4421B] dark:bg-[#3B1409] dark:text-[#FFB199]' },
  ],
};

function prettyReason(code) {
  const t = String(code || '').replaceAll('_', ' ').toLowerCase();
  return t ? t.charAt(0).toUpperCase() + t.slice(1) : '—';
}

function Sparkline({ values = [], stroke = '#C4421B', id = 'spark' }) {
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

function FloatCard({ icon: Icon, label, value, tone, className = '', delay = '0s' }) {
  return (
    <div className={`float-slow absolute z-10 flex items-center gap-2 rounded-2xl border border-white/80 bg-white/90 px-2.5 py-1.5 shadow-[0_14px_34px_-16px_rgba(16,24,40,.35)] backdrop-blur dark:border-dark-outline-variant dark:bg-dark-surface-container-lowest/95 ${className}`} style={{ animationDelay: delay }}>
      <span className={`flex h-7 w-7 shrink-0 items-center justify-center rounded-xl ${tone}`}><Icon size={15} /></span>
      <span className="leading-tight">
        <span className="block text-[9px] font-label uppercase tracking-[.08em] text-light-on-surface-variant dark:text-dark-on-surface-variant">{label}</span>
        <span className="block whitespace-nowrap font-label text-label-sm text-light-on-surface dark:text-dark-on-surface">{value}</span>
      </span>
    </div>
  );
}

function GatewayOrbit({ agents, policies, events, pending }) {
  return (
    <div className="relative mx-auto hidden h-[270px] w-full max-w-[400px] lg:block" aria-hidden="true">
      <svg className="absolute inset-0 h-full w-full" viewBox="0 0 360 270" fill="none">
        <defs>
          <linearGradient id="orbitLine" x1="0" y1="0" x2="1" y2="1">
            <stop offset="0" stopColor="#E55A31" stopOpacity=".55" />
            <stop offset="1" stopColor="#0F766E" stopOpacity=".55" />
          </linearGradient>
        </defs>
        <circle cx="180" cy="135" r="82" stroke="#E55A31" strokeOpacity=".22" strokeWidth="1.5" strokeDasharray="4 8" className="flow-dash" />
        <circle cx="180" cy="135" r="116" stroke="#0F766E" strokeOpacity=".14" strokeWidth="1.5" strokeDasharray="2 10" />
        <path d="M180 135 L74 62 M180 135 L286 58 M180 135 L78 208 M180 135 L284 210" stroke="url(#orbitLine)" strokeWidth="1.5" strokeDasharray="4 6" className="flow-dash" />
      </svg>

      <div className="absolute left-1/2 top-1/2 h-[188px] w-[188px] -translate-x-1/2 -translate-y-1/2">
        <motion.div className="h-full w-full" animate={{ rotate: 360 }} transition={{ duration: 26, repeat: Infinity, ease: 'linear' }}>
          <span className="absolute left-1/2 top-0 h-2.5 w-2.5 -translate-x-1/2 rounded-full bg-[#E55A31] shadow-[0_0_0_5px_rgba(229,90,49,.14)]" />
          <span className="absolute bottom-2 right-3 h-2 w-2 rounded-full bg-[#0F766E] shadow-[0_0_0_4px_rgba(15,118,110,.16)]" />
        </motion.div>
      </div>

      <div className="absolute left-1/2 top-1/2 -translate-x-1/2 -translate-y-1/2">
        <span className="ring-pulse absolute inset-0 rounded-[32px] bg-[#E55A31]/25" />
        <div className="relative flex h-24 w-24 items-center justify-center rounded-[30px] bg-gradient-to-br from-[#F1754C] via-[#E55A31] to-[#B93713] text-white shadow-[0_22px_45px_-15px_rgba(196,66,27,.55)] ring-1 ring-white/30">
          <ShieldCheck size={44} strokeWidth={1.7} />
        </div>
        <span className="absolute -bottom-4 left-1/2 flex -translate-x-1/2 items-center gap-1.5 whitespace-nowrap rounded-full border border-emerald-200 bg-white px-2.5 py-1 text-[10px] font-label text-emerald-700 shadow-sm dark:border-emerald-800/60 dark:bg-dark-surface-container-lowest dark:text-emerald-300">
          <span className="h-1.5 w-1.5 animate-pulse rounded-full bg-emerald-500" /> Gateway online
        </span>
      </div>

      <FloatCard className="left-0 top-3" icon={Bot} label="AI agents" value={`${agents} active`} tone="bg-[#DDF4FB] text-[#0F766E] dark:bg-[#0B2F3B] dark:text-[#77D1FF]" />
      <FloatCard className="right-0 top-1" icon={Scale} label="Policies" value={`${policies} enforcing`} tone="bg-[#FFEDE8] text-[#C4421B] dark:bg-[#3B1409] dark:text-[#FFB199]" delay="1.2s" />
      <FloatCard className="left-0 bottom-1" icon={ScrollText} label="Audit log" value={`${events} events`} tone="bg-[#FDF1D9] text-[#9A5B10] dark:bg-[#3A2A0C] dark:text-[#FCD34D]" delay="2.1s" />
      <FloatCard className="right-0 bottom-0" icon={Clock3} label="Approvals" value={`${pending} waiting`} tone="bg-[#DCFCE7] text-[#15803D] dark:bg-[#0D2A19] dark:text-[#86EFAC]" delay=".7s" />
    </div>
  );
}

function TrendChart({ data }) {
  const [active, setActive] = useState(Math.max(0, data.length - 1));
  const max = Math.max(20, ...data.map((d) => d.profit + d.loss));
  const niceMax = Math.ceil(max / 20) * 20;
  const W = 620; const H = 236; const left = 38; const right = 10; const top = 16; const bottom = 30;
  const innerW = W - left - right;
  const innerH = H - top - bottom;
  const slot = innerW / data.length;
  const bw = Math.min(30, slot * 0.5);
  const baseY = top + innerH;
  const activeD = data[active] || data[0];
  const activeDenied = Math.max(0, activeD.loss - activeD.approval);
  const totalAllowed = data.reduce((a, d) => a + d.profit, 0);
  const totalReview = data.reduce((a, d) => a + d.approval, 0);
  const totalDenied = data.reduce((a, d) => a + Math.max(0, d.loss - d.approval), 0);

  return (
    <div className="flex flex-col gap-3">
      <div className="flex flex-wrap items-center gap-x-4 gap-y-1.5 text-label-sm text-light-on-surface-variant dark:text-dark-on-surface-variant">
        <span className="inline-flex items-center gap-1.5"><span className="h-2.5 w-2.5 rounded-sm bg-gradient-to-b from-[#FFA07A] to-[#C4421B]" />Allowed <b className="tabular-nums text-light-on-surface dark:text-dark-on-surface">{totalAllowed}</b></span>
        <span className="inline-flex items-center gap-1.5"><span className="h-2.5 w-2.5 rounded-sm bg-gradient-to-b from-[#FCD34D] to-[#B45309]" />Paused <b className="tabular-nums text-light-on-surface dark:text-dark-on-surface">{totalReview}</b></span>
        <span className="inline-flex items-center gap-1.5"><span className="h-2.5 w-2.5 rounded-sm bg-gradient-to-b from-[#F87171] to-[#991B1B]" />Blocked <b className="tabular-nums text-light-on-surface dark:text-dark-on-surface">{totalDenied}</b></span>
      </div>

      <svg viewBox={`0 0 ${W} ${H}`} className="w-full overflow-visible" role="img" aria-label={`Monthly decisions. ${activeD.month}: ${activeD.profit} allowed, ${activeD.approval} paused, ${activeDenied} blocked.`}>
        <defs>
          <linearGradient id="allowGrad" x1="0" y1="1" x2="0" y2="0"><stop offset="0" stopColor="#C4421B" /><stop offset="1" stopColor="#FFA07A" /></linearGradient>
          <linearGradient id="reviewGrad" x1="0" y1="1" x2="0" y2="0"><stop offset="0" stopColor="#B45309" /><stop offset="1" stopColor="#FCD34D" /></linearGradient>
          <linearGradient id="denyGrad" x1="0" y1="1" x2="0" y2="0"><stop offset="0" stopColor="#991B1B" /><stop offset="1" stopColor="#F87171" /></linearGradient>
        </defs>
        {[0, 0.25, 0.5, 0.75, 1].map((f) => {
          const y = top + (1 - f) * innerH;
          return (
            <g key={f}>
              <line x1={left} x2={W - right} y1={y} y2={y} strokeWidth="1" strokeDasharray="3 4" className="stroke-light-outline-variant dark:stroke-dark-outline-variant" />
              <text x={left - 8} y={y + 3.5} textAnchor="end" fontSize="9.5" className="fill-light-on-surface-variant dark:fill-dark-on-surface-variant">{Math.round(niceMax * f)}</text>
            </g>
          );
        })}
        {data.map((d, i) => {
          const x = left + i * slot + (slot - bw) / 2;
          const allowedH = (d.profit / niceMax) * innerH;
          const reviewH = (d.approval / niceMax) * innerH;
          const deniedH = (Math.max(0, d.loss - d.approval) / niceMax) * innerH;
          const yAllowed = baseY - allowedH;
          const yReview = yAllowed - reviewH;
          const yDenied = yReview - deniedH;
          return (
            <g key={d.month} tabIndex={0} onMouseEnter={() => setActive(i)} onFocus={() => setActive(i)} onClick={() => setActive(i)} className="cursor-pointer outline-none" aria-label={`${d.month}: ${d.profit} allowed, ${d.approval} paused, ${Math.max(0, d.loss - d.approval)} blocked`}>
              <rect x={left + i * slot} y={top} width={slot} height={innerH} rx="8" fill={active === i ? 'rgba(229,90,49,.07)' : 'transparent'} />
              <motion.rect initial={{ height: 0, y: baseY }} animate={{ height: allowedH, y: yAllowed }} transition={{ delay: .1 + i * .04, duration: .5, ease: 'easeOut' }} x={x} width={bw} rx="4" fill="url(#allowGrad)" />
              <motion.rect initial={{ height: 0, y: baseY }} animate={{ height: reviewH, y: yReview }} transition={{ delay: .14 + i * .04, duration: .5, ease: 'easeOut' }} x={x} width={bw} rx="2" fill="url(#reviewGrad)" />
              <motion.rect initial={{ height: 0, y: baseY }} animate={{ height: deniedH, y: yDenied }} transition={{ delay: .18 + i * .04, duration: .5, ease: 'easeOut' }} x={x} width={bw} rx="3" fill="url(#denyGrad)" />
              {active === i && <text x={x + bw / 2} y={yDenied - 7} textAnchor="middle" fontSize="10" fontWeight="600" className="fill-light-on-surface dark:fill-dark-on-surface">{d.profit + d.loss}</text>}
              <text x={x + bw / 2} y={H - 9} textAnchor="middle" fontSize="9.5" className="fill-light-on-surface-variant dark:fill-dark-on-surface-variant">{d.month}</text>
            </g>
          );
        })}
      </svg>

      <div className="flex flex-wrap items-center gap-x-4 gap-y-1 rounded-xl bg-light-surface-container-low px-3.5 py-2.5 text-body-sm dark:bg-dark-surface-container-low" aria-live="polite">
        <span className="font-label text-label-md text-light-on-surface dark:text-dark-on-surface">{activeD.month} · {activeD.profit + activeD.loss} actions</span>
        <span className="text-[#C4421B] dark:text-[#FF8B6A]">{activeD.profit} allowed</span>
        <span className="text-[#A16207] dark:text-[#FCD34D]">{activeD.approval} paused</span>
        <span className="text-[#B91C1C] dark:text-[#FCA5A5]">{activeDenied} blocked</span>
        <span className="ml-auto hidden text-label-sm text-light-on-surface-variant dark:text-dark-on-surface-variant sm:inline">Hover or tap a month</span>
      </div>
    </div>
  );
}

function DecisionDonut({ allowed, review, denied, pending }) {
  const size = 168; const stroke = 17; const r = (size - stroke) / 2; const c = 2 * Math.PI * r;
  const total = allowed + review + denied;
  const segs = [
    { label: 'Allowed', value: allowed, color: '#22C55E' },
    { label: 'Paused by policy', value: review, color: '#F59E0B' },
    { label: 'Denied', value: denied, color: '#EF4444' },
  ];
  let offset = 0;
  return (
    <div className="flex flex-1 flex-col items-center justify-center gap-4">
      <div className="relative">
        <svg width={size} height={size} viewBox={`0 0 ${size} ${size}`} className="-rotate-90" role="img" aria-label={`${allowed} allowed, ${review} paused, ${denied} denied`}>
          <circle cx={size / 2} cy={size / 2} r={r} fill="none" strokeWidth={stroke} className="stroke-light-surface-container dark:stroke-dark-surface-container" />
          {segs.map((sg) => {
            const len = total ? (sg.value / total) * c : 0;
            const draw = Math.max(0, len - 4);
            const circle = (
              <motion.circle key={sg.label} cx={size / 2} cy={size / 2} r={r} fill="none" stroke={sg.color} strokeWidth={stroke} strokeLinecap="round"
                initial={{ strokeDasharray: `0 ${c}` }} animate={{ strokeDasharray: `${draw} ${c - draw}` }} transition={{ duration: 1, delay: .15 }}
                strokeDashoffset={-offset} />
            );
            offset += len;
            return circle;
          })}
        </svg>
        <div className="absolute inset-0 flex flex-col items-center justify-center">
          <span className="font-display text-[28px] font-semibold leading-none tabular-nums"><CountUp value={total} immediate /></span>
          <span className="mt-1 text-label-sm text-light-on-surface-variant dark:text-dark-on-surface-variant">decisions</span>
        </div>
      </div>
      <div className="flex w-full flex-col gap-2.5">
        {segs.map((sg) => (
          <div key={sg.label} className="flex items-center gap-2.5">
            <span className="h-2.5 w-2.5 shrink-0 rounded-full" style={{ background: sg.color }} />
            <span className="flex-1 text-body-sm text-light-on-surface-variant dark:text-dark-on-surface-variant">{sg.label}</span>
            <span className="font-label text-label-md tabular-nums">{sg.value}</span>
            <span className="w-9 text-right text-label-sm tabular-nums text-light-on-surface-variant dark:text-dark-on-surface-variant">{total ? Math.round((sg.value / total) * 100) : 0}%</span>
          </div>
        ))}
      </div>
      <p className="text-body-sm text-light-on-surface-variant dark:text-dark-on-surface-variant">
        {pending > 0 ? <><b className="text-light-on-surface dark:text-dark-on-surface">{pending}</b> waiting for approval now. <Link to="/app/approvals" className="font-label text-light-primary hover:underline">Review →</Link></> : 'No approvals waiting right now.'}
      </p>
    </div>
  );
}

export default function Overview() {
  const { user } = useAuth();
  const role = user?.role || 'admin';
  const { data, err, loading, reload } = useLoad(() => Promise.all([
    api.summary(), api.trends(), api.agents(), api.requests(), api.approvals(), api.policies(),
  ]).then(([summary, trends, agents, reqs, approvals, policies]) => ({ summary, trends, agents, reqs: reqs.items || [], approvals, policies })));
  const [q, setQ] = useState('');
  const [filter, setFilter] = useState('ALL');
  const hour = new Date().getHours();
  const greet = hour < 12 ? 'Good morning' : hour < 18 ? 'Good afternoon' : 'Good evening';
  const today = new Date().toLocaleDateString([], { weekday: 'long', day: 'numeric', month: 'long' });
  const reqs = data?.reqs || [];
  const acts = useMemo(() => reqs.filter((r) => (filter === 'ALL' || r.decision === filter) && JSON.stringify(r).toLowerCase().includes(q.toLowerCase())).slice(0, 8), [reqs, q, filter]);
  const filterCounts = useMemo(() => ({ ALL: reqs.length, ALLOW: reqs.filter((r) => r.decision === 'ALLOW').length, DENY: reqs.filter((r) => r.decision === 'DENY').length, REQUIRE_APPROVAL: reqs.filter((r) => r.decision === 'REQUIRE_APPROVAL').length }), [reqs]);

  if (loading && !data) return <Page><Loading text="Getting your security overview ready…" /></Page>;
  if (err) return <Page><ErrorBox e={err} onRetry={reload} /></Page>;

  const summary = data.summary;
  const pending = summary.pendingApprovals;
  const pendingList = data.approvals.filter((a) => a.status === 'pending');
  const activePolicies = data.policies.filter((p) => p.is_enabled !== false).length;
  const paused = Math.max(0, summary.evaluated - summary.allowed - summary.denied);
  const firstName = (user?.display_name || 'there').split(' ')[0];

  const pct = (n) => summary.evaluated ? `${Math.round((n / summary.evaluated) * 100)}% of all` : '0%';
  const kpis = [
    { id: 'evaluated', label: 'Actions checked', value: summary.evaluated, sub: 'Every agent action passes through', meta: 'All time', icon: ShieldCheck, chip: 'bg-gradient-to-br from-[#FFEDE8] to-[#FFD9CC] text-[#C4421B] dark:from-[#3B1409] dark:to-[#521A0B] dark:text-[#FFB199]', color: '#C4421B', spark: data.trends.map((d) => d.profit + d.loss), to: role === 'approver' ? '/app/audit' : '/app/gateway' },
    { id: 'allowed', label: 'Allowed safely', value: summary.allowed, sub: 'Completed through the gateway', meta: pct(summary.allowed), icon: CheckCircle2, chip: 'bg-gradient-to-br from-[#DCFCE7] to-[#BBF7D0] text-[#15803D] dark:from-[#0D2A19] dark:to-[#123B22] dark:text-[#86EFAC]', color: '#15803D', spark: data.trends.map((d) => d.profit), to: role === 'approver' ? '/app/audit' : '/app/gateway' },
    { id: 'denied', label: 'Blocked', value: summary.denied, sub: 'Stopped before the tool ran', meta: pct(summary.denied), icon: Ban, chip: 'bg-gradient-to-br from-[#FEE2E2] to-[#FECACA] text-[#B91C1C] dark:from-[#3A1010] dark:to-[#4C1414] dark:text-[#FCA5A5]', color: '#DC2626', spark: data.trends.map((d) => Math.max(0, d.loss - d.approval)), to: '/app/audit' },
    { id: 'pending', label: 'Waiting approval', value: pending, sub: pending > 0 ? 'A human must decide first' : 'Nothing is waiting right now', meta: pending > 0 ? 'Needs you' : 'Clear', icon: Hourglass, chip: 'bg-gradient-to-br from-[#FEF9C3] to-[#FEF08A] text-[#A16207] dark:from-[#33270A] dark:to-[#44360C] dark:text-[#FDE047]', color: '#D97706', spark: data.trends.map((d) => d.approval), to: role === 'analyst' ? '/app/audit' : '/app/approvals' },
  ];

  const pendingLine = pending > 0
    ? <><b className="text-light-on-surface dark:text-dark-on-surface">{pending} action{pending === 1 ? ' is' : 's are'} waiting for approval</b> — nothing runs until a human decides.</>
    : <>Nothing is waiting right now — every action has already been decided.</>;

  const primaryTo = role === 'approver' ? '/app/approvals' : role === 'analyst' ? '/app/audit' : '/app/gateway';
  const primaryLabel = role === 'approver' ? `Review approvals${pending > 0 ? ` (${pending})` : ''}` : role === 'analyst' ? 'Verify audit trail' : 'Open gateway';
  const quickLinks = QUICK_BY_ROLE[role] || QUICK_BY_ROLE.admin;

  return (<Page>
    {/* Welcome hero */}
    <motion.section {...fadeUp} className="relative overflow-hidden rounded-2xl border border-light-outline-variant bg-gradient-to-br from-[#FFF7F2] via-white to-[#F0FAFF] shadow-[0_24px_70px_-42px_rgba(196,66,27,.4)] dark:border-dark-outline-variant dark:from-[#1C1411] dark:via-[#161619] dark:to-[#0E1A20]">
      <div aria-hidden className="pointer-events-none absolute -left-20 -top-24 h-64 w-64 rounded-full bg-[#FFD9CC] opacity-60 blur-3xl drift-a dark:bg-[#7C2D12] dark:opacity-25" />
      <div aria-hidden className="pointer-events-none absolute -bottom-24 right-4 h-64 w-64 rounded-full bg-[#C9F0FF] opacity-50 blur-3xl drift-b dark:bg-[#0E4A5C] dark:opacity-30" />
      <div aria-hidden className="pointer-events-none absolute right-1/3 top-0 h-40 w-40 rounded-full bg-[#E9DDFF] opacity-40 blur-3xl dark:bg-[#4C1D95] dark:opacity-20" />
      <div className="relative grid items-center gap-6 p-6 sm:p-8 lg:grid-cols-[1.1fr_.9fr]">
        <div>
          <div className="flex flex-wrap items-center gap-2">
            <span className="chip border border-emerald-200 bg-emerald-50 text-emerald-700 dark:border-emerald-800/60 dark:bg-emerald-950/40 dark:text-emerald-300"><span className="h-1.5 w-1.5 animate-pulse rounded-full bg-emerald-500" />Gateway active</span>
            <span className="chip border border-light-outline-variant bg-white/70 text-light-on-surface-variant dark:border-dark-outline-variant dark:bg-dark-surface-container-lowest/60 dark:text-dark-on-surface-variant"><CalendarDays size={12} />{today}</span>
            <span className="chip bg-[#FFEDE8] text-[#C4421B] dark:bg-[#3B1409] dark:text-[#FFB199]">{ROLE_CHIP[role] || role}</span>
          </div>
          <h1 className="mt-4 font-display text-[30px] font-semibold leading-[1.08] tracking-[-.8px] text-light-on-surface dark:text-dark-on-surface sm:text-[38px]">{greet}, {firstName}</h1>
          <p className="mt-3 max-w-xl text-body-md text-light-on-surface-variant dark:text-dark-on-surface-variant">
            {pendingLine} <span className="text-light-on-surface-variant/80 dark:text-dark-on-surface-variant/80">{ROLE_LINE[role]}</span>
          </p>
          <div className="mt-5 flex flex-wrap items-center gap-2.5">
            <Link to={primaryTo} className="btn-dark">
              {role === 'approver' ? <Hourglass size={17} /> : <ShieldCheck size={17} />}
              {primaryLabel}
              <ArrowRight size={16} />
            </Link>
            <a href="#how-it-works" className="btn-ghost"><Sparkles size={16} />See how it works</a>
          </div>
          <div className="mt-6 flex flex-wrap items-center gap-x-5 gap-y-2 text-body-sm text-light-on-surface-variant dark:text-dark-on-surface-variant">
            <span className="flex items-center gap-1.5"><Bot size={14} className="text-[#0F766E] dark:text-[#77D1FF]" /><b className="text-light-on-surface dark:text-dark-on-surface">{summary.activeAgents}</b> active agents</span>
            <span className="hidden h-3 w-px bg-light-outline-variant dark:bg-dark-outline-variant sm:block" />
            <span className="flex items-center gap-1.5"><Scale size={14} className="text-[#C4421B] dark:text-[#FF8B6A]" /><b className="text-light-on-surface dark:text-dark-on-surface">{activePolicies}</b> policies enforcing</span>
            <span className="hidden h-3 w-px bg-light-outline-variant dark:bg-dark-outline-variant sm:block" />
            <span className="flex items-center gap-1.5"><ScrollText size={14} className="text-[#9A5B10] dark:text-[#FCD34D]" /><b className="text-light-on-surface dark:text-dark-on-surface">{summary.auditEvents}</b> audit events</span>
          </div>
        </div>
        <GatewayOrbit agents={summary.activeAgents} policies={activePolicies} events={summary.auditEvents} pending={pending} />
      </div>
    </motion.section>

    {/* First-time explainer */}
    <motion.section id="how-it-works" {...fadeUp} transition={{ delay: .04 }} className="card scroll-mt-6 overflow-hidden">
      <div className="flex flex-wrap items-center justify-between gap-2 border-b border-light-outline-variant px-5 py-3.5 dark:border-dark-outline-variant">
        <h2 className="flex items-center gap-2 font-title text-title-md"><Sparkles size={16} className="text-light-primary" />New here? How AIGuard works</h2>
        <Link to={primaryTo} className="inline-flex items-center gap-1.5 font-label text-label-md text-light-primary transition-all hover:gap-2.5">{role === 'approver' ? 'Open approval centre' : role === 'analyst' ? 'Inspect audit trail' : 'Try a live demo'} <ArrowRight size={14} /></Link>
      </div>
      <div className="grid gap-3 p-4 md:grid-cols-3">
        {STEPS.map((s) => (
          <div key={s.n} className={`group flex items-start gap-3 rounded-xl p-3.5 transition-colors ${s.wrap}`}>
            <span className={`relative flex h-10 w-10 shrink-0 items-center justify-center rounded-xl ${s.chip}`}>
              <s.icon size={18} />
              <span className="absolute -right-1 -top-1 flex h-4 w-4 items-center justify-center rounded-full bg-white text-[9px] font-bold text-light-on-surface shadow dark:bg-dark-surface-container-lowest dark:text-dark-on-surface">{s.n}</span>
            </span>
            <div>
              <p className="font-label text-label-lg text-light-on-surface dark:text-dark-on-surface">{s.title}</p>
              <p className="mt-0.5 text-body-sm text-light-on-surface-variant dark:text-dark-on-surface-variant">{s.desc}</p>
            </div>
          </div>
        ))}
      </div>
    </motion.section>

    {/* KPI cards */}
    <div className="grid grid-cols-2 gap-4 xl:grid-cols-4">
      {kpis.map((k, i) => (
        <motion.div key={k.id} {...fadeUp} transition={{ delay: .05 + i * .04 }}>
          <Link to={k.to} className="card card-shine group relative flex h-full flex-col gap-3 overflow-hidden p-5 transition duration-200 hover:-translate-y-1 hover:border-light-primary/30">
            <span aria-hidden className="pointer-events-none absolute -right-10 -top-10 h-28 w-28 rounded-full opacity-[.13] blur-2xl" style={{ background: k.color }} />
            <span className="flex items-start justify-between gap-2">
              <span className={`flex h-11 w-11 items-center justify-center rounded-2xl ${k.chip}`}><k.icon size={20} /></span>
              <span className="chip bg-light-surface-container-low text-light-on-surface-variant dark:bg-dark-surface-container dark:text-dark-on-surface-variant">{k.meta}</span>
            </span>
            <span className="font-display text-[34px] font-semibold leading-none tabular-nums text-light-on-surface dark:text-dark-on-surface"><CountUp value={k.value} immediate /></span>
            <span>
              <span className="block font-label text-label-lg text-light-on-surface dark:text-dark-on-surface">{k.label}</span>
              <span className="mt-0.5 block text-body-sm text-light-on-surface-variant dark:text-dark-on-surface-variant">{k.sub}</span>
            </span>
            <span className="mt-auto block pt-1"><Sparkline values={k.spark} stroke={k.color} id={`spark-${k.id}`} /></span>
            <ArrowUpRight size={15} className="absolute bottom-5 right-4 text-light-on-surface-variant opacity-0 transition group-hover:opacity-100 dark:text-dark-on-surface-variant" />
          </Link>
        </motion.div>
      ))}
    </div>

    {/* Chart + mix */}
    <div className="grid grid-cols-1 items-stretch gap-4 lg:grid-cols-12">
      <motion.article {...fadeUp} transition={{ delay: .08 }} className="card flex min-w-0 flex-col gap-4 p-card-pad lg:col-span-8">
        <header className="flex flex-wrap items-start justify-between gap-3">
          <div>
            <h2 className="font-title text-title-lg">Actions over time</h2>
            <p className="mt-0.5 text-body-sm text-light-on-surface-variant dark:text-dark-on-surface-variant">Allowed, paused and blocked, month by month.</p>
          </div>
          <span className="chip bg-light-surface-container-low text-light-on-surface-variant dark:bg-dark-surface-container dark:text-dark-on-surface-variant"><Activity size={13} />8 months</span>
        </header>
        <TrendChart data={data.trends} />
        <p className="flex items-center gap-1.5 text-body-sm text-light-on-surface-variant dark:text-dark-on-surface-variant"><Eye size={13} />Seeded demo history plus live gateway decisions.</p>
      </motion.article>

      <motion.article {...fadeUp} transition={{ delay: .12 }} className="card flex min-w-0 flex-col gap-4 p-card-pad lg:col-span-4">
        <header>
          <h2 className="font-title text-title-lg">Decision mix</h2>
          <p className="mt-0.5 text-body-sm text-light-on-surface-variant dark:text-dark-on-surface-variant">Where all recorded actions landed.</p>
        </header>
        <DecisionDonut allowed={summary.allowed} review={paused} denied={summary.denied} pending={pending} />
      </motion.article>
    </div>

    {/* Attention + agents */}
    <div className="grid grid-cols-1 items-start gap-4 lg:grid-cols-12">
      <motion.article {...fadeUp} transition={{ delay: .1 }} className={`flex min-w-0 flex-col gap-4 rounded-2xl border p-5 lg:col-span-5 ${pending > 0 ? 'border-amber-200 bg-gradient-to-br from-amber-50 to-white dark:border-amber-800/50 dark:from-amber-950/30 dark:to-dark-surface-container-lowest' : 'border-emerald-200 bg-gradient-to-br from-emerald-50 to-white dark:border-emerald-800/50 dark:from-emerald-950/25 dark:to-dark-surface-container-lowest'}`}>
        <header className="flex items-center gap-3">
          <span className={`flex h-11 w-11 shrink-0 items-center justify-center rounded-2xl ${pending > 0 ? 'bg-[#FEF3C7] text-[#B45309] dark:bg-[#3B2A0A] dark:text-[#FCD34D]' : 'bg-[#DCFCE7] text-[#15803D] dark:bg-[#0D2A19] dark:text-[#86EFAC]'}`}>
            {pending > 0 ? <Hourglass size={20} /> : <CheckCircle2 size={20} />}
          </span>
          <div>
            <h2 className="font-title text-title-lg">{pending > 0 ? 'Needs your decision' : 'You are all caught up'}</h2>
            <p className="text-body-sm text-light-on-surface-variant dark:text-dark-on-surface-variant">{pending > 0 ? 'Nothing runs until a human approves the exact action.' : 'No action is paused waiting for approval.'}</p>
          </div>
        </header>

        {pending > 0 ? <>
          <div className="flex flex-col gap-2">
            {pendingList.slice(0, 2).map((a) => (
              <div key={a.id} className="flex items-center gap-3 rounded-xl border border-amber-200/80 bg-white/80 p-3 dark:border-amber-800/40 dark:bg-dark-surface-container-lowest/70">
                <span className="flex h-9 w-9 shrink-0 items-center justify-center rounded-xl bg-[#FFEDE8] text-[#C4421B] dark:bg-[#3B1409] dark:text-[#FFB199]"><Bot size={17} /></span>
                <div className="min-w-0 flex-1">
                  <p className="truncate font-label text-label-md">{a.agent_name}</p>
                  <p className="truncate font-mono text-[11.5px] text-light-on-surface-variant dark:text-dark-on-surface-variant">{a.tool_name}</p>
                </div>
                <Link to="/app/approvals" className="inline-flex shrink-0 items-center gap-1 rounded-full border border-amber-200 bg-white px-2.5 py-1 text-[10px] font-label text-[#A16207] transition hover:border-amber-300 dark:border-amber-800/60 dark:bg-dark-surface-container dark:text-[#FCD34D]">Review <ArrowRight size={11} /></Link>
              </div>
            ))}
            {pendingList.length > 2 && <p className="text-body-sm text-light-on-surface-variant dark:text-dark-on-surface-variant">+{pendingList.length - 2} more waiting</p>}
          </div>
          <Link to="/app/approvals" className="btn-dark w-fit"><Hourglass size={16} />Review {pending} pending <ArrowRight size={15} /></Link>
          <p className="flex items-center gap-1.5 text-body-sm text-light-on-surface-variant dark:text-dark-on-surface-variant"><Clock3 size={13} />Approvals expire automatically if nobody decides.</p>
        </> : <>
          <div className="flex items-center gap-3 rounded-xl border border-emerald-200/80 bg-white/80 p-3 dark:border-emerald-800/40 dark:bg-dark-surface-container-lowest/70">
            <span className="flex h-9 w-9 items-center justify-center rounded-xl bg-[#DCFCE7] text-[#15803D] dark:bg-[#0D2A19] dark:text-[#86EFAC]"><CheckCircle2 size={17} /></span>
            <p className="text-body-sm text-light-on-surface-variant dark:text-dark-on-surface-variant">Every sensitive request has been reviewed. New ones will appear here.</p>
          </div>
          <Link to={primaryTo} className="btn-dark w-fit">{role === 'approver' ? <Hourglass size={16} /> : role === 'analyst' ? <ScrollText size={16} /> : <ShieldCheck size={16} />}{role === 'approver' ? 'Open approval centre' : role === 'analyst' ? 'Inspect audit logs' : 'Open security gateway'} <ArrowRight size={15} /></Link>
        </>}
      </motion.article>

      <motion.article {...fadeUp} transition={{ delay: .14 }} className="card flex min-w-0 flex-col gap-4 p-card-pad lg:col-span-7">
        <header className="flex flex-wrap items-center justify-between gap-2">
          <div>
            <h2 className="font-title text-title-lg">Your AI agents</h2>
            <p className="mt-0.5 text-body-sm text-light-on-surface-variant dark:text-dark-on-surface-variant">Who is connected, and what they are allowed to use.</p>
          </div>
          <span className="chip bg-[#DCFCE7] text-[#15803D] dark:bg-[#0D2A19] dark:text-[#86EFAC]"><span className="h-1.5 w-1.5 rounded-full bg-[#15803D] dark:bg-[#86EFAC]" />{data.agents.filter((a) => a.status === 'active').length} active</span>
        </header>
        <div className="grid gap-3 sm:grid-cols-2">
          {data.agents.map((a, i) => (
            <Link key={a.id} to="/app/agents" className={`group flex flex-col gap-2.5 rounded-xl border border-light-outline-variant p-3.5 transition hover:-translate-y-0.5 hover:border-light-primary/30 hover:shadow-sm dark:border-dark-outline-variant ${a.status === 'active' ? '' : 'opacity-65'}`}>
              <div className="flex items-center gap-3">
                <span className={`flex h-10 w-10 shrink-0 items-center justify-center rounded-xl ${AGENT_TONES[i % AGENT_TONES.length]}`}><Bot size={19} /></span>
                <div className="min-w-0 flex-1">
                  <p className="truncate font-label text-label-lg">{a.name}</p>
                  <p className="truncate text-body-sm text-light-on-surface-variant dark:text-dark-on-surface-variant">{a.description}</p>
                </div>
                <span className={`flex shrink-0 items-center gap-1.5 text-label-sm ${a.status === 'active' ? 'text-[#15803D] dark:text-[#86EFAC]' : 'text-light-on-surface-variant dark:text-dark-on-surface-variant'}`}>
                  <span className={`h-1.5 w-1.5 rounded-full ${a.status === 'active' ? 'bg-[#22C55E]' : 'bg-light-outline dark:bg-dark-outline'}`} />
                  {a.status === 'active' ? 'Active' : 'Disabled'}
                </span>
              </div>
              <div className="flex items-center justify-between gap-2">
                <span className="flex min-w-0 flex-wrap gap-1">
                  {a.tools.slice(0, 2).map((t) => <span key={t} className="chip max-w-[130px] truncate bg-light-surface-container-low font-mono text-[10px] text-light-on-surface-variant dark:bg-dark-surface-container dark:text-dark-on-surface-variant">{t}</span>)}
                  {a.tools.length > 2 && <span className="chip bg-light-surface-container-low text-[10px] text-light-on-surface-variant dark:bg-dark-surface-container dark:text-dark-on-surface-variant">+{a.tools.length - 2}</span>}
                </span>
                <ChevronRight size={15} className="shrink-0 text-light-on-surface-variant transition group-hover:translate-x-0.5 dark:text-dark-on-surface-variant" />
              </div>
            </Link>
          ))}
        </div>
        <Link to="/app/agents" className="inline-flex w-fit items-center gap-1.5 pt-1 font-label text-label-md text-light-primary transition-all hover:gap-2.5">{role === 'admin' ? 'Manage agents' : 'View all agents'} <ArrowRight size={15} /></Link>
      </motion.article>
    </div>

    {/* Quick actions */}
    <motion.section {...fadeUp} transition={{ delay: .16 }} className="flex flex-col gap-3">
      <header>
        <h2 className="font-title text-title-lg">Jump back in</h2>
        <p className="mt-0.5 text-body-sm text-light-on-surface-variant dark:text-dark-on-surface-variant">Shortcuts to the things you do most.</p>
      </header>
      <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
        {quickLinks.map((a) => (
          <Link key={a.to} to={a.to} className="card card-shine group flex items-center gap-3 p-4 transition hover:-translate-y-0.5 hover:border-light-primary/30">
            <span className={`flex h-11 w-11 shrink-0 items-center justify-center rounded-2xl ${a.chip}`}><a.icon size={19} /></span>
            <span className="min-w-0 flex-1">
              <span className="block font-label text-label-lg">{a.title}</span>
              <span className="block text-body-sm text-light-on-surface-variant dark:text-dark-on-surface-variant">{a.desc}</span>
            </span>
            <ArrowUpRight size={16} className="shrink-0 text-light-on-surface-variant opacity-40 transition group-hover:-translate-y-0.5 group-hover:translate-x-0.5 group-hover:opacity-100 dark:text-dark-on-surface-variant" />
          </Link>
        ))}
      </div>
    </motion.section>

    {/* Recent decisions */}
    <motion.article {...fadeUp} transition={{ delay: .2 }} className="card flex flex-col gap-4 p-card-pad">
      <header className="flex flex-col gap-3">
        <div className="flex flex-wrap items-start justify-between gap-3">
          <div>
            <h2 className="font-title text-title-lg">Recent decisions</h2>
            <p className="mt-0.5 text-body-sm text-light-on-surface-variant dark:text-dark-on-surface-variant">The latest actions agents tried — and what AIGuard decided.</p>
          </div>
          <label className="relative flex items-center">
            <Search size={17} className="absolute left-3 text-light-on-surface-variant dark:text-dark-on-surface-variant" />
            <input value={q} onChange={(e) => setQ(e.target.value)} placeholder="Search agent or tool…" className="w-full rounded-full border border-light-outline-variant bg-light-surface-container-low py-2 pl-9 pr-4 text-body-sm focus:outline-none focus:ring-2 focus:ring-light-primary dark:border-dark-outline-variant dark:bg-dark-surface-container-low sm:w-56" />
          </label>
        </div>
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div className="flex items-center gap-1 overflow-x-auto rounded-full border border-light-outline-variant bg-light-surface-container-low p-1 dark:border-dark-outline-variant dark:bg-dark-surface-container-low">
            {FILTERS.map(([value, label]) => (
              <button key={value} onClick={() => setFilter(value)} className={`whitespace-nowrap rounded-full px-3 py-1.5 font-label text-label-md transition ${filter === value ? 'bg-light-secondary text-light-on-secondary shadow-sm dark:bg-dark-secondary dark:text-dark-on-secondary' : 'text-light-on-surface-variant hover:bg-light-surface-container dark:text-dark-on-surface-variant dark:hover:bg-dark-surface-container'}`}>
                {label} <span className="ml-0.5 tabular-nums opacity-60">{filterCounts[value]}</span>
              </button>
            ))}
          </div>
          <span className="text-body-sm text-light-on-surface-variant dark:text-dark-on-surface-variant">Showing {acts.length} latest</span>
        </div>
      </header>

      <div className="w-full overflow-x-auto rounded-lg border border-light-outline-variant dark:border-dark-outline-variant">
        <table className="w-full min-w-[760px] border-collapse text-left">
          <thead className="bg-light-surface-container-low dark:bg-dark-surface-container-low"><tr>
            <th className="lbl">When</th><th className="lbl">Agent</th><th className="lbl">Action requested</th><th className="lbl">Decision</th><th className="lbl">Why</th>
          </tr></thead>
          <tbody className="divide-y divide-light-outline-variant dark:divide-dark-outline-variant">
            {acts.map((r, i) => (
              <tr key={r.id} className="transition hover:bg-light-surface-container-low dark:hover:bg-dark-surface-container-low">
                <td className="cell whitespace-nowrap text-body-sm tabular-nums text-light-on-surface-variant dark:text-dark-on-surface-variant">{fmtDate(r.created_at)}</td>
                <td className="cell">
                  <span className="flex items-center gap-2.5">
                    <span className={`flex h-8 w-8 shrink-0 items-center justify-center rounded-full font-title text-[13px] ${AGENT_TONES[i % AGENT_TONES.length]}`}>{r.agent_name?.[0] || 'A'}</span>
                    <span className="font-label text-label-md">{r.agent_name}</span>
                  </span>
                </td>
                <td className="cell"><span className="inline-flex items-center gap-1.5 font-mono text-[12.5px]"><Wrench size={12} className="text-light-on-surface-variant dark:text-dark-on-surface-variant" />{r.tool_name}</span></td>
                <td className="cell"><DecisionBadge d={r.decision} /></td>
                <td className="cell text-body-sm text-light-on-surface-variant dark:text-dark-on-surface-variant">{prettyReason(r.reason_code)}</td>
              </tr>
            ))}
            {acts.length === 0 && (
              <tr><td colSpan={5} className="px-4 py-10 text-center">
                <span className="mx-auto flex h-11 w-11 items-center justify-center rounded-full bg-light-surface-container text-light-on-surface-variant dark:bg-dark-surface-container dark:text-dark-on-surface-variant"><SearchX size={20} /></span>
                <p className="mt-2 font-label text-label-lg">No decisions match</p>
                <p className="mt-0.5 text-body-sm text-light-on-surface-variant dark:text-dark-on-surface-variant">Try a different search or filter.</p>
              </td></tr>
            )}
          </tbody>
        </table>
      </div>

      <div className="flex flex-wrap items-center justify-between gap-2 text-body-sm text-light-on-surface-variant dark:text-dark-on-surface-variant">
        <span className="flex items-center gap-1.5"><Eye size={14} />Denied actions never ran their tool — the gateway blocks them first.</span>
        <Link to="/app/audit" className="inline-flex items-center gap-1 font-label text-light-primary transition-all hover:gap-2">Open full audit trail <ArrowRight size={14} /></Link>
      </div>
    </motion.article>
  </Page>);
}
