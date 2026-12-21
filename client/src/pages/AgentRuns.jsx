import { useEffect, useState } from 'react';
import { Link, useSearchParams } from 'react-router-dom';
import {
  Bot, CheckCircle2, ChevronRight, CircleAlert, CircleSlash, Clock, FileJson, Gauge, Hourglass,
  ListChecks, Play, Plug, Radio, RefreshCw, Send, ShieldCheck, TerminalSquare, XCircle, Zap,
} from 'lucide-react';
import { api, fmtDate } from '../lib/api';
import { useAuth } from '../context/AuthContext';
import { Page, PageHeader, Panel, Notice, Empty, Loading, ErrorBox, StatusPill, useLoad } from '../components/ui';

const STATE_TONE = {
  COMPLETED: 'bg-[#DCFCE7] text-[#15803D] dark:bg-[#0D2A19] dark:text-[#86EFAC]',
  FAILED: 'bg-[#FEE2E2] text-[#B91C1C] dark:bg-[#3A1010] dark:text-[#FCA5A5]',
  WAITING_FOR_APPROVAL: 'bg-[#FEF9C3] text-[#A16207] dark:bg-[#33270A] dark:text-[#FDE047]',
  RUNNING: 'bg-[#DDF4FB] text-[#0F766E] dark:bg-[#0B2F3B] dark:text-[#77D1FF]',
  PLANNING: 'bg-[#FDF1D9] text-[#9A5B10] dark:bg-[#3A2A0C] dark:text-[#FCD34D]',
};
const STATE_LABEL = {
  CREATED: 'Created', VALIDATING: 'Validating', PLANNING: 'Planning', RUNNING: 'Running',
  WAITING_FOR_APPROVAL: 'Needs approval', VERIFYING: 'Verifying', COMPLETED: 'Completed',
  FAILED: 'Failed', CANCELLED: 'Cancelled',
};

function StateChip({ state }) {
  return <span className={`chip ${STATE_TONE[state] || 'bg-light-surface-container text-light-on-surface-variant dark:bg-dark-surface-container'}`}>
    <span className={`h-1.5 w-1.5 rounded-full ${['RUNNING', 'PLANNING'].includes(state) ? 'animate-pulse bg-current' : 'bg-current'}`} />
    {STATE_LABEL[state] || state}
  </span>;
}

const EVENT_ICON = {
  RUN_CREATED: Play, VALIDATION_OK: ShieldCheck, PLAN_CREATED: ListChecks, STEP_STARTED: ChevronRight,
  TOOL_SELECTED: Bot, TOOL_CALL: TerminalSquare, TOOL_RESULT: CheckCircle2,
  APPROVAL_REQUIRED: Hourglass, APPROVAL_DECIDED: ShieldCheck, VERIFICATION_STARTED: RefreshCw,
  VERIFICATION_RESULT: ShieldCheck, RUN_COMPLETED: CheckCircle2, RUN_FAILED: XCircle, RUN_CANCELLED: CircleSlash, NOTE: Zap,
};

function formatEventSummary(type, data) {
  if (!data || typeof data !== 'object') return '';
  if (data.message) return String(data.message);
  if (data.note) return String(data.note);
  if (type === 'VALIDATION_OK') return `Task validated (${data.length || 0} characters).`;
  if (type === 'PLAN_CREATED' && Array.isArray(data.steps)) return `Created ${data.steps.length}-step execution plan.`;
  if (type === 'STEP_STARTED') return data.action ? `Started: ${data.action}` : `Started step ${data.step || ''}`.trim();
  if (type === 'TOOL_SELECTED' || type === 'TOOL_CALL') return `Selected tool: ${data.tool || data.tool_name || 'tool'}`;
  if (type === 'TOOL_RESULT') return data.status ? `Tool finished (${data.status})` : 'Tool finished.';
  if (type === 'APPROVAL_REQUIRED') return `Paused for human approval (${data.approval_id || 'pending'}).`;
  if (type === 'APPROVAL_DECIDED') return `Approval ${data.decision || data.status || 'updated'}.`;
  if (type === 'VERIFICATION_RESULT') return `Verification: ${data.status || data.verification_status || 'checked'}.`;
  if (type === 'RUN_COMPLETED') return 'Task completed successfully.';
  if (type === 'RUN_FAILED') return data.error ? `Failed: ${data.error}` : 'Run failed.';
  const pairs = Object.entries(data).filter(([, v]) => ['string', 'number', 'boolean'].includes(typeof v)).slice(0, 3);
  return pairs.map(([k, v]) => `${k.replaceAll('_', ' ')}: ${v}`).join(' · ');
}

function EventRow({ event }) {
  const Icon = EVENT_ICON[event.type] || Zap;
  const label = String(event.type || '').replaceAll('_', ' ').toLowerCase().replace(/^\w/, (c) => c.toUpperCase());
  const summary = formatEventSummary(event.type, event.data);
  return <div className="flex gap-3 py-2.5 border-b border-light-outline-variant/60 last:border-0 dark:border-dark-outline-variant/60">
    <span className="mt-0.5 flex h-7 w-7 shrink-0 items-center justify-center rounded-lg bg-light-surface-container text-light-primary dark:bg-dark-surface-container"><Icon size={14} /></span>
    <div className="min-w-0 flex-1">
      <div className="flex flex-wrap items-center gap-2">
        <span className="font-label text-label-md">{label}</span>
        <span className="text-label-sm text-light-on-surface-variant dark:text-dark-on-surface-variant">#{event.sequence}</span>
        <span className="text-label-sm text-light-on-surface-variant/70 dark:text-dark-on-surface-variant/70">{event.timestamp ? fmtDate(event.timestamp) : ''}</span>
      </div>
      {summary && <p className="mt-0.5 text-body-sm text-light-on-surface-variant dark:text-dark-on-surface-variant">{summary}</p>}
      {event.data && Object.keys(event.data).length > 0 && (
        <details className="mt-1">
          <summary className="cursor-pointer text-[11px] font-label text-light-on-surface-variant/80 hover:text-light-primary dark:text-dark-on-surface-variant/80">Technical details</summary>
          <pre className="mt-1 max-h-28 overflow-auto rounded-lg bg-light-surface-container-low p-2 font-mono text-[11px] leading-snug text-light-on-surface-variant dark:bg-dark-surface-container-low dark:text-dark-on-surface-variant">
            {JSON.stringify(event.data, null, 2)}
          </pre>
        </details>
      )}
    </div>
  </div>;
}

function HumanResult({ result }) {
  if (!result || typeof result !== 'object') return null;
  const candidates = Array.isArray(result.candidates) ? result.candidates : Array.isArray(result.items) ? result.items : null;
  const repoName = result.full_name || result.repo;
  const entries = Object.entries(result).filter(([, v]) => ['string', 'number', 'boolean'].includes(typeof v) && String(v).length < 240);
  return <div className="mt-2 space-y-2 rounded-xl bg-light-surface-container-low p-3 text-body-sm dark:bg-dark-surface-container-low">
    {repoName && <div className="flex flex-wrap items-center gap-2">
      <span className="font-label text-label-md">{repoName}</span>
      {result.html_url && <a href={result.html_url} target="_blank" rel="noreferrer" className="text-label-sm text-light-primary hover:underline">Open on GitHub ↗</a>}
    </div>}
    {result.description && <p className="text-light-on-surface-variant dark:text-dark-on-surface-variant">{result.description}</p>}
    {result.readme_excerpt && <p className="whitespace-pre-wrap text-light-on-surface-variant dark:text-dark-on-surface-variant">{String(result.readme_excerpt).slice(0, 320)}{String(result.readme_excerpt).length > 320 ? '…' : ''}</p>}
    {candidates && candidates.length > 0 && <ul className="space-y-1.5">
      {candidates.slice(0, 3).map((c, idx) => (
        <li key={c.id || c.full_name || idx} className="rounded-lg border border-light-outline-variant/60 bg-light-surface-container-lowest p-2 dark:border-dark-outline-variant/60 dark:bg-dark-surface-container-lowest">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <span className="font-label text-label-md">{c.full_name || c.name || `Result ${idx + 1}`}</span>
            {c.html_url && <a href={c.html_url} target="_blank" rel="noreferrer" className="text-label-sm text-light-primary hover:underline">View ↗</a>}
          </div>
          {c.description && <p className="mt-0.5 text-label-sm text-light-on-surface-variant dark:text-dark-on-surface-variant">{c.description}</p>}
        </li>
      ))}
    </ul>}
    {!repoName && !candidates && entries.length > 0 && <div className="flex flex-wrap gap-2">
      {entries.slice(0, 6).map(([k, v]) => <span key={k} className="chip text-[11px]"><b>{k.replaceAll('_', ' ')}:</b>&nbsp;{String(v)}</span>)}
    </div>}
    <details>
      <summary className="cursor-pointer text-[11px] font-label text-light-on-surface-variant/80 hover:text-light-primary dark:text-dark-on-surface-variant/80">View raw JSON</summary>
      <pre className="mt-1 max-h-36 overflow-auto rounded bg-light-surface-container p-2 font-mono text-[11px] dark:bg-dark-surface-container">{JSON.stringify(result, null, 2)}</pre>
    </details>
  </div>;
}

function RunDetail({ run, onDecided }) {
  const isFinished = ['COMPLETED', 'FAILED', 'CANCELLED'].includes(run.state);
  const { data: eventsData, reload: reloadEvents } = useLoad(() => api.runEvents(run.id), [run.id], isFinished ? 0 : 4000);
  const [evidence, setEvidence] = useState(null);
  const [stream, setStream] = useState({ connected: false, error: '', head: 0 });
  const [streamKey, setStreamKey] = useState(0);
  useEffect(() => { api.runEvidence(run.id).then(setEvidence).catch(() => {}); }, [run.id, run.state]);

  // Live SSE stream for active runs only (finished runs read persisted events cleanly).
  useEffect(() => {
    if (isFinished) {
      setStream({ connected: false, error: '', head: 0 });
      return undefined;
    }
    let es;
    try {
      es = new EventSource(api.runStreamUrl(run.id), { withCredentials: true });
    } catch (e) {
      setStream({ connected: false, error: e.message, head: 0 });
      return undefined;
    }
    es.addEventListener('ready', (e) => {
      try {
        const meta = JSON.parse(e.data);
        setStream({ connected: true, error: '', head: meta.head || 0 });
      } catch { setStream({ connected: true, error: '', head: 0 }); }
      reloadEvents();
    });
    es.addEventListener('run', () => reloadEvents());
    es.addEventListener('stream_error', (e) => {
      let detail = 'stream error';
      try { detail = JSON.parse(e.data).error || detail; } catch { /* ignore malformed frame */ }
      setStream({ connected: false, error: detail, head: 0 });
    });
    es.addEventListener('reconnect', () => reloadEvents());
    es.onerror = () => setStream((s) => ({ ...s, connected: false, error: s.error || 'Event stream disconnected.' }));
    return () => es.close();
  }, [run.id, isFinished, reloadEvents, streamKey]);

  const totals = run.token_usage?.totals || {};
  const finalResponse = run.token_usage?.final_response || {};
  return <div className="flex flex-col gap-gutter-lg">
    <div className="card flex flex-wrap items-center gap-2 p-3 text-label-sm">
      <span className="chip">run id: <b className="ml-1 font-mono">{run.id}</b></span>
      <span className="chip">planner: <b className="ml-1">{run.plan?.planner || 'unknown'}</b></span>
      <span className="chip">provider: <b className="ml-1">{run.ai_provider || 'none'}</b></span>
      <span className="chip">model: <b className="ml-1 font-mono">{run.ai_model || '—'}</b></span>
      <span className="chip">plan mode: <b className="ml-1">{run.provider_mode || run.model_mode || '—'}</b></span>
      <span className="chip">final answer: <b className="ml-1">{finalResponse.mode || '—'}</b></span>
      <span className="chip">tokens: <b className="ml-1">{totals.total_tokens || 0}</b></span>
      <span className="chip">cost: <b className="ml-1">{run.cost_estimate ?? 0}</b></span>
      <span className="chip">duration: <b className="ml-1">{run.duration_ms ?? '—'} ms</b></span>
    </div>
    <div className="grid gap-gutter-lg lg:grid-cols-2">
    <div className="flex flex-col gap-gutter-lg">
      <Panel icon={ListChecks} title="Execution plan" subtitle={`Generated by ${run.plan?.planner || 'unknown'} planner`}>
        {run.plan?.steps?.length ? <ol className="space-y-2">
          {run.plan.steps.map((s, i) => <li key={s.id} className="flex items-start gap-3 rounded-xl border border-light-outline-variant p-3 dark:border-dark-outline-variant">
            <span className="flex h-6 w-6 shrink-0 items-center justify-center rounded-full bg-light-secondary text-[11px] font-bold dark:bg-dark-secondary">{i + 1}</span>
            <div className="min-w-0 flex-1">
              <div className="flex flex-wrap items-center gap-2"><span className="font-label text-label-md">{s.action}</span><span className="chip font-mono text-[10px]">{s.tool}</span><span className="chip text-[10px]">{s.risk} risk</span></div>
              <p className="mt-1 text-body-sm text-light-on-surface-variant dark:text-dark-on-surface-variant">{s.reason}</p>
              {s.arguments && Object.keys(s.arguments).length > 0 && (
                <div className="mt-2 flex flex-wrap gap-1.5">
                  {Object.entries(s.arguments).map(([k, v]) => (
                    <span key={k} className="chip bg-light-surface-container-low text-[11px] dark:bg-dark-surface-container-low">
                      <b className="mr-1">{k.replaceAll('_', ' ')}:</b>{typeof v === 'object' ? JSON.stringify(v) : String(v)}
                    </span>
                  ))}
                </div>
              )}
            </div>
          </li>)}
        </ol> : <p className="text-body-sm text-light-on-surface-variant">No structured plan was produced for this task.</p>}
        {run.plan?.notes && <p className="mt-3 text-body-sm text-light-on-surface-variant dark:text-dark-on-surface-variant">{run.plan.notes}</p>}
      </Panel>

      <Panel icon={TerminalSquare} title="Tool calls & results" subtitle="Every call was authorized by the governance gateway">
        {!run.steps?.length ? <p className="text-body-sm text-light-on-surface-variant">No steps executed.</p> :
          <div className="space-y-3">
            {run.steps.map((s) => {
              const call = run.tool_calls?.find((c) => c.step === s.id);
              const receipt = run.receipts?.find((r) => r.tool_call_id === call?.id) || run.receipts?.find((r) => r.tool === s.tool);
              const result = run.results?.find((r) => r.tool_call_id === call?.id);
              return <div key={s.id} className="rounded-xl border border-light-outline-variant p-3 dark:border-dark-outline-variant">
                <div className="flex flex-wrap items-center gap-2"><span className="font-label text-label-md font-mono text-[12px]">{s.tool}</span><StatusPill s={s.status} />{s.decision && <StatusPill s={s.decision} />}{s.reason_code && <span className="chip font-mono text-[10px]">{s.reason_code}</span>}</div>
                {s.policy_reason && <p className="mt-1 text-label-sm"><b>Policy reason:</b> {s.policy_reason}</p>}
                {s.approval_id && <p className="mt-1 text-label-sm"><Link className="text-light-primary hover:underline" to="/app/approvals">Approval {s.approval_id} →</Link></p>}
                {s.result_summary && !result?.result && <p className="mt-1 truncate text-body-sm text-light-on-surface-variant dark:text-dark-on-surface-variant" title={s.result_summary}>{s.result_summary}</p>}
                {receipt && <div className="mt-2 flex flex-wrap gap-2 text-label-sm">
                  <span className="chip">verify: <b className="ml-1">{receipt.verification_status}</b></span>
                  <span className="chip">provider: <b className="ml-1">{receipt.provider}</b></span>
                  <span className="chip">{receipt.duration_ms} ms</span>
                  <span className="chip font-mono text-[10px]">receipt {receipt.execution_id}</span>
                  {receipt.provider_reference && <a className="chip text-light-primary hover:underline" href={receipt.provider_reference.startsWith('http') ? receipt.provider_reference : '#'} target="_blank" rel="noreferrer">evidence ↗</a>}
                </div>}
                {result?.result && <HumanResult result={result.result} />}
              </div>;
            })}
          </div>}
      </Panel>
    </div>

    <div className="flex flex-col gap-gutter-lg">
      <Panel icon={Radio} title="Live execution timeline" subtitle="Persisted events; reconnects with Last-Event-ID"
        actions={<span className="flex flex-wrap items-center gap-1">
          <span className={`chip text-[10px] ${isFinished ? 'text-[#15803D]' : stream.connected ? 'text-[#15803D]' : 'text-[#B91C1C]'}`}>
            <span className={`mr-1 inline-block h-1.5 w-1.5 rounded-full ${isFinished || stream.connected ? 'bg-emerald-500' : 'bg-red-500'}`} />
            {isFinished ? 'recorded' : stream.connected ? 'live' : 'offline'}
          </span>
          {!isFinished && <button onClick={() => setStreamKey((k) => k + 1)} className="chip"><RefreshCw size={12} /> Reconnect</button>}
          <button onClick={reloadEvents} className="chip"><Clock size={12} /> Replay</button>
        </span>}>
        {!isFinished && stream.error && <p className="mb-2 flex items-center gap-1 text-label-sm text-[#B91C1C]"><CircleAlert size={12} /> Stream error: {stream.error} — use Reconnect.</p>}
        {eventsData?.events?.length ? <div className="max-h-[520px] overflow-y-auto pr-1">{eventsData.events.map((e) => <EventRow key={e.eventId} event={e} />)}</div> : <Loading text="Waiting for events…" />}
      </Panel>

      <Panel icon={FileJson} title="Final report" subtitle="Based on actual verified results">
        <p className="whitespace-pre-wrap text-body-md">{run.final_answer || (run.error ? `Failed: ${run.error}` : 'Still running…')}</p>
        {finalResponse.mode && <p className="mt-2 text-label-sm text-light-on-surface-variant dark:text-dark-on-surface-variant">
          Final response: <b>{finalResponse.mode}</b> via <span className="font-mono">{finalResponse.provider || 'none'}/{finalResponse.model || '—'}</span>
          {finalResponse.error ? ` · ${finalResponse.error}` : ''}
        </p>}
        {evidence?.receipts?.length > 0 && <div className="mt-3 border-t border-light-outline-variant pt-3 dark:border-dark-outline-variant">
          <p className="font-label text-label-md mb-1">Verification receipts</p>
          {evidence.receipts.map((r) => <div key={r.id} className="flex flex-wrap gap-2 py-1 text-label-sm"><span className="font-mono">{r.tool}</span><span className="chip">{r.verification_status}</span><span className="text-light-on-surface-variant">{r.executed_at ? fmtDate(r.executed_at) : ''}</span></div>)}
        </div>}
      </Panel>
    </div>
    </div>
  </div>;
}

export default function AgentRuns() {
  const { user } = useAuth();
  const [params] = useSearchParams();
  const runParam = params.get('run');
  const [instruction, setInstruction] = useState('');
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState(null);
  const [selected, setSelected] = useState(null);
  const { data, loading, reload } = useLoad(() => api.runs('?limit=30'), [], 6000);
  const providerData = useLoad(() => api.providers(), [], 10000);
  const active = (providerData.data?.ai_providers || []).find((p) => p.active);
  const liveMode = !!active && ['connected_tested'].includes(active.status);

  // Deep link from Audit/evidence: /app/runs?run=<id> opens that stored run.
  useEffect(() => {
    if (!runParam) return;
    let alive = true;
    api.run(runParam).then((r) => { if (alive) setSelected(r); }).catch(() => {});
    return () => { alive = false; };
  }, [runParam]);

  const submit = async (e, retryText) => {
    e?.preventDefault();
    const text = (retryText || instruction).trim();
    if (!text) return;
    setSubmitting(true); setError(null);
    try {
      const run = await api.submitTask({ instruction: text });
      setInstruction('');
      setSelected(run);
      reload();
    } catch (err) { setError(err); } finally { setSubmitting(false); }
  };

  const onDecided = () => { reload(); if (selected) api.run(selected.id).then(setSelected).catch(() => {}); };

  return <Page>
    <PageHeader icon={Bot} title="Agent workspace" toneName="coral"
      subtitle="Submit a natural-language task. Watch a real plan form, governed tool calls execute, and results get verified — live."
      chips={[
        <span className="chip" key="p">AI: <b className="ml-1 font-mono">{active ? `${active.provider}/${active.model}` : 'sandbox planner'}</b></span>,
        <span className={`chip ${liveMode ? 'text-[#15803D]' : 'text-[#A16207]'}`} key="m">{liveMode ? 'live model' : 'not live-tested'}</span>,
      ]} />

    <div className="card flex flex-wrap items-center justify-between gap-3 p-3 text-body-sm">
      <span className="flex flex-wrap items-center gap-2">
        <Bot size={15} />
        <b>{active ? `${active.provider} / ${active.model}` : 'No live provider selected'}</b>
        <span className="chip text-[10px]">{active?.status || 'sandbox'}</span>
        <span className="chip text-[10px]">{providerData.data?.free_only_mode ? 'FREE_ONLY_MODE' : 'free-only off'}</span>
        {liveMode && <span className="chip text-[10px] text-[#15803D]">Live model tested</span>}
      </span>
      <Link to="/app/providers" className="chip inline-flex items-center gap-1">Change provider <ChevronRight size={12} /></Link>
    </div>

    {selected && <div className="card p-4 flex flex-wrap items-center justify-between gap-3">
      <div><span className="font-label text-label-lg">Inspecting run</span> <span className="font-mono text-[12px]">{selected.id}</span> <StateChip state={selected.state} /></div>
      <button className="chip" onClick={() => setSelected(null)}>Close detail</button>
    </div>}

    {selected?.state === 'WAITING_FOR_APPROVAL' && <Notice toneName="warning">
      This run is paused for human approval. Open the <Link className="underline" to="/app/approvals">Approval Centre</Link> to review the exact arguments before anything executes.
    </Notice>}

    <Panel icon={Send} title="Give the agent a task" subtitle="Try: “Find a relevant AI agent security repository on GitHub, retrieve its README, and summarize the grounded facts”">
      <form onSubmit={submit} className="flex flex-col gap-3">
        <textarea value={instruction} onChange={(e) => setInstruction(e.target.value)} rows={2} maxLength={4000}
          placeholder="Describe a business task using one of the listed capabilities…"
          className="w-full resize-none rounded-xl border border-light-outline-variant bg-light-surface-container-low p-3 text-body-md focus:outline-none focus:ring-2 focus:ring-light-primary dark:border-dark-outline-variant dark:bg-dark-surface-container-low" />
        <div className="flex flex-wrap items-center justify-between gap-2">
          <p className="text-label-sm text-light-on-surface-variant dark:text-dark-on-surface-variant">
            {submitting
              ? 'Planning and executing governed steps… (local Ollama models may take 5–20 s)'
              : 'The model proposes; AIGuard authorizes every action. Sensitive operations pause for approval.'}
          </p>
          <button disabled={submitting || !instruction.trim()} className="btn-dark inline-flex items-center gap-2 disabled:opacity-50"><Play size={15} />{submitting ? 'Running…' : 'Run task'}</button>
        </div>
      </form>
      {error && <div className="mt-3"><ErrorBox e={error} title="That task didn't run" onRetry={instruction.trim() ? () => submit() : undefined} /></div>}
      {error?.status === 429 && <p className="mt-2 flex items-center gap-1 text-label-sm text-[#A16207]"><CircleAlert size={13} /> Provider rate limit reached. Wait for the quota to reset, then retry — no paid fallback is used in free-only mode.</p>}
    </Panel>

    {selected && ['FAILED', 'CANCELLED'].includes(selected.state) && <div className="card flex flex-wrap items-center justify-between gap-3 p-3 text-body-sm">
      <span className="flex items-center gap-2 text-[#B91C1C]"><CircleAlert size={14} /> {selected.error || `Run ${selected.state.toLowerCase()}`}</span>
      <button disabled={submitting} className="chip inline-flex items-center gap-1 disabled:opacity-50" onClick={(e) => submit(e, selected.instruction)}><RefreshCw size={12} /> Retry same task</button>
    </div>}

    {selected && <RunDetail key={selected.id + selected.state} run={selected} onDecided={onDecided} />}

    <Panel icon={Gauge} title="Recent runs" subtitle="Persisted execution history for this workspace" actions={<button onClick={reload} className="chip"><RefreshCw size={12} /> Refresh</button>}>
      {loading && !data ? <Loading /> : !data?.items?.length ? <Empty title="No runs yet" sub="Submit a task above to see the agent work." icon={Bot} /> :
        <div className="overflow-x-auto"><table className="w-full text-body-sm">
          <thead><tr className="border-b border-light-outline-variant text-left text-label-sm uppercase tracking-wide text-light-on-surface-variant dark:border-dark-outline-variant">
            <th className="py-2">Task</th><th>Agent</th><th>Mode</th><th>State</th><th>Created</th><th />
          </tr></thead>
          <tbody>{data.items.map((r) => <tr key={r.id} className="border-b border-light-outline-variant/60 last:border-0 dark:border-dark-outline-variant/60">
            <td className="max-w-[320px] truncate py-2.5" title={r.instruction}>{r.instruction}</td>
            <td className="font-mono text-[11px]">{r.agent}</td>
            <td><span className="chip text-[10px]">{r.model_mode}</span>{r.provider_mode && <span className="chip ml-1 text-[10px]">{r.provider_mode}</span>}</td>
            <td><StateChip state={r.state} /></td>
            <td className="text-light-on-surface-variant">{fmtDate(r.created_at)}</td>
            <td><button className="chip inline-flex items-center gap-1" onClick={() => api.run(r.id).then(setSelected)}>Inspect <ChevronRight size={12} /></button></td>
          </tr>)}</tbody>
        </table></div>}
    </Panel>
  </Page>;
}
