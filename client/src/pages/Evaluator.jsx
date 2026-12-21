import { useCallback, useEffect, useRef, useState } from 'react';
import {
  Bot, CheckCircle2, ClipboardList, Clock, FileJson, FlaskConical, Play, Radio,
  RotateCcw, Send, ShieldCheck, XCircle,
} from 'lucide-react';
import { api, fmtDate } from '../lib/api';
import { useAuth } from '../context/AuthContext';
import { Page, PageHeader, Panel, Notice, Loading, Empty, ErrorBox, useLoad } from '../components/ui';

export default function Evaluator() {
  const [instruction, setInstruction] = useState('');
  const [running, setRunning] = useState(null);
  const [current, setCurrent] = useState(null);
  const [evidence, setEvidence] = useState(null);
  const [error, setError] = useState(null);
  const failedAction = useRef(null);
  const scenarios = useLoad(() => api.evalScenarios(), [], 0);
  const history = useLoad(() => api.evalRuns(), [], 5000);

  const run = async (fn, label) => {
    setRunning(label); setError(null); setCurrent(null); failedAction.current = null;
    try {
      const r = await fn(); setCurrent(r); setEvidence(null);
      if (r?.id) api.evalEvidence(r.id).then(setEvidence).catch(() => {});
      history.reload();
    }
    catch (e) { failedAction.current = () => run(fn, label); setError(e); }
    finally { setRunning(null); }
  };

  const reset = async () => {
    failedAction.current = null;
    try { await api.evalReset(); setCurrent(null); setEvidence(null); history.reload(); }
    catch (e) { failedAction.current = () => reset(); setError(e); }
  };

  const stateTone = (s) => s === 'COMPLETED' ? 'text-[#15803D]' : s === 'FAILED' ? 'text-light-error' : s === 'WAITING_FOR_APPROVAL' ? 'text-[#A16207]' : 'text-light-primary';

  return <Page>
    <PageHeader icon={FlaskConical} title="Evaluator workspace" toneName="copper"
      subtitle="An isolated tenant. Run guided scenarios or your own tasks and inspect the real plan, tool calls, approvals and verification evidence."
      chips={[<span className="chip" key="iso">Isolated tenant</span>, <span className="chip" key="r">Real runtime</span>]}
      actions={<button onClick={reset} className="chip inline-flex items-center gap-1"><RotateCcw size={13} /> Reset workspace</button>} />

    <Notice toneName="info">External tools call real public APIs (GitHub). Sandbox tools produce clearly-labelled fixture data — never presented as live company data. No company data is reachable from this workspace.</Notice>
    {error && <ErrorBox e={error} title="That evaluation didn't finish"
      onRetry={failedAction.current ? () => failedAction.current() : () => { setError(null); history.reload(); }} />}

    <Panel icon={ClipboardList} title="Guided test scenarios" subtitle="Each runs through the real agent runtime and governance gateway">
      {scenarios.loading && !scenarios.data ? <Loading text="Loading guided scenarios…" /> : scenarios.error ? <ErrorBox e={scenarios.error} onRetry={scenarios.reload} /> : !scenarios.data?.items?.length ? <Empty title="No scenarios yet" sub="The evaluator workspace has no guided scenarios. Try refreshing, or describe your own task below." /> :
        <div className="space-y-4">
          {Object.entries(scenarios.data.items.reduce((acc, s) => { (acc[s.group || 'general'] ||= []).push(s); return acc; }, {})).map(([group, items]) => (
            <div key={group}>
              <p className="mb-2 font-label text-label-lg">Group {group} — {items[0]?.category}</p>
              <div className="grid gap-3 md:grid-cols-2">
                {items.map((s) => <div key={s.key} className="flex flex-col rounded-xl border border-light-outline-variant p-3 dark:border-dark-outline-variant">
                  <div className="flex items-start justify-between gap-2">
                    <div><p className="font-label text-label-lg">{s.title}</p><span className="chip text-[10px]">{s.category}</span></div>
                    <button disabled={running === s.key} onClick={() => run(() => api.runScenario(s.key), s.key)} className="btn-dark inline-flex items-center gap-1.5 disabled:opacity-50"><Play size={13} />{running === s.key ? 'Running…' : 'Run'}</button>
                  </div>
                  <p className="mt-2 text-body-sm text-light-on-surface-variant dark:text-dark-on-surface-variant">“{s.instruction}”</p>
                  <p className="mt-1 text-label-sm text-light-on-surface-variant/80 dark:text-dark-on-surface-variant/80">{s.note}</p>
                  <p className="mt-1 text-label-sm">Requires: {s.requires}</p>
                  <div className="mt-2 flex flex-wrap gap-1">{s.expected_tools?.map((t) => <span key={t} className="chip font-mono text-[10px]">{t}</span>)}</div>
                </div>)}
              </div>
            </div>
          ))}
        </div>}
    </Panel>

    <Panel icon={Send} title="Custom task" subtitle="Submit any task you want to test independently">
      <form onSubmit={(e) => { e.preventDefault(); if (instruction.trim()) run(() => api.evalCustom(instruction.trim()), 'custom'); }} className="flex flex-col gap-3">
        <textarea value={instruction} onChange={(e) => setInstruction(e.target.value)} rows={2} maxLength={4000} placeholder="Write an unfamiliar task to test the agent…"
          className="w-full resize-none rounded-xl border border-light-outline-variant bg-light-surface-container-low p-3 text-body-md focus:outline-none focus:ring-2 focus:ring-light-primary dark:border-dark-outline-variant dark:bg-dark-surface-container-low" />
        <div className="flex justify-end"><button disabled={running === 'custom' || !instruction.trim()} className="btn-dark inline-flex items-center gap-2 disabled:opacity-50"><Send size={14} />{running === 'custom' ? 'Running…' : 'Submit task'}</button></div>
      </form>
    </Panel>

    {current && <Panel icon={Radio} title="Execution evidence" subtitle={`Run ${current.id}`} actions={<span className={`chip ${stateTone(current.state)}`}>{current.state}</span>}>
      <div className="flex flex-wrap gap-2 text-label-sm">
        <span className="chip">planner: <b className="ml-1">{current.plan?.planner}</b></span>
        <span className="chip">steps: <b className="ml-1">{current.plan?.steps?.length || 0}</b></span>
        <span className="chip">duration: <b className="ml-1">{current.duration_ms ?? '—'} ms</b></span>
        {evidence?.model_provider && <span className="chip">provider: <b className="ml-1">{evidence.model_provider}</b></span>}
      </div>
      {!!evidence?.labels?.length && <div className="mt-2 flex flex-wrap gap-1">{evidence.labels.map(l => <span key={l} className={`chip text-[10px] ${l === 'LIVE INTEGRATION' ? 'text-[#15803D]' : l === 'DISCONNECTED INTEGRATION' ? 'text-[#B91C1C]' : 'text-[#A16207]'}`}>{l}</span>)}</div>}
      {!!current.tool_calls?.length && <div className="mt-2 text-label-sm">Arguments (redacted): {current.tool_calls.map(c => <span key={c.id} className="ml-1 font-mono">{c.tool}={JSON.stringify(c.arguments)}</span>)}</div>}
      <ol className="mt-3 space-y-2">{current.steps?.map((s, i) => <li key={s.id} className="flex flex-wrap items-center gap-2 rounded-lg border border-light-outline-variant p-2 text-body-sm dark:border-dark-outline-variant">
        <span className="font-mono text-[11px] opacity-60">#{i + 1}</span><span className="font-mono">{s.tool}</span>
        <span className="chip text-[10px]">{s.status}</span>
        {s.risk && <span className="chip text-[10px]">{s.risk}</span>}
        {s.result_summary && <span className="min-w-0 flex-1 truncate text-light-on-surface-variant">{s.result_summary}</span>}
      </li>)}</ol>
      {current.receipts?.length > 0 && <div className="mt-3 border-t border-light-outline-variant pt-3 dark:border-dark-outline-variant">
        <p className="font-label text-label-md">Verification receipts</p>
        {current.receipts.map((r) => <div key={r.id} className="flex flex-wrap gap-2 py-1 text-label-sm"><span className="font-mono">{r.tool}</span><span className="chip">{r.verification_status}</span><span>{r.provider_reference}</span></div>)}
      </div>}
      {!!evidence?.approval_events?.length && <div className="mt-3 border-t border-light-outline-variant pt-3 dark:border-dark-outline-variant">
        <p className="font-label text-label-md">Approval events</p>
        {evidence.approval_events.map((e, i) => <p key={i} className="text-label-sm">#{e.sequence} {e.type} — {JSON.stringify(e.data)}</p>)}
      </div>}
      {!!evidence?.verification?.length && <div className="mt-3 border-t border-light-outline-variant pt-3 dark:border-dark-outline-variant">
        <p className="font-label text-label-md">Verification</p>
        {evidence.verification.map((v, i) => <p key={i} className="text-label-sm">{v.tool}: <b>{v.status}</b></p>)}
      </div>}
      {evidence?.failure?.error && <Notice toneName="warning">Failure: {evidence.failure.error}</Notice>}
      <p className="mt-3 whitespace-pre-wrap text-body-md">{current.final_answer || current.error}</p>
      {current.state === 'WAITING_FOR_APPROVAL' && <Notice toneName="warning">This run paused for approval. Open the Approval Centre to approve or reject, then return here to see the outcome.</Notice>}
    </Panel>}

    <Panel icon={Clock} title="Execution history" subtitle="Your own runs in this isolated tenant" actions={<button onClick={history.reload} className="chip"><RotateCcw size={12} /> Refresh</button>}>
      {history.loading && !history.data ? <Loading /> : !history.data?.items?.length ? <Empty title="No evaluations yet" sub="Run a scenario above to generate real evidence." icon={FlaskConical} /> :
        <div className="overflow-x-auto"><table className="w-full text-body-sm"><thead><tr className="border-b border-light-outline-variant text-left text-label-sm uppercase text-light-on-surface-variant dark:border-dark-outline-variant"><th className="py-2">Instruction</th><th>Status</th><th>Type</th><th>Created</th></tr></thead>
          <tbody>{history.data.items.map((e) => <tr key={e.id} className="border-b border-light-outline-variant/60 last:border-0 dark:border-dark-outline-variant/60"><td className="max-w-[340px] truncate py-2.5">{e.instruction}</td><td className={stateTone(e.status)}>{e.status}</td><td>{e.score?.custom ? 'custom' : 'scenario'}</td><td>{fmtDate(e.created_at)}</td></tr>)}</tbody>
        </table></div>}
    </Panel>
  </Page>;
}
