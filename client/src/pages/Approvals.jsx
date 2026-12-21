import { useMemo, useState, useEffect } from 'react';
import { Link } from 'react-router-dom';
import { motion, AnimatePresence } from 'framer-motion';
import {
  Hourglass, CheckCircle2, XCircle, Ban, ShieldCheck, ArrowRight, Clock3, Bot, Wrench,
  AlertTriangle, Lock, SearchX, FileKey2, Fingerprint, Play, UserCheck, History,
  Inbox, ChevronRight, RefreshCw, Hash,
} from 'lucide-react';
import { api, fmtDate } from '../lib/api';
import { useAuth } from '../context/AuthContext';
import {
  Page, Loading, ErrorBox, StatusPill, PageHeader, StatCard, Panel, SearchInput, Modal,
  DetailRow, CopyButton, Notice, RoleNotice, Empty, ExpiryCountdown, useLoad, fadeUp,
} from '../components/ui';

const RISK = {
  critical: 'bg-[#FEE2E2] text-[#B91C1C] dark:bg-[#3A1010] dark:text-[#FCA5A5]',
  high: 'bg-[#FFEDE8] text-[#C4421B] dark:bg-[#3B1409] dark:text-[#FFB199]',
  medium: 'bg-[#FEF9C3] text-[#A16207] dark:bg-[#33270A] dark:text-[#FDE047]',
  low: 'bg-[#DCFCE7] text-[#15803D] dark:bg-[#0D2A19] dark:text-[#86EFAC]',
};
const STATUS_TABS = [['ALL', 'All'], ['consumed', 'Approved'], ['rejected', 'Rejected'], ['expired', 'Expired'], ['invalidated', 'Invalidated']];

function pretty(code) {
  const t = String(code || '').replaceAll('_', ' ').toLowerCase();
  return t ? t.charAt(0).toUpperCase() + t.slice(1) : '—';
}
function riskChip(risk) { return <span className={`chip ${RISK[risk] || RISK.medium}`}>{String(risk || 'medium').toUpperCase()} risk</span>; }

function Timeline({ approval }) {
  const steps = [
    ['Requested', 'The gateway paused the action.', true, 'bg-[#DDF4FB] text-[#0F766E] dark:bg-[#0B2F3B] dark:text-[#77D1FF]'],
    ['Reviewed', approval.reviewed_at ? `by ${approval.reviewed_by || 'reviewer'}` : 'Waiting for a human', !!approval.reviewed_at, 'bg-[#FEF9C3] text-[#A16207] dark:bg-[#33270A] dark:text-[#FDE047]'],
    ['Consumed', approval.consumed_at ? 'Approval used once' : approval.status === 'rejected' ? 'Not executed' : 'Not yet', !!approval.consumed_at, 'bg-[#FDF1D9] text-[#9A5B10] dark:bg-[#3A2A0C] dark:text-[#FCD34D]'],
    ['Executed', approval.status === 'consumed' ? 'Tool called through gateway' : 'Never called', approval.status === 'consumed', 'bg-[#DCFCE7] text-[#15803D] dark:bg-[#0D2A19] dark:text-[#86EFAC]'],
  ];
  return <div className="grid gap-2 sm:grid-cols-4">{steps.map(([title, sub, done, tone], i) => <div key={title} className="relative rounded-xl border border-light-outline-variant p-2.5 dark:border-dark-outline-variant"><div className="flex items-center gap-1.5"><span className={`flex h-6 w-6 items-center justify-center rounded-full text-[10px] font-bold ${done ? tone : 'bg-light-surface-container text-light-on-surface-variant dark:bg-dark-surface-container dark:text-dark-on-surface-variant'}`}>{done ? <CheckCircle2 size={12} /> : i + 1}</span><span className="font-label text-label-md">{title}</span></div><p className="mt-1 text-label-sm text-light-on-surface-variant dark:text-dark-on-surface-variant">{sub}</p></div>)}</div>;
}

export default function Approvals() {
  const { user } = useAuth();
  const canApprove = ['admin', 'approver'].includes(user?.role);
  const { data, err, loading, reload } = useLoad(() => api.approvals());
  const [selectedId, setSelectedId] = useState(null);
  const [q, setQ] = useState('');
  const [histFilter, setHistFilter] = useState('ALL');
  const [review, setReview] = useState(null); // { mode, approval }
  const [reason, setReason] = useState('');
  const [actionMsg, setActionMsg] = useState(null);
  const [modalErr, setModalErr] = useState('');
  const [busy, setBusy] = useState(false);
  const [result, setResult] = useState(null);

  const approvals = data || [];
  const pending = useMemo(() => approvals.filter((a) => a.status === 'pending'), [approvals]);
  const history = useMemo(() => approvals.filter((a) => a.status !== 'pending' && (histFilter === 'ALL' || a.status === histFilter) && JSON.stringify(a).toLowerCase().includes(q.toLowerCase())), [approvals, histFilter, q]);
  const selected = pending.find((a) => a.id === selectedId) || pending[0];

  useEffect(() => { if (selected && selected.id !== selectedId) setSelectedId(selected.id); }, [selected, selectedId]);

  const stats = useMemo(() => {
    const by = (s) => approvals.filter((a) => a.status === s).length;
    return { pending: pending.length, consumed: by('consumed'), rejected: by('rejected'), expired: by('expired') + by('invalidated') };
  }, [approvals, pending.length]);

  const start = (mode, a) => { setReview({ mode, approval: a }); setReason(''); setModalErr(''); };
  const submit = async () => {
    if (reason.trim().length < 3) { setModalErr('Please add a review reason of at least 3 characters.'); return; }
    setBusy(true); setModalErr(''); setActionMsg(null);
    try {
      const r = review.mode === 'approve' ? await api.approve(review.approval.id, reason) : await api.reject(review.approval.id, reason);
      setResult(r);
      setActionMsg({ type: review.mode === 'approve' ? 'success' : 'warning', text: review.mode === 'approve' ? `Approved and executed once through the gateway. Approval ${review.approval.id} is consumed and cannot be reused.` : `Rejected. Request ${review.approval.action_request_id} was not executed; the tool's invocation count did not change.` });
      setReview(null); setSelectedId(null); reload();
    } catch (x) {
      setModalErr(x.message);
      setActionMsg({ type: 'error', text: x.message });
      reload();
    }
    finally { setBusy(false); }
  };

  if (loading && !data) return <Page><Loading text="Loading approvals waiting for a human decision…" /></Page>;
  if (err) return <Page><ErrorBox e={err} onRetry={reload} /></Page>;

  return (<Page>
    <PageHeader icon={Hourglass} title="Approval Centre" toneName="amber"
      subtitle="Sensitive actions stop here until a human reviews the exact operation. Approvals bind to the arguments, expire quickly and execute at most once."
      chips={[
        <span key="pending" className={`chip ${pending.length ? 'bg-[#FEF9C3] text-[#A16207] dark:bg-[#33270A] dark:text-[#FDE047]' : 'bg-[#DCFCE7] text-[#15803D] dark:bg-[#0D2A19] dark:text-[#86EFAC]'}`}><span className={`h-1.5 w-1.5 rounded-full ${pending.length ? 'animate-pulse bg-amber-500' : 'bg-emerald-500'}`} />{pending.length} waiting</span>,
        <span key="expiry" className="chip bg-light-surface-container text-light-on-surface-variant dark:bg-dark-surface-container dark:text-dark-on-surface-variant"><Clock3 size={12} />15-minute expiry</span>,
        <span key="single" className="chip bg-light-surface-container text-light-on-surface-variant dark:bg-dark-surface-container dark:text-dark-on-surface-variant"><Fingerprint size={12} />argument-bound</span>,
      ]}
      actions={<button onClick={reload} className="btn-ghost"><RefreshCw size={15} />Refresh</button>} />

    <RoleNotice role={user?.role}>
      {canApprove ? `${user.role === 'admin' ? 'Admin' : 'Approver'}: you can approve or reject pending requests. You will be asked for a review reason and must confirm the exact action.` : 'Analyst: you can inspect pending approvals and their exact arguments, but approving and rejecting is restricted to Approvers and Admins.'}
    </RoleNotice>

    {actionMsg && <Notice toneName={actionMsg.type} onClose={() => setActionMsg(null)}>{actionMsg.text}</Notice>}
    {result?.approval?.status === 'consumed' && <Notice toneName="success" onClose={() => setResult(null)}>
      Execution completed (synthetic): {Object.entries(result.execution?.result || {}).filter(([, v]) => typeof v !== 'object').map(([k, v]) => `${k.replaceAll('_', ' ')}: ${v}`).join(' · ') || 'Done'}
    </Notice>}

    <div className="grid grid-cols-2 gap-4 xl:grid-cols-4">
      <StatCard icon={Inbox} label="Waiting for review" value={stats.pending} sub="Nothing runs until a human decides" meta={stats.pending ? 'Action needed' : 'Clear'} toneName="amber" />
      <StatCard icon={CheckCircle2} label="Approved & executed" value={stats.consumed} sub="Consumed exactly once" meta="Single use" toneName="green" />
      <StatCard icon={XCircle} label="Rejected" value={stats.rejected} sub="Tool was never invoked" meta="Recorded" toneName="red" />
      <StatCard icon={Clock3} label="Expired / invalidated" value={stats.expired} sub="Failed closed without execution" meta="No replay" toneName="copper" />
    </div>

    <div className="grid grid-cols-1 items-start gap-4 lg:grid-cols-12">
      <motion.article {...fadeUp} transition={{ delay: .05 }} className="card flex min-w-0 flex-col overflow-hidden lg:col-span-5">
        <header className="flex items-center justify-between gap-2 border-b border-light-outline-variant px-4 py-3.5 dark:border-dark-outline-variant">
          <div><h2 className="flex items-center gap-2 font-title text-title-md"><Inbox size={16} className="text-[#A16207] dark:text-[#FCD34D]" />Review queue</h2><p className="text-label-sm text-light-on-surface-variant dark:text-dark-on-surface-variant">{pending.length} open request{pending.length === 1 ? '' : 's'}</p></div>
          <span className="chip bg-[#FEF9C3] text-[#A16207] dark:bg-[#33270A] dark:text-[#FDE047]">Oldest first</span>
        </header>
        <div className="flex flex-col">
          {pending.map((a, i) => (
            <button key={a.id} onClick={() => setSelectedId(a.id)} className={`flex items-start gap-3 border-b border-light-outline-variant px-4 py-3.5 text-left transition last:border-0 dark:border-dark-outline-variant ${selected?.id === a.id ? 'bg-[#FFF8F2] dark:bg-[#241710]' : 'hover:bg-light-surface-container-low dark:hover:bg-dark-surface-container-low'}`}>
              <span className={`mt-0.5 flex h-9 w-9 shrink-0 items-center justify-center rounded-xl ${i % 2 ? 'bg-[#DDF4FB] text-[#0F766E] dark:bg-[#0B2F3B] dark:text-[#77D1FF]' : 'bg-[#FFEDE8] text-[#C4421B] dark:bg-[#3B1409] dark:text-[#FFB199]'}`}><Bot size={17} /></span>
              <span className="min-w-0 flex-1">
                <span className="flex items-center gap-1.5"><span className="truncate font-label text-label-md">{a.agent_name}</span>{riskChip(a.risk)}</span>
                <span className="mt-0.5 block truncate font-mono text-[11px] text-light-on-surface-variant dark:text-dark-on-surface-variant">{a.tool_name}</span>
                <span className="mt-1 flex flex-wrap items-center gap-2 text-label-sm text-light-on-surface-variant dark:text-dark-on-surface-variant"><Clock3 size={11} />{fmtDate(a.created_at)}<ExpiryCountdown iso={a.expires_at} status={a.status} /></span>
              </span>
              <ChevronRight size={16} className={`mt-1 shrink-0 ${selected?.id === a.id ? 'text-light-primary' : 'text-light-on-surface-variant'}`} />
            </button>
          ))}
          {!pending.length && <div className="px-4 py-10 text-center"><span className="mx-auto flex h-12 w-12 items-center justify-center rounded-full bg-[#DCFCE7] text-[#15803D] dark:bg-[#0D2A19] dark:text-[#86EFAC]"><CheckCircle2 size={22} /></span><p className="mt-2 font-title text-title-md">You are all caught up</p><p className="mt-1 text-body-sm text-light-on-surface-variant dark:text-dark-on-surface-variant">No sensitive action is waiting for a human. New requests will appear here automatically.</p><Link to="/app/gateway" className="mt-3 inline-flex items-center gap-1 font-label text-label-md text-light-primary hover:underline">Test a sensitive action <ArrowRight size={14} /></Link></div>}
        </div>
        <div className="mt-auto border-t border-light-outline-variant px-4 py-3 text-label-sm text-light-on-surface-variant dark:border-dark-outline-variant dark:text-dark-on-surface-variant">
          <Lock size={12} className="mr-1 inline" />Reviewers see the exact stored arguments. The browser cannot execute the operation itself.
        </div>
      </motion.article>

      <motion.div {...fadeUp} transition={{ delay: .08 }} className="min-w-0 lg:col-span-7">
        {selected ? (
          <article className="card flex flex-col gap-4 p-card-pad">
            <header className="flex flex-wrap items-start justify-between gap-3">
              <div className="flex items-start gap-3">
                <span className="flex h-12 w-12 shrink-0 items-center justify-center rounded-2xl bg-gradient-to-br from-[#FBBF24] to-[#B45309] text-white shadow"><Hourglass size={22} /></span>
                <div><div className="flex flex-wrap items-center gap-2"><h2 className="font-title text-title-lg">{selected.tool_name}</h2>{riskChip(selected.risk)}</div><p className="mt-0.5 text-body-sm text-light-on-surface-variant dark:text-dark-on-surface-variant">Requested by <b>{selected.agent_name}</b> · {fmtDate(selected.created_at)}</p></div>
              </div>
              <div className="text-right"><p className="text-label-sm text-light-on-surface-variant dark:text-dark-on-surface-variant">Expires in</p><ExpiryCountdown iso={selected.expires_at} status={selected.status} /></div>
            </header>

            <Timeline approval={selected} />

            <div className="rounded-xl border border-amber-200 bg-[#FFFBEB] p-3.5 dark:border-amber-800/50 dark:bg-[#2A2008]">
              <p className="flex items-center gap-1.5 font-label text-label-md text-[#92400E] dark:text-[#FDE047]"><AlertTriangle size={15} />Why this was paused</p>
              <p className="mt-1 text-body-sm text-[#92400E]/90 dark:text-[#FDE047]/80">{selected.reason || `${pretty(selected.reason_code)} — human approval is required before this high-impact action can run.`} The protected tool has not been called.</p>
            </div>

            <div>
              <div className="mb-1.5 flex items-center justify-between"><p className="flex items-center gap-1.5 font-label text-label-md"><FileKey2 size={14} />Exact requested operation</p><span className="chip bg-light-surface-container text-light-on-surface-variant dark:bg-dark-surface-container dark:text-dark-on-surface-variant"><Wrench size={11} />synthetic</span></div>
              <div className="rounded-xl bg-light-surface-container-low p-3.5 text-body-sm dark:bg-dark-surface-container-low">
                <div className="flex flex-wrap gap-2">
                  <span className="chip"><b>Agent:</b>&nbsp;{selected.agent_name}</span>
                  <span className="chip"><b>Tool:</b>&nbsp;{selected.tool_name}</span>
                  {Object.entries(selected.arguments || {}).map(([k, v]) => (
                    <span key={k} className="chip"><b>{k.replaceAll('_', ' ')}:</b>&nbsp;{typeof v === 'object' ? JSON.stringify(v) : String(v)}</span>
                  ))}
                </div>
                <details className="mt-2">
                  <summary className="cursor-pointer text-[11px] font-label text-light-on-surface-variant hover:text-light-primary dark:text-dark-on-surface-variant">View raw JSON</summary>
                  <pre className="mt-1.5 max-h-48 overflow-auto rounded-lg bg-light-surface-container p-2.5 font-mono text-[11.5px] leading-relaxed dark:bg-dark-surface-container">{JSON.stringify({ agent: selected.agent_name, tool: selected.tool_name, arguments: selected.arguments || {} }, null, 2)}</pre>
                </details>
              </div>
            </div>

            <div>
              <DetailRow label="Approval ID" mono>{selected.id} <CopyButton text={selected.id} /></DetailRow>
              <DetailRow label="Action request" mono><Link to="/app/gateway" className="text-light-primary hover:underline">{selected.action_request_id}</Link></DetailRow>
              <DetailRow label="Matching policy" mono>{selected.policy_id || 'pol-finance-approval'} v{selected.policy_version || '—'}</DetailRow>
              <DetailRow label="Arguments hash" mono>{selected.arguments_hash} <CopyButton text={selected.arguments_hash} label="Hash" /></DetailRow>
              <DetailRow label="Assigned reviewer">{canApprove ? 'Any authorized approver (demo)' : 'Reviewer required'}</DetailRow>
              <DetailRow label="Expires">{fmtDate(selected.expires_at)}</DetailRow>
            </div>

            {selected.is_expired && <Notice toneName="error">This approval has passed its expiry. A decision will fail with 410 and the tool will not run. Refresh to see the updated status.</Notice>}

            {canApprove ? (
              <div className="flex flex-wrap items-center gap-2 border-t border-light-outline-variant pt-4 dark:border-dark-outline-variant">
                <button onClick={() => start('approve', selected)} className="inline-flex items-center gap-2 rounded-full bg-[#15803D] px-4 py-2.5 text-label-md font-label text-white transition hover:bg-[#166534] active:scale-[.98]"><CheckCircle2 size={16} />Approve & execute once</button>
                <button onClick={() => start('reject', selected)} className="inline-flex items-center gap-2 rounded-full border border-[#FECACA] bg-[#FEF2F2] px-4 py-2.5 text-label-md font-label text-[#B91C1C] transition hover:bg-[#FEE2E2] dark:border-[#7F1D1D] dark:bg-[#2A0E0E] dark:text-[#FCA5A5]"><XCircle size={16} />Reject</button>
                <span className="ml-auto inline-flex items-center gap-1 text-label-sm text-light-on-surface-variant dark:text-dark-on-surface-variant"><UserCheck size={13} />A reason is required</span>
              </div>
            ) : <Notice toneName="info"><Lock size={13} className="mr-1 inline" />Review-only view. An Approver or Security Admin must make this decision.</Notice>}
          </article>
        ) : (
          <div className="card flex min-h-[420px] flex-col items-center justify-center gap-3 p-card-pad text-center">
            <span className="flex h-16 w-16 items-center justify-center rounded-2xl bg-[#DCFCE7] text-[#15803D] dark:bg-[#0D2A19] dark:text-[#86EFAC]"><ShieldCheck size={30} /></span>
            <h2 className="font-title text-title-lg">Nothing is waiting for a decision</h2>
            <p className="max-w-sm text-body-md text-light-on-surface-variant dark:text-dark-on-surface-variant">When a sensitive action needs a human, the exact operation and its binding hash will appear here. Nothing runs until then.</p>
            <Link to="/app/gateway" className="btn-dark mt-1"><Play size={15} />Try a sensitive action</Link>
          </div>
        )}
      </motion.div>
    </div>

    <Panel icon={Fingerprint} title="How approvals stay safe" subtitle="The properties enforced by the backend, not just stated in the UI." delay={.1}>
      <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-4">
        {[
          [Hash, 'Bound to arguments', 'The approval stores a SHA-256 hash of the exact canonical arguments. Changed arguments cannot reuse it.'],
          [Clock3, 'Expires', 'Every approval expires 15 minutes after creation. Expired requests return 410 and never run.'],
          [Lock, 'Single use', 'The approval is consumed before execution. A second attempt returns 409 — replay is rejected.'],
          [ShieldCheck, 'Re-checked', 'Before execution the gateway re-evaluates identity, permissions and current policy. Changes invalidate it.'],
        ].map(([Icon, title, desc]) => <div key={title} className="rounded-xl border border-light-outline-variant p-3.5 dark:border-dark-outline-variant"><span className="flex h-8 w-8 items-center justify-center rounded-xl bg-[#FDF1D9] text-[#9A5B10] dark:bg-[#3A2A0C] dark:text-[#FCD34D]"><Icon size={16} /></span><p className="mt-2 font-label text-label-md">{title}</p><p className="mt-0.5 text-body-sm text-light-on-surface-variant dark:text-dark-on-surface-variant">{desc}</p></div>)}
      </div>
    </Panel>

    <motion.article {...fadeUp} transition={{ delay: .14 }} className="card flex flex-col gap-4 p-card-pad">
      <header className="flex flex-col gap-3">
        <div className="flex flex-wrap items-start justify-between gap-3">
          <div><h2 className="flex items-center gap-2 font-title text-title-lg"><History size={18} className="text-light-primary" />Decision history</h2><p className="mt-0.5 text-body-sm text-light-on-surface-variant dark:text-dark-on-surface-variant">Every review is stored with the reviewer, reason and execution outcome.</p></div>
          <SearchInput value={q} onChange={setQ} placeholder="Search history…" />
        </div>
        <div className="flex items-center gap-1 overflow-x-auto rounded-full border border-light-outline-variant bg-light-surface-container-low p-1 dark:border-dark-outline-variant dark:bg-dark-surface-container-low">
          {STATUS_TABS.map(([k, l]) => <button key={k} onClick={() => setHistFilter(k)} className={`whitespace-nowrap rounded-full px-3 py-1.5 font-label text-label-md transition ${histFilter === k ? 'bg-light-secondary text-light-on-secondary dark:bg-dark-secondary dark:text-dark-on-secondary' : 'text-light-on-surface-variant hover:bg-light-surface-container dark:text-dark-on-surface-variant dark:hover:bg-dark-surface-container'}`}>{l}</button>)}
        </div>
      </header>
      <div className="w-full overflow-x-auto rounded-lg border border-light-outline-variant dark:border-dark-outline-variant">
        <table className="w-full min-w-[860px] text-left">
          <thead className="bg-light-surface-container-low dark:bg-dark-surface-container-low"><tr><th className="lbl">Requested</th><th className="lbl">Agent</th><th className="lbl">Tool</th><th className="lbl">Status</th><th className="lbl">Reviewer</th><th className="lbl">Review reason</th><th className="lbl">Reviewed</th></tr></thead>
          <tbody className="divide-y divide-light-outline-variant dark:divide-dark-outline-variant">
            {history.slice(0, 20).map((a) => <tr key={a.id} className="hover:bg-light-surface-container-low dark:hover:bg-dark-surface-container-low"><td className="cell whitespace-nowrap text-body-sm text-light-on-surface-variant dark:text-dark-on-surface-variant">{fmtDate(a.created_at)}</td><td className="cell font-label text-label-md">{a.agent_name}</td><td className="cell font-mono text-[12px]">{a.tool_name}</td><td className="cell"><StatusPill s={a.status} /></td><td className="cell text-body-sm">{a.reviewed_by || '—'}</td><td className="cell max-w-[240px] truncate text-body-sm text-light-on-surface-variant dark:text-dark-on-surface-variant" title={a.review_reason}>{a.review_reason || '—'}</td><td className="cell whitespace-nowrap text-body-sm text-light-on-surface-variant dark:text-dark-on-surface-variant">{fmtDate(a.reviewed_at)}</td></tr>)}
            {!history.length && <tr><td colSpan={7} className="px-4 py-12 text-center"><span className="mx-auto flex h-11 w-11 items-center justify-center rounded-full bg-light-surface-container text-light-on-surface-variant dark:bg-dark-surface-container dark:text-dark-on-surface-variant"><SearchX size={20} /></span><p className="mt-2 font-label text-label-lg">No reviewed approvals match</p><p className="text-body-sm text-light-on-surface-variant dark:text-dark-on-surface-variant">History appears after someone approves or rejects a request.</p></td></tr>}
          </tbody>
        </table>
      </div>
    </motion.article>

    <Modal open={!!review} onClose={() => setReview(null)} title={review?.mode === 'approve' ? 'Approve and execute this exact action?' : 'Reject this request?'} subtitle={review ? `${review.approval.agent_name} → ${review.approval.tool_name}` : ''}
      footer={<><button onClick={() => setReview(null)} className="btn-ghost">Cancel</button><button onClick={submit} disabled={busy || reason.trim().length < 3} className={`inline-flex items-center gap-2 rounded-full px-4 py-2.5 text-label-md font-label text-white disabled:opacity-50 ${review?.mode === 'approve' ? 'bg-[#15803D] hover:bg-[#166534]' : 'bg-light-error hover:opacity-90'}`}>{busy ? 'Recording…' : review?.mode === 'approve' ? <><CheckCircle2 size={15} />Confirm approve</> : <><XCircle size={15} />Confirm reject</>}</button></>}>
      {review && <div className="flex flex-col gap-3">
        <Notice toneName={review.mode === 'approve' ? 'warning' : 'info'}>
          {review.mode === 'approve'
            ? 'This consumes the approval and executes the stored request once, through the gateway. The action cannot be undone or replayed.'
            : 'This marks the action denied. The protected tool will not be called.'}
        </Notice>
        <div className="rounded-xl bg-light-surface-container-low p-3 dark:bg-dark-surface-container-low">
          <p className="text-label-sm uppercase tracking-wide text-light-on-surface-variant dark:text-dark-on-surface-variant">Exact arguments</p>
          <div className="mt-1.5 flex flex-wrap gap-1.5">
            {Object.entries(review.approval.arguments || {}).map(([k, v]) => (
              <span key={k} className="chip text-[11px]"><b>{k.replaceAll('_', ' ')}:</b>&nbsp;{typeof v === 'object' ? JSON.stringify(v) : String(v)}</span>
            ))}
          </div>
          <p className="mt-2 break-all font-mono text-[10px] text-light-on-surface-variant dark:text-dark-on-surface-variant">hash: {review.approval.arguments_hash}</p>
        </div>
        <label className="flex flex-col gap-1.5"><span className="font-label text-label-md">Review reason <span className="text-light-error">*</span></span>
          <textarea value={reason} onChange={(e) => setReason(e.target.value)} rows={3} maxLength={300} placeholder="e.g. Verified with Finance Lead; amount matches ticket FIN-204." className="w-full rounded-xl border border-light-outline-variant bg-light-surface-container-low px-3.5 py-2.5 text-body-md focus:outline-none focus:ring-2 focus:ring-light-primary dark:border-dark-outline-variant dark:bg-dark-surface-container-low" />
          <span className="text-label-sm text-light-on-surface-variant dark:text-dark-on-surface-variant">At least 3 characters. This is stored in the audit trail.</span>
        </label>
        {modalErr && <Notice toneName="error">{modalErr}</Notice>}
      </div>}
    </Modal>
  </Page>);
}
