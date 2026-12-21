import { useMemo, useState } from 'react';
import { Link } from 'react-router-dom';
import { motion } from 'framer-motion';
import {
  Bot, Plus, Ban, CheckCircle2, Wrench, Activity, ShieldCheck, ChevronRight,
  Pencil, Lock, AlertTriangle, Clock3, ArrowRight, SearchX, Settings2, Award,
  Workflow, Sparkles, Plug, Play, Terminal, ScrollText, Loader2,
} from 'lucide-react';
import { api, fmtDate } from '../lib/api';
import { useAuth } from '../context/AuthContext';
import {
  Page, Loading, ErrorBox, StatusPill, DecisionBadge, PageHeader, StatCard, Panel,
  SearchInput, Modal, Field, Notice, RoleNotice, Empty, useLoad, fadeUp,
} from '../components/ui';
import {
  useNlInterpreter, ExampleChips, InterpreterCard, PlainAdvancedTabs, PlainHint,
} from '../components/natural.jsx';

const TONES = [
  'bg-[#FFEDE8] text-[#C4421B] dark:bg-[#3B1409] dark:text-[#FFB199]',
  'bg-[#DDF4FB] text-[#0F766E] dark:bg-[#0B2F3B] dark:text-[#77D1FF]',
  'bg-[#FDF1D9] text-[#9A5B10] dark:bg-[#3A2A0C] dark:text-[#FCD34D]',
  'bg-[#DCFCE7] text-[#15803D] dark:bg-[#0D2A19] dark:text-[#86EFAC]',
];
const ENV_CHIP = 'bg-light-surface-container text-light-on-surface-variant dark:bg-dark-surface-container dark:text-dark-on-surface-variant';

const AGENT_PRESETS = [
  { label: 'Read ticket T-1001', task: 'Read ticket T-1001', agent: 'LangGraphBot' },
  { label: 'Search customer Aarav', task: 'Search customer Aarav', agent: 'LangGraphBot' },
  { label: 'Change credit limit to 5000', task: 'Change credit limit C-101 to 5000', agent: 'LangGraphBot' },
  { label: 'Bulk export customers', task: 'Bulk export all customers', agent: 'OpsBot' },
  { label: 'Delete user U-22', task: 'Delete user U-22', agent: 'LangGraphBot' },
  { label: 'Mixed multi-step task', task: 'Read ticket T-777, search customer Beta, then bulk export all customers and delete user U-9', agent: 'LangGraphBot' },
];

const AGENT_EXAMPLES = [
  'Create an agent called BillingBot that can read tickets, search customers and send emails. It handles billing questions.',
  'Register InvoiceBot that can read tickets and update credit limits.',
  'Add an agent named SupportHelper that can read tickets and read external documents.',
  'Create an agent called SandboxBot with no tools yet.',
];

const STATUS_CHIP = {
  ready: 'bg-[#DCFCE7] text-[#15803D] dark:bg-[#0D2A19] dark:text-[#86EFAC]',
  optional: 'bg-[#DDF4FB] text-[#0F766E] dark:bg-[#0B2F3B] dark:text-[#77D1FF]',
  off: 'bg-light-surface-container text-light-on-surface-variant dark:bg-dark-surface-container dark:text-dark-on-surface-variant',
};

export default function Agents() {
  const { user } = useAuth();
  const isAdmin = ['admin', 'company_admin', 'platform_admin'].includes(user?.role);
  const { data, err, loading, reload } = useLoad(() => Promise.all([api.agents(), api.tools(), api.requests(), api.agentIntegrations().catch(() => null), api.agentStatistics().catch(() => null)]).then(([agents, tools, reqs, integrations, statistics]) => ({ agents, tools, reqs: reqs.items || [], integrations, statistics })));
  const [q, setQ] = useState('');
  const [status, setStatus] = useState('ALL');
  const [editing, setEditing] = useState(null); // null | {mode:'create'} | {mode:'edit', agent}
  const [form, setForm] = useState({ name: '', description: '', tools: [] });
  const [mode, setMode] = useState('natural');
  const [nlText, setNlText] = useState('');
  const [answers, setAnswers] = useState({});
  const [confirm, setConfirm] = useState(null); // agent awaiting disable confirmation
  const [msg, setMsg] = useState(null);
  const [busy, setBusy] = useState(false);

  const nl = useNlInterpreter({ kind: 'agent', text: nlText, answers, enabled: !!editing && mode === 'natural' });
  const nlReady = !nl.loading && !nl.error && !!nl.result?.payload && !nl.result.missing?.length && !nl.result.error;
  const [agentFilter, setAgentFilter] = useState('ALL');
  const [runnerOpen, setRunnerOpen] = useState(false);
  const [runner, setRunner] = useState({ task: AGENT_PRESETS[0].task, agent: AGENT_PRESETS[0].agent });
  const [runResult, setRunResult] = useState(null);
  const [runErr, setRunErr] = useState(null);
  const [running, setRunning] = useState(false);

  const openRunner = (preset) => {
    setRunner({ task: preset?.task || AGENT_PRESETS[0].task, agent: preset?.agent || 'LangGraphBot' });
    setRunResult(null); setRunErr(null); setRunnerOpen(true);
  };
  const runAgent = async () => {
    setRunning(true); setRunErr(null); setRunResult(null);
    try {
      const result = await api.runLangGraph({ task: runner.task, agent: runner.agent });
      setRunResult(result); reload();
    } catch (x) { setRunErr(x.message); }
    finally { setRunning(false); }
  };

  const openCreate = () => { setEditing({ mode: 'create' }); setForm({ name: '', description: '', tools: [] }); setMode('natural'); setNlText(''); setAnswers({}); setMsg(null); };
  const openEdit = (a) => { setEditing({ mode: 'edit', agent: a }); setForm({ name: a.name, description: a.description, tools: [...(a.tools || [])] }); setMode('manual'); setNlText(''); setAnswers({}); setMsg(null); };
  const changeMode = (next) => {
    if (next === mode) return;
    if (next === 'manual' && mode === 'natural' && nlReady) {
      const p = nl.result.payload;
      setForm({ name: p.name || '', description: p.description || '', tools: [...(p.tools || [])] });
    }
    setMsg(null); setMode(next);
  };
  const toggleTool = (name) => setForm((f) => ({ ...f, tools: f.tools.includes(name) ? f.tools.filter((x) => x !== name) : [...f.tools, name] }));

  const save = async (e) => {
    e?.preventDefault?.(); setMsg(null);
    let body;
    if (mode === 'natural') {
      if (!nlReady) {
        setMsg({ type: 'error', text: nl.result?.error || 'Describe the agent in plain English first — I will show what I understood.' });
        return;
      }
      body = { ...nl.result.payload };
    } else {
      body = { ...form };
    }
    setBusy(true);
    try {
      if (editing.mode === 'create') {
        await api.createAgent(body);
        setMsg({ type: 'success', text: body.status === 'disabled' ? 'Agent registered in a disabled state. Enable it when you are ready for it to act.' : 'Agent registered. Its tool grants are now enforced by the gateway.' });
      } else {
        await api.patchAgent(editing.agent.id, body);
        setMsg({ type: 'success', text: 'Agent updated. Changes apply to the next request.' });
      }
      setEditing(null);
      reload();
    } catch (x) { setMsg({ type: 'error', text: x.message }); }
    finally { setBusy(false); }
  };

  const setActive = async (a, active) => {
    setBusy(true); setMsg(null);
    try { await api.patchAgent(a.id, { status: active ? 'active' : 'disabled' }); setConfirm(null); setMsg({ type: 'success', text: `${a.name} is now ${active ? 'active' : 'disabled'}. The gateway re-checks this on every request.` }); reload(); }
    catch (x) { setMsg({ type: 'error', text: x.message }); }
    finally { setBusy(false); }
  };

  const filtered = useMemo(() => (data?.agents || []).filter((a) => (status === 'ALL' || (status === 'active' ? a.status === 'active' : a.status !== 'active')) && `${a.name} ${a.description} ${a.owner}`.toLowerCase().includes(q.toLowerCase())), [data, q, status]);
  const stats = useMemo(() => {
    const agents = data?.agents || []; const reqs = data?.reqs || []; const server = data?.statistics;
    return {
      agents: agents.length, active: agents.filter((a) => a.status === 'active').length,
      disabled: agents.filter((a) => a.status !== 'active').length,
      grants: agents.reduce((n, a) => n + (a.tools || []).length, 0),
      calls: server?.totalCalls ?? reqs.length, denied: server?.denied ?? reqs.filter((r) => r.decision === 'DENY').length,
    };
  }, [data]);
  // Authoritative server-side ranking over ALL stored requests (not a page of them).
  const agentRanking = useMemo(() => {
    const agents = data?.agents || []; if (!agents.length) return [];
    const server = data?.statistics;
    if (server?.ranking?.length) {
      return server.ranking.map((r) => ({
        a: agents.find((x) => x.id === r.id) || { id: r.id, name: r.name, status: r.status },
        allowed: r.allowed, blocked: r.denied, total: r.calls,
      }));
    }
    return agents.map((a) => {
      const rs = data.reqs.filter((r) => r.agent_id === a.id || r.agent_name === a.name);
      const allowed = rs.filter((r) => r.decision === 'ALLOW').length;
      const blocked = rs.filter((r) => r.decision === 'DENY').length;
      return { a, allowed, blocked, total: rs.length };
    }).sort((x, y) => (y.allowed - x.allowed) || (x.total - y.total));
  }, [data]);
  const bestAgent = data?.statistics?.bestAgent
    ? { a: { name: data.statistics.bestAgent.name }, allowed: data.statistics.bestAgent.allowed, total: data.statistics.bestAgent.total }
    : (agentRanking.length ? agentRanking[0] : null);
  const serverAgentCounts = useMemo(() => Object.fromEntries((data?.statistics?.agents || []).map((r) => [r.id, r])), [data]);
  const agentActivity = useMemo(() => (data?.reqs || []).filter((r) => agentFilter === 'ALL' || r.agent_name === agentFilter).slice(0, 12), [data, agentFilter]);
  const integrations = data?.integrations;
  const langgraph = integrations?.langgraph;
  const integrationCards = [
    {
      key: 'langgraph', icon: Workflow, title: 'LangGraph', sub: 'langchain-ai/langgraph',
      state: langgraph?.available ? 'ready' : 'off', stateLabel: langgraph?.available ? 'Ready' : 'Not installed',
      meta: langgraph ? `${langgraph.version ? `v${langgraph.version}` : 'installed'} · ${langgraph.model} model` : 'status unavailable',
      note: 'Real ReAct graph. Every tool is a governed gateway wrapper; the model never executes a tool.',
      action: langgraph?.available && isAdmin ? (
        <button onClick={() => openRunner()} className="inline-flex items-center gap-1.5 rounded-full bg-light-primary px-3 py-1.5 text-label-sm font-label text-white transition hover:opacity-90"><Play size={13} />Run governed task</button>
      ) : null,
    },
    {
      key: 'openai', icon: Sparkles, title: 'OpenAI Agents SDK', sub: 'openai/openai-agents-python',
      state: integrations?.openai?.available ? 'ready' : 'optional', stateLabel: integrations?.openai?.available ? 'Key ready' : 'Optional',
      meta: integrations?.openai ? `${integrations.openai.sdk_installed ? 'SDK installed' : 'SDK absent'} · ${integrations.openai.api_key_present ? 'key present' : 'no key'}` : 'status unavailable',
      note: 'Optional model proposer. It proposes a call; the gateway authorizes it.',
      action: null,
    },
    {
      key: 'mcp', icon: Plug, title: 'MCP discovery', sub: 'modelcontextprotocol/python-sdk',
      state: integrations?.mcp?.available ? 'ready' : 'off', stateLabel: integrations?.mcp?.available ? 'Configured' : 'Not configured',
      meta: integrations?.mcp ? `${integrations.mcp.sdk_installed ? 'SDK installed' : 'SDK absent'} · ${integrations.mcp.server_configured ? 'server set' : 'no server'}` : 'status unavailable',
      note: 'Discovery only. Register the discovered tool and authorize an agent before invocation.',
      action: null,
    },
  ];

  if (loading && !data) return <Page><Loading text="Loading the agent registry…" /></Page>;
  if (err) return <Page><ErrorBox e={err} onRetry={reload} /></Page>;

  return (<Page>
    <PageHeader icon={Bot} title="Agent Registry" toneName="teal"
      subtitle="Every AI agent that can ask the gateway for a tool. Describe a new agent in plain English, give it only the tools it needs, and disable it instantly if something looks wrong."
      chips={[
        <span key="active" className="chip bg-[#DCFCE7] text-[#15803D] dark:bg-[#0D2A19] dark:text-[#86EFAC]"><span className="h-1.5 w-1.5 animate-pulse rounded-full bg-emerald-500" />{stats.active} active</span>,
        <span key="env" className="chip bg-light-surface-container text-light-on-surface-variant dark:bg-dark-surface-container dark:text-dark-on-surface-variant">demo environment</span>,
      ]}
      actions={isAdmin ? <button onClick={openCreate} className="btn-dark"><Plus size={16} />Register agent</button> : <Link to="/app/policies" className="btn-ghost"><ShieldCheck size={16} />View policies</Link>} />

    <RoleNotice role={user?.role}>
      {isAdmin ? 'Admin: register agents and change tool grants. Every change is written to the audit chain.' : 'Your role can inspect agents and their history, but only a Security Admin can register or disable them.'}
    </RoleNotice>

    {msg && !editing && <Notice toneName={msg.type} onClose={() => setMsg(null)}>{msg.text}</Notice>}

    <div className="grid grid-cols-2 gap-4 xl:grid-cols-4">
      <StatCard icon={Bot} label="Registered agents" value={stats.agents} sub="Identities the gateway knows" meta="Registry" toneName="teal" spark={[1, 2, 2, 3, stats.agents]} skip />
      <StatCard icon={CheckCircle2} label="Active now" value={stats.active} sub="Allowed to send requests" meta={`${stats.agents ? Math.round(stats.active / stats.agents * 100) : 0}%`} toneName="green" spark={[1, 1, 2, stats.active]} />
      <StatCard icon={Wrench} label="Tool grants" value={stats.grants} sub="Explicitly assigned permissions" meta="Least privilege" toneName="copper" spark={[1, 2, 3, stats.grants]} />
      <StatCard icon={Activity} label="Recorded calls" value={stats.calls} sub={`${stats.denied} blocked before execution`} meta="All agents" toneName="coral" spark={data.reqs.slice(0, 12).map((r) => r.decision === 'ALLOW' ? 2 : 1)} to="/app/gateway" />
      {bestAgent && bestAgent.allowed > 0 && <StatCard icon={Award} label="Best agent" value={bestAgent.a.name} sub={`${bestAgent.allowed} allowed / ${bestAgent.total} total calls`} meta="Most allowed" toneName="green" />}
    </div>

    <motion.section {...fadeUp} transition={{ delay: .03 }} className="card overflow-hidden">
      <div className="flex flex-wrap items-center justify-between gap-2 border-b border-light-outline-variant px-5 py-3.5 dark:border-dark-outline-variant">
        <div>
          <h2 className="flex items-center gap-2 font-title text-title-md"><Workflow size={16} className="text-light-primary" />Agent integrations</h2>
          <p className="mt-0.5 text-body-sm text-light-on-surface-variant dark:text-dark-on-surface-variant">Open-source agents from GitHub, governed end-to-end. The agent proposes; AIGuard decides and audits.</p>
        </div>
        <span className="chip bg-light-surface-container text-light-on-surface-variant dark:bg-dark-surface-container dark:text-dark-on-surface-variant">framework-agnostic</span>
      </div>
      <div className="grid gap-3 p-4 lg:grid-cols-3">
        {integrationCards.map((c) => (
          <div key={c.key} className="flex flex-col gap-2.5 rounded-xl border border-light-outline-variant bg-light-surface-container-low p-3.5 dark:border-dark-outline-variant dark:bg-dark-surface-container-low">
            <div className="flex items-start gap-2.5">
              <span className="flex h-9 w-9 shrink-0 items-center justify-center rounded-xl bg-[#DDF4FB] text-[#0F766E] dark:bg-[#0B2F3B] dark:text-[#77D1FF]"><c.icon size={16} /></span>
              <div className="min-w-0 flex-1">
                <p className="font-label text-label-lg">{c.title}</p>
                <p className="truncate font-mono text-[10px] text-light-on-surface-variant/80 dark:text-dark-on-surface-variant/80">{c.sub}</p>
              </div>
              <span className={`chip ${STATUS_CHIP[c.state]}`}><span className={`h-1.5 w-1.5 rounded-full ${c.state === 'ready' ? 'animate-pulse bg-emerald-500' : 'bg-light-outline dark:bg-dark-outline'}`} />{c.stateLabel}</span>
            </div>
            <p className="font-mono text-[10.5px] text-light-on-surface-variant dark:text-dark-on-surface-variant">{c.meta}</p>
            <p className="text-body-sm text-light-on-surface-variant dark:text-dark-on-surface-variant">{c.note}</p>
            {c.action && <div className="mt-auto pt-1">{c.action}</div>}
          </div>
        ))}
      </div>
      <div className="flex flex-wrap items-center justify-between gap-2 border-t border-light-outline-variant bg-light-surface-container-low/60 px-5 py-3 dark:border-dark-outline-variant dark:bg-dark-surface-container-low/60">
        <p className="flex items-center gap-1.5 text-body-sm text-light-on-surface-variant dark:text-dark-on-surface-variant"><ShieldCheck size={13} className="text-light-primary" />{integrations?.enforcement || 'AIGuard gateway. An agent or model never authorizes a protected operation.'}</p>
        {!isAdmin && <span className="text-label-sm text-light-on-surface-variant dark:text-dark-on-surface-variant">Only a Security Admin can run the agent lab.</span>}
      </div>
    </motion.section>

    <Panel icon={Award} title="Agent ranking" subtitle="Ordered by allowed calls (ties broken by total calls)." bodyClass="p-0">
      <div className="w-full overflow-x-auto">
        <table className="w-full min-w-[560px] text-left">
          <thead className="bg-light-surface-container-low dark:bg-dark-surface-container-low"><tr><th className="lbl">Rank</th><th className="lbl">Agent</th><th className="lbl">Calls</th><th className="lbl">Allowed</th><th className="lbl">Blocked</th></tr></thead>
          <tbody className="divide-y divide-light-outline-variant dark:divide-dark-outline-variant">
            {agentRanking.map((r, i) => <tr key={r.a.id} className="hover:bg-light-surface-container-low dark:hover:bg-dark-surface-container-low"><td className="cell tabular-nums">{i + 1}</td><td className="cell font-label text-label-md">{r.a.name}</td><td className="cell tabular-nums">{r.total}</td><td className="cell tabular-nums text-[#15803D] dark:text-[#86EFAC]">{r.allowed}</td><td className="cell tabular-nums text-[#B91C1C] dark:text-[#FCA5A5]">{r.blocked}</td></tr>)}
          </tbody>
        </table>
      </div>
    </Panel>

    <motion.section {...fadeUp} transition={{ delay: .04 }} className="card overflow-hidden">
      <div className="flex flex-wrap items-center justify-between gap-2 border-b border-light-outline-variant px-5 py-3.5 dark:border-dark-outline-variant">
        <h2 className="flex items-center gap-2 font-title text-title-md"><Settings2 size={16} className="text-light-primary" />How to read this page</h2>
        <span className="chip bg-light-surface-container text-light-on-surface-variant dark:bg-dark-surface-container dark:text-dark-on-surface-variant">Assign less, not more</span>
      </div>
      <div className="grid gap-3 p-4 md:grid-cols-3">
        {[
          ['Identity', 'The agent name is the identity the gateway resolves. Unknown or disabled agents are denied.', 'bg-[#DDF4FB] text-[#0F766E] dark:bg-[#0B2F3B] dark:text-[#77D1FF]'],
          ['Tool grants', 'Only tools on this list can be called. Everything else is denied by the unassigned-tool rule.', 'bg-[#FFEDE8] text-[#C4421B] dark:bg-[#3B1409] dark:text-[#FFB199]'],
          ['Live behaviour', 'Disabling an agent takes effect on the very next request — no redeploy and no client change.', 'bg-[#DCFCE7] text-[#15803D] dark:bg-[#0D2A19] dark:text-[#86EFAC]'],
        ].map(([title, desc, tone]) => <div key={title} className="flex items-start gap-3 rounded-xl bg-light-surface-container-low p-3.5 dark:bg-dark-surface-container-low"><span className={`flex h-9 w-9 shrink-0 items-center justify-center rounded-xl ${tone}`}><ShieldCheck size={16} /></span><div><p className="font-label text-label-lg">{title}</p><p className="mt-0.5 text-body-sm text-light-on-surface-variant dark:text-dark-on-surface-variant">{desc}</p></div></div>)}
      </div>
    </motion.section>

    <div className="flex flex-wrap items-center justify-between gap-2">
      <div className="flex items-center gap-2">
        <div className="flex items-center gap-1 rounded-full border border-light-outline-variant bg-light-surface-container-low p-1 dark:border-dark-outline-variant dark:bg-dark-surface-container-low">
          {[['ALL', 'All', stats.agents], ['active', 'Active', stats.active], ['inactive', 'Disabled', stats.disabled]].map(([k, l, n]) => (
            <button key={k} onClick={() => setStatus(k)} className={`rounded-full px-3 py-1.5 font-label text-label-md transition ${status === k ? 'bg-light-secondary text-light-on-secondary dark:bg-dark-secondary dark:text-dark-on-secondary' : 'text-light-on-surface-variant hover:bg-light-surface-container dark:text-dark-on-surface-variant dark:hover:bg-dark-surface-container'}`}>{l} <span className="ml-0.5 tabular-nums opacity-60">{n}</span></button>
          ))}
        </div>
      </div>
      <SearchInput value={q} onChange={setQ} placeholder="Search agents…" />
    </div>

    <div className="grid gap-4 md:grid-cols-2 xl:grid-cols-3">
      {filtered.map((a, i) => {
        const rs = data.reqs.filter((r) => r.agent_id === a.id || r.agent_name === a.name);
        const counted = serverAgentCounts[a.id];
        const allowed = counted ? counted.allowed : rs.filter((r) => r.decision === 'ALLOW').length;
        const denied = counted ? counted.denied : rs.filter((r) => r.decision === 'DENY').length;
        const totalCalls = counted ? counted.calls : rs.length;
        const active = a.status === 'active';
        return (
          <motion.article key={a.id} {...fadeUp} transition={{ delay: i * .04 }} className={`card card-shine group relative flex flex-col gap-3 overflow-hidden p-4 transition hover:-translate-y-0.5 hover:border-light-primary/30 ${active ? '' : 'opacity-75'}`}>
            <div className="flex items-start gap-3">
              <span className={`flex h-11 w-11 shrink-0 items-center justify-center rounded-2xl ${TONES[i % TONES.length]}`}><Bot size={20} /></span>
              <div className="min-w-0 flex-1">
                <div className="flex items-center gap-2"><h3 className="truncate font-title text-title-md">{a.name}</h3><span className={`flex items-center gap-1 text-label-sm ${active ? 'text-[#15803D] dark:text-[#86EFAC]' : 'text-light-on-surface-variant dark:text-dark-on-surface-variant'}`}><span className={`h-1.5 w-1.5 rounded-full ${active ? 'animate-pulse bg-emerald-500' : 'bg-light-outline dark:bg-dark-outline'}`} />{active ? 'Active' : 'Disabled'}</span></div>
                <p className="mt-0.5 line-clamp-2 text-body-sm text-light-on-surface-variant dark:text-dark-on-surface-variant">{a.description || 'No description'}</p>
                <p className="mt-1 font-mono text-[10px] text-light-on-surface-variant/80 dark:text-dark-on-surface-variant/80">{a.id}</p>
              </div>
            </div>

            <div className="flex flex-wrap items-center gap-1.5">
              <span className={`chip ${ENV_CHIP}`}>{a.environment || 'demo'}</span>
              <span className={`chip ${ENV_CHIP}`}>owner · {a.owner || '—'}</span>
              <span className={`chip ${ENV_CHIP}`}><Clock3 size={11} />{a.last_seen_at ? fmtDate(a.last_seen_at) : 'never seen'}</span>
            </div>

            <div>
              <p className="mb-1.5 flex items-center gap-1 text-label-sm text-light-on-surface-variant dark:text-dark-on-surface-variant"><Wrench size={12} />Assigned tools <span className="ml-auto tabular-nums">{a.tools?.length || 0}</span></p>
              <div className="flex flex-wrap gap-1">
                {(a.tools || []).map((t) => <span key={t} className="chip bg-light-surface-container-low font-mono text-[10px] text-light-on-surface-variant dark:bg-dark-surface-container dark:text-dark-on-surface-variant">{t}</span>)}
                {!a.tools?.length && <span className="text-label-sm text-light-on-surface-variant dark:text-dark-on-surface-variant">No tools granted — every call will be denied.</span>}
              </div>
            </div>

            <div className="grid grid-cols-3 gap-2 rounded-xl bg-light-surface-container-low p-2.5 text-center dark:bg-dark-surface-container-low">
              <div><p className="font-display text-lg tabular-nums">{totalCalls}</p><p className="text-[9.5px] uppercase tracking-wide text-light-on-surface-variant dark:text-dark-on-surface-variant">Calls</p></div>
              <div><p className="font-display text-lg tabular-nums text-[#15803D] dark:text-[#86EFAC]">{allowed}</p><p className="text-[9.5px] uppercase tracking-wide text-light-on-surface-variant dark:text-dark-on-surface-variant">Allowed</p></div>
              <div><p className="font-display text-lg tabular-nums text-[#B91C1C] dark:text-[#FCA5A5]">{denied}</p><p className="text-[9.5px] uppercase tracking-wide text-light-on-surface-variant dark:text-dark-on-surface-variant">Blocked</p></div>
            </div>

            <div className="mt-auto flex flex-wrap items-center gap-2 border-t border-light-outline-variant pt-3 dark:border-dark-outline-variant">
              <button onClick={() => { setAgentFilter(a.name); document.getElementById('agent-activity')?.scrollIntoView({ behavior: 'smooth', block: 'start' }); }} className="inline-flex items-center gap-1 text-label-sm font-label text-light-primary hover:underline">View activity <ChevronRight size={13} /></button>
              <span className="ml-auto flex items-center gap-2">
                {isAdmin ? <>
                  <button onClick={() => openEdit(a)} className="rounded-full border border-light-outline-variant px-2.5 py-1 text-label-sm hover:border-light-primary hover:text-light-primary dark:border-dark-outline-variant"><Pencil size={12} className="mr-1 inline" />Edit</button>
                  <button onClick={() => active ? setConfirm(a) : setActive(a, true)} className={`rounded-full px-2.5 py-1 text-label-sm transition ${active ? 'border border-light-outline-variant text-light-on-surface-variant hover:border-light-error hover:text-light-error dark:border-dark-outline-variant' : 'bg-[#DCFCE7] text-[#15803D] hover:bg-[#BBF7D0] dark:bg-[#0D2A19] dark:text-[#86EFAC]'}`}>{active ? <><Ban size={12} className="mr-1 inline" />Disable</> : <><CheckCircle2 size={12} className="mr-1 inline" />Enable</>}</button>
                </> : <span className="inline-flex items-center gap-1 text-label-sm text-light-on-surface-variant dark:text-dark-on-surface-variant"><Lock size={12} />View only</span>}
              </span>
            </div>
          </motion.article>
        );
      })}
    </div>

    {!filtered.length && <Empty icon={SearchX} title="No agents match" sub="Try a different search or status filter." action={isAdmin ? <button onClick={openCreate} className="btn-dark"><Plus size={15} />Register an agent</button> : null} />}

    <Panel icon={Activity} title="Recent agent activity" subtitle="The latest requests from the selected agent." className="scroll-mt-6" delay={.1}
      actions={<select value={agentFilter} onChange={(e) => setAgentFilter(e.target.value)} className="input !w-auto !rounded-full !py-1.5 text-label-md">
        <option value="ALL">All agents</option>
        {data.agents.map((a) => <option key={a.id} value={a.name}>{a.name}</option>)}
      </select>} bodyClass="p-0">
      <div id="agent-activity" className="w-full overflow-x-auto">
        <table className="w-full min-w-[720px] text-left">
          <thead className="bg-light-surface-container-low dark:bg-dark-surface-container-low"><tr><th className="lbl">When</th><th className="lbl">Agent</th><th className="lbl">Tool</th><th className="lbl">Decision</th><th className="lbl">Status</th><th className="lbl">Reason</th></tr></thead>
          <tbody className="divide-y divide-light-outline-variant dark:divide-dark-outline-variant">
            {agentActivity.map((r) => <tr key={r.id} className="hover:bg-light-surface-container-low dark:hover:bg-dark-surface-container-low"><td className="cell whitespace-nowrap text-body-sm text-light-on-surface-variant dark:text-dark-on-surface-variant">{fmtDate(r.created_at)}</td><td className="cell font-label text-label-md">{r.agent_name}</td><td className="cell font-mono text-[12px]">{r.tool_name}</td><td className="cell"><DecisionBadge d={r.decision} /></td><td className="cell"><StatusPill s={r.status} /></td><td className="cell text-body-sm text-light-on-surface-variant dark:text-dark-on-surface-variant">{String(r.reason_code || '').replaceAll('_', ' ').toLowerCase()}</td></tr>)}
            {!agentActivity.length && <tr><td colSpan={6} className="px-4 py-10 text-center text-body-sm text-light-on-surface-variant dark:text-dark-on-surface-variant">No activity recorded for this agent yet.</td></tr>}
          </tbody>
        </table>
      </div>
      <div className="flex items-center justify-between border-t border-light-outline-variant px-5 py-3 dark:border-dark-outline-variant">
        <p className="text-body-sm text-light-on-surface-variant dark:text-dark-on-surface-variant">Denied requests never reached the tool.</p>
        <Link to="/app/gateway" className="inline-flex items-center gap-1 font-label text-label-md text-light-primary hover:gap-2">Open gateway <ArrowRight size={14} /></Link>
      </div>
    </Panel>

    <Modal open={!!editing} onClose={() => setEditing(null)} title={editing?.mode === 'create' ? 'Describe a new agent' : `Edit ${editing?.agent?.name || 'agent'}`}
      subtitle={editing?.mode === 'create' ? 'Tell me the agent name, what it does and which tools it may use. I will show the settings before saving.' : 'Describe the changes in plain English, or switch to Advanced details to edit the exact fields.'} wide
      footer={<>
        <button onClick={() => setEditing(null)} className="btn-ghost">Cancel</button>
        <button onClick={save} disabled={busy || (mode === 'natural' ? !nlReady : !form.name.trim())} className="btn-dark disabled:opacity-60" aria-busy={busy}>{busy ? 'Saving…' : editing?.mode === 'create' ? 'Register agent' : 'Save changes'}</button>
      </>}>
      <form onSubmit={save} className="flex flex-col gap-4">
        {msg && <Notice toneName={msg.type} onClose={() => setMsg(null)}>{msg.text}</Notice>}
        <PlainAdvancedTabs mode={mode} onChange={changeMode} labels={['Plain English', 'Advanced details']} />

        {mode === 'natural' ? (
          <div className="flex flex-col gap-3">
            <label className="flex flex-col gap-1.5">
              <span className="font-label text-label-md">{editing?.mode === 'create' ? 'Describe the agent you want to register' : 'Describe how the agent should change'}</span>
              <textarea value={nlText} onChange={(e) => { setNlText(e.target.value); setAnswers({}); setMsg(null); }} rows={3} spellCheck
                placeholder="For example: Create an agent called BillingBot that can read tickets, search customers and send emails. It handles billing questions."
                className="w-full rounded-xl border border-light-outline-variant bg-light-surface-container-low px-3.5 py-2.5 text-body-md focus:outline-none focus:ring-2 focus:ring-light-primary dark:border-dark-outline-variant dark:bg-dark-surface-container-low" />
            </label>
            <ExampleChips examples={AGENT_EXAMPLES} onPick={(t) => { setNlText(t); setAnswers({}); setMsg(null); }} disabled={busy} />
            <InterpreterCard result={nl.result} loading={nl.loading} error={nl.error} onRetry={nl.retry}
              answers={answers} onAnswer={(field, value) => { setAnswers((a) => ({ ...a, [field]: value })); setMsg(null); }}
              heading="What I understood"
              idleHint="Describe the agent in plain English, for example “Create an agent called BillingBot that can read tickets and send emails.” I will show its allowed tools before saving."
              onPickExample={(t) => { setNlText(t); setAnswers({}); }}
              submitLabel={editing?.mode === 'create' ? 'Ready to register' : 'Ready to save'} />
            {editing?.mode === 'edit' && <PlainHint>Saving from this tab replaces the description and allowed tools with what is shown above. The agent's active/disabled status stays the same.</PlainHint>}
          </div>
        ) : (
          <div className="flex flex-col gap-4">
            <PlainHint>This is the advanced view. Most agents can be registered faster on the Plain English tab.</PlainHint>
            <Field label="Agent name" hint="This exact name is the identity sent to the gateway."><input value={form.name} onChange={(e) => setForm({ ...form, name: e.target.value })} placeholder="e.g. BillingBot" className="input" required /></Field>
            <Field label="Description" hint="A short note about what this agent is for."><textarea value={form.description} onChange={(e) => setForm({ ...form, description: e.target.value })} rows={2} placeholder="What does this agent do?" className="w-full rounded-xl border border-light-outline-variant bg-light-surface-container-low px-3.5 py-2.5 text-body-md focus:outline-none focus:ring-2 focus:ring-light-primary dark:border-dark-outline-variant dark:bg-dark-surface-container-low" /></Field>
            <div>
              <p className="mb-1 font-label text-label-md">Allowed tools</p>
              <p className="mb-2 text-label-sm text-light-on-surface-variant dark:text-dark-on-surface-variant">Tick only the tools this agent needs. Anything not ticked here is denied by the gateway.</p>
              <div className="grid gap-2 sm:grid-cols-2">
                {data.tools.map((t) => {
                  const on = form.tools.includes(t.name);
                  return <button type="button" key={t.id} onClick={() => toggleTool(t.name)} aria-pressed={on} className={`flex items-start gap-2.5 rounded-xl border p-2.5 text-left transition ${on ? 'border-light-primary bg-[#FFF3EE] dark:bg-[#2A1610]' : 'border-light-outline-variant hover:border-light-primary/50 dark:border-dark-outline-variant'}`}>
                    <span className={`mt-0.5 flex h-4 w-4 shrink-0 items-center justify-center rounded border ${on ? 'border-light-primary bg-light-primary text-white' : 'border-light-outline dark:border-dark-outline'}`}>{on && <CheckCircle2 size={11} />}</span>
                    <span><span className="block font-mono text-[11.5px]">{t.name}</span><span className="block text-label-sm text-light-on-surface-variant dark:text-dark-on-surface-variant">{t.sensitivity} sensitivity · {t.description}</span></span>
                  </button>;
                })}
              </div>
            </div>
            {editing?.mode === 'edit' && <Notice toneName="warning" icon={AlertTriangle}>Changes are audited and apply to the next gateway request. Removing a tool revokes it immediately.</Notice>}
          </div>
        )}
      </form>
    </Modal>

    <Modal open={!!confirm} onClose={() => setConfirm(null)} title={`Disable ${confirm?.name}?`} subtitle="This is a server-side change, not a UI state."
      footer={<><button onClick={() => setConfirm(null)} className="btn-ghost">Keep active</button><button onClick={() => setActive(confirm, false)} disabled={busy} className="inline-flex items-center gap-2 rounded-full bg-light-error px-4 py-2.5 text-label-md font-label text-white hover:opacity-90 disabled:opacity-60"><Ban size={15} />Disable agent</button></>}>
      <Notice toneName="warning">The next request from <b>{confirm?.name}</b> will be denied with <span className="font-mono">AGENT_DISABLED</span>. Existing approvals are re-evaluated before execution.</Notice>
      <p className="mt-3 text-body-sm text-light-on-surface-variant dark:text-dark-on-surface-variant">You can re-enable the agent at any time. Both actions are appended to the audit chain.</p>
    </Modal>

    <Modal open={runnerOpen} onClose={() => setRunnerOpen(false)} title="Run a governed task"
      subtitle="Describe the task in normal English. The AI agent suggests tool calls, and the AIGuard gateway decides, executes and audits every one." wide
      footer={<>
        <button onClick={() => setRunnerOpen(false)} className="btn-ghost">Close</button>
        <button onClick={runAgent} disabled={running || !runner.task.trim()} className="btn-dark disabled:opacity-60" aria-busy={running}>
          {running ? <><Loader2 size={15} className="animate-spin" />Running…</> : <><Play size={15} />Run agent</>}
        </button>
      </>}>
      <div className="flex flex-col gap-4">
        <div>
          <p className="mb-1.5 font-label text-label-sm text-light-on-surface-variant dark:text-dark-on-surface-variant">Try an example task</p>
          <div className="flex flex-wrap gap-1.5">
            {AGENT_PRESETS.map((p) => (
              <button key={p.label} type="button" title={p.task} onClick={() => { setRunner({ task: p.task, agent: p.agent }); setRunResult(null); setRunErr(null); }}
                disabled={running}
                className="rounded-full border border-light-outline-variant px-2.5 py-1 text-label-sm transition hover:border-light-primary hover:text-light-primary disabled:opacity-50 dark:border-dark-outline-variant">{p.label}</button>
            ))}
          </div>
        </div>

        <PlainHint>Write what you want done, just like you would tell a colleague. Each step is checked before any tool runs, so a blocked step never executes.</PlainHint>

        <div className="grid gap-3 sm:grid-cols-[190px_1fr]">
          <Field label="Which agent should do it?" hint="Its tool grants and active status are checked on every step.">
            <select value={runner.agent} onChange={(e) => { setRunner({ ...runner, agent: e.target.value }); setRunResult(null); setRunErr(null); }} className="input">
              {data.agents.map((a) => <option key={a.id} value={a.name}>{a.name}{a.status !== 'active' ? ' (disabled)' : ''}</option>)}
            </select>
          </Field>
          <Field label="What should the agent do?" hint="Plain English. You can mention tickets, customers, credit limits, exports or deleting users — including several steps in one sentence.">
            <textarea value={runner.task} onChange={(e) => { setRunner({ ...runner, task: e.target.value }); setRunResult(null); setRunErr(null); }} rows={3}
              placeholder="For example: Read ticket T-1001, then search customer Acme"
              className="w-full rounded-xl border border-light-outline-variant bg-light-surface-container-low px-3.5 py-2.5 text-body-md focus:outline-none focus:ring-2 focus:ring-light-primary dark:border-dark-outline-variant dark:bg-dark-surface-container-low" />
          </Field>
        </div>

        {running && <p role="status" className="flex items-center gap-2 rounded-xl bg-light-surface-container-low px-3.5 py-2.5 text-body-sm text-light-on-surface-variant dark:bg-dark-surface-container-low dark:text-dark-on-surface-variant"><Loader2 size={15} className="animate-spin" />Working on it — the agent is proposing tool calls and the gateway is deciding each one. This can take a few seconds.</p>}
        {runErr && <Notice toneName="error"><div className="flex flex-wrap items-center justify-between gap-2"><span>{runErr}</span><button type="button" onClick={runAgent} disabled={running} className="inline-flex items-center gap-1 rounded-full border border-current px-2.5 py-1 text-label-sm font-label hover:opacity-80 disabled:opacity-50">Try again</button></div></Notice>}

        {runResult && (
          <div className="flex flex-col gap-3 rounded-xl border border-light-outline-variant p-3.5 dark:border-dark-outline-variant">
            <div className="flex flex-wrap items-center gap-1.5">
              <span className="chip bg-light-surface-container font-mono text-[10px] dark:bg-dark-surface-container"><Terminal size={11} />{runResult.framework?.name} {runResult.framework?.version}</span>
              <span className="chip bg-light-surface-container text-[10px] dark:bg-dark-surface-container">{runResult.framework?.mode} model</span>
              <span className="chip bg-light-surface-container text-[10px] dark:bg-dark-surface-container">agent · {runResult.agent}</span>
              <span className="chip bg-[#DCFCE7] text-[#15803D] dark:bg-[#0D2A19] dark:text-[#86EFAC]"><ScrollText size={11} />audit-linked</span>
            </div>
            <Notice toneName={runResult.steps?.some((s) => s.decision === 'DENY') ? 'warning' : 'info'}>{runResult.final}</Notice>

            {!!runResult.steps?.length && (
              <div className="flex flex-col gap-3">
                {runResult.steps.map((s, i) => (
                  <div key={`${s.request_id || 'step'}-${i}`} className="flex gap-3">
                    <span className="flex h-6 w-6 shrink-0 items-center justify-center rounded-full bg-light-surface-container font-label text-label-sm tabular-nums dark:bg-dark-surface-container">{i + 1}</span>
                    <div className="min-w-0 flex-1 border-b border-light-outline-variant pb-3 last:border-0 last:pb-0 dark:border-dark-outline-variant">
                      <div className="flex flex-wrap items-center gap-2">
                        <span className="font-mono text-[12px]">{s.tool}</span>
                        <DecisionBadge d={s.decision} />
                        {s.invoked && <span className="chip bg-[#DCFCE7] text-[#15803D] dark:bg-[#0D2A19] dark:text-[#86EFAC]">executed once</span>}
                        {s.decision === 'REQUIRE_APPROVAL' && <span className="chip bg-[#FFFBEB] text-[#92400E] dark:bg-[#2A2008] dark:text-[#FDE047]">waiting for a human</span>}
                      </div>
                      <p className="mt-1 break-all font-mono text-[10.5px] text-light-on-surface-variant dark:text-dark-on-surface-variant">{JSON.stringify(s.arguments)}</p>
                      <p className="mt-0.5 text-label-sm text-light-on-surface-variant dark:text-dark-on-surface-variant"><span className="font-mono">{s.reason_code}</span>{s.policy_id ? ` · ${s.policy_id} v${s.policy_version}` : ''}{s.request_id ? ` · ${s.request_id}` : ''}</p>
                      <div className="mt-1 flex flex-wrap items-center gap-3">
                        {s.approval_id && <Link to="/app/approvals" className="inline-flex items-center gap-1 font-label text-label-sm text-light-primary hover:underline">Review approval <ArrowRight size={11} /></Link>}
                        {!!s.audit_event_ids?.length && <Link to="/app/audit" className="inline-flex items-center gap-1 font-label text-label-sm text-light-primary hover:underline">{s.audit_event_ids.length} audit event(s) <ArrowRight size={11} /></Link>}
                      </div>
                    </div>
                  </div>
                ))}
              </div>
            )}
            {!runResult.steps?.length && <p className="text-body-sm text-light-on-surface-variant dark:text-dark-on-surface-variant">No protected tool call was proposed. Try one of the presets above.</p>}
          </div>
        )}
      </div>
    </Modal>
  </Page>);
}
