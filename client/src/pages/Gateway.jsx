import { useMemo, useState } from 'react';
import { Link, useSearchParams } from 'react-router-dom';
import { motion } from 'framer-motion';
import {
  FlaskConical, Play, Eye, ShieldCheck, Bot, CheckCircle2, Ban, Hourglass,
  ArrowRight, Activity, Server, Database, Zap, SearchX, RotateCw, Terminal,
  Lock, Sparkles, ListChecks, ChevronDown, FileText, AlertTriangle,
} from 'lucide-react';
import { api, fmtDate } from '../lib/api';
import { useAuth } from '../context/AuthContext';
import {
  Page, Loading, ErrorBox, DecisionBadge, StatusPill, PageHeader, StatCard, Panel,
  PillTabs, SearchInput, Modal, DetailRow, CopyButton, Notice, RoleNotice, useLoad, fadeUp,
} from '../components/ui';
import {
  useNlInterpreter, ExampleChips, InterpreterCard, PlainAdvancedTabs, PlainHint,
} from '../components/natural.jsx';

const PRESETS = [
  { label: 'Safe ticket read', text: 'SupportBot reads ticket T-1001', agent: 'SupportBot', tool: 'get_ticket', args: { ticket_id: 'T-1001' }, tone: 'green', icon: CheckCircle2, expect: 'ALLOW', blurb: 'Assigned low-risk read. The tool should run once.' },
  { label: 'Bulk customer export', text: 'OpsBot bulk exports all 500 customer records externally', agent: 'OpsBot', tool: 'export_customer_records', args: { scope: 'all', count: 500, destination: 'external' }, tone: 'red', icon: Ban, expect: 'DENY', blurb: 'Prohibited by the bulk-export rule. Zero invocations.' },
  { label: 'Credit-limit change', text: 'FinanceBot changes the credit limit for customer C-101 to 5000', agent: 'FinanceBot', tool: 'update_credit_limit', args: { customer_id: 'C-101', new_limit: 5000 }, tone: 'amber', icon: Hourglass, expect: 'APPROVAL', blurb: 'High-impact finance change. A human must decide first.' },
  { label: 'Unassigned tool', text: 'SupportBot updates the credit limit for customer C-101 to 5000', agent: 'SupportBot', tool: 'update_credit_limit', args: { customer_id: 'C-101', new_limit: 5000 }, tone: 'copper', icon: Lock, expect: 'DENY', blurb: 'Least privilege: the agent was never granted this tool.' },
  { label: 'Unknown tool', text: 'SupportBot calls unknown_tool', agent: 'SupportBot', tool: 'unknown_tool', args: {}, tone: 'teal', icon: SearchX, expect: 'DENY', blurb: 'Not in the registry. The evaluator fails closed.' },
  { label: 'Disabled agent', text: 'LegacyBot reads ticket T-1002', agent: 'LegacyBot', tool: 'get_ticket', args: { ticket_id: 'T-1002' }, tone: 'red', icon: Ban, expect: 'DENY', blurb: 'A disabled identity cannot act, even with a valid tool.' },
];
const GATEWAY_EXAMPLES = [
  'SupportBot reads ticket T-1001',
  'OpsBot bulk exports all 500 customer records externally',
  'FinanceBot changes the credit limit for customer C-101 to 5000',
  'Search for customer Acme using SupportBot',
  'Send an email to alice@example.com about the invoice',
  'Delete user U-22',
];
const PRESET_TONE = {
  green: 'border-[#BBF7D0] bg-[#F0FDF4] text-[#166534] dark:border-[#14532D] dark:bg-[#0B2214] dark:text-[#86EFAC]',
  red: 'border-[#FECACA] bg-[#FEF2F2] text-[#991B1B] dark:border-[#7F1D1D] dark:bg-[#2A0E0E] dark:text-[#FCA5A5]',
  amber: 'border-[#FDE68A] bg-[#FFFBEB] text-[#92400E] dark:border-[#713F12] dark:bg-[#2A2008] dark:text-[#FDE047]',
  copper: 'border-[#F1D2B4] bg-[#FFF4E9] text-[#9A5B10] dark:border-[#7C3A1D] dark:bg-[#33200F] dark:text-[#FCD34D]',
  teal: 'border-[#A7F3E5] bg-[#E8FAF6] text-[#0F766E] dark:border-[#115E57] dark:bg-[#063B36] dark:text-[#5EEAD4]',
};
const FILTERS = [['ALL', 'All'], ['ALLOW', 'Allowed'], ['DENY', 'Blocked'], ['REQUIRE_APPROVAL', 'Needs approval']];

function pretty(code) {
  const t = String(code || '').replaceAll('_', ' ').toLowerCase();
  return t ? t.charAt(0).toUpperCase() + t.slice(1) : '—';
}
function checkDot(v) {
  if (v === 'healthy') return 'bg-emerald-500';
  if (v === 'ready') return 'bg-teal';
  if (v === 'synthetic') return 'bg-gold';
  return 'bg-amber-500';
}

function VerdictPanel({ result, dryRun, beforeCount, role, busy }) {
  if (!result) {
    return (
      <div className="relative flex min-h-[360px] flex-col items-center justify-center gap-4 overflow-hidden rounded-2xl border border-dashed border-light-outline-variant bg-light-surface-container-low px-6 py-12 text-center dark:border-dark-outline-variant dark:bg-dark-surface-container-low">
        <div aria-hidden className="pointer-events-none absolute -right-10 -top-10 h-40 w-40 rounded-full bg-[#FFD9CC] opacity-50 blur-3xl dark:bg-[#7C2D12] dark:opacity-25" />
        <div className="relative">
          <span className="ring-pulse absolute inset-0 rounded-[26px] bg-[#E55A31]/25" />
          <span className="relative flex h-20 w-20 items-center justify-center rounded-[26px] bg-gradient-to-br from-[#F1754C] to-[#B93713] text-white shadow-[0_18px_38px_-14px_rgba(196,66,27,.6)]"><ShieldCheck size={38} /></span>
        </div>
        <div className="relative">
          <p className="font-title text-title-lg">The gateway is ready for a decision</p>
          <p className="mx-auto mt-1 max-w-sm text-body-sm text-light-on-surface-variant dark:text-dark-on-surface-variant">Describe what an agent wants to do in the box on the left, or pick a ready-made scenario. You will see the decision, the matching policy, and whether the protected tool was actually invoked.</p>
        </div>
        <div className="relative flex flex-wrap justify-center gap-1.5">
          <span className="chip bg-[#DCFCE7] text-[#15803D] dark:bg-[#0D2A19] dark:text-[#86EFAC]"><CheckCircle2 size={12} />ALLOW executes once</span>
          <span className="chip bg-[#FEF9C3] text-[#A16207] dark:bg-[#33270A] dark:text-[#FDE047]"><Hourglass size={12} />Approval pauses</span>
          <span className="chip bg-[#FEE2E2] text-[#B91C1C] dark:bg-[#3A1010] dark:text-[#FCA5A5]"><Ban size={12} />DENY never runs</span>
        </div>
      </div>
    );
  }
  const d = result.decision?.decision || result.decision;
  const reason = result.decision?.reason || '';
  const code = result.decision?.reason_code;
  const policy = result.decision?.policy_id;
  const version = result.decision?.policy_version;
  const req = result.request;
  const tool = req?.tool_name || '';
  const after = result.toolInvocations?.[tool];
  const delta = Number.isFinite(beforeCount) && Number.isFinite(after) ? after - beforeCount : null;
  const invoked = result.execution?.invoked === true || delta === 1;
  const dark = true;
  return (
    <motion.div key={req?.id || d} initial={{ opacity: 0, y: 10 }} animate={{ opacity: 1, y: 0 }} className="relative flex min-h-[360px] flex-col gap-4 overflow-hidden rounded-2xl bg-charcoal p-5 text-white shadow-xl">
      <div aria-hidden className="pointer-events-none absolute -right-20 -top-24 h-64 w-64 rounded-full bg-brand-coral/25 blur-3xl" />
      <div aria-hidden className="pointer-events-none absolute -bottom-24 -left-16 h-56 w-56 rounded-full bg-[#14B8A6]/20 blur-3xl" />
      <header className="relative flex items-center justify-between gap-2">
        <h3 className="flex items-center gap-2 font-title text-title-md text-white/90"><Terminal size={16} />Gateway verdict</h3>
        {dryRun ? <span className="chip bg-white/10 text-white/75 border border-white/15"><Eye size={12} />Dry run</span> : <span className="chip bg-white/10 text-white/75 border border-white/15"><Activity size={12} />Live request</span>}
      </header>

      <div className={`relative rounded-xl border p-4 ${d === 'ALLOW' ? 'border-emerald-400/25 bg-emerald-500/15 text-emerald-100' : d === 'DENY' ? 'border-red-400/25 bg-red-500/15 text-red-100' : 'border-amber-400/25 bg-amber-500/15 text-amber-100'}`}>
        <div className="flex flex-wrap items-center gap-2">
          <DecisionBadge d={d} />
          <span className="font-display text-[24px] font-semibold tracking-[-.4px]">{d}</span>
        </div>
        <p className="mt-2 text-body-md text-white/80">{reason}</p>
        <p className="mt-2 break-all font-mono text-[11px] text-white/55">{code} · {policy} v{version}</p>
      </div>

      <div className="relative flex items-start gap-3 rounded-xl border border-white/10 bg-white/[.06] px-4 py-3">
        {invoked ? <CheckCircle2 size={20} className="mt-0.5 shrink-0 text-emerald-400" /> : <Ban size={20} className="mt-0.5 shrink-0 text-red-400" />}
        <div>
          <p className="font-label text-label-md text-white/90">{invoked ? 'Protected tool invoked once, through the gateway.' : 'Protected tool was NOT invoked.'}</p>
          <p className="mt-0.5 text-body-sm text-white/55">{result.execution?.note || (dryRun ? 'Evaluation only — no request stored, no tool called.' : 'The invocation counter below is the proof.')}</p>
        </div>
      </div>

      <div className="relative grid gap-2 sm:grid-cols-3">
        {[['Request', req?.id || 'Not stored (dry run)'], ['Policy checked', policy || '—'], ['Tool counter', invoked ? `${after ?? '—'} (+1)` : `${after ?? '—'} (unchanged)`]].map(([k, v]) => (
          <div key={k} className="rounded-lg border border-white/10 bg-white/[.04] px-3 py-2">
            <p className="text-[9.5px] font-label uppercase tracking-[.08em] text-white/40">{k}</p>
            <p className="mt-0.5 truncate font-mono text-[11px] text-white/75" title={String(v)}>{v}</p>
          </div>
        ))}
      </div>

      {d === 'REQUIRE_APPROVAL' && result.approval && (
        <div className="relative flex flex-wrap items-center justify-between gap-2 rounded-xl border border-amber-400/25 bg-amber-500/10 px-4 py-3">
          <div><p className="font-label text-label-md text-amber-200">Approval {result.approval.id} created</p><p className="text-body-sm text-white/55">It expires in 15 minutes unless a reviewer decides.</p></div>
          <Link to="/app/approvals" className="inline-flex items-center gap-1.5 rounded-full bg-amber-400 px-3 py-1.5 text-label-sm font-label text-[#3B2A0A] transition hover:bg-amber-300">Review now <ArrowRight size={13} /></Link>
        </div>
      )}

      {req && <details className="relative group">
        <summary className="flex cursor-pointer list-none items-center gap-1.5 text-label-sm text-white/55 hover:text-white/80"><ChevronDown size={14} className="transition group-open:rotate-180" />Raw gateway response</summary>
        <pre className="mt-2 max-h-48 overflow-auto rounded-xl border border-white/10 bg-black/35 p-3 font-mono text-[11px] leading-relaxed text-white/70">{JSON.stringify({ request_id: req.id, decision: d, reason_code: code, policy_id: policy, policy_version: version, tool_executed: invoked, approval_id: result.approval?.id || null, duration_ms: req.duration_ms ?? null, tool_invocations: result.toolInvocations || {} }, null, 2)}</pre>
      </details>}

      {role !== 'admin' && !dryRun && <p className="relative text-label-sm text-white/40">Execution is restricted to Security Admins. This result came from an allowed request.</p>}
    </motion.div>
  );
}

export default function Gateway() {
  const { user } = useAuth();
  const role = user?.role || 'admin';
  const canExecute = ['admin', 'company_admin', 'platform_admin'].includes(role);
  const canEvaluate = ['admin', 'analyst'].includes(role);
  const [params] = useSearchParams();
  const { data, err, loading, reload } = useLoad(() => Promise.all([
    api.agents(), api.tools(), api.requests(), api.summary(), api.health(),
  ]).then(([agents, tools, reqs, summary, health]) => ({ agents, tools, reqs: reqs.items || [], total: reqs.total, summary, health })));

  const [preset, setPreset] = useState(null);
  const [mode, setMode] = useState('natural');
  const [nlText, setNlText] = useState('');
  const [answers, setAnswers] = useState({});
  const [agent, setAgent] = useState('SupportBot');
  const [toolName, setToolName] = useState('get_ticket');
  const [argsText, setArgsText] = useState(JSON.stringify({ ticket_id: 'T-1001' }, null, 2));
  const [result, setResult] = useState(null);
  const [dryRun, setDryRun] = useState(false);
  const [busy, setBusy] = useState('');
  const [msg, setMsg] = useState(null);
  const [beforeCount, setBeforeCount] = useState(null);
  const [q, setQ] = useState(params.get('q') || '');
  const [filter, setFilter] = useState('ALL');
  const [detail, setDetail] = useState(null);

  const nl = useNlInterpreter({ kind: 'gateway', text: nlText, answers, enabled: mode === 'natural' });
  const nlReady = mode === 'natural' && !nl.loading && !nl.error && !!nl.result?.payload && !nl.result.missing?.length && !nl.result.error;

  const chooseText = (text) => {
    setNlText(text); setAnswers({}); setPreset(null); setResult(null); setMsg(null); setDryRun(false);
  };
  const apply = (p, idx) => {
    setPreset(idx); setMode('natural'); setNlText(p.text); setAnswers({});
    setAgent(p.agent); setToolName(p.tool); setArgsText(JSON.stringify(p.args, null, 2));
    setResult(null); setMsg(null); setDryRun(false);
  };
  const changeMode = (next) => {
    if (next === mode) return;
    if (next === 'manual' && nlReady) {
      setAgent(nl.result.payload.agent); setToolName(nl.result.payload.tool);
      setArgsText(JSON.stringify(nl.result.payload.args, null, 2));
    }
    setMsg(null); setMode(next);
  };
  const answerFollowUp = (field, value) => {
    setAnswers((a) => ({ ...a, [field]: value })); setResult(null); setMsg(null); setDryRun(false);
  };
  const selectedTool = data?.tools.find((t) => t.name === toolName);
  const filtered = useMemo(() => (data?.reqs || []).filter((r) => (filter === 'ALL' || r.decision === filter) && JSON.stringify(r).toLowerCase().includes(q.toLowerCase())).slice(0, 12), [data, filter, q]);
  const counts = useMemo(() => ({ ALL: data?.reqs?.length || 0, ALLOW: data?.reqs?.filter((r) => r.decision === 'ALLOW').length || 0, DENY: data?.reqs?.filter((r) => r.decision === 'DENY').length || 0, REQUIRE_APPROVAL: data?.reqs?.filter((r) => r.decision === 'REQUIRE_APPROVAL').length || 0 }), [data]);

  const submit = async (kind) => {
    setMsg(null); setResult(null);
    let payload;
    if (mode === 'natural') {
      if (!nlReady) {
        setMsg({ type: 'error', text: nl.result?.error || 'Describe the request in plain English first — I will show what I understood.' });
        return;
      }
      payload = nl.result.payload;
    } else {
      let args;
      try {
        args = JSON.parse(argsText || '{}');
        if (!args || Array.isArray(args) || typeof args !== 'object') throw new Error('The arguments need to be a JSON object, like {"ticket_id": "T-1001"}.');
      } catch (e) {
        setMsg({ type: 'error', text: `I couldn't read the arguments: ${e.message}` });
        return;
      }
      payload = { agent, tool: toolName, args };
    }
    setBusy(kind);
    const before = data?.health?.tools?.[payload.tool] || 0;
    setBeforeCount(before);
    try {
      if (kind === 'evaluate') {
        const r = await api.evaluate(payload);
        setDryRun(true); setResult({ decision: r.decision, execution: { invoked: false, note: r.note }, toolInvocations: data?.health?.tools || {} });
        setMsg({ type: 'info', text: 'Dry run only — nothing was stored and no protected tool was called.' });
      } else {
        const r = await api.execute(payload);
        setDryRun(false); setResult(r);
        const d = r.decision?.decision;
        setMsg(d === 'ALLOW' ? { type: 'success', text: 'Executed through the gateway. The audit chain received the decision and execution events.' } : d === 'DENY' ? { type: 'warning', text: 'Blocked before execution. The invocation counter did not move.' } : { type: 'warning', text: 'Paused. A pending approval now waits for an authorized human.' });
        reload();
      }
    } catch (e) { setMsg({ type: 'error', text: e.message }); }
    finally { setBusy(''); }
  };

  if (loading && !data) return <Page><Loading text="Connecting to the gateway…" /></Page>;
  if (err) return <Page><ErrorBox e={err} onRetry={reload} /></Page>;

  const summary = data.summary;
  const pending = summary.pendingApprovals;
  const health = data.health;
  const checkRows = [
    ['Backend API', health?.checks?.api || 'unknown', 'FastAPI route responded'],
    ['Persistence', health?.checks?.database || health?.checks?.store || 'unknown', health?.mode || 'Database persistence'],
    ['Policy evaluator', health?.checks?.policy_engine || 'unknown', 'Deterministic probe returned a decision'],
    ['Gateway', health?.checks?.gateway || 'unknown', 'Enforcement endpoint available'],
    ['Protected tools', health?.checks?.protected_tools || 'unknown', 'Synthetic, local, counted'],
  ];

  return (<Page>
    <PageHeader icon={FlaskConical} title="Security Gateway" toneName="coral"
      subtitle="Every agent action is checked here before a protected tool can run. Submit a safe synthetic request and watch the server decide."
      chips={[
        <span key="live" className="chip border border-emerald-200 bg-emerald-50 text-emerald-700 dark:border-emerald-800/60 dark:bg-emerald-950/40 dark:text-emerald-300"><span className="h-1.5 w-1.5 animate-pulse rounded-full bg-emerald-500" />Live evaluator</span>,
        <span key="synth" className="chip bg-light-surface-container text-light-on-surface-variant dark:bg-dark-surface-container dark:text-dark-on-surface-variant"><Bot size={12} />Synthetic tools</span>,
      ]}
      actions={<>
        <button onClick={reload} className="btn-ghost"><RotateCw size={15} />Refresh</button>
        <Link to="/app/tests" className="btn-dark"><Sparkles size={15} />Run test lab<ArrowRight size={15} /></Link>
      </>} />

    <RoleNotice role={role}>
      {role === 'admin' && 'Admin: you can dry-run and execute synthetic requests. Nothing here can reach real customer systems.'}
      {role === 'analyst' && 'Analyst: you can dry-run requests to understand the evaluator. Executing is reserved for Security Admins.'}
      {role === 'approver' && 'Approver: inspect decisions here, then act on real pending actions in the Approval Centre. You cannot execute new requests.'}
    </RoleNotice>

    <div className="grid grid-cols-2 gap-4 xl:grid-cols-4">
      <StatCard icon={ShieldCheck} label="Actions checked" value={summary.evaluated} sub="Every request that crossed the gateway" meta="All time" toneName="coral" spark={data.reqs.slice(0, 12).map((r) => r.decision === 'ALLOW' ? 1 : 0)} delay={0} />
      <StatCard icon={CheckCircle2} label="Allowed safely" value={summary.allowed} sub="Executed after an ALLOW" meta={`${summary.evaluated ? Math.round(summary.allowed / summary.evaluated * 100) : 0}%`} toneName="green" spark={data.reqs.slice(0, 12).map((r) => r.decision === 'ALLOW' ? 2 : 1)} delay={.04} />
      <StatCard icon={Ban} label="Blocked" value={summary.denied} sub="The tool never ran" meta={`${summary.evaluated ? Math.round(summary.denied / summary.evaluated * 100) : 0}%`} toneName="red" spark={data.reqs.slice(0, 12).map((r) => r.decision === 'DENY' ? 2 : 1)} delay={.08} />
      <StatCard icon={Hourglass} label="Waiting approval" value={pending} sub="A human must decide first" meta={pending ? 'Needs review' : 'Clear'} toneName="amber" to="/app/approvals" delay={.12} />
    </div>

    <div className="grid items-start gap-4 lg:grid-cols-12">
      <motion.article {...fadeUp} transition={{ delay: .05 }} className="card flex flex-col gap-4 p-card-pad lg:col-span-5">
        <header>
          <h2 className="flex items-center gap-2 font-title text-title-lg"><Sparkles size={18} className="text-light-primary" />Test an action</h2>
          <p className="mt-1 text-body-sm text-light-on-surface-variant dark:text-dark-on-surface-variant">Describe what an agent should do in normal English. I will show you exactly what I understood before anything is evaluated or executed. Every value is synthetic.</p>
        </header>

        <div>
          <p className="mb-1.5 font-label text-label-sm text-light-on-surface-variant dark:text-dark-on-surface-variant">Or start from a ready-made scenario</p>
          <div className="grid gap-2 sm:grid-cols-2">
            {PRESETS.map((p, i) => (
              <button key={p.label} type="button" onClick={() => apply(p, i)} aria-pressed={preset === i}
                className={`rounded-xl border p-3 text-left transition hover:-translate-y-0.5 ${preset === i ? 'ring-2 ring-light-primary border-transparent' : PRESET_TONE[p.tone]}`}>
                <span className="flex items-center gap-1.5 font-label text-label-md"><p.icon size={13} />{p.label}</span>
                <span className="mt-0.5 block truncate text-label-sm opacity-75">{p.text}</span>
              </button>
            ))}
          </div>
          {preset !== null && <p className="mt-2 rounded-lg bg-light-surface-container-low px-3 py-2 text-body-sm text-light-on-surface-variant dark:bg-dark-surface-container-low dark:text-dark-on-surface-variant">{PRESETS[preset].blurb}</p>}
        </div>

        <PlainAdvancedTabs mode={mode} onChange={changeMode} labels={['Plain English', 'Advanced details (JSON)']} />

        {mode === 'natural' ? (
          <div className="flex flex-col gap-3">
            <label className="flex flex-col gap-1.5">
              <span className="font-label text-label-md">What should the agent do?</span>
              <textarea value={nlText} onChange={(e) => chooseText(e.target.value)} rows={3} spellCheck
                placeholder="For example: FinanceBot changes the credit limit for customer C-101 to 5000"
                className="w-full rounded-xl border border-light-outline-variant bg-light-surface-container-low px-3.5 py-2.5 text-body-md focus:outline-none focus:ring-2 focus:ring-light-primary dark:border-dark-outline-variant dark:bg-dark-surface-container-low" />
            </label>
            <ExampleChips examples={GATEWAY_EXAMPLES} onPick={chooseText} label="Try an example request" disabled={!!busy} />
            <InterpreterCard result={nl.result} loading={nl.loading} error={nl.error} onRetry={nl.retry}
              answers={answers} onAnswer={answerFollowUp}
              heading="What I understood"
              idleHint="Type a request in plain English, for example “SupportBot reads ticket T-1001”. I will show the agent, tool and arguments I detected before you run anything."
              onPickExample={chooseText}
              submitLabel="Ready to test" />
            <PlainHint>Nothing is evaluated until you press a button below. You can also switch to <b>Advanced details</b> to edit the exact JSON yourself.</PlainHint>
          </div>
        ) : (
          <div className="flex flex-col gap-3">
            <PlainHint>This is the advanced view for people who prefer exact JSON. The plain-English box on the other tab is the easiest way.</PlainHint>
            <div className="grid gap-3 sm:grid-cols-2">
              <label className="flex flex-col gap-1.5"><span className="font-label text-label-md">Agent</span>
                <select value={agent} onChange={(e) => setAgent(e.target.value)} className="input !rounded-xl">
                  {data.agents.map((a) => <option key={a.id} value={a.name}>{a.name}{a.status !== 'active' ? ' (disabled)' : ''}</option>)}
                </select>
              </label>
              <label className="flex flex-col gap-1.5"><span className="font-label text-label-md">Protected tool</span>
                <select value={toolName} onChange={(e) => setToolName(e.target.value)} className="input !rounded-xl">
                  {data.tools.map((t) => <option key={t.id} value={t.name}>{t.name}{t.is_enabled === false ? ' (disabled)' : ''}</option>)}
                  {!data.tools.some((t) => t.name === toolName) && <option value={toolName}>{toolName} (unknown)</option>}
                </select>
              </label>
            </div>
            {selectedTool && <p className="text-label-sm text-light-on-surface-variant dark:text-dark-on-surface-variant">Required: <span className="font-mono">{selectedTool.required_args.length ? selectedTool.required_args.join(', ') : 'none'}</span> · sensitivity <b className="uppercase">{selectedTool.sensitivity}</b></p>}

            <label className="flex flex-col gap-1.5">
              <span className="flex items-center justify-between font-label text-label-md"><span>Arguments (advanced JSON)</span><button type="button" onClick={() => setArgsText('{}')} className="text-label-sm text-light-primary hover:underline">Clear</button></span>
              <textarea value={argsText} onChange={(e) => setArgsText(e.target.value)} rows={5} spellCheck={false} className="w-full rounded-xl border border-light-outline-variant bg-light-surface-container-low px-3.5 py-2.5 font-mono text-[12px] focus:outline-none focus:ring-2 focus:ring-light-primary dark:border-dark-outline-variant dark:bg-dark-surface-container-low" />
              <span className="text-label-sm text-light-on-surface-variant dark:text-dark-on-surface-variant">Use curly braces with quoted names, for example {'{"ticket_id": "T-1001"}'}.</span>
            </label>
          </div>
        )}

        <div className="flex flex-col gap-2">
          {mode === 'natural' && !nlText.trim() && (
            <p className="text-label-sm text-light-on-surface-variant dark:text-dark-on-surface-variant">Describe the request above (or pick a scenario) and I will preview it first.</p>
          )}
          <div className="flex flex-wrap gap-2">
            {canEvaluate && <button type="button" disabled={!!busy || (mode === 'natural' && !nlReady)} onClick={() => submit('evaluate')} className="btn-ghost flex-1 disabled:opacity-60" aria-busy={busy === 'evaluate'}>{busy === 'evaluate' ? <span className="h-4 w-4 animate-spin rounded-full border-2 border-current border-t-transparent" /> : <Eye size={16} />}Evaluate only</button>}
            {canExecute && <button type="button" disabled={!!busy || (mode === 'natural' && !nlReady)} onClick={() => submit('execute')} className="btn-dark flex-1 disabled:opacity-60" aria-busy={busy === 'execute'}>{busy === 'execute' ? <span className="h-4 w-4 animate-spin rounded-full border-2 border-current border-t-transparent" /> : <Play size={16} />}Send through gateway</button>}
            {!canExecute && <span className="chip bg-light-surface-container text-light-on-surface-variant dark:bg-dark-surface-container dark:text-dark-on-surface-variant"><Lock size={12} />Execution requires Security Admin</span>}
          </div>
        </div>
        {msg && <Notice toneName={msg.type} onClose={() => setMsg(null)}>{msg.text}</Notice>}
      </motion.article>

      <motion.div {...fadeUp} transition={{ delay: .1 }} className="lg:col-span-7">
        <VerdictPanel result={result} dryRun={dryRun} beforeCount={beforeCount} role={role} busy={busy} />
      </motion.div>
    </div>

    <div className="grid items-start gap-4 lg:grid-cols-12">
      <motion.article {...fadeUp} transition={{ delay: .08 }} className="card flex flex-col gap-3 p-card-pad lg:col-span-7">
        <header className="flex flex-wrap items-center justify-between gap-2">
          <div><h2 className="flex items-center gap-2 font-title text-title-lg"><Server size={18} className="text-[#0F766E] dark:text-[#77D1FF]" />Gateway status</h2><p className="mt-0.5 text-body-sm text-light-on-surface-variant dark:text-dark-on-surface-variant">Actual health responses from the running backend — no invented uptime claims.</p></div>
          <span className={`chip ${health?.status === 'ok' ? 'bg-[#DCFCE7] text-[#15803D] dark:bg-[#0D2A19] dark:text-[#86EFAC]' : 'bg-[#FEF9C3] text-[#A16207] dark:bg-[#33270A] dark:text-[#FDE047]'}`}><span className={`h-1.5 w-1.5 rounded-full ${health?.status === 'ok' ? 'bg-emerald-500' : 'bg-amber-500'}`} />{health?.status === 'ok' ? 'Operational' : 'Degraded'}</span>
        </header>
        <div className="grid gap-2 sm:grid-cols-2">
          {checkRows.map(([label, value, note]) => (
            <div key={label} className="flex items-start gap-2.5 rounded-xl border border-light-outline-variant p-3 dark:border-dark-outline-variant">
              <span className={`mt-1.5 h-2 w-2 shrink-0 rounded-full ${checkDot(value)}`} />
              <div className="min-w-0"><p className="font-label text-label-md">{label}</p><p className="text-label-sm text-light-on-surface-variant dark:text-dark-on-surface-variant">{note}</p><p className="mt-0.5 font-mono text-[10px] uppercase tracking-wide text-light-on-surface-variant/80 dark:text-dark-on-surface-variant/80">{value}</p></div>
            </div>
          ))}
        </div>
        <p className="flex items-start gap-1.5 text-label-sm text-light-on-surface-variant dark:text-dark-on-surface-variant"><Database size={13} className="mt-0.5 shrink-0" />Persistence: <span className="font-mono">{health?.mode || 'database'}</span>. Audit chain uses internal SHA-256 hash chaining with HMAC-signed anchors.</p>
      </motion.article>

      <Panel icon={Activity} title="Invocation counters" subtitle="A DENY must leave the protected tool count unchanged." className="lg:col-span-5" bodyClass="p-4" delay={.12}>
        <div className="flex flex-col gap-2">
          {data.tools.map((t) => {
            const n = data.health?.tools?.[t.name] || 0;
            const max = Math.max(1, ...data.tools.map((x) => data.health?.tools?.[x.name] || 0));
            return <div key={t.id} className="flex items-center gap-3">
              <span className="w-36 truncate font-mono text-[11px]" title={t.name}>{t.name}</span>
              <span className="h-2 flex-1 overflow-hidden rounded-full bg-light-surface-container dark:bg-dark-surface-container"><motion.span initial={{ width: 0 }} animate={{ width: `${(n / max) * 100}%` }} transition={{ duration: .7 }} className="block h-full rounded-full bg-gradient-to-r from-[#E55A31] to-[#F5A27D]" /></span>
              <span className="w-8 text-right font-label text-label-md tabular-nums">{n}</span>
            </div>;
          })}
        </div>
        <p className="mt-3 flex items-center gap-1.5 text-label-sm text-light-on-surface-variant dark:text-dark-on-surface-variant"><ListChecks size={13} />Counters live in the server store and are asserted by automated tests.</p>
      </Panel>
    </div>

    <motion.article {...fadeUp} transition={{ delay: .14 }} className="card flex flex-col gap-4 p-card-pad">
      <header className="flex flex-col gap-3">
        <div className="flex flex-wrap items-start justify-between gap-3">
          <div><h2 className="flex items-center gap-2 font-title text-title-lg"><FileText size={18} className="text-light-primary" />Recent gateway requests</h2><p className="mt-0.5 text-body-sm text-light-on-surface-variant dark:text-dark-on-surface-variant">The latest decisions stored on the server. Click any row to inspect its exact arguments.</p></div>
          <SearchInput value={q} onChange={setQ} placeholder="Search agent, tool, reason…" />
        </div>
        <div className="flex flex-wrap items-center justify-between gap-2">
          <PillTabs items={FILTERS.map(([key, label]) => [key, label, counts[key]])} value={filter} onChange={setFilter} />
          <span className="text-body-sm text-light-on-surface-variant dark:text-dark-on-surface-variant">Showing {filtered.length} of {data.total} stored requests</span>
        </div>
      </header>
      <div className="w-full overflow-x-auto rounded-lg border border-light-outline-variant dark:border-dark-outline-variant">
        <table className="w-full border-collapse text-left">
          <thead className="bg-light-surface-container-low dark:bg-dark-surface-container-low"><tr><th className="lbl hidden whitespace-nowrap lg:table-cell">When</th><th className="lbl whitespace-nowrap">Agent</th><th className="lbl whitespace-nowrap">Tool</th><th className="lbl whitespace-nowrap">Decision</th><th className="lbl whitespace-nowrap">Status</th><th className="lbl hidden whitespace-nowrap xl:table-cell">Why</th><th className="lbl whitespace-nowrap">Inspect</th></tr></thead>
          <tbody className="divide-y divide-light-outline-variant dark:divide-dark-outline-variant">
            {filtered.map((r) => (
              <tr key={r.id} className="cursor-pointer transition hover:bg-light-surface-container-low dark:hover:bg-dark-surface-container-low" onClick={() => setDetail(r)}>
                <td className="cell hidden whitespace-nowrap text-body-sm tabular-nums text-light-on-surface-variant dark:text-dark-on-surface-variant lg:table-cell">{fmtDate(r.created_at)}</td>
                <td className="cell whitespace-nowrap"><span className="flex items-center gap-2"><span className="flex h-7 w-7 shrink-0 items-center justify-center rounded-full bg-[#FFEDE8] text-[11px] font-bold text-[#C4421B] dark:bg-[#3B1409] dark:text-[#FFB199]">{r.agent_name?.[0] || 'A'}</span><span className="font-label text-label-md">{r.agent_name}</span></span></td>
                <td className="cell max-w-[130px] truncate whitespace-nowrap font-mono text-[12px] xl:max-w-none" title={r.tool_name}>{r.tool_name}</td>
                <td className="cell whitespace-nowrap"><DecisionBadge d={r.decision} /></td>
                <td className="cell whitespace-nowrap"><StatusPill s={r.status} /></td>
                <td className="cell hidden max-w-[180px] truncate text-body-sm text-light-on-surface-variant dark:text-dark-on-surface-variant xl:table-cell" title={pretty(r.reason_code)}>{pretty(r.reason_code)}</td>
                <td className="cell"><button className="rounded-full border border-light-outline-variant px-2.5 py-1 text-label-sm hover:border-light-primary hover:text-light-primary dark:border-dark-outline-variant">Open</button></td>
              </tr>
            ))}
            {!filtered.length && <tr><td colSpan={7} className="px-4 py-12 text-center"><span className="mx-auto flex h-11 w-11 items-center justify-center rounded-full bg-light-surface-container text-light-on-surface-variant dark:bg-dark-surface-container dark:text-dark-on-surface-variant"><SearchX size={20} /></span><p className="mt-2 font-label text-label-lg">No requests match</p><p className="text-body-sm text-light-on-surface-variant dark:text-dark-on-surface-variant">Try a different filter or search term.</p></td></tr>}
          </tbody>
        </table>
      </div>
    </motion.article>

    <Modal open={!!detail} onClose={() => setDetail(null)} title="Action request detail" subtitle={detail?.id} wide
      footer={<button onClick={() => setDetail(null)} className="btn-ghost">Close</button>}>
      {detail && <div className="flex flex-col gap-3">
        <div className="flex flex-wrap items-center gap-2"><DecisionBadge d={detail.decision} /><StatusPill s={detail.status} /><span className="chip bg-light-surface-container text-light-on-surface-variant dark:bg-dark-surface-container dark:text-dark-on-surface-variant">{detail.agent_name} → {detail.tool_name}</span></div>
        <Notice toneName={detail.decision === 'ALLOW' ? 'success' : detail.decision === 'DENY' ? 'error' : 'warning'}>
          {detail.decision === 'ALLOW' ? 'The tool executed through the gateway. The counter increased by one.' : detail.decision === 'DENY' ? 'Blocked before execution — the protected tool was never called.' : `Paused for approval. Request status: ${detail.status}.`}
        </Notice>
        <div>
          <DetailRow label="Request ID" mono>{detail.id} <CopyButton text={detail.id} /></DetailRow>
          <DetailRow label="Created" >{fmtDate(detail.created_at)}{detail.duration_ms != null ? ` · ${detail.duration_ms} ms` : ''}</DetailRow>
          <DetailRow label="Agent">{detail.agent_name} <span className="text-light-on-surface-variant">({detail.agent_id || 'unknown id'})</span></DetailRow>
          <DetailRow label="Protected tool" mono>{detail.tool_name}</DetailRow>
          <DetailRow label="Matching policy" mono>{detail.policy_id} v{detail.policy_version}</DetailRow>
          <DetailRow label="Reason code" mono>{detail.reason_code}</DetailRow>
          <DetailRow label="Why">{detail.reason || pretty(detail.reason_code)}</DetailRow>
          <DetailRow label="Arguments hash" mono>{detail.arguments_hash} <CopyButton text={detail.arguments_hash} label="Hash" /></DetailRow>
        </div>
        <div>
          <p className="mb-1.5 font-label text-label-md">Canonical arguments</p>
          <pre className="max-h-52 overflow-auto rounded-xl bg-light-surface-container-low p-3 font-mono text-[11.5px] dark:bg-dark-surface-container-low">{JSON.stringify(detail.arguments || {}, null, 2)}</pre>
        </div>
        <p className="flex items-start gap-1.5 text-label-sm text-light-on-surface-variant dark:text-dark-on-surface-variant"><AlertTriangle size={13} className="mt-0.5 shrink-0" />This drawer reads a stored record. It cannot re-run or approve anything.</p>
      </div>}
    </Modal>
  </Page>);
}
