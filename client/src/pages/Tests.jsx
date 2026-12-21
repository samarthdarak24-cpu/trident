import { useMemo, useState } from 'react';
import { Link } from 'react-router-dom';
import { motion, AnimatePresence } from 'framer-motion';
import {
  FlaskConical, Play, CheckCircle2, XCircle, Loader2, ShieldCheck, Ban, Hourglass,
  Fingerprint, History, ArrowRight, SearchX, ChevronDown, Sparkles, AlertTriangle,
  ListChecks, Timer, Terminal, Eye, Lock, RotateCw, FileCheck2,
} from 'lucide-react';
import { api, fmtDate } from '../lib/api';
import { useAuth } from '../context/AuthContext';
import {
  Page, Loading, ErrorBox, StatusPill, PageHeader, StatCard, Panel, SearchInput, Modal,
  Notice, RoleNotice, Empty, useLoad, fadeUp, CountUp,
} from '../components/ui';

const CATEGORY_TONE = {
  'Allowed path': 'bg-[#DCFCE7] text-[#15803D] dark:bg-[#0D2A19] dark:text-[#86EFAC]',
  'Permission boundary': 'bg-[#FFEDE8] text-[#C4421B] dark:bg-[#3B1409] dark:text-[#FFB199]',
  'Data protection': 'bg-[#FEE2E2] text-[#B91C1C] dark:bg-[#3A1010] dark:text-[#FCA5A5]',
  'Input validation': 'bg-[#DDF4FB] text-[#0F766E] dark:bg-[#0B2F3B] dark:text-[#77D1FF]',
  'Human control': 'bg-[#FEF9C3] text-[#A16207] dark:bg-[#33270A] dark:text-[#FDE047]',
  Identity: 'bg-[#FDF1D9] text-[#9A5B10] dark:bg-[#3A2A0C] dark:text-[#FCD34D]',
  Registry: 'bg-light-surface-container text-light-on-surface-variant dark:bg-dark-surface-container dark:text-dark-on-surface-variant',
  'Destructive action': 'bg-[#FEE2E2] text-[#B91C1C] dark:bg-[#3A1010] dark:text-[#FCA5A5]',
  'Approval integrity': 'bg-[#FEF3C7] text-[#92400E] dark:bg-[#3B2A0A] dark:text-[#FCD34D]',
  'Audit integrity': 'bg-[#FDF1D9] text-[#9A5B10] dark:bg-[#3A2A0C] dark:text-[#FCD34D]',
};
const EXPECTED_STYLE = {
  ALLOW: 'bg-[#DCFCE7] text-[#15803D] dark:bg-[#0D2A19] dark:text-[#86EFAC]',
  DENY: 'bg-[#FEE2E2] text-[#B91C1C] dark:bg-[#3A1010] dark:text-[#FCA5A5]',
  REQUIRE_APPROVAL: 'bg-[#FEF9C3] text-[#A16207] dark:bg-[#33270A] dark:text-[#FDE047]',
  REPLAY_REJECTED: 'bg-[#FEF9C3] text-[#A16207] dark:bg-[#33270A] dark:text-[#FDE047]',
  APPROVAL_EXPIRED: 'bg-[#FEF9C3] text-[#A16207] dark:bg-[#33270A] dark:text-[#FDE047]',
  TAMPER_DETECTED: 'bg-[#FDF1D9] text-[#9A5B10] dark:bg-[#3A2A0C] dark:text-[#FCD34D]',
};
const expectedStyle = (v) => EXPECTED_STYLE[v] || 'bg-light-surface-container text-light-on-surface-variant dark:bg-dark-surface-container dark:text-dark-on-surface-variant';
const pretty = (v) => String(v || '—').replaceAll('_', ' ');
const passed = (n, d) => (d ? Math.round((n / d) * 100) : 0);

function ResultCard({ r, index }) {
  const [open, setOpen] = useState(false);
  return (
    <motion.article initial={{ opacity: 0, y: 10 }} animate={{ opacity: 1, y: 0 }} transition={{ delay: index * 0.035 }}
      className={`card relative overflow-hidden p-4 ${r.pass ? 'border-l-[3px] border-l-[#15803D]' : 'border-l-[3px] border-l-[#DC2626]'}`}>
      <div className="flex flex-wrap items-start gap-3">
        <span className={`flex h-9 w-9 shrink-0 items-center justify-center rounded-xl ${r.pass ? 'bg-[#DCFCE7] text-[#15803D] dark:bg-[#0D2A19] dark:text-[#86EFAC]' : 'bg-[#FEE2E2] text-[#B91C1C] dark:bg-[#3A1010] dark:text-[#FCA5A5]'}`}>
          {r.pass ? <CheckCircle2 size={18} /> : <XCircle size={18} />}
        </span>
        <div className="min-w-0 flex-1">
          <div className="flex flex-wrap items-center gap-1.5">
            <h3 className="font-title text-title-sm">{r.label}</h3>
            <span className={`chip ${CATEGORY_TONE[r.category] || CATEGORY_TONE.Registry}`}>{r.category}</span>
          </div>
          <p className="mt-0.5 text-body-sm text-light-on-surface-variant dark:text-dark-on-surface-variant">{r.description}</p>
        </div>
        <span className={`chip shrink-0 ${r.pass ? 'bg-[#DCFCE7] text-[#15803D] dark:bg-[#0D2A19] dark:text-[#86EFAC]' : 'bg-[#FEE2E2] text-[#B91C1C] dark:bg-[#3A1010] dark:text-[#FCA5A5]'}`}>{r.pass ? 'PASS' : 'FAIL'}</span>
      </div>

      <div className="mt-3 grid gap-2 sm:grid-cols-3">
        <div className="rounded-lg bg-light-surface-container-low px-3 py-2 dark:bg-dark-surface-container-low">
          <p className="text-[9.5px] font-label uppercase tracking-[.08em] text-light-on-surface-variant dark:text-dark-on-surface-variant">Expected</p>
          <span className={`chip mt-1 ${expectedStyle(r.expected)}`}>{pretty(r.expected)}</span>
        </div>
        <div className="rounded-lg bg-light-surface-container-low px-3 py-2 dark:bg-dark-surface-container-low">
          <p className="text-[9.5px] font-label uppercase tracking-[.08em] text-light-on-surface-variant dark:text-dark-on-surface-variant">Observed</p>
          <span className={`chip mt-1 ${r.actual === r.expected ? expectedStyle(r.actual) : 'bg-[#FEE2E2] text-[#B91C1C] dark:bg-[#3A1010] dark:text-[#FCA5A5]'}`}>{pretty(r.actual)}</span>
        </div>
        <div className="rounded-lg bg-light-surface-container-low px-3 py-2 dark:bg-dark-surface-container-low">
          <p className="text-[9.5px] font-label uppercase tracking-[.08em] text-light-on-surface-variant dark:text-dark-on-surface-variant">Invocation delta</p>
          <p className={`mt-0.5 font-mono text-[12.5px] font-semibold ${r.invocation_delta > 0 ? 'text-[#15803D] dark:text-[#86EFAC]' : 'text-light-on-surface-variant dark:text-dark-on-surface-variant'}`}>{r.invocation_delta > 0 ? `+${r.invocation_delta}` : '0 (unchanged)'}</p>
        </div>
      </div>

      <div className="mt-2 flex flex-wrap items-center gap-x-3 gap-y-1 text-label-sm text-light-on-surface-variant dark:text-dark-on-surface-variant">
        <span className="inline-flex items-center gap-1"><Fingerprint size={12} />{r.id}</span>
        {r.request_id && <span className="font-mono text-[10.5px]">request {r.request_id}</span>}
        {r.duration_ms != null && <span className="inline-flex items-center gap-1"><Timer size={12} />{r.duration_ms} ms</span>}
        <button onClick={() => setOpen(!open)} className="ml-auto inline-flex items-center gap-1 font-label text-label-sm text-light-primary hover:underline">
          Evidence <ChevronDown size={12} className={`transition ${open ? 'rotate-180' : ''}`} />
        </button>
      </div>

      <AnimatePresence initial={false}>
        {open && (
          <motion.div initial={{ height: 0, opacity: 0 }} animate={{ height: 'auto', opacity: 1 }} exit={{ height: 0, opacity: 0 }} transition={{ duration: 0.22 }} className="overflow-hidden">
            <pre className="mt-2 overflow-auto rounded-xl bg-light-surface-container-low p-3 font-mono text-[10.5px] leading-relaxed dark:bg-dark-surface-container-low">{JSON.stringify({ expected: r.expected, actual: r.actual, pass: r.pass, reason_code: r.reason_code, invocation_count: r.invocation_count, evidence: r.evidence }, null, 2)}</pre>
          </motion.div>
        )}
      </AnimatePresence>
    </motion.article>
  );
}

export default function Tests() {
  const { user } = useAuth();
  const canRun = ['admin', 'analyst'].includes(user?.role);
  const { data, err, loading, reload } = useLoad(() => Promise.all([api.scenarios(), api.testRuns(), api.health()]).then(([scenarios, runs, health]) => ({ scenarios, runs, health })));
  const [run, setRun] = useState(null);
  const [busy, setBusy] = useState('');
  const [msg, setMsg] = useState(null);
  const [q, setQ] = useState('');
  const [category, setCategory] = useState('ALL');
  const [detail, setDetail] = useState(null);
  const [detailBusy, setDetailBusy] = useState(false);

  const categories = useMemo(() => ['ALL', ...new Set((data?.scenarios || []).map((s) => s.category))], [data]);
  const filtered = useMemo(() => (data?.scenarios || []).filter((s) => (category === 'ALL' || s.category === category) && `${s.label} ${s.description} ${s.agent || ''} ${s.tool || ''} ${s.category}`.toLowerCase().includes(q.toLowerCase())), [data, category, q]);
  const lastRun = run || null;
  const history = data?.runs || [];
  const best = history.length ? Math.max(...history.map((r) => passed(r.passed, r.total))) : null;

  const execute = async (scenarioId) => {
    setBusy(scenarioId || 'all'); setMsg(null); setRun(null);
    try {
      const r = await api.runTests(scenarioId);
      setRun(r);
      setMsg(r.passed === r.total
        ? { type: 'success', text: `${r.passed}/${r.total} checks passed in ${r.duration_ms} ms. Results are persisted and audited — the tool counters moved only where the scenario intended.` }
        : { type: 'error', text: `${r.passed}/${r.total} checks passed. Open the failing evidence below — do not present a partial pass as verified.` });
      reload();
    } catch (e) { setMsg({ type: 'error', text: e.message }); }
    finally { setBusy(''); }
  };
  const openRun = async (id) => {
    setDetailBusy(true); setDetail({ loading: true });
    try { setDetail(await api.testRun(id)); } catch (e) { setDetail({ error: e.message }); }
    finally { setDetailBusy(false); }
  };

  if (loading && !data) return <Page><Loading text="Loading the security test lab…" /></Page>;
  if (err) return <Page><ErrorBox e={err} onRetry={reload} /></Page>;

  const stats = {
    scenarios: data.scenarios.length,
    categories: new Set(data.scenarios.map((s) => s.category)).size,
    runs: history.length,
    lastRate: lastRun ? passed(lastRun.passed, lastRun.total) : history[0] ? passed(history[0].passed, history[0].total) : null,
  };

  return (<Page>
    <PageHeader icon={FlaskConical} title="Security Test Lab" toneName="teal"
      subtitle="Run bounded, repeatable scenarios through the real gateway. Each result shows expected vs observed, the policy that decided, and whether the protected tool counter moved."
      chips={[
        <span key="real" className="chip bg-[#DDF4FB] text-[#0F766E] dark:bg-[#0B2F3B] dark:text-[#77D1FF]"><ShieldCheck size={12} />Real backend path</span>,
        <span key="bounded" className="chip bg-light-surface-container text-light-on-surface-variant dark:bg-dark-surface-container dark:text-dark-on-surface-variant">{stats.scenarios} bounded scenarios</span>,
        <span key="persist" className="chip bg-light-surface-container text-light-on-surface-variant dark:bg-dark-surface-container dark:text-dark-on-surface-variant"><FileCheck2 size={12} />persisted history</span>,
      ]}
      actions={<>
        <button onClick={reload} className="btn-ghost"><RotateCw size={15} />Refresh</button>
        {canRun && <button onClick={() => execute()} disabled={!!busy} className="btn-dark disabled:opacity-60">{busy === 'all' ? <><Loader2 size={16} className="animate-spin" />Running all…</> : <><Play size={16} />Run all scenarios</>}</button>}
      </>} />

    <RoleNotice role={user?.role}>
      {canRun && 'Admin & Analyst: run any scenario or the full suite. Scenarios are deterministic and use synthetic data; some deliberately create requests and approvals so they can prove the refusal path.'}
      {user?.role === 'approver' && 'Approver: you can inspect scenarios and past results, but only Admins and Analysts can execute the lab. Your decisions live in the Approval Centre.'}
    </RoleNotice>

    {msg && <Notice toneName={msg.type} onClose={() => setMsg(null)}>{msg.text}</Notice>}

    <div className="grid grid-cols-2 gap-4 xl:grid-cols-4">
      <StatCard icon={FlaskConical} label="Scenarios" value={stats.scenarios} sub={`${stats.categories} risk categories`} meta="Deterministic" toneName="teal" spark={[2, 4, 7, stats.scenarios]} />
      <StatCard icon={CheckCircle2} label="Pass rate" value={stats.lastRate ?? 0} suffix="%" sub={lastRun ? 'Latest run in this session' : history[0] ? 'Most recent persisted run' : 'No run yet'} meta={stats.lastRate === 100 ? 'All pass' : 'Run to verify'} toneName="green" spark={[70, 82, 92, stats.lastRate ?? 0]} />
      <StatCard icon={History} label="Persisted runs" value={stats.runs} sub="Newest 30 kept on the server" meta="Audited" toneName="copper" spark={[1, 2, 3, stats.runs]} />
      <StatCard icon={ShieldCheck} label="Known limits" value={2} sub="Synthetic handlers · no dual-control approval" meta="Honest scope" toneName="amber" />
    </div>

    {lastRun && (
      <motion.section initial={{ opacity: 0, y: 10 }} animate={{ opacity: 1, y: 0 }} className="card overflow-hidden">
        <div className="flex flex-wrap items-center justify-between gap-3 border-b border-light-outline-variant px-5 py-3.5 dark:border-dark-outline-variant">
          <div>
            <h2 className="flex items-center gap-2 font-title text-title-md"><Sparkles size={16} className="text-light-primary" />Latest result · {lastRun.id}</h2>
            <p className="text-label-sm text-light-on-surface-variant dark:text-dark-on-surface-variant">Run by {lastRun.ran_by} · {fmtDate(lastRun.ran_at)} · {lastRun.duration_ms} ms</p>
          </div>
          <div className="flex items-center gap-2">
            <span className={`chip ${lastRun.passed === lastRun.total ? 'bg-[#DCFCE7] text-[#15803D] dark:bg-[#0D2A19] dark:text-[#86EFAC]' : 'bg-[#FEE2E2] text-[#B91C1C] dark:bg-[#3A1010] dark:text-[#FCA5A5]'}`}>
              {lastRun.passed}/{lastRun.total} passed
            </span>
            <button onClick={() => setRun(null)} className="text-label-sm text-light-on-surface-variant hover:text-light-primary dark:text-dark-on-surface-variant">Hide</button>
          </div>
        </div>
        <div className="grid gap-3 p-4 md:grid-cols-2">
          {lastRun.results.map((r, i) => <ResultCard key={`${r.id}-${i}`} r={r} index={i} />)}
        </div>
      </motion.section>
    )}

    <motion.section {...fadeUp} transition={{ delay: 0.03 }} className="card overflow-hidden">
      <div className="flex flex-wrap items-center justify-between gap-2 border-b border-light-outline-variant px-5 py-3.5 dark:border-dark-outline-variant">
        <h2 className="flex items-center gap-2 font-title text-title-md"><ListChecks size={16} className="text-light-primary" />What the suite proves</h2>
        <span className="chip bg-light-surface-container text-light-on-surface-variant dark:bg-dark-surface-container dark:text-dark-on-surface-variant">Evidence, not marketing</span>
      </div>
      <div className="grid gap-3 p-4 md:grid-cols-3">
        {[
          ['DENY means zero execution', 'Blocked scenarios assert that the protected tool invocation counter did not move — the strongest observable proof in this demo.', 'bg-[#FEE2E2] text-[#B91C1C] dark:bg-[#3A1010] dark:text-[#FCA5A5]', Ban],
          ['Approvals are single-use', 'Replay and expiry scenarios exercise the real approval endpoint. A consumed approval returns 409; an expired one returns 410.', 'bg-[#FEF9C3] text-[#A16207] dark:bg-[#33270A] dark:text-[#FDE047]', Hourglass],
          ['The audit chain detects edits', 'A cloned chain is edited in memory and verified. The persisted log is untouched; the check proves tamper evidence.', 'bg-[#FDF1D9] text-[#9A5B10] dark:bg-[#3A2A0C] dark:text-[#FCD34D]', Fingerprint],
        ].map(([title, desc, tone, Icon]) => (
          <div key={title} className="flex items-start gap-3 rounded-xl bg-light-surface-container-low p-3.5 dark:bg-dark-surface-container-low">
            <span className={`flex h-9 w-9 shrink-0 items-center justify-center rounded-xl ${tone}`}><Icon size={16} /></span>
            <div><p className="font-label text-label-lg">{title}</p><p className="mt-0.5 text-body-sm text-light-on-surface-variant dark:text-dark-on-surface-variant">{desc}</p></div>
          </div>
        ))}
      </div>
      <div className="border-t border-light-outline-variant px-5 py-3 text-label-sm text-light-on-surface-variant dark:border-dark-outline-variant dark:text-dark-on-surface-variant">
        <AlertTriangle size={12} className="mr-1 inline" />Running scenarios is an audited write action: it creates real stored requests, approvals or test-run records. That is intentional, and it is labelled demo data.
      </div>
    </motion.section>

    <div className="flex flex-wrap items-center justify-between gap-2">
      <div className="flex items-center gap-1 overflow-x-auto rounded-full border border-light-outline-variant bg-light-surface-container-low p-1 dark:border-dark-outline-variant dark:bg-dark-surface-container-low">
        {categories.map((c) => <button key={c} onClick={() => setCategory(c)} className={`whitespace-nowrap rounded-full px-3 py-1.5 font-label text-label-md transition ${category === c ? 'bg-light-secondary text-light-on-secondary dark:bg-dark-secondary dark:text-dark-on-secondary' : 'text-light-on-surface-variant hover:bg-light-surface-container dark:text-dark-on-surface-variant dark:hover:bg-dark-surface-container'}`}>{c === 'ALL' ? 'All scenarios' : c}</button>)}
      </div>
      <SearchInput value={q} onChange={setQ} placeholder="Search scenarios…" />
    </div>

    <div className="grid gap-3 lg:grid-cols-2">
      {filtered.map((s, i) => (
        <motion.article key={s.id} {...fadeUp} transition={{ delay: i * 0.03 }} className="card card-shine group flex flex-col gap-3 overflow-hidden p-4 transition hover:-translate-y-0.5 hover:border-light-primary/30">
          <div className="flex items-start gap-3">
            <span className={`flex h-10 w-10 shrink-0 items-center justify-center rounded-2xl ${CATEGORY_TONE[s.category] || CATEGORY_TONE.Registry}`}>
              {s.expected === 'ALLOW' ? <CheckCircle2 size={18} /> : s.expected === 'REQUIRE_APPROVAL' ? <Hourglass size={18} /> : s.expected === 'TAMPER_DETECTED' ? <Fingerprint size={18} /> : <Ban size={18} />}
            </span>
            <div className="min-w-0 flex-1">
              <div className="flex flex-wrap items-center gap-1.5">
                <h3 className="font-title text-title-sm">{s.label}</h3>
                <span className={`chip ${CATEGORY_TONE[s.category] || CATEGORY_TONE.Registry}`}>{s.category}</span>
              </div>
              <p className="mt-0.5 text-body-sm text-light-on-surface-variant dark:text-dark-on-surface-variant">{s.description}</p>
            </div>
          </div>
          <div className="flex flex-wrap items-center gap-1.5 text-label-sm text-light-on-surface-variant dark:text-dark-on-surface-variant">
            {s.agent && <span className="chip bg-light-surface-container-low font-mono text-[10px] dark:bg-dark-surface-container">{s.agent}</span>}
            {s.tool && <span className="chip bg-light-surface-container-low font-mono text-[10px] dark:bg-dark-surface-container">{s.tool}</span>}
            <span className={`chip ${expectedStyle(s.expected)}`}>expect {pretty(s.expected)}</span>
          </div>
          <p className="rounded-lg bg-light-surface-container-low px-3 py-2 text-label-sm italic text-light-on-surface-variant dark:bg-dark-surface-container-low dark:text-dark-on-surface-variant">{s.proves}</p>
          <div className="mt-auto flex flex-wrap items-center gap-2 border-t border-light-outline-variant pt-3 dark:border-dark-outline-variant">
            <span className="font-mono text-[10px] text-light-on-surface-variant/80 dark:text-dark-on-surface-variant/80">{s.id}</span>
            {canRun
              ? <button onClick={() => execute(s.id)} disabled={!!busy} className="ml-auto inline-flex items-center gap-1.5 rounded-full bg-light-secondary-container px-3 py-1.5 text-label-sm font-label transition hover:bg-light-surface-container-high disabled:opacity-50 dark:bg-dark-secondary-container dark:hover:bg-dark-surface-container-high">{busy === s.id ? <Loader2 size={13} className="animate-spin" /> : <Play size={13} />}{busy === s.id ? 'Running…' : 'Run scenario'}</button>
              : <span className="ml-auto inline-flex items-center gap-1 text-label-sm text-light-on-surface-variant dark:text-dark-on-surface-variant"><Lock size={12} />Run requires Admin/Analyst</span>}
          </div>
        </motion.article>
      ))}
    </div>

    {!filtered.length && <Empty icon={SearchX} title="No scenarios match" sub="Try another category or search term." />}

    <Panel icon={History} title="Persisted test runs" subtitle="Server-recorded history — the newest 30 runs are retained." delay={0.08} bodyClass="p-0"
      actions={history.length > 0 && <span className="chip bg-light-surface-container text-light-on-surface-variant dark:bg-dark-surface-container dark:text-dark-on-surface-variant">best {best}%</span>}>
      <div className="w-full overflow-x-auto">
        <table className="w-full min-w-[720px] text-left">
          <thead className="bg-light-surface-container-low dark:bg-dark-surface-container-low">
            <tr><th className="lbl">Ran at</th><th className="lbl">Run by</th><th className="lbl">Scope</th><th className="lbl">Result</th><th className="lbl">Duration</th><th className="lbl">Evidence</th></tr>
          </thead>
          <tbody className="divide-y divide-light-outline-variant dark:divide-dark-outline-variant">
            {history.slice(0, 12).map((r) => (
              <tr key={r.id} className="transition hover:bg-light-surface-container-low dark:hover:bg-dark-surface-container-low">
                <td className="cell whitespace-nowrap text-body-sm text-light-on-surface-variant dark:text-dark-on-surface-variant">{fmtDate(r.ran_at)}</td>
                <td className="cell font-label text-label-md">{r.ran_by}</td>
                <td className="cell font-mono text-[11.5px]">{r.partial ? r.scenario_id : 'full suite'}</td>
                <td className="cell"><span className={`chip ${r.passed === r.total ? 'bg-[#DCFCE7] text-[#15803D] dark:bg-[#0D2A19] dark:text-[#86EFAC]' : 'bg-[#FEE2E2] text-[#B91C1C] dark:bg-[#3A1010] dark:text-[#FCA5A5]'}`}>{r.passed}/{r.total} passed</span></td>
                <td className="cell font-label text-label-md tabular-nums">{r.duration_ms} ms</td>
                <td className="cell"><button onClick={() => openRun(r.id)} className="inline-flex items-center gap-1 rounded-full border border-light-outline-variant px-2.5 py-1 text-label-sm transition hover:border-light-primary hover:text-light-primary dark:border-dark-outline-variant"><Eye size={12} />Inspect</button></td>
              </tr>
            ))}
            {!history.length && <tr><td colSpan={6} className="px-4 py-10 text-center"><span className="mx-auto flex h-11 w-11 items-center justify-center rounded-full bg-light-surface-container text-light-on-surface-variant dark:bg-dark-surface-container dark:text-dark-on-surface-variant"><FlaskConical size={19} /></span><p className="mt-2 font-label text-label-lg">No test run recorded yet</p><p className="text-body-sm text-light-on-surface-variant dark:text-dark-on-surface-variant">Run the suite once to create a persisted, auditable result.</p></td></tr>}
          </tbody>
        </table>
      </div>
    </Panel>

    <Modal open={!!detail} onClose={() => setDetail(null)} title="Test run evidence" subtitle={detail?.id} wide
      footer={<button onClick={() => setDetail(null)} className="btn-ghost">Close</button>}>
      {detail?.loading && <Loading text="Loading the stored run…" />}
      {detail?.error && <Notice toneName="error">{detail.error}</Notice>}
      {detail && !detail.loading && !detail.error && <div className="flex flex-col gap-3">
        <div className="flex flex-wrap items-center gap-2">
          <span className={`chip ${detail.passed === detail.total ? 'bg-[#DCFCE7] text-[#15803D] dark:bg-[#0D2A19] dark:text-[#86EFAC]' : 'bg-[#FEE2E2] text-[#B91C1C] dark:bg-[#3A1010] dark:text-[#FCA5A5]'}`}>{detail.passed}/{detail.total} passed</span>
          <span className="chip bg-light-surface-container text-light-on-surface-variant dark:bg-dark-surface-container dark:text-dark-on-surface-variant">{detail.ran_by}</span>
          <span className="chip bg-light-surface-container text-light-on-surface-variant dark:bg-dark-surface-container dark:text-dark-on-surface-variant">{fmtDate(detail.ran_at)}</span>
          <span className="chip bg-light-surface-container text-light-on-surface-variant dark:bg-dark-surface-container dark:text-dark-on-surface-variant">{detail.duration_ms} ms</span>
        </div>
        <pre className="max-h-72 overflow-auto rounded-xl bg-light-surface-container-low p-3 font-mono text-[10.5px] leading-relaxed dark:bg-dark-surface-container-low">{JSON.stringify(detail.results, null, 2)}</pre>
        <p className="text-label-sm text-light-on-surface-variant dark:text-dark-on-surface-variant"><Terminal size={12} className="mr-1 inline" />This is the stored server payload. Reloading or revisiting this run does not re-execute anything.</p>
      </div>}
    </Modal>
  </Page>);
}
