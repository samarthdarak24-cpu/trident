import { useMemo, useState } from 'react';
import { Link } from 'react-router-dom';
import { motion, AnimatePresence } from 'framer-motion';
import {
  ScrollText, ShieldCheck, ShieldAlert, Search, Download, Copy, Link2, Hash,
  Fingerprint, Clock3, Activity, FileKey2, ChevronRight, SearchX, CheckCircle2,
  XCircle, Lock, Terminal, ArrowRight, RefreshCw, Filter, FileJson, FileSpreadsheet,
} from 'lucide-react';
import { api, fmtDate } from '../lib/api';
import { useAuth } from '../context/AuthContext';
import {
  Page, Loading, ErrorBox, PageHeader, StatCard, Panel, SearchInput, Modal, DetailRow,
  CopyButton, Notice, RoleNotice, Empty, useLoad, fadeUp,
} from '../components/ui';

const CATS = [
  ['ALL', 'All events'],
  ['gateway', 'Gateway'],
  ['approval', 'Approvals'],
  ['auth', 'Sign-in'],
  ['policy', 'Policies'],
  ['config', 'Config'],
  ['integrity', 'Integrity'],
];
const CAT_MATCH = {
  gateway: ['gateway.', 'tool.'],
  approval: ['approval.'],
  auth: ['auth.'],
  policy: ['policy.'],
  config: ['agent.', 'tool.created', 'tool.updated', 'user.'],
  integrity: ['audit.', 'security_tests.', 'report.'],
};
const EVENT_TONE = {
  'gateway.decision': 'bg-[#FFEDE8] text-[#C4421B] dark:bg-[#3B1409] dark:text-[#FFB199]',
  'tool.executed': 'bg-[#DCFCE7] text-[#15803D] dark:bg-[#0D2A19] dark:text-[#86EFAC]',
  'tool.failed': 'bg-[#FEE2E2] text-[#B91C1C] dark:bg-[#3A1010] dark:text-[#FCA5A5]',
  'approval.approved': 'bg-[#DCFCE7] text-[#15803D] dark:bg-[#0D2A19] dark:text-[#86EFAC]',
  'approval.rejected': 'bg-[#FEE2E2] text-[#B91C1C] dark:bg-[#3A1010] dark:text-[#FCA5A5]',
  'approval.expired': 'bg-[#FEF9C3] text-[#A16207] dark:bg-[#33270A] dark:text-[#FDE047]',
  'approval.invalidated': 'bg-[#FDF1D9] text-[#9A5B10] dark:bg-[#3A2A0C] dark:text-[#FCD34D]',
  'audit.verified': 'bg-[#FDF1D9] text-[#9A5B10] dark:bg-[#3A2A0C] dark:text-[#FCD34D]',
  'security_tests.run': 'bg-[#DDF4FB] text-[#0F766E] dark:bg-[#0B2F3B] dark:text-[#77D1FF]',
  'report.exported': 'bg-[#DDF4FB] text-[#0F766E] dark:bg-[#0B2F3B] dark:text-[#77D1FF]',
};
const eventTone = (t) => EVENT_TONE[t] || 'bg-light-surface-container text-light-on-surface-variant dark:bg-dark-surface-container dark:text-dark-on-surface-variant';
const shortHash = (h, n = 10) => h ? `${String(h).slice(0, n)}…` : '—';
const pretty = (v) => String(v || '').replaceAll('_', ' ');
const matchesCat = (e, cat) => cat === 'ALL' || (CAT_MATCH[cat] || []).some((p) => e.event_type?.startsWith(p));

function downloadBlob(content, type, name) {
  const blob = new Blob([content], { type });
  const url = URL.createObjectURL(blob);
  const a = document.createElement('a');
  a.href = url; a.download = name; a.click();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}

export default function Audit() {
  const { user } = useAuth();
  const canExport = ['admin', 'analyst'].includes(user?.role);
  const { data, err, loading, reload } = useLoad(() => Promise.all([
    api.audit('?limit=200'), api.report(), api.runs('?limit=20'),
  ]).then(([audit, report, runs]) => ({ audit, report, runs: runs.items || [] })));
  const [q, setQ] = useState('');
  const [cat, setCat] = useState('ALL');
  const [decision, setDecision] = useState('ALL');
  const [detail, setDetail] = useState(null);
  const [verdict, setVerdict] = useState(null);
  const [busy, setBusy] = useState('');
  const [msg, setMsg] = useState(null);

  const items = data?.audit?.items || [];
  const filtered = useMemo(() => items.filter((e) => matchesCat(e, cat)
    && (decision === 'ALL' || e.decision === decision)
    && JSON.stringify(e).toLowerCase().includes(q.toLowerCase())), [items, cat, decision, q]);

  const stats = useMemo(() => {
    const gateway = items.filter((e) => e.event_type === 'gateway.decision');
    const today = new Date(); today.setHours(0, 0, 0, 0);
    return {
      total: data?.audit?.total ?? items.length,
      decisions: gateway.length,
      today: items.filter((e) => new Date(e.created_at) >= today).length,
      lastAt: items[0]?.created_at,
    };
  }, [items, data]);

  const chain = useMemo(() => [...items].slice(0, 8).reverse(), [items]);
  const integrity = verdict || data?.report?.verification;

  const verify = async () => {
    setBusy('verify'); setMsg(null);
    try {
      const v = await api.verify();
      setVerdict(v);
      setMsg(v.ok ? { type: 'success', text: `Chain valid: ${v.count} events verified. The verification event itself was appended after the check — verify again to include it.` } : { type: 'error', text: `Chain broken at event #${v.at}: ${v.reason}` });
      reload();
    } catch (e) { setMsg({ type: 'error', text: e.message }); }
    finally { setBusy(''); }
  };

  const exportAs = async (format) => {
    setBusy(format); setMsg(null);
    try {
      const r = await api.exportData(format);
      if (format === 'csv') downloadBlob(String(r.raw || ''), 'text/csv;charset=utf-8', 'aiguard-audit.csv');
      else downloadBlob(JSON.stringify(r, null, 2), 'application/json', 'aiguard-audit.json');
      setMsg({ type: 'success', text: `Exported ${format.toUpperCase()} evidence. The export itself is recorded as an audit event.` });
      reload();
    } catch (e) { setMsg({ type: 'error', text: e.message }); }
    finally { setBusy(''); }
  };

  if (loading && !data) return <Page><Loading text="Loading the audit chain…" /></Page>;
  if (err) return <Page><ErrorBox e={err} onRetry={reload} /></Page>;

  return (<Page>
    <PageHeader icon={ScrollText} title="Audit & Integrity" toneName="copper"
      subtitle="Every decision, approval and configuration change is appended to a SHA-256 hash chain. Verify it in one request, inspect individual evidence, and export a signed-scope bundle."
      chips={[
        <span key="events" className="chip bg-[#FDF1D9] text-[#9A5B10] dark:bg-[#3A2A0C] dark:text-[#FCD34D]"><Fingerprint size={12} />{stats.total} chained events</span>,
        <span key="formula" className="chip bg-light-surface-container font-mono text-[10px] text-light-on-surface-variant dark:bg-dark-surface-container dark:text-dark-on-surface-variant">hash = sha256(prev ‖ event)</span>,
      ]}
      actions={<>
        <button onClick={reload} className="btn-ghost"><RefreshCw size={15} />Refresh</button>
        {canExport && <button onClick={verify} disabled={!!busy} className="btn-dark disabled:opacity-60">{busy === 'verify' ? <><RefreshCw size={15} className="animate-spin" />Verifying…</> : <><ShieldCheck size={15} />Verify chain</>}</button>}
      </>} />

    <RoleNotice role={user?.role}>
      {canExport ? 'Admin & Analyst: you can verify the chain and export evidence. Verification and export are themselves audited events.' : 'Approver: you can inspect every event and its hashes. Verification and export are restricted to Admins and Analysts on the server.'}
    </RoleNotice>

    {msg && <Notice toneName={msg.type} onClose={() => setMsg(null)}>{msg.text}</Notice>}

    <div className="grid grid-cols-2 gap-4 xl:grid-cols-4">
      <StatCard icon={ScrollText} label="Chained events" value={stats.total} sub="Newest 200 loaded for inspection" meta="Append-only" toneName="copper" spark={[2, 4, 6, 8]} />
      <StatCard icon={Activity} label="Gateway decisions" value={stats.decisions} sub="Allow, deny or approval" meta="Decision path" toneName="coral" spark={[1, 2, 3, 4]} />
      <StatCard icon={Clock3} label="Today" value={stats.today} sub="Events written since midnight" meta="Live" toneName="teal" spark={[0, 1, 2, stats.today]} />
      <StatCard icon={ShieldCheck} label="Verified events" value={integrity?.ok ? integrity.count : 0} sub={integrity ? (integrity.ok ? 'Whole chain matches its hashes' : 'Broken — inspect immediately') : 'Run Verify chain to check'} meta={integrity?.ok ? 'Chain valid' : integrity ? 'Broken' : 'Not checked'} toneName={integrity && !integrity.ok ? 'red' : 'green'} />
    </div>

    <div className="grid items-start gap-4 lg:grid-cols-12">
      <motion.section {...fadeUp} transition={{ delay: 0.04 }} className="card overflow-hidden lg:col-span-8">
        <div className="flex flex-wrap items-center justify-between gap-2 border-b border-light-outline-variant px-5 py-3.5 dark:border-dark-outline-variant">
          <div><h2 className="flex items-center gap-2 font-title text-title-md"><Link2 size={16} className="text-light-primary" />Hash-chain visualiser</h2><p className="text-label-sm text-light-on-surface-variant dark:text-dark-on-surface-variant">The latest eight events, linked by previous_hash → event_hash.</p></div>
          <span className={`chip ${integrity?.ok ? 'bg-[#DCFCE7] text-[#15803D] dark:bg-[#0D2A19] dark:text-[#86EFAC]' : integrity ? 'bg-[#FEE2E2] text-[#B91C1C] dark:bg-[#3A1010] dark:text-[#FCA5A5]' : 'bg-light-surface-container text-light-on-surface-variant dark:bg-dark-surface-container dark:text-dark-on-surface-variant'}`}>
            {integrity?.ok ? <><CheckCircle2 size={12} />verified</> : integrity ? <><XCircle size={12} />broken</> : 'not checked'}
          </span>
        </div>
        <div className="overflow-x-auto px-4 py-4">
          <div className="flex min-w-max items-stretch gap-2">
            {chain.map((e, i) => (
              <div key={e.id} className="flex items-center gap-2">
                <button onClick={() => setDetail(e)} className="group w-[130px] rounded-xl border border-light-outline-variant bg-light-surface-container-low p-2.5 text-left transition hover:-translate-y-0.5 hover:border-light-primary/40 dark:border-dark-outline-variant dark:bg-dark-surface-container-low">
                  <div className="flex items-center justify-between"><span className="font-mono text-[10px] text-light-on-surface-variant dark:text-dark-on-surface-variant">#{e.sequence_number}</span><span className={`h-1.5 w-1.5 rounded-full ${e.decision === 'DENY' ? 'bg-red-500' : e.decision === 'ALLOW' ? 'bg-emerald-500' : 'bg-amber-500'}`} /></div>
                  <p className="mt-1 truncate font-label text-[11px]">{pretty(e.event_type)}</p>
                  <p className="truncate font-mono text-[9px] text-light-on-surface-variant/80 dark:text-dark-on-surface-variant/80">{shortHash(e.event_hash, 8)}</p>
                </button>
                {i < chain.length - 1 && <ArrowRight size={13} className="shrink-0 text-light-on-surface-variant/50 dark:text-dark-on-surface-variant/50" />}
              </div>
            ))}
            {!chain.length && <p className="px-2 py-6 text-body-sm text-light-on-surface-variant dark:text-dark-on-surface-variant">No events recorded yet.</p>}
          </div>
        </div>
        <div className="border-t border-light-outline-variant px-5 py-3 text-label-sm text-light-on-surface-variant dark:border-dark-outline-variant dark:text-dark-on-surface-variant">
          <Terminal size={12} className="mr-1 inline" />Chain head: <span className="font-mono text-[10.5px]">{integrity?.head ? shortHash(integrity.head, 24) : 'not available'}</span>{integrity?.verified_at ? ` · checked ${fmtDate(integrity.verified_at)}` : ''}
        </div>
      </motion.section>

      <motion.section {...fadeUp} transition={{ delay: 0.08 }} className="card flex flex-col gap-3 p-5 lg:col-span-4">
        <h2 className="flex items-center gap-2 font-title text-title-md"><ShieldCheck size={16} className="text-[#15803D] dark:text-[#86EFAC]" />What verification proves</h2>
        <ul className="flex flex-col gap-2">
          {[
            ['Detects edits', 'Changing any stored payload breaks its event_hash.'],
            ['Detects removal', 'A sequence_number gap and previous_hash mismatch fail.'],
            ['Detects reordering', 'Sequence and parent-hash links no longer line up.'],
          ].map(([t, d]) => <li key={t} className="flex items-start gap-2 text-body-sm"><CheckCircle2 size={14} className="mt-0.5 shrink-0 text-[#15803D] dark:text-[#86EFAC]" /><span><b className="font-label">{t}:</b> <span className="text-light-on-surface-variant dark:text-dark-on-surface-variant">{d}</span></span></li>)}
        </ul>
        <div className="rounded-xl border border-[#FDE68A] bg-[#FFFBEB] p-3 text-body-sm text-[#92400E] dark:border-[#713F12] dark:bg-[#2A2008] dark:text-[#FDE047]">
          <p className="flex items-center gap-1.5 font-label text-label-md"><ShieldAlert size={14} />Not absolute immutability</p>
          <p className="mt-1 opacity-90">An attacker who rewrites the whole file and rebuilds every hash could produce a new valid chain. Production should anchor the chain head in an external append-only store.</p>
        </div>
        <div className="mt-auto flex flex-wrap gap-2">
          {canExport && <button onClick={verify} disabled={!!busy} className="btn-ghost flex-1 disabled:opacity-60"><ShieldCheck size={15} />Verify now</button>}
          {canExport && <button onClick={() => exportAs('json')} disabled={!!busy} className="btn-dark flex-1 disabled:opacity-60"><Download size={15} />JSON</button>}
        </div>
        {canExport && <div className="flex gap-2">
          <button onClick={() => exportAs('csv')} disabled={!!busy} className="flex flex-1 items-center justify-center gap-1.5 rounded-full border border-light-outline-variant px-3 py-2 text-label-sm font-label transition hover:border-light-primary hover:text-light-primary disabled:opacity-50 dark:border-dark-outline-variant"><FileSpreadsheet size={14} />CSV evidence</button>
          <Link to="/app/reports" className="flex flex-1 items-center justify-center gap-1.5 rounded-full border border-light-outline-variant px-3 py-2 text-label-sm font-label transition hover:border-light-primary hover:text-light-primary dark:border-dark-outline-variant"><FileJson size={14} />Reports</Link>
        </div>}
        {!canExport && <p className="inline-flex items-center gap-1 text-label-sm text-light-on-surface-variant dark:text-dark-on-surface-variant"><Lock size={12} />Read-only role: export requires Admin/Analyst.</p>}
      </motion.section>
    </div>

    <Panel icon={FileJson} title="Agent run evidence" subtitle="Persisted runs, model mode, gateway decisions, verification and approvals — click a run to open its full timeline"
      actions={<Link to="/app/runs" className="chip inline-flex items-center gap-1">Open workspace <ArrowRight size={12} /></Link>}>
      {!data?.runs?.length ? <Empty title="No runs yet" sub="Submit a task in the agent workspace to create inspectable evidence." icon={FileJson} /> :
        <div className="overflow-x-auto"><table className="w-full min-w-[860px] text-body-sm">
          <thead><tr className="border-b border-light-outline-variant text-left text-label-sm uppercase tracking-wide text-light-on-surface-variant dark:border-dark-outline-variant">
            <th className="py-2">Run / instruction</th><th>Model mode</th><th>Tool decisions</th><th>Verification</th><th>Approval</th><th>State</th><th />
          </tr></thead>
          <tbody>{data.runs.map((r) => {
            const decisions = (r.tool_calls || r.steps || []).map((s) => `${s.tool}:${String(s.decision || s.status || '—').replace('REQUIRE_APPROVAL', 'APPROVAL')}`).slice(0, 3).join(', ') || '—';
            const verification = (r.receipts || []).map((x) => x.verification_status).filter((v) => v && v !== 'not_required').slice(0, 2).join(', ') || '—';
            const approval = (r.tool_calls || []).find((c) => c.approval_id)?.approval_id || '—';
            return <tr key={r.id} className="border-b border-light-outline-variant/60 last:border-0 dark:border-dark-outline-variant/60">
              <td className="max-w-[300px] py-2.5"><span className="block truncate font-mono text-[10.5px] text-light-on-surface-variant dark:text-dark-on-surface-variant">{r.id}</span><span className="block truncate" title={r.instruction}>{r.instruction}</span></td>
              <td><span className="chip text-[10px]">{r.ai_provider || r.model_mode || 'sandbox'}/{r.ai_model || '—'}</span><span className="ml-1 chip text-[10px]">{r.provider_mode || r.model_mode}</span></td>
              <td className="font-mono text-[10.5px]">{decisions}</td>
              <td className="font-mono text-[10.5px]">{verification}</td>
              <td className="font-mono text-[10.5px]">{approval === '—' ? approval : <Link className="text-light-primary hover:underline" to="/app/approvals">{approval} ↗</Link>}</td>
              <td><span className="chip text-[10px]">{r.state}</span></td>
              <td><Link className="chip inline-flex items-center gap-1" to={`/app/runs?run=${r.id}`}>Inspect <ChevronRight size={12} /></Link></td>
            </tr>;
          })}</tbody>
        </table></div>}
    </Panel>

    <div className="flex flex-col gap-2">
      <div className="flex flex-wrap items-center gap-2">
        <div className="flex items-center gap-1 overflow-x-auto rounded-full border border-light-outline-variant bg-light-surface-container-low p-1 dark:border-dark-outline-variant dark:bg-dark-surface-container-low">
          {CATS.map(([k, l]) => <button key={k} onClick={() => setCat(k)} className={`whitespace-nowrap rounded-full px-3 py-1.5 font-label text-label-md transition ${cat === k ? 'bg-light-secondary text-light-on-secondary dark:bg-dark-secondary dark:text-dark-on-secondary' : 'text-light-on-surface-variant hover:bg-light-surface-container dark:text-dark-on-surface-variant dark:hover:bg-dark-surface-container'}`}>{l}</button>)}
        </div>
        <div className="flex items-center gap-1 rounded-full border border-light-outline-variant bg-light-surface-container-low p-1 dark:border-dark-outline-variant dark:bg-dark-surface-container-low">
          {[['ALL', 'Any decision'], ['ALLOW', 'Allow'], ['DENY', 'Deny']].map(([k, l]) => <button key={k} onClick={() => setDecision(k)} className={`whitespace-nowrap rounded-full px-2.5 py-1.5 font-label text-label-sm transition ${decision === k ? 'bg-light-surface-container-high dark:bg-dark-surface-container-high' : 'text-light-on-surface-variant dark:text-dark-on-surface-variant'}`}>{l}</button>)}
        </div>
        <div className="ml-auto"><SearchInput value={q} onChange={setQ} placeholder="Search actor, reason, hash…" /></div>
      </div>
      <p className="text-label-sm text-light-on-surface-variant dark:text-dark-on-surface-variant">Showing {filtered.length} of {items.length} loaded events ({stats.total} total). Click any row to inspect the stored record.</p>
    </div>

    <motion.article {...fadeUp} transition={{ delay: 0.12 }} className="card overflow-hidden">
      <div className="w-full overflow-x-auto">
        <table className="w-full min-w-[960px] text-left">
          <thead className="bg-light-surface-container-low dark:bg-dark-surface-container-low">
            <tr><th className="lbl">#</th><th className="lbl">Event</th><th className="lbl">Actor</th><th className="lbl">Decision</th><th className="lbl">Reason</th><th className="lbl">Event hash</th><th className="lbl">Time</th><th className="lbl" /></tr>
          </thead>
          <tbody className="divide-y divide-light-outline-variant dark:divide-dark-outline-variant">
            {filtered.slice(0, 80).map((e) => (
              <tr key={e.id} className="group cursor-pointer transition hover:bg-light-surface-container-low dark:hover:bg-dark-surface-container-low" onClick={() => setDetail(e)}>
                <td className="cell font-mono text-[11.5px] tabular-nums text-light-on-surface-variant dark:text-dark-on-surface-variant">{e.sequence_number}</td>
                <td className="cell"><span className={`chip ${eventTone(e.event_type)} font-mono !text-[10.5px]`}>{e.event_type}</span>{e.action_request_id && <span className="mt-0.5 block truncate font-mono text-[10px] text-light-on-surface-variant dark:text-dark-on-surface-variant">{e.action_request_id}</span>}</td>
                <td className="cell whitespace-nowrap text-body-sm"><span className="text-light-on-surface-variant dark:text-dark-on-surface-variant">{e.actor_type}</span> · <span className="font-mono text-[10.5px]">{String(e.actor_id || '—').slice(0, 20)}</span></td>
                <td className="cell">{e.decision ? <span className={`chip !px-2 !py-0.5 ${e.decision === 'ALLOW' ? 'bg-[#DCFCE7] text-[#15803D] dark:bg-[#0D2A19] dark:text-[#86EFAC]' : e.decision === 'DENY' ? 'bg-[#FEE2E2] text-[#B91C1C] dark:bg-[#3A1010] dark:text-[#FCA5A5]' : 'bg-[#FEF9C3] text-[#A16207] dark:bg-[#33270A] dark:text-[#FDE047]'}`}>{e.decision}</span> : '—'}</td>
                <td className="cell font-mono text-[10.5px]">{e.reason_code || '—'}</td>
                <td className="cell font-mono text-[10.5px] text-light-on-surface-variant dark:text-dark-on-surface-variant">{shortHash(e.event_hash)}</td>
                <td className="cell whitespace-nowrap text-body-sm tabular-nums text-light-on-surface-variant dark:text-dark-on-surface-variant">{fmtDate(e.created_at)}</td>
                <td className="cell"><ChevronRight size={15} className="text-light-on-surface-variant/40 transition group-hover:translate-x-0.5 group-hover:text-light-primary" /></td>
              </tr>
            ))}
            {!filtered.length && <tr><td colSpan={8} className="px-4 py-12 text-center"><span className="mx-auto flex h-11 w-11 items-center justify-center rounded-full bg-light-surface-container text-light-on-surface-variant dark:bg-dark-surface-container dark:text-dark-on-surface-variant"><SearchX size={20} /></span><p className="mt-2 font-label text-label-lg">No events match</p><p className="text-body-sm text-light-on-surface-variant dark:text-dark-on-surface-variant">Try another category, decision or search term.</p></td></tr>}
          </tbody>
        </table>
      </div>
      {filtered.length > 80 && <div className="border-t border-light-outline-variant px-5 py-3 text-label-sm text-light-on-surface-variant dark:border-dark-outline-variant dark:text-dark-on-surface-variant">Showing the newest 80 matches. Use search to narrow the set, or export the full bundle.</div>}
    </motion.article>

    <Modal open={!!detail} onClose={() => setDetail(null)} title="Audit event evidence" subtitle={detail ? `Sequence #${detail.sequence_number}` : ''} wide
      footer={<><button onClick={() => setDetail(null)} className="btn-ghost">Close</button>{detail && <CopyButton text={JSON.stringify(detail, null, 2)} label="Copy full JSON" className="!px-3 !py-2" />}</>}>
      {detail && <div className="flex flex-col gap-3">
        <div className="flex flex-wrap items-center gap-2">
          <span className={`chip ${eventTone(detail.event_type)} font-mono`}>{detail.event_type}</span>
          {detail.decision && <span className={`chip ${detail.decision === 'ALLOW' ? 'bg-[#DCFCE7] text-[#15803D] dark:bg-[#0D2A19] dark:text-[#86EFAC]' : detail.decision === 'DENY' ? 'bg-[#FEE2E2] text-[#B91C1C] dark:bg-[#3A1010] dark:text-[#FCA5A5]' : 'bg-[#FEF9C3] text-[#A16207] dark:bg-[#33270A] dark:text-[#FDE047]'}`}>{detail.decision}</span>}
          <span className="chip bg-light-surface-container text-light-on-surface-variant dark:bg-dark-surface-container dark:text-dark-on-surface-variant">{detail.actor_type} · {detail.actor_id}</span>
        </div>
        <div>
          <DetailRow label="Event ID" mono>{detail.id} <CopyButton text={detail.id} /></DetailRow>
          <DetailRow label="Sequence" mono>#{detail.sequence_number}</DetailRow>
          <DetailRow label="Created">{fmtDate(detail.created_at)}</DetailRow>
          <DetailRow label="Reason code" mono>{detail.reason_code || '—'}</DetailRow>
          <DetailRow label="Action request" mono>{detail.action_request_id ? <Link to="/app/gateway" className="text-light-primary hover:underline">{detail.action_request_id}</Link> : '—'}</DetailRow>
          <DetailRow label="Policy" mono>{detail.policy_id ? `${detail.policy_id} v${detail.policy_version ?? '—'}` : '—'}</DetailRow>
          <DetailRow label="Event hash" mono><span className="break-all">{detail.event_hash}</span> <CopyButton text={detail.event_hash} label="Hash" /></DetailRow>
          <DetailRow label="Previous hash" mono><span className="break-all">{detail.previous_hash}</span> <CopyButton text={detail.previous_hash} label="Hash" /></DetailRow>
        </div>
        <div>
          <p className="mb-1.5 font-label text-label-md">Stored payload</p>
          <pre className="max-h-64 overflow-auto rounded-xl bg-light-surface-container-low p-3 font-mono text-[11px] leading-relaxed dark:bg-dark-surface-container-low">{JSON.stringify(detail, null, 2)}</pre>
        </div>
        <p className="flex items-start gap-1.5 text-label-sm text-light-on-surface-variant dark:text-dark-on-surface-variant"><Lock size={12} className="mt-0.5 shrink-0" />This view is read-only evidence. It cannot re-run, approve or alter the event.</p>
      </div>}
    </Modal>
  </Page>);
}
