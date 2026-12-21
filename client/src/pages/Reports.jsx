import { useMemo, useState } from 'react';
import { Link } from 'react-router-dom';
import { motion } from 'framer-motion';
import {
  FileBarChart, Download, ShieldCheck, CheckCircle2, Ban, Hourglass, Clock3, Users,
  Wrench, Activity, ArrowRight, FileJson, FileSpreadsheet, RefreshCw, AlertTriangle,
  Timer, Lock, Fingerprint, TrendingUp, CalendarDays, Database,
} from 'lucide-react';
import { api, fmtDate } from '../lib/api';
import { useAuth } from '../context/AuthContext';
import {
  Page, Loading, ErrorBox, PageHeader, StatCard, Panel, Notice, RoleNotice, useLoad,
  fadeUp, CountUp, Empty,
} from '../components/ui';

const fmtMinutes = (m) => m == null ? '—' : m < 60 ? `${m} min` : `${(m / 60).toFixed(1)} h`;
function downloadBlob(content, type, name) {
  const blob = new Blob([content], { type });
  const url = URL.createObjectURL(blob);
  const a = document.createElement('a');
  a.href = url; a.download = name; a.click();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}

function Donut({ allowed = 0, review = 0, denied = 0 }) {
  const total = allowed + review + denied;
  const radius = 42; const c = 2 * Math.PI * radius;
  const parts = [
    { n: allowed, color: '#15803D', label: 'Allowed' },
    { n: review, color: '#D97706', label: 'Approval' },
    { n: denied, color: '#DC2626', label: 'Blocked' },
  ];
  let offset = 0;
  return (
    <div className="flex flex-wrap items-center justify-center gap-5">
      <div className="relative h-44 w-44 shrink-0">
        <svg viewBox="0 0 100 100" className="h-full w-full -rotate-90" role="img" aria-label={`Decision mix: ${allowed} allowed, ${review} approval, ${denied} blocked`}>
          <circle cx="50" cy="50" r={radius} fill="none" stroke="currentColor" strokeWidth="12" className="text-light-surface-container dark:text-dark-surface-container" />
          {parts.map((p) => {
            const len = total ? (p.n / total) * c : 0;
            const el = <motion.circle key={p.label} cx="50" cy="50" r={radius} fill="none" stroke={p.color} strokeWidth="12" strokeLinecap="round"
              initial={{ strokeDasharray: `0 ${c}` }} animate={{ strokeDasharray: `${len} ${c - len}`, strokeDashoffset: -offset }} transition={{ duration: 0.9, ease: 'easeOut' }} />;
            offset += len;
            return el;
          })}
        </svg>
        <div className="absolute inset-0 flex flex-col items-center justify-center">
          <span className="font-display text-[27px] font-semibold leading-none tabular-nums"><CountUp value={total} /></span>
          <span className="mt-1 text-label-sm text-light-on-surface-variant dark:text-dark-on-surface-variant">decisions</span>
        </div>
      </div>
      <div className="flex flex-col gap-2">
        {parts.map((p) => (
          <div key={p.label} className="flex items-center gap-2 text-body-sm">
            <span className="h-2.5 w-2.5 rounded-full" style={{ background: p.color }} />
            <span className="w-20">{p.label}</span>
            <span className="font-label text-label-md tabular-nums">{p.n}</span>
            <span className="text-label-sm tabular-nums text-light-on-surface-variant dark:text-dark-on-surface-variant">{total ? Math.round((p.n / total) * 100) : 0}%</span>
          </div>
        ))}
      </div>
    </div>
  );
}

export default function Reports() {
  const { user } = useAuth();
  const canExport = ['admin', 'analyst'].includes(user?.role);
  const { data, err, loading, reload } = useLoad(() => api.report());
  const [busy, setBusy] = useState('');
  const [msg, setMsg] = useState(null);

  const exportAs = async (format) => {
    setBusy(format); setMsg(null);
    try {
      const r = await api.exportData(format);
      if (format === 'csv') downloadBlob(String(r.raw || ''), 'text/csv;charset=utf-8', 'aiguard-evidence.csv');
      else downloadBlob(JSON.stringify(r, null, 2), 'application/json', 'aiguard-evidence.json');
      setMsg({ type: 'success', text: `${format.toUpperCase()} evidence bundle downloaded. The export is recorded in the audit chain.` });
      reload();
    } catch (e) { setMsg({ type: 'error', text: e.message }); }
    finally { setBusy(''); }
  };

  const agentMax = useMemo(() => Math.max(1, ...(data?.byAgent || []).map((a) => a.calls)), [data]);
  const deniedMax = useMemo(() => Math.max(1, ...(data?.topDeniedTools || []).map((t) => t.denied || t.calls)), [data]);
  const approvalRows = data ? [
    ['pending', 'Pending', '#A16207'], ['consumed', 'Approved & executed', '#15803D'],
    ['rejected', 'Rejected', '#DC2626'], ['expired', 'Expired', '#6B7280'], ['invalidated', 'Invalidated', '#9A5B10'],
  ].filter(([k]) => data.approvals?.[k] != null) : [];

  if (loading && !data) return <Page><Loading text="Building the evidence report…" /></Page>;
  if (err) return <Page><ErrorBox e={err} onRetry={reload} /></Page>;
  if (!data) return <Page><Empty icon={FileBarChart} title="No report available" sub="The server returned no summary payload." /></Page>;

  return (<Page>
    <PageHeader icon={FileBarChart} title="Reports & Evidence" toneName="teal"
      subtitle="A scoped summary of what the gateway actually recorded: decisions, blocked tools, approval throughput and measured latency. Export the underlying evidence when you need to prove it."
      chips={[
        <span key="gen" className="chip bg-[#DDF4FB] text-[#0F766E] dark:bg-[#0B2F3B] dark:text-[#77D1FF]"><CalendarDays size={12} />generated {fmtDate(data.generated_at)}</span>,
        <span key="chain" className={`chip ${data.verification?.ok ? 'bg-[#DCFCE7] text-[#15803D] dark:bg-[#0D2A19] dark:text-[#86EFAC]' : 'bg-[#FEE2E2] text-[#B91C1C] dark:bg-[#3A1010] dark:text-[#FCA5A5]'}`}><Fingerprint size={12} />chain {data.verification?.ok ? 'valid' : 'broken'}</span>,
      ]}
      actions={<>
        <button onClick={reload} className="btn-ghost"><RefreshCw size={15} />Refresh</button>
        {canExport && <button onClick={() => exportAs('json')} disabled={!!busy} className="btn-dark disabled:opacity-60">{busy === 'json' ? <><RefreshCw size={15} className="animate-spin" />Exporting…</> : <><Download size={15} />Export JSON</>}</button>}
      </>} />

    <RoleNotice role={user?.role}>
      {canExport ? 'Admin & Analyst: you can export the evidence bundle. The JSON includes the summary, chain verification and full event list; CSV is audit-row friendly.' : 'Approver: you can read the whole report. Exporting evidence is restricted to Admins and Analysts by the backend.'}
    </RoleNotice>

    {msg && <Notice toneName={msg.type} onClose={() => setMsg(null)}>{msg.text}</Notice>}

    <div className="grid grid-cols-2 gap-4 xl:grid-cols-4">
      <StatCard icon={Activity} label="Actions evaluated" value={data.evaluated} sub="Seeded demo history + live requests" meta="All time" toneName="coral" spark={[3, 5, 6, 8]} />
      <StatCard icon={CheckCircle2} label="Allowed" value={data.byDecision.ALLOW} sub={`${data.allowedRate}% of all evaluated actions`} meta="Executed" toneName="green" spark={[2, 3, 4, 5]} />
      <StatCard icon={Ban} label="Blocked" value={data.byDecision.DENY} sub={`${data.blockedRate}% never reached a tool`} meta="Fail closed" toneName="red" />
      <StatCard icon={Hourglass} label="Needed approval" value={data.byDecision.REQUIRE_APPROVAL} sub={`avg review ${fmtMinutes(data.avgReviewMinutes)}`} meta="Human control" toneName="amber" to="/app/approvals" />
    </div>

    <div className="grid items-start gap-4 lg:grid-cols-12">
      <motion.section {...fadeUp} transition={{ delay: 0.04 }} className="card p-5 lg:col-span-5">
        <header className="mb-4 flex items-start justify-between gap-2">
          <div><h2 className="flex items-center gap-2 font-title text-title-md"><TrendingUp size={16} className="text-light-primary" />Decision mix</h2><p className="text-label-sm text-light-on-surface-variant dark:text-dark-on-surface-variant">Every stored action request, including seeded demo history.</p></div>
          <span className="chip bg-light-surface-container text-light-on-surface-variant dark:bg-dark-surface-container dark:text-dark-on-surface-variant">3 outcomes</span>
        </header>
        <Donut allowed={data.byDecision.ALLOW} review={data.byDecision.REQUIRE_APPROVAL} denied={data.byDecision.DENY} />
        <p className="mt-4 rounded-lg bg-light-surface-container-low px-3 py-2 text-label-sm text-light-on-surface-variant dark:bg-dark-surface-container-low dark:text-dark-on-surface-variant">A high block rate is not automatically good — it depends on whether the blocked calls were genuinely out of scope. Inspect the reasons in Audit.</p>
      </motion.section>

      <motion.section {...fadeUp} transition={{ delay: 0.07 }} className="card p-5 lg:col-span-7">
        <header className="mb-4 flex items-start justify-between gap-2">
          <div><h2 className="flex items-center gap-2 font-title text-title-md"><Users size={16} className="text-[#0F766E] dark:text-[#77D1FF]" />Calls by agent</h2><p className="text-label-sm text-light-on-surface-variant dark:text-dark-on-surface-variant">Stacked by outcome. Longer bars mean more requests, not more risk.</p></div>
          <span className="chip bg-light-surface-container text-light-on-surface-variant dark:bg-dark-surface-container dark:text-dark-on-surface-variant">{data.byAgent.length} agents</span>
        </header>
        <div className="flex flex-col gap-3">
          {data.byAgent.map((a) => (
            <div key={a.agent}>
              <div className="mb-1 flex flex-wrap items-center gap-2 text-label-md">
                <span className="font-label">{a.agent}</span>
                <span className={`chip !px-2 !py-0.5 ${a.status === 'active' ? 'bg-[#DCFCE7] text-[#15803D] dark:bg-[#0D2A19] dark:text-[#86EFAC]' : 'bg-light-surface-container text-light-on-surface-variant dark:bg-dark-surface-container dark:text-dark-on-surface-variant'}`}>{a.status}</span>
                <span className="ml-auto text-label-sm tabular-nums text-light-on-surface-variant dark:text-dark-on-surface-variant">{a.calls} calls</span>
              </div>
              <div className="flex h-3.5 overflow-hidden rounded-full bg-light-surface-container dark:bg-dark-surface-container" title={`${a.allowed} allowed · ${a.review} approval · ${a.denied} blocked`}>
                <motion.span initial={{ width: 0 }} animate={{ width: `${(a.allowed / agentMax) * 100}%` }} transition={{ duration: 0.7 }} className="bg-[#15803D]" />
                <motion.span initial={{ width: 0 }} animate={{ width: `${(a.review / agentMax) * 100}%` }} transition={{ duration: 0.7, delay: 0.08 }} className="bg-[#D97706]" />
                <motion.span initial={{ width: 0 }} animate={{ width: `${(a.denied / agentMax) * 100}%` }} transition={{ duration: 0.7, delay: 0.16 }} className="bg-[#DC2626]" />
              </div>
              <div className="mt-1 flex gap-3 text-[10px] tabular-nums text-light-on-surface-variant dark:text-dark-on-surface-variant">
                <span><span className="mr-1 inline-block h-1.5 w-1.5 rounded-full bg-[#15803D]" />{a.allowed} allowed</span>
                <span><span className="mr-1 inline-block h-1.5 w-1.5 rounded-full bg-[#D97706]" />{a.review} approval</span>
                <span><span className="mr-1 inline-block h-1.5 w-1.5 rounded-full bg-[#DC2626]" />{a.denied} blocked</span>
              </div>
            </div>
          ))}
          {!data.byAgent.length && <p className="py-6 text-center text-body-sm text-light-on-surface-variant dark:text-dark-on-surface-variant">No agents registered.</p>}
        </div>
      </motion.section>
    </div>

    <div className="grid items-start gap-4 lg:grid-cols-12">
      <Panel icon={Wrench} title="Most-denied tools" subtitle="Where the policy boundary is doing the most work." className="lg:col-span-6" delay={0.09}>
        <div className="flex flex-col gap-3">
          {(data.topDeniedTools || []).map((t, i) => (
            <div key={t.tool}>
              <div className="mb-1 flex items-center gap-2"><span className="w-5 font-mono text-[10px] text-light-on-surface-variant dark:text-dark-on-surface-variant">{i + 1}.</span><span className="truncate font-mono text-[11.5px]">{t.tool}</span><span className="ml-auto tabular-nums text-label-sm">{t.denied} blocked <span className="text-light-on-surface-variant dark:text-dark-on-surface-variant">/ {t.calls} calls</span></span></div>
              <span className="block h-2 overflow-hidden rounded-full bg-light-surface-container dark:bg-dark-surface-container"><motion.span initial={{ width: 0 }} animate={{ width: `${((t.denied || t.calls) / deniedMax) * 100}%` }} transition={{ duration: 0.7, delay: i * 0.04 }} className="block h-full rounded-full bg-gradient-to-r from-[#DC2626] to-[#F87171]" /></span>
            </div>
          ))}
          {!data.topDeniedTools?.length && <p className="py-4 text-body-sm text-light-on-surface-variant dark:text-dark-on-surface-variant">No tool calls recorded yet.</p>}
        </div>
      </Panel>

      <Panel icon={Hourglass} title="Approval throughput" subtitle="What happened after a sensitive action paused." className="lg:col-span-6" delay={0.12}>
        <div className="grid grid-cols-2 gap-2 sm:grid-cols-3">
          {approvalRows.map(([k, label, color]) => (
            <div key={k} className="rounded-xl bg-light-surface-container-low p-3 dark:bg-dark-surface-container-low">
              <p className="text-[9.5px] font-label uppercase tracking-[.07em] text-light-on-surface-variant dark:text-dark-on-surface-variant">{label}</p>
              <p className="mt-1 font-display text-[22px] font-semibold tabular-nums" style={{ color }}>{data.approvals?.[k] ?? 0}</p>
            </div>
          ))}
        </div>
        <div className="mt-3 flex items-center gap-2 rounded-xl border border-light-outline-variant px-3 py-2.5 dark:border-dark-outline-variant">
          <Timer size={16} className="shrink-0 text-light-primary" />
          <p className="text-body-sm text-light-on-surface-variant dark:text-dark-on-surface-variant">Average human review time: <b className="text-light-on-surface dark:text-dark-on-surface">{fmtMinutes(data.avgReviewMinutes)}</b> across completed reviews.</p>
        </div>
        <p className="mt-2 text-label-sm text-light-on-surface-variant dark:text-dark-on-surface-variant">A consumed approval has been approved and executed. Expired or invalidated approvals were never executed.</p>
      </Panel>
    </div>

    <div className="grid items-start gap-4 lg:grid-cols-12">
      <Panel icon={Activity} title="Measured gateway latency" subtitle="Only requests carrying a measured duration are included." className="lg:col-span-5" delay={0.14}>
        <div className="grid grid-cols-3 gap-2">
          {[['p50', data.latency?.p50, 'median'], ['p95', data.latency?.p95, 'tail'], ['samples', data.latency?.measured, 'requests']].map(([k, v, sub]) => (
            <div key={k} className="rounded-xl bg-light-surface-container-low p-3 text-center dark:bg-dark-surface-container-low">
              <p className="text-[9.5px] font-label uppercase tracking-[.08em] text-light-on-surface-variant dark:text-dark-on-surface-variant">{k}</p>
              <p className="mt-1 font-display text-[22px] font-semibold tabular-nums">{v == null ? '—' : v}{k !== 'samples' && v != null ? <span className="ml-0.5 text-[11px] font-normal">ms</span> : null}</p>
              <p className="text-[9.5px] text-light-on-surface-variant dark:text-dark-on-surface-variant">{sub}</p>
            </div>
          ))}
        </div>
        <p className="mt-3 text-label-sm text-light-on-surface-variant dark:text-dark-on-surface-variant">These are in-process FastAPI timings on synthetic handlers — not a benchmark of a production deployment.</p>
      </Panel>

      <Panel icon={Fingerprint} title="Evidence window & integrity" subtitle="What the bundle covers, and whether it still verifies." className="lg:col-span-7" delay={0.16}>
        <div className="flex flex-col gap-2">
          <div className="flex flex-wrap items-center gap-2 rounded-xl bg-light-surface-container-low px-3 py-2.5 dark:bg-dark-surface-container-low">
            <CalendarDays size={15} className="text-light-on-surface-variant dark:text-dark-on-surface-variant" />
            <span className="text-body-sm">{fmtDate(data.first_event_at)}</span>
            <ArrowRight size={13} className="text-light-on-surface-variant" />
            <span className="text-body-sm">{fmtDate(data.last_event_at)}</span>
            <span className="ml-auto chip bg-light-surface-container text-light-on-surface-variant dark:bg-dark-surface-container dark:text-dark-on-surface-variant">{data.verification?.count ?? 0} events</span>
          </div>
          <div className={`flex items-start gap-2 rounded-xl border p-3 ${data.verification?.ok ? 'border-[#BBF7D0] bg-[#F0FDF4] text-[#166534] dark:border-[#14532D] dark:bg-[#0B2214] dark:text-[#86EFAC]' : 'border-[#FECACA] bg-[#FEF2F2] text-[#991B1B] dark:border-[#7F1D1D] dark:bg-[#2A0E0E] dark:text-[#FCA5A5]'}`}>
            {data.verification?.ok ? <ShieldCheck size={18} className="mt-0.5 shrink-0" /> : <AlertTriangle size={18} className="mt-0.5 shrink-0" />}
            <div><p className="font-label text-label-md">{data.verification?.ok ? 'Hash chain verifies at report time' : 'Hash chain did not verify'}</p><p className="mt-0.5 break-all font-mono text-[10px] opacity-80">head {data.verification?.head || '—'}</p></div>
          </div>
          <p className="text-label-sm text-light-on-surface-variant dark:text-dark-on-surface-variant"><Database size={12} className="mr-1 inline" />{data.note}</p>
        </div>
      </Panel>
    </div>

    <motion.article {...fadeUp} transition={{ delay: 0.18 }} className="card flex flex-col gap-3 p-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div><h2 className="flex items-center gap-2 font-title text-title-md"><FileJson size={16} className="text-light-primary" />Export the evidence bundle</h2><p className="text-label-sm text-light-on-surface-variant dark:text-dark-on-surface-variant">JSON contains the summary, chain verification and full event list; CSV is one row per audit event.</p></div>
        <div className="flex flex-wrap gap-2">
          {canExport ? <>
            <button onClick={() => exportAs('csv')} disabled={!!busy} className="btn-ghost disabled:opacity-60"><FileSpreadsheet size={15} />{busy === 'csv' ? 'Exporting…' : 'CSV'}</button>
            <button onClick={() => exportAs('json')} disabled={!!busy} className="btn-dark disabled:opacity-60"><Download size={15} />{busy === 'json' ? 'Exporting…' : 'JSON bundle'}</button>
          </> : <span className="inline-flex items-center gap-1 text-label-md text-light-on-surface-variant dark:text-dark-on-surface-variant"><Lock size={13} />Approver role: read-only report</span>}
        </div>
      </div>
      <div className="flex flex-wrap gap-2">
        <span className="chip bg-light-surface-container text-light-on-surface-variant dark:bg-dark-surface-container dark:text-dark-on-surface-variant"><CheckCircle2 size={12} />{data.byDecision.ALLOW} allowed</span>
        <span className="chip bg-light-surface-container text-light-on-surface-variant dark:bg-dark-surface-container dark:text-dark-on-surface-variant"><Ban size={12} />{data.byDecision.DENY} blocked</span>
        <span className="chip bg-light-surface-container text-light-on-surface-variant dark:bg-dark-surface-container dark:text-dark-on-surface-variant"><Hourglass size={12} />{data.byDecision.REQUIRE_APPROVAL} paused</span>
        <span className="chip bg-light-surface-container text-light-on-surface-variant dark:bg-dark-surface-container dark:text-dark-on-surface-variant"><Clock3 size={12} />generated {fmtDate(data.generated_at)}</span>
        <Link to="/app/audit" className="chip border border-light-outline-variant text-light-primary transition hover:border-light-primary dark:border-dark-outline-variant">Open audit trail <ArrowRight size={12} /></Link>
      </div>
    </motion.article>
  </Page>);
}
