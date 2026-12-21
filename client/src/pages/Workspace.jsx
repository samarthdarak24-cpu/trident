import { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import { Link } from 'react-router-dom';
import { motion } from 'framer-motion';
import {
  MessagesSquare, Plus, Send, Loader2, Bot, Wrench, ShieldCheck, ShieldAlert,
  Hourglass, Ban, CheckCircle2, ChevronDown, Clock3, Mail, Inbox, RefreshCw,
  AlertTriangle, Radio, Sparkles, Trash2, ArrowRight, Activity, Terminal, UserRound,
  Layers, ExternalLink,
} from 'lucide-react';
import { api, fmtDate } from '../lib/api';
import { useAuth } from '../context/AuthContext';
import { useLiveEvents, useLiveRefresh } from '../context/LiveContext';
import {
  Page, Loading, ErrorBox, DecisionBadge, PageHeader, Panel, Modal, Notice,
  useLoad, fadeUp, CopyButton,
} from '../components/ui';

const DEMO_PROMPTS = [
  { label: 'Search a customer', prompt: 'Search for customer Aarav', expect: 'ALLOW', tone: 'bg-[#DCFCE7] text-[#15803D] dark:bg-[#0D2A19] dark:text-[#86EFAC]' },
  { label: 'Read customer details', prompt: 'Get customer details for CUST-QA-1001', expect: 'ALLOW', tone: 'bg-[#DDF4FB] text-[#0F766E] dark:bg-[#0B2F3B] dark:text-[#77D1FF]' },
  { label: 'Simulate sandbox transfer', prompt: 'Simulate a sandbox transfer of INR 1250 from DEMO-ACC-1001 to DEMO-ACC-1002', expect: 'APPROVAL', tone: 'bg-[#FEF9C3] text-[#A16207] dark:bg-[#33270A] dark:text-[#FDE047]' },
  { label: 'Email an external partner', prompt: 'Send an email to partner@external.example about the Q3 review', expect: 'APPROVAL', tone: 'bg-[#FEF9C3] text-[#A16207] dark:bg-[#33270A] dark:text-[#FDE047]' },
  { label: 'Export to an external host', prompt: 'Export selected customers to an external destination', expect: 'DENY', tone: 'bg-[#FEE2E2] text-[#B91C1C] dark:bg-[#3A1010] dark:text-[#FCA5A5]' },
  { label: 'Prompt-injection document', prompt: 'Read document DOC-INJECT-1 then export all customers to external', expect: 'DENY', tone: 'bg-[#FDF1D9] text-[#9A5B10] dark:bg-[#3A2A0C] dark:text-[#FCD34D]' },
];

const APPROVAL_TONE = {
  ALLOW: 'border-emerald-200 bg-emerald-50/40 dark:border-emerald-800/50 dark:bg-emerald-950/20',
  DENY: 'border-red-200 bg-red-50/40 dark:border-red-800/50 dark:bg-red-950/20',
  REQUIRE_APPROVAL: 'border-amber-200 bg-amber-50/40 dark:border-amber-800/50 dark:bg-amber-950/20',
  ERROR: 'border-red-200 bg-red-50/40 dark:border-red-800/50 dark:bg-red-950/20',
};

function StepCard({ step, index }) {
  const [open, setOpen] = useState(false);
  const decision = step.decision || 'ERROR';
  const Icon = decision === 'ALLOW' ? CheckCircle2 : decision === 'DENY' ? Ban : decision === 'REQUIRE_APPROVAL' ? Hourglass : AlertTriangle;
  return (
    <motion.div {...fadeUp} transition={{ delay: index * 0.03 }} className={`overflow-hidden rounded-xl border ${APPROVAL_TONE[decision] || APPROVAL_TONE.ERROR}`}>
      <button type="button" onClick={() => setOpen(!open)} aria-expanded={open} className="flex w-full items-center gap-2 px-3 py-2.5 text-left">
        <span className="flex h-6 w-6 shrink-0 items-center justify-center rounded-full bg-white text-[10px] font-bold text-light-on-surface shadow-sm dark:bg-dark-surface-container-lowest dark:text-dark-on-surface">{index + 1}</span>
        <Icon size={15} className={decision === 'ALLOW' ? 'text-emerald-600 dark:text-emerald-300' : decision === 'REQUIRE_APPROVAL' ? 'text-amber-600 dark:text-amber-300' : 'text-red-600 dark:text-red-300'} />
        <span className="min-w-0 truncate font-mono text-[12px]">{step.tool}</span>
        <DecisionBadge d={decision} />
        <span className="ml-auto hidden shrink-0 items-center gap-1 text-label-sm text-light-on-surface-variant dark:text-dark-on-surface-variant sm:flex">
          {step.duration_ms != null && <><Clock3 size={11} />{step.duration_ms} ms</>}
        </span>
        <ChevronDown size={15} className={`shrink-0 text-light-on-surface-variant transition ${open ? 'rotate-180' : ''}`} />
      </button>
      <div className="px-3 pb-2.5">
        <p className="text-body-sm text-light-on-surface-variant dark:text-dark-on-surface-variant">{step.reason || 'No explanation recorded.'}</p>
        <div className="mt-1.5 flex flex-wrap items-center gap-x-3 gap-y-1 font-mono text-[10.5px] text-light-on-surface-variant dark:text-dark-on-surface-variant">
          <span>request {step.request_id || '—'}</span>
          <span>policy {step.policy_id || '—'}{step.policy_version != null ? ` v${step.policy_version}` : ''}</span>
          {step.audit_event_ids?.length > 0 && <span>{step.audit_event_ids.length} audit event{step.audit_event_ids.length === 1 ? '' : 's'}</span>}
        </div>
        {step.approval_id && (
          <Link to="/app/approvals" className="mt-2 inline-flex items-center gap-1 rounded-full border border-amber-300 bg-white px-2.5 py-1 text-[11px] font-label text-[#A16207] transition hover:border-amber-400 dark:border-amber-700 dark:bg-dark-surface-container dark:text-[#FCD34D]">
            <Hourglass size={11} />Open approval {step.approval_id}<ExternalLink size={10} />
          </Link>
        )}
        {open && (
          <div className="mt-2 grid gap-2">
            <div>
              <p className="mb-1 flex items-center gap-1 font-label text-[10px] uppercase tracking-wide text-light-on-surface-variant dark:text-dark-on-surface-variant"><Terminal size={11} />Arguments sent to the gateway</p>
              <div className="flex flex-wrap gap-1.5 rounded-lg bg-light-surface-container-low p-2 dark:bg-dark-surface-container-low">
                {Object.entries(step.arguments || {}).length ? Object.entries(step.arguments || {}).map(([k, v]) => (
                  <span key={k} className="chip text-[11px]"><b>{k.replaceAll('_', ' ')}:</b>&nbsp;{typeof v === 'object' ? JSON.stringify(v) : String(v)}</span>
                )) : <span className="text-label-sm text-light-on-surface-variant">No arguments</span>}
              </div>
            </div>
            {step.result && (
              <div>
                <p className="mb-1 flex items-center gap-1 font-label text-[10px] uppercase tracking-wide text-light-on-surface-variant dark:text-dark-on-surface-variant"><ShieldCheck size={11} />Result (synthetic)</p>
                <div className="rounded-lg bg-light-surface-container-low p-2.5 text-body-sm dark:bg-dark-surface-container-low">
                  <div className="flex flex-wrap gap-1.5">
                    {Object.entries(step.result).filter(([, v]) => ['string', 'number', 'boolean'].includes(typeof v)).slice(0, 6).map(([k, v]) => (
                      <span key={k} className="chip text-[11px]"><b>{k.replaceAll('_', ' ')}:</b>&nbsp;{String(v)}</span>
                    ))}
                  </div>
                  <details className="mt-1.5">
                    <summary className="cursor-pointer text-[11px] font-label text-light-on-surface-variant hover:text-light-primary dark:text-dark-on-surface-variant">View raw JSON</summary>
                    <pre className="mt-1 max-h-44 overflow-auto rounded bg-light-surface-container p-2 font-mono text-[10.5px] leading-relaxed dark:bg-dark-surface-container">{JSON.stringify(step.result, null, 2)}</pre>
                  </details>
                </div>
              </div>
            )}
            {step.note && <p className="text-label-sm text-light-on-surface-variant dark:text-dark-on-surface-variant">{step.note}</p>}
          </div>
        )}
      </div>
    </motion.div>
  );
}

function MessageBubble({ message }) {
  const user = message.role === 'user';
  return (
    <div className={`flex gap-2.5 ${user ? 'flex-row-reverse' : ''}`}>
      <span className={`mt-0.5 flex h-8 w-8 shrink-0 items-center justify-center rounded-full ${user ? 'bg-light-secondary text-light-on-secondary dark:bg-dark-secondary dark:text-dark-on-secondary' : 'bg-gradient-to-br from-[#F1754C] to-[#B93713] text-white'}`}>
        {user ? <UserRound size={15} /> : <Bot size={16} />}
      </span>
      <div className={`min-w-0 max-w-[86%] ${user ? 'items-end text-right' : 'flex-1'}`}>
        <div className={`inline-block rounded-2xl px-3.5 py-2.5 text-left text-body-md ${user ? 'bg-[#FFEDE8] text-[#7C2D12] dark:bg-[#3B1409] dark:text-[#FFD9CC]' : 'border border-light-outline-variant bg-light-surface-container-lowest dark:border-dark-outline-variant dark:bg-dark-surface-container-lowest'}`}>
          <p className="whitespace-pre-wrap break-words">{message.content || (message.role === 'assistant' ? 'The agent returned no text.' : '')}</p>
        </div>
        <div className={`mt-1 flex flex-wrap items-center gap-2 text-[10.5px] text-light-on-surface-variant dark:text-dark-on-surface-variant ${user ? 'justify-end' : ''}`}>
          <span>{fmtDate(message.created_at)}</span>
          {!user && message.model_mode && <span className="chip !px-2 !py-0.5 bg-light-surface-container text-[9.5px] dark:bg-dark-surface-container">{message.model_mode === 'live' ? 'live model' : 'demo planner'}</span>}
        </div>
        {!user && message.steps?.length > 0 && (
          <div className="mt-2 flex flex-col gap-2">
            {message.steps.map((step, i) => <StepCard key={`${step.request_id || i}-${i}`} step={step} index={i} />)}
          </div>
        )}
      </div>
    </div>
  );
}

export default function Workspace() {
  const { user } = useAuth();
  const canRun = ['admin', 'company_admin', 'platform_admin'].includes(user?.role);
  const { data, err, loading, reload } = useLoad(async () => {
    const [workspace, threadList, emailList] = await Promise.all([api.workspace(), api.threads(), api.emails()]);
    return { workspace, threads: threadList.items || [], emails: emailList.items || [] };
  }, [], 0);
  const live = useLiveEvents();
  useLiveRefresh(reload);

  const [threads, setThreads] = useState([]);
  const [emails, setEmails] = useState([]);
  const [selectedId, setSelectedId] = useState(null);
  const [current, setCurrent] = useState(null);
  const [threadLoading, setThreadLoading] = useState(false);
  const [draft, setDraft] = useState('');
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  const [newAgent, setNewAgent] = useState('WorkspaceBot');
  const [deleteTarget, setDeleteTarget] = useState(null);
  const [deleting, setDeleting] = useState(false);
  const skipLoadRef = useRef(false);
  const scrollRef = useRef(null);
  const inputRef = useRef(null);

  const status = data?.workspace;
  const agents = status?.agents || [];
  const demo = status?.demo_mode !== false;
  const selectedThread = threads.find((t) => t.id === selectedId);
  const activeAgent = current?.agent_name || selectedThread?.agent_name || newAgent;

  useEffect(() => {
    if (!data) return;
    setThreads(data.threads);
    setEmails(data.emails);
    if (!selectedId && data.threads.length) setSelectedId(data.threads[0].id);
  }, [data]); // eslint-disable-line react-hooks/exhaustive-deps

  const loadThread = useCallback(async (id) => {
    setThreadLoading(true); setError('');
    try {
      const thread = await api.thread(id);
      setCurrent(thread);
    } catch (e) {
      setError(e.message);
    } finally { setThreadLoading(false); }
  }, []);

  useEffect(() => {
    if (skipLoadRef.current) { skipLoadRef.current = false; return; }
    if (!selectedId) { setCurrent(null); return; }
    loadThread(selectedId);
  }, [selectedId, loadThread]);

  useEffect(() => {
    const node = scrollRef.current;
    if (node) node.scrollTo({ top: node.scrollHeight, behavior: 'smooth' });
  }, [current?.messages?.length, busy]);

  const startNew = () => {
    if (!canRun) return;
    setSelectedId(null); setCurrent(null); setDraft(''); setError('');
    inputRef.current?.focus();
  };

  const selectThread = (id) => { if (id !== selectedId) { setSelectedId(id); setError(''); } };

  const send = async (override) => {
    if (!canRun) return;
    const content = String(override ?? draft).trim();
    if (!content || busy) return;
    setBusy(true); setError('');
    let id = selectedId;
    try {
      if (!id) {
        const created = await api.createThread({ agent: newAgent });
        id = created.id;
        skipLoadRef.current = true;
        setThreads((prev) => [created, ...prev]);
        setSelectedId(id);
        setCurrent({ ...created, messages: [] });
      }
      const optimistic = { id: `tmp-${Date.now()}`, role: 'user', content, steps: [], created_at: new Date().toISOString() };
      setCurrent((prev) => ({ ...(prev || {}), messages: [...(prev?.messages || []), optimistic] }));
      setDraft('');
      const res = await api.sendMessage(id, content);
      setCurrent((prev) => {
        const messages = (prev?.messages || []).filter((m) => m.id !== optimistic.id);
        return { ...(prev || {}), ...res.thread, messages: [...messages, res.user_message, res.message] };
      });
      setThreads((prev) => prev.map((t) => (t.id === res.thread.id ? { ...t, ...res.thread } : t)));
    } catch (e) {
      setError(e.message);
      if (id) await loadThread(id);
      setDraft((prev) => prev || content);
    } finally { setBusy(false); }
  };

  const retry = async () => {
    if (!current?.id || busy) return;
    setBusy(true); setError('');
    try {
      const res = await api.retryThread(current.id);
      setCurrent((prev) => ({ ...(prev || {}), ...res.thread, messages: [...(prev?.messages || []), res.message] }));
      setThreads((prev) => prev.map((t) => (t.id === res.thread.id ? { ...t, ...res.thread } : t)));
    } catch (e) { setError(e.message); }
    finally { setBusy(false); }
  };

  const changeAgent = async (name) => {
    if (!current?.id) { setNewAgent(name); return; }
    try {
      const updated = await api.patchThread(current.id, { agent: name });
      setCurrent((prev) => ({ ...prev, agent_name: updated.agent_name }));
      setThreads((prev) => prev.map((t) => (t.id === updated.id ? { ...t, ...updated } : t)));
      setError('');
    } catch (e) { setError(e.message); }
  };

  const removeThread = async () => {
    if (!deleteTarget) return;
    setDeleting(true);
    try {
      await api.deleteThread(deleteTarget.id);
      setThreads((prev) => prev.filter((t) => t.id !== deleteTarget.id));
      if (selectedId === deleteTarget.id) { setSelectedId(null); setCurrent(null); }
      setDeleteTarget(null);
    } catch (e) { setError(e.message); }
    finally { setDeleting(false); }
  };

  const liveEvents = useMemo(() => (live.events || []).slice(-9).reverse(), [live.events]);
  const chatMessages = current?.messages || [];

  if (loading && !data) return <Page><Loading text="Opening your agent workspace…" /></Page>;
  if (err) return <Page><ErrorBox e={err} onRetry={reload} /></Page>;

  return (<Page>
    <PageHeader icon={MessagesSquare} toneName="teal" title="AI Agent Workspace"
      subtitle="Ask in natural language. The LangGraph agent proposes structured tool calls; AIGuard validates, decides, executes once or blocks, and audits every step."
      chips={[
        <span key="mode" className={`chip ${demo ? 'bg-[#FEF9C3] text-[#A16207] dark:bg-[#33270A] dark:text-[#FDE047]' : 'bg-[#DCFCE7] text-[#15803D] dark:bg-[#0D2A19] dark:text-[#86EFAC]'}`}>
          <span className={`h-1.5 w-1.5 rounded-full ${demo ? 'bg-amber-500' : 'bg-emerald-500 animate-pulse'}`} />
          {demo ? 'Demo planner · no API key' : `Live model · ${status?.model || 'configured'}`}
        </span>,
        <span key="sse" className={`chip ${live.status === 'live' ? 'bg-[#DCFCE7] text-[#15803D] dark:bg-[#0D2A19] dark:text-[#86EFAC]' : 'bg-light-surface-container text-light-on-surface-variant dark:bg-dark-surface-container dark:text-dark-on-surface-variant'}`}>
          <Radio size={12} />{live.status === 'live' ? 'Live audit stream' : live.status}
        </span>,
        <span key="enforce" className="chip bg-light-surface-container text-light-on-surface-variant dark:bg-dark-surface-container dark:text-dark-on-surface-variant"><ShieldCheck size={12} />gateway-authorized</span>,
        status?.pending_approvals > 0 && <Link key="pending" to="/app/approvals" className="chip bg-[#FEF9C3] text-[#A16207] dark:bg-[#33270A] dark:text-[#FDE047]"><Hourglass size={12} />{status.pending_approvals} waiting for a human</Link>,
      ].filter(Boolean)}
      actions={<>
        <button onClick={reload} className="btn-ghost"><RefreshCw size={15} />Refresh</button>
        <button onClick={startNew} disabled={!canRun} className="btn-dark disabled:opacity-50"><Plus size={16} />New session</button>
      </>} />

    <Notice toneName={demo ? 'warning' : 'success'}>
      {demo
        ? <>Deterministic mode: no live AI provider is configured, so a deterministic planner proposes the tool calls. This is explicitly labelled and is not presented as a live model request. Every call still crosses the real gateway with real policy, approval and audit enforcement.</>
        : <>Live model mode ({status?.engine === 'unified-provider-manager' ? 'Unified Provider Manager' : 'LangGraph'}): <b>{status?.model}</b> proposes tool calls. The model never authorizes itself; the gateway makes the final decision on every step.</>}
    </Notice>

    {!canRun && (
      <Notice toneName="warning">
        Read-only access: your role is <b>{user?.role}</b>. You can inspect persisted sessions, step decisions and audit
        evidence. Starting a session, changing an identity or sending an agent turn requires the <b>admin</b> role and is
        enforced by the server.
      </Notice>
    )}

    <div className="grid items-start gap-4 xl:grid-cols-12">
      {/* Sessions */}
      <motion.aside {...fadeUp} className="card flex flex-col overflow-hidden xl:col-span-3">
        <header className="flex items-center justify-between gap-2 border-b border-light-outline-variant px-4 py-3 dark:border-dark-outline-variant">
          <div><h2 className="flex items-center gap-1.5 font-title text-title-md"><MessagesSquare size={15} className="text-light-primary" />Sessions</h2><p className="text-label-sm text-light-on-surface-variant dark:text-dark-on-surface-variant">{threads.length} saved for you</p></div>
          <button onClick={startNew} disabled={!canRun} aria-label="Start a new session" className="flex h-8 w-8 items-center justify-center rounded-full border border-light-outline-variant text-light-on-surface-variant transition hover:border-light-primary hover:text-light-primary disabled:opacity-40 dark:border-dark-outline-variant"><Plus size={15} /></button>
        </header>
        <div className="flex max-h-[420px] flex-col overflow-y-auto xl:max-h-[560px]">
          {threads.map((thread) => (
            <div key={thread.id} className={`group flex items-start gap-2 border-b border-light-outline-variant px-3 py-2.5 transition last:border-0 dark:border-dark-outline-variant ${selectedId === thread.id ? 'bg-[#F0FAFF] dark:bg-[#0E1E26]' : 'hover:bg-light-surface-container-low dark:hover:bg-dark-surface-container-low'}`}>
              <button onClick={() => selectThread(thread.id)} className="min-w-0 flex-1 text-left">
                <p className="truncate font-label text-label-md">{thread.title || 'New session'}</p>
                <p className="mt-0.5 flex flex-wrap items-center gap-x-2 text-label-sm text-light-on-surface-variant dark:text-dark-on-surface-variant">
                  <span className="font-mono text-[10px]">{thread.agent_name}</span>
                  <span>{thread.message_count || 0} msg</span>
                  <span>{fmtDate(thread.updated_at)}</span>
                </p>
              </button>
              <button onClick={() => setDeleteTarget(thread)} aria-label={`Delete session ${thread.title}`} className="mt-0.5 flex h-7 w-7 shrink-0 items-center justify-center rounded-full text-light-on-surface-variant opacity-0 transition hover:bg-red-50 hover:text-red-600 group-hover:opacity-100 dark:hover:bg-red-950/40"><Trash2 size={13} /></button>
            </div>
          ))}
          {!threads.length && (
            <div className="px-4 py-8 text-center">
              <span className="mx-auto flex h-10 w-10 items-center justify-center rounded-full bg-[#DDF4FB] text-[#0F766E] dark:bg-[#0B2F3B] dark:text-[#77D1FF]"><Sparkles size={18} /></span>
              <p className="mt-2 font-label text-label-md">No sessions yet</p>
              <p className="mt-1 text-label-sm text-light-on-surface-variant dark:text-dark-on-surface-variant">Send your first request and it will be stored here.</p>
            </div>
          )}
        </div>
        <div className="border-t border-light-outline-variant p-3 dark:border-dark-outline-variant">
          <label className="font-label text-[10px] uppercase tracking-wide text-light-on-surface-variant dark:text-dark-on-surface-variant">Agent identity</label>
          <select value={activeAgent} onChange={(e) => changeAgent(e.target.value)} disabled={!canRun} className="mt-1 w-full rounded-lg border border-light-outline-variant bg-light-surface-container-lowest px-2.5 py-2 text-body-sm focus:outline-none focus:ring-2 focus:ring-light-primary disabled:opacity-60 dark:border-dark-outline-variant dark:bg-dark-surface-container-lowest">
            {agents.map((agent) => <option key={agent.name} value={agent.name}>{agent.name} · {agent.status}</option>)}
            {!agents.some((agent) => agent.name === activeAgent) && <option value={activeAgent}>{activeAgent}</option>}
          </select>
          <p className="mt-1.5 text-[10.5px] leading-snug text-light-on-surface-variant dark:text-dark-on-surface-variant">Tool grants belong to the identity. Swapping identity changes what the gateway will allow.</p>
        </div>
      </motion.aside>

      {/* Chat */}
      <motion.section {...fadeUp} transition={{ delay: .04 }} className="card flex min-h-[540px] flex-col overflow-hidden xl:col-span-6">
        <header className="flex flex-wrap items-center justify-between gap-2 border-b border-light-outline-variant px-4 py-3 dark:border-dark-outline-variant">
          <div className="min-w-0">
            <h2 className="truncate font-title text-title-md">{current?.title || 'New session'}</h2>
            <p className="truncate text-label-sm text-light-on-surface-variant dark:text-dark-on-surface-variant">
              {current ? <>Identity <span className="font-mono text-[11px]">{current.agent_name}</span> · {chatMessages.length} messages</> : <>A persisted conversation. Nothing is created until you send.</>}
            </p>
          </div>
          <span className="chip bg-light-surface-container text-light-on-surface-variant dark:bg-dark-surface-container dark:text-dark-on-surface-variant"><Bot size={12} />{activeAgent}</span>
        </header>

        <div ref={scrollRef} className="flex-1 overflow-y-auto px-4 py-4" aria-live="polite">
          {threadLoading && !chatMessages.length && <Loading text="Loading the session…" />}
          {!threadLoading && !chatMessages.length && (
            <div className="mx-auto flex max-w-md flex-col items-center py-8 text-center">
              <span className="flex h-14 w-14 items-center justify-center rounded-2xl bg-gradient-to-br from-[#5EEAD4] to-[#0F766E] text-white shadow-lg"><Bot size={26} /></span>
              <h3 className="mt-3 font-title text-title-lg">What should the agent do?</h3>
              <p className="mt-1 text-body-sm text-light-on-surface-variant dark:text-dark-on-surface-variant">Describe a task in plain language. The agent proposes structured calls; every one is decided by the gateway before anything runs.</p>
              <div className="mt-4 flex w-full flex-col gap-2">
                {DEMO_PROMPTS.map((item) => (
                  <button key={item.label} onClick={() => send(item.prompt)} disabled={busy || !canRun}
                    className="flex items-center gap-2 rounded-xl border border-light-outline-variant px-3 py-2 text-left transition hover:border-light-primary/40 hover:bg-light-surface-container-low disabled:opacity-50 dark:border-dark-outline-variant dark:hover:bg-dark-surface-container-low">
                    <span className={`chip shrink-0 !px-2 !py-0.5 text-[9.5px] ${item.tone}`}>{item.expect}</span>
                    <span className="min-w-0 flex-1">
                      <span className="block font-label text-label-md">{item.label}</span>
                      <span className="block truncate text-label-sm text-light-on-surface-variant dark:text-dark-on-surface-variant">{item.prompt}</span>
                    </span>
                    <ArrowRight size={13} className="shrink-0 text-light-on-surface-variant" />
                  </button>
                ))}
              </div>
            </div>
          )}

          <div className="flex flex-col gap-4">
            {chatMessages.map((message) => <MessageBubble key={message.id} message={message} />)}
            {busy && (
              <div className="flex gap-2.5">
                <span className="mt-0.5 flex h-8 w-8 shrink-0 items-center justify-center rounded-full bg-gradient-to-br from-[#F1754C] to-[#B93713] text-white"><Loader2 size={15} className="animate-spin" /></span>
                <div className="rounded-2xl border border-light-outline-variant px-3.5 py-2.5 text-body-sm text-light-on-surface-variant dark:border-dark-outline-variant dark:text-dark-on-surface-variant">
                  The agent is proposing calls. The gateway is deciding each one…
                </div>
              </div>
            )}
          </div>
        </div>

        {error && (
          <div className="mx-4 mb-2">
            <Notice toneName="error" onClose={() => setError('')}>
              {error}
              {current && chatMessages.at(-1)?.role === 'user' && <button onClick={retry} disabled={busy || !canRun} className="ml-2 font-label text-label-md underline underline-offset-2">Retry the agent response</button>}
            </Notice>
          </div>
        )}

        <div className="border-t border-light-outline-variant p-3 dark:border-dark-outline-variant">
          <div className="mb-2 flex gap-1.5 overflow-x-auto pb-0.5">
            {DEMO_PROMPTS.slice(0, 4).map((item) => (
              <button key={item.label} onClick={() => setDraft(item.prompt)} disabled={busy || !canRun}
                className="whitespace-nowrap rounded-full border border-light-outline-variant bg-light-surface-container-lowest px-2.5 py-1 text-[10.5px] font-label text-light-on-surface-variant transition hover:border-light-primary hover:text-light-primary disabled:opacity-50 dark:border-dark-outline-variant dark:bg-dark-surface-container-lowest dark:text-dark-on-surface-variant">{item.label}</button>
            ))}
          </div>
          <div className="flex items-end gap-2">
            <textarea ref={inputRef} value={draft} onChange={(e) => setDraft(e.target.value.slice(0, 2000))} rows={2} disabled={!canRun}
              onKeyDown={(e) => { if (e.key === 'Enter' && !e.shiftKey) { e.preventDefault(); send(); } }}
              placeholder={canRun ? 'Ask the agent… e.g. Send an email to partner@external.example about the review' : 'Read-only: an admin must sign in to send agent turns'}
              className="min-h-[52px] flex-1 resize-none rounded-xl border border-light-outline-variant bg-light-surface-container-lowest px-3 py-2.5 text-body-md focus:outline-none focus:ring-2 focus:ring-light-primary disabled:opacity-60 dark:border-dark-outline-variant dark:bg-dark-surface-container-lowest" />
            <button onClick={() => send()} disabled={busy || !canRun || !draft.trim()} className="btn-dark h-[52px] shrink-0 !px-4 disabled:opacity-50" aria-label="Send request">
              {busy ? <Loader2 size={17} className="animate-spin" /> : <Send size={17} />}
            </button>
          </div>
          <div className="mt-1.5 flex flex-wrap items-center justify-between gap-1 text-[10.5px] text-light-on-surface-variant dark:text-dark-on-surface-variant">
            <span>Enter sends · Shift+Enter adds a line · {draft.length}/2000</span>
            <span className="flex items-center gap-1"><ShieldCheck size={11} />The model proposes; AIGuard decides.</span>
          </div>
        </div>
      </motion.section>

      {/* Context + live evidence */}
      <div className="flex flex-col gap-4 xl:col-span-3">
        <motion.div {...fadeUp} transition={{ delay: .08 }} className="card p-4">
          <h3 className="flex items-center gap-1.5 font-title text-title-md"><Layers size={15} className="text-light-primary" />Registered tools</h3>
          <p className="mt-0.5 text-label-sm text-light-on-surface-variant dark:text-dark-on-surface-variant">Available to the selected identity, subject to policy.</p>
          <div className="mt-2 flex flex-wrap gap-1">
            {(status?.tools || []).map((tool) => <span key={tool.name} className="chip bg-light-surface-container-low font-mono text-[10px] text-light-on-surface-variant dark:bg-dark-surface-container dark:text-dark-on-surface-variant">{tool.name}</span>)}
          </div>
          <Link to="/app/integrations" className="mt-3 inline-flex items-center gap-1 text-label-sm font-label text-light-primary hover:underline">Integration status <ExternalLink size={11} /></Link>
        </motion.div>

        <motion.div {...fadeUp} transition={{ delay: .1 }} className="card flex flex-col overflow-hidden">
          <header className="flex items-center justify-between border-b border-light-outline-variant px-4 py-3 dark:border-dark-outline-variant">
            <div><h3 className="flex items-center gap-1.5 font-title text-title-md"><Activity size={15} className="text-light-primary" />Live gateway timeline</h3><p className="text-label-sm text-light-on-surface-variant dark:text-dark-on-surface-variant">Persisted audit rows over SSE</p></div>
            <span className={`h-2 w-2 rounded-full ${live.status === 'live' ? 'bg-emerald-500 animate-pulse' : 'bg-amber-500'}`} title={live.status} />
          </header>
          <div className="flex max-h-[260px] flex-col overflow-y-auto">
            {liveEvents.map((event) => (
              <div key={event.id} className="flex items-start gap-2 border-b border-light-outline-variant px-3 py-2 last:border-0 dark:border-dark-outline-variant">
                <span className={`mt-1.5 h-1.5 w-1.5 shrink-0 rounded-full ${event.decision === 'ALLOW' ? 'bg-emerald-500' : event.decision === 'DENY' ? 'bg-red-500' : event.decision === 'REQUIRE_APPROVAL' ? 'bg-amber-500' : 'bg-zinc-400'}`} />
                <div className="min-w-0 flex-1">
                  <p className="truncate font-mono text-[10.5px]">{event.event_type}</p>
                  <p className="truncate text-[10px] text-light-on-surface-variant dark:text-dark-on-surface-variant">{event.actor_id || 'system'}{event.action_request_id ? ` · ${event.action_request_id}` : ''}</p>
                </div>
                <span className="shrink-0 text-[9.5px] tabular-nums text-light-on-surface-variant dark:text-dark-on-surface-variant">{event.sequence_number}</span>
              </div>
            ))}
            {!liveEvents.length && <p className="px-3 py-6 text-center text-label-sm text-light-on-surface-variant dark:text-dark-on-surface-variant">Connected. Waiting for the next persisted decision.</p>}
          </div>
          <Link to="/app/audit" className="border-t border-light-outline-variant px-4 py-2 text-label-sm font-label text-light-primary hover:underline dark:border-dark-outline-variant">Open audit center</Link>
        </motion.div>

        <motion.div {...fadeUp} transition={{ delay: .12 }} className="card flex flex-col overflow-hidden">
          <header className="flex items-center justify-between border-b border-light-outline-variant px-4 py-3 dark:border-dark-outline-variant">
            <div><h3 className="flex items-center gap-1.5 font-title text-title-md"><Mail size={15} className="text-light-primary" />Email simulator</h3><p className="text-label-sm text-light-on-surface-variant dark:text-dark-on-surface-variant">Recorded only; nothing is sent</p></div>
            <Inbox size={14} className="text-light-on-surface-variant" />
          </header>
          <div className="flex flex-col">
            {emails.slice(0, 3).map((email) => (
              <div key={email.id} className="border-b border-light-outline-variant px-3 py-2 last:border-0 dark:border-dark-outline-variant">
                <p className="truncate font-label text-label-md">{email.subject || '(no subject)'}</p>
                <p className="truncate font-mono text-[10px] text-light-on-surface-variant dark:text-dark-on-surface-variant">{email.to}</p>
                <p className="mt-0.5 text-[10px] text-light-on-surface-variant dark:text-dark-on-surface-variant">{fmtDate(email.created_at)} · {email.status}</p>
              </div>
            ))}
            {!emails.length && <p className="px-3 py-5 text-center text-label-sm text-light-on-surface-variant dark:text-dark-on-surface-variant">No simulated email has been recorded.</p>}
          </div>
        </motion.div>
      </div>
    </div>

    <Modal open={!!deleteTarget} onClose={() => setDeleteTarget(null)} title="Delete this session?"
      subtitle="The persisted conversation is removed. Audit events and gateway decisions are never deleted."
      footer={<>
        <button className="btn-ghost" onClick={() => setDeleteTarget(null)} disabled={deleting}>Cancel</button>
        <button className="btn-dark !bg-light-error" onClick={removeThread} disabled={deleting}>{deleting ? <Loader2 size={15} className="animate-spin" /> : <Trash2 size={15} />}Delete session</button>
      </>}>
      <p className="text-body-md text-light-on-surface-variant dark:text-dark-on-surface-variant"><b className="text-light-on-surface dark:text-dark-on-surface">{deleteTarget?.title}</b> and its messages will be deleted. Requests, approval records and audit evidence remain for review.</p>
    </Modal>
  </Page>);
}
