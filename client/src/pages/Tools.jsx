import { useMemo, useState } from 'react';
import { Link } from 'react-router-dom';
import { motion } from 'framer-motion';
import {
  Wrench, Plus, ShieldCheck, Zap, Layers, SearchX, Pencil, Ban, CheckCircle2, Lock,
  Activity, ArrowRight, AlertTriangle, Database, KeyRound, FileJson, Users, ChevronDown,
} from 'lucide-react';
import { api, fmtDate } from '../lib/api';
import { useAuth } from '../context/AuthContext';
import {
  Page, Loading, ErrorBox, PageHeader, StatCard, Panel, SearchInput, Modal, Field,
  Notice, RoleNotice, Empty, Switch, DetailRow, useLoad, fadeUp,
} from '../components/ui';
import {
  useNlInterpreter, ExampleChips, InterpreterCard, PlainAdvancedTabs, PlainHint,
} from '../components/natural.jsx';

const SENS = {
  low: ['bg-[#DCFCE7] text-[#15803D] dark:bg-[#0D2A19] dark:text-[#86EFAC]', 'Low'],
  medium: ['bg-[#DDF4FB] text-[#0F766E] dark:bg-[#0B2F3B] dark:text-[#77D1FF]', 'Medium'],
  high: ['bg-[#FEF9C3] text-[#A16207] dark:bg-[#33270A] dark:text-[#FDE047]', 'High'],
  critical: ['bg-[#FEE2E2] text-[#B91C1C] dark:bg-[#3A1010] dark:text-[#FCA5A5]', 'Critical'],
};
const FILTERS = [['ALL', 'All'], ['low', 'Low'], ['medium', 'Medium'], ['high', 'High'], ['critical', 'Critical']];
const TOOL_EXAMPLES = [
  'Register a tool called send_invoice that takes invoice_id and amount. High sensitivity. Sends invoices to customers.',
  'Create a tool named lookup_order that requires order_id (string) and email (string). Medium sensitivity.',
  'Add a low-sensitivity tool get_notes that needs note_id.',
  'Register a tool called track_shipment that takes shipment_id and weight (number) with critical sensitivity.',
];
const EMPTY_TOOL_FORM = { name: '', description: '', sensitivity: 'medium', required_args: '', args_schema: '', is_enabled: true };

export default function Tools() {
  const { user } = useAuth();
  const isAdmin = ['admin', 'company_admin', 'platform_admin'].includes(user?.role);
  const { data, err, loading, reload } = useLoad(() => Promise.all([api.tools(), api.agents(), api.requests()]).then(([tools, agents, reqs]) => ({ tools, agents, reqs: reqs.items || [] })));
  const [q, setQ] = useState('');
  const [filter, setFilter] = useState('ALL');
  const [detail, setDetail] = useState(null);
  const [editing, setEditing] = useState(null);
  const [form, setForm] = useState(EMPTY_TOOL_FORM);
  const [mode, setMode] = useState('natural');
  const [nlText, setNlText] = useState('');
  const [answers, setAnswers] = useState({});
  const [confirm, setConfirm] = useState(null);
  const [msg, setMsg] = useState(null);
  const [busy, setBusy] = useState(false);

  const nl = useNlInterpreter({ kind: 'tool', text: nlText, answers, enabled: !!editing && mode === 'natural' });
  const nlReady = !nl.loading && !nl.error && !!nl.result?.payload && !nl.result.missing?.length && !nl.result.error;

  const openCreate = () => { setEditing({ mode: 'create' }); setForm(EMPTY_TOOL_FORM); setMode('natural'); setNlText(''); setAnswers({}); setMsg(null); };
  const openEdit = (t) => { setEditing({ mode: 'edit', tool: t }); setForm({ name: t.name, description: t.description, sensitivity: t.sensitivity, required_args: (t.required_args || []).join(', '), args_schema: t.args_schema ? JSON.stringify(t.args_schema, null, 2) : '', is_enabled: t.is_enabled !== false }); setMode('manual'); setNlText(''); setAnswers({}); setMsg(null); };
  const changeMode = (next) => {
    if (next === mode) return;
    if (next === 'manual' && mode === 'natural' && nlReady && editing?.mode === 'create') {
      const p = nl.result.payload;
      setForm({ name: p.name || '', description: p.description || '', sensitivity: p.sensitivity || 'medium', required_args: (p.required_args || []).join(', '), args_schema: p.args_schema ? JSON.stringify(p.args_schema, null, 2) : '', is_enabled: p.is_enabled !== false });
    }
    setMsg(null); setMode(next);
  };
  const save = async (e) => {
    e?.preventDefault?.(); setBusy(true); setMsg(null);
    let body;
    if (mode === 'natural') {
      if (!nlReady) {
        setMsg({ type: 'error', text: nl.result?.error || 'Describe the tool in plain English first — I will show what I understood.' });
        setBusy(false); return;
      }
      const p = nl.result.payload;
      if (editing.mode === 'create') body = { ...p };
      else body = {
        description: p.description, sensitivity: p.sensitivity, required_args: p.required_args,
        args_schema: p.args_schema || {}, is_enabled: editing.tool.is_enabled !== false,
      };
    } else {
      let args_schema = null;
      if (form.args_schema.trim()) {
        try { args_schema = JSON.parse(form.args_schema); }
        catch (x) { setMsg({ type: 'error', text: `I couldn't read the argument schema JSON: ${x.message}` }); setBusy(false); return; }
      }
      body = { name: form.name, description: form.description, sensitivity: form.sensitivity, required_args: form.required_args.split(',').map((s) => s.trim()).filter(Boolean), args_schema: editing.mode === 'create' ? args_schema : (args_schema || {}), is_enabled: form.is_enabled };
    }
    try {
      if (editing.mode === 'create') {
        await api.createTool(body);
        setMsg({ type: 'success', text: body.is_enabled === false ? 'Tool registered and disabled. Enable it when you are ready for agents to call it.' : 'Tool registered. It can now be assigned to agents and called only through the gateway.' });
      } else {
        await api.patchTool(editing.tool.id, body);
        setMsg({ type: 'success', text: 'Tool updated. The evaluator reads the new state on the next request.' });
      }
      setEditing(null); await reload();
    } catch (x) { setMsg({ type: 'error', text: x.message }); }
    finally { setBusy(false); }
  };
  const toggle = async (t, enabled) => {
    setBusy(true);
    try { await api.patchTool(t.id, { is_enabled: enabled }); setConfirm(null); setMsg({ type: 'success', text: `${t.name} is now ${enabled ? 'enabled' : 'disabled'}. ${enabled ? 'Assigned agents can call it again.' : 'Every call will be denied with TOOL_DISABLED.'}` }); setDetail((d) => d && d.id === t.id ? { ...d, is_enabled: enabled } : d); reload(); }
    catch (x) { setMsg({ type: 'error', text: x.message }); }
    finally { setBusy(false); }
  };

  const filtered = useMemo(() => (data?.tools || []).filter((t) => (filter === 'ALL' || t.sensitivity === filter) && JSON.stringify(t).toLowerCase().includes(q.toLowerCase())), [data, q, filter]);
  const stats = useMemo(() => {
    const tools = data?.tools || [];
    return {
      total: tools.length, enabled: tools.filter((t) => t.is_enabled !== false).length,
      sensitive: tools.filter((t) => ['high', 'critical'].includes(t.sensitivity)).length,
      invocations: tools.reduce((n, t) => n + (t.invocations || 0), 0),
      denied: (data?.reqs || []).filter((r) => r.decision === 'DENY').length,
    };
  }, [data]);

  if (loading && !data) return <Page><Loading text="Loading protected tools…" /></Page>;
  if (err) return <Page><ErrorBox e={err} onRetry={reload} /></Page>;

  return (<Page>
    <PageHeader icon={Wrench} title="Protected Tools" toneName="copper"
      subtitle="The tools agents can ask to use. Every call still goes through the gateway. Register a new tool by describing it in plain English — I will show you what it will accept before saving."
      chips={[
        <span key="enabled" className="chip bg-[#DCFCE7] text-[#15803D] dark:bg-[#0D2A19] dark:text-[#86EFAC]">{stats.enabled} enabled</span>,
        <span key="synth" className="chip bg-light-surface-container text-light-on-surface-variant dark:bg-dark-surface-container dark:text-dark-on-surface-variant"><Database size={12} />synthetic data only</span>,
      ]}
      actions={isAdmin ? <button onClick={openCreate} className="btn-dark"><Plus size={16} />Register tool</button> : <Link to="/app/audit" className="btn-ghost"><ShieldCheck size={16} />View evidence</Link>} />

    <RoleNotice role={user?.role}>
      {isAdmin ? 'Admin: register tools or disable one instantly. A disabled tool is denied before any handler runs.' : 'Your role can inspect tool schemas and counters. Registering or disabling tools requires a Security Admin.'}
    </RoleNotice>

    {msg && !editing && <Notice toneName={msg.type} onClose={() => setMsg(null)}>{msg.text}</Notice>}

    <div className="grid grid-cols-2 gap-4 xl:grid-cols-4">
      <StatCard icon={Wrench} label="Protected tools" value={stats.total} sub="Registered server-side handlers" meta="Registry" toneName="copper" spark={[1, 2, 3, stats.total]} />
      <StatCard icon={CheckCircle2} label="Enabled" value={stats.enabled} sub="Callable through the gateway" meta={`${stats.total ? Math.round(stats.enabled / stats.total * 100) : 0}%`} toneName="green" spark={[1, 2, stats.enabled]} />
      <StatCard icon={ShieldCheck} label="High / critical" value={stats.sensitive} sub="Extra review and denial rules" meta="Sensitivity" toneName="amber" spark={[1, 1, 2, stats.sensitive]} />
      <StatCard icon={Activity} label="Total invocations" value={stats.invocations} sub={`${stats.denied} requests blocked before any call`} meta="Measured" toneName="coral" spark={[1, 2, 2, 3, 4]} />
    </div>

    <motion.section {...fadeUp} transition={{ delay: .04 }} className="card overflow-hidden">
      <div className="flex flex-wrap items-center justify-between gap-2 border-b border-light-outline-variant px-5 py-3.5 dark:border-dark-outline-variant">
        <h2 className="flex items-center gap-2 font-title text-title-md"><KeyRound size={16} className="text-light-primary" />Why the counter matters</h2>
        <span className="chip bg-[#FFF3EE] text-[#C4421B] dark:bg-[#2A1610] dark:text-[#FFB199]">DENY = zero invocations</span>
      </div>
      <div className="grid gap-3 p-4 md:grid-cols-3">
        {[
          ['A tool has one entrance', 'The protected handler is called only by the gateway after an ALLOW. Denied and pending requests never reach it.', 'bg-[#FDF1D9] text-[#9A5B10] dark:bg-[#3A2A0C] dark:text-[#FCD34D]'],
          ['Arguments are checked', 'Required fields and basic types are validated before policy matching. Malformed input fails closed.', 'bg-[#DDF4FB] text-[#0F766E] dark:bg-[#0B2F3B] dark:text-[#77D1FF]'],
          ['Counters prove it', 'Each real invocation increments the server counter. Automated tests assert a DENY leaves it unchanged.', 'bg-[#DCFCE7] text-[#15803D] dark:bg-[#0D2A19] dark:text-[#86EFAC]'],
        ].map(([title, desc, tone]) => <div key={title} className="flex items-start gap-3 rounded-xl bg-light-surface-container-low p-3.5 dark:bg-dark-surface-container-low"><span className={`flex h-9 w-9 shrink-0 items-center justify-center rounded-xl ${tone}`}><Zap size={16} /></span><div><p className="font-label text-label-lg">{title}</p><p className="mt-0.5 text-body-sm text-light-on-surface-variant dark:text-dark-on-surface-variant">{desc}</p></div></div>)}
      </div>
    </motion.section>

    <div className="flex flex-wrap items-center justify-between gap-2">
      <div className="flex items-center gap-1 overflow-x-auto rounded-full border border-light-outline-variant bg-light-surface-container-low p-1 dark:border-dark-outline-variant dark:bg-dark-surface-container-low">
        {FILTERS.map(([k, l]) => <button key={k} onClick={() => setFilter(k)} className={`whitespace-nowrap rounded-full px-3 py-1.5 font-label text-label-md transition ${filter === k ? 'bg-light-secondary text-light-on-secondary dark:bg-dark-secondary dark:text-dark-on-secondary' : 'text-light-on-surface-variant hover:bg-light-surface-container dark:text-dark-on-surface-variant dark:hover:bg-dark-surface-container'}`}>{l}</button>)}
      </div>
      <SearchInput value={q} onChange={setQ} placeholder="Search tools…" />
    </div>

    <div className="grid gap-4 md:grid-cols-2 xl:grid-cols-3">
      {filtered.map((t, i) => {
        const [sensCls, sensLabel] = SENS[t.sensitivity] || SENS.medium;
        const enabled = t.is_enabled !== false;
        const max = Math.max(1, ...data.tools.map((x) => x.invocations || 0));
        return (
          <motion.article key={t.id} {...fadeUp} transition={{ delay: i * .04 }} className={`card card-shine group relative flex flex-col gap-3 overflow-hidden p-4 transition hover:-translate-y-0.5 hover:border-light-primary/30 ${enabled ? '' : 'opacity-75'}`}>
            <div className="flex items-start gap-3">
              <span className={`flex h-11 w-11 shrink-0 items-center justify-center rounded-2xl ${enabled ? 'bg-[#FDF1D9] text-[#9A5B10] dark:bg-[#3A2A0C] dark:text-[#FCD34D]' : 'bg-light-surface-container text-light-on-surface-variant dark:bg-dark-surface-container dark:text-dark-on-surface-variant'}`}><Wrench size={20} /></span>
              <div className="min-w-0 flex-1">
                <div className="flex items-center justify-between gap-2"><h3 className="truncate font-mono text-[13px] font-semibold">{t.name}</h3><span className={`chip shrink-0 ${sensCls}`}>{sensLabel}</span></div>
                <p className="mt-0.5 line-clamp-2 text-body-sm text-light-on-surface-variant dark:text-dark-on-surface-variant">{t.description}</p>
                <p className="mt-1 font-mono text-[10px] text-light-on-surface-variant/80 dark:text-dark-on-surface-variant/80">{t.id} · {enabled ? 'enabled' : 'disabled'}</p>
              </div>
            </div>

            <div>
              <p className="mb-1 flex items-center gap-1 text-label-sm text-light-on-surface-variant dark:text-dark-on-surface-variant"><FileJson size={12} />What the caller must provide</p>
              <div className="flex flex-wrap gap-1">{(t.required_args || []).length ? t.required_args.map((a) => <span key={a} className="chip bg-light-surface-container-low font-mono text-[10px] text-light-on-surface-variant dark:bg-dark-surface-container dark:text-dark-on-surface-variant">{a}</span>) : <span className="text-label-sm text-light-on-surface-variant dark:text-dark-on-surface-variant">none</span>}</div>
            </div>

            <div>
              <p className="mb-1 flex items-center gap-1 text-label-sm text-light-on-surface-variant dark:text-dark-on-surface-variant"><Users size={12} />Assigned to</p>
              <div className="flex flex-wrap gap-1">{(t.assigned_agents || []).length ? t.assigned_agents.map((a) => <span key={a} className="chip bg-[#FFEDE8] text-[#C4421B] dark:bg-[#3B1409] dark:text-[#FFB199]">{a}</span>) : <span className="text-label-sm text-light-on-surface-variant dark:text-dark-on-surface-variant">No agent has this tool — calls will be denied.</span>}</div>
            </div>

            <div className="rounded-xl bg-light-surface-container-low p-3 dark:bg-dark-surface-container-low">
              <div className="flex items-center justify-between"><p className="flex items-center gap-1 text-label-sm text-light-on-surface-variant dark:text-dark-on-surface-variant"><Activity size={12} />Invocations</p><p className="font-display text-lg tabular-nums">{t.invocations || 0}</p></div>
              <span className="mt-1.5 block h-2 overflow-hidden rounded-full bg-light-surface-container dark:bg-dark-surface-container"><motion.span initial={{ width: 0 }} animate={{ width: `${((t.invocations || 0) / max) * 100}%` }} transition={{ duration: .7 }} className="block h-full rounded-full bg-gradient-to-r from-[#D97706] to-[#FCD34D]" /></span>
            </div>

            <div className="mt-auto flex flex-wrap items-center gap-2 border-t border-light-outline-variant pt-3 dark:border-dark-outline-variant">
              <button onClick={() => setDetail(t)} className="inline-flex items-center gap-1 text-label-sm font-label text-light-primary hover:underline">Details <ArrowRight size={13} /></button>
              <span className="ml-auto flex items-center gap-2">
                {isAdmin ? <>
                  <button onClick={() => openEdit(t)} aria-label={`Edit ${t.name}`} className="rounded-full border border-light-outline-variant p-1.5 hover:border-light-primary hover:text-light-primary dark:border-dark-outline-variant"><Pencil size={13} /></button>
                  <Switch checked={enabled} onChange={(v) => v ? toggle(t, true) : setConfirm(t)} label={`${enabled ? 'Disable' : 'Enable'} ${t.name}`} disabled={busy} />
                </> : <span className="inline-flex items-center gap-1 text-label-sm text-light-on-surface-variant dark:text-dark-on-surface-variant"><Lock size={12} />View only</span>}
              </span>
            </div>
          </motion.article>
        );
      })}
    </div>

    {!filtered.length && <Empty icon={SearchX} title="No tools match" sub="Try another sensitivity filter or search term." action={isAdmin ? <button onClick={openCreate} className="btn-dark"><Plus size={15} />Register a tool</button> : null} />}

    <Panel icon={ShieldCheck} title="Enforcement notes" subtitle="What is actually enforced today, without exaggeration." delay={.1}>
      <div className="grid gap-3 md:grid-cols-2">
        <div className="rounded-xl border border-[#BBF7D0] bg-[#F0FDF4] p-3.5 dark:border-[#14532D] dark:bg-[#0B2214]">
          <p className="flex items-center gap-1.5 font-label text-label-md text-[#166534] dark:text-[#86EFAC]"><CheckCircle2 size={15} />Enforced by the gateway</p>
          <ul className="mt-2 flex list-disc flex-col gap-1 pl-4 text-body-sm text-[#166534]/90 dark:text-[#86EFAC]/80"><li>Tool must be registered and enabled.</li><li>Agent must be active and explicitly assigned the tool.</li><li>Required arguments and basic types are validated.</li><li>Every decision and invocation is audited.</li></ul>
        </div>
        <div className="rounded-xl border border-[#FDE68A] bg-[#FFFBEB] p-3.5 dark:border-[#713F12] dark:bg-[#2A2008]">
          <p className="flex items-center gap-1.5 font-label text-label-md text-[#92400E] dark:text-[#FDE047]"><AlertTriangle size={15} />Known demo limits</p>
          <ul className="mt-2 flex list-disc flex-col gap-1 pl-4 text-body-sm text-[#92400E]/90 dark:text-[#FDE047]/80"><li>Handlers are synthetic and local, not external systems.</li><li>JSON Schema validation runs when a tool has a schema; otherwise only the built-in checks apply.</li><li>Custom policies with matchers are compiled into the evaluator; unconfigured drafts stay inert.</li></ul>
        </div>
      </div>
    </Panel>

    <Modal open={!!detail} onClose={() => setDetail(null)} title={detail?.name} subtitle={detail?.description} wide
      footer={<button onClick={() => setDetail(null)} className="btn-ghost">Close</button>}>
      {detail && <div className="flex flex-col gap-3">
        <div className="flex flex-wrap gap-2"><span className={`chip ${(SENS[detail.sensitivity] || SENS.medium)[0]}`}>{(SENS[detail.sensitivity] || SENS.medium)[1]} sensitivity</span><span className={`chip ${detail.is_enabled !== false ? 'bg-[#DCFCE7] text-[#15803D] dark:bg-[#0D2A19] dark:text-[#86EFAC]' : 'bg-light-surface-container text-light-on-surface-variant dark:bg-dark-surface-container dark:text-dark-on-surface-variant'}`}>{detail.is_enabled !== false ? 'Enabled' : 'Disabled'}</span><span className="chip bg-light-surface-container text-light-on-surface-variant dark:bg-dark-surface-container dark:text-dark-on-surface-variant"><Activity size={12} />{detail.invocations || 0} invocations</span></div>
        <DetailRow label="Tool ID" mono>{detail.id}</DetailRow>
        <DetailRow label="Adapter" mono>{detail.adapter_name || 'synthetic'}</DetailRow>
        <DetailRow label="Needs from the caller" mono>{(detail.required_args || []).join(', ') || 'nothing'}</DetailRow>
        <DetailRow label="Created">{fmtDate(detail.created_at)}</DetailRow>
        <div>
          <p className="mb-1.5 font-label text-label-md">Assigned agents</p>
          <div className="flex flex-wrap gap-1">{(detail.assigned_agents || []).map((a) => <span key={a} className="chip bg-[#FFEDE8] text-[#C4421B] dark:bg-[#3B1409] dark:text-[#FFB199]">{a}</span>)}{!detail.assigned_agents?.length && <span className="text-body-sm text-light-on-surface-variant dark:text-dark-on-surface-variant">None. Every call is denied by the unassigned-tool rule.</span>}</div>
        </div>
        <div>
          <p className="mb-1.5 font-label text-label-md">Recent requests for this tool</p>
          <div className="max-h-48 overflow-y-auto rounded-xl border border-light-outline-variant dark:border-dark-outline-variant">
            {data.reqs.filter((r) => r.tool_name === detail.name).slice(0, 10).map((r) => <div key={r.id} className="flex items-center justify-between gap-2 border-b border-light-outline-variant px-3 py-2 text-body-sm last:border-0 dark:border-dark-outline-variant"><span className="truncate">{r.agent_name} · {String(r.reason_code || '').replaceAll('_', ' ').toLowerCase()}</span><span className={`chip shrink-0 ${r.decision === 'ALLOW' ? 'bg-[#DCFCE7] text-[#15803D] dark:bg-[#0D2A19] dark:text-[#86EFAC]' : r.decision === 'DENY' ? 'bg-[#FEE2E2] text-[#B91C1C] dark:bg-[#3A1010] dark:text-[#FCA5A5]' : 'bg-[#FEF9C3] text-[#A16207] dark:bg-[#33270A] dark:text-[#FDE047]'}`}>{r.decision}</span></div>)}
            {!data.reqs.some((r) => r.tool_name === detail.name) && <p className="px-3 py-4 text-center text-body-sm text-light-on-surface-variant dark:text-dark-on-surface-variant">No stored requests for this tool.</p>}
          </div>
        </div>
      </div>}
    </Modal>

    <Modal open={!!editing} onClose={() => setEditing(null)} title={editing?.mode === 'create' ? 'Describe a new protected tool' : `Edit ${editing?.tool?.name || ''}`} subtitle={editing?.mode === 'create' ? 'Tell me the tool name, what it needs from the caller and how sensitive it is. The synthetic handler is still enforced by the gateway.' : 'Rewrite the tool in plain English or switch to Advanced details to edit the exact fields.'} wide
      footer={<><button onClick={() => setEditing(null)} className="btn-ghost">Cancel</button><button onClick={save} disabled={busy || (mode === 'natural' ? !nlReady : !form.name.trim())} className="btn-dark disabled:opacity-60" aria-busy={busy}>{busy ? 'Saving…' : editing?.mode === 'create' ? 'Register tool' : 'Save changes'}</button></>}>
      <form onSubmit={save} className="flex flex-col gap-4">
        {msg && <Notice toneName={msg.type} onClose={() => setMsg(null)}>{msg.text}</Notice>}
        <PlainAdvancedTabs mode={mode} onChange={changeMode} labels={['Plain English', 'Advanced details (JSON)']} />

        {mode === 'natural' ? (
          <div className="flex flex-col gap-3">
            <label className="flex flex-col gap-1.5">
              <span className="font-label text-label-md">{editing?.mode === 'create' ? 'Describe the tool you want to register' : 'Describe the tool in normal English'}</span>
              <textarea value={nlText} onChange={(e) => { setNlText(e.target.value); setAnswers({}); setMsg(null); }} rows={3} spellCheck
                placeholder="For example: Register a tool called send_invoice that takes invoice_id and amount. High sensitivity. Sends invoices to customers."
                className="w-full rounded-xl border border-light-outline-variant bg-light-surface-container-low px-3.5 py-2.5 text-body-md focus:outline-none focus:ring-2 focus:ring-light-primary dark:border-dark-outline-variant dark:bg-dark-surface-container-low" />
            </label>
            <ExampleChips examples={TOOL_EXAMPLES} onPick={(t) => { setNlText(t); setAnswers({}); setMsg(null); }} disabled={busy} />
            <InterpreterCard result={nl.result} loading={nl.loading} error={nl.error} onRetry={nl.retry}
              answers={answers} onAnswer={(field, value) => { setAnswers((a) => ({ ...a, [field]: value })); setMsg(null); }}
              heading="What I understood"
              idleHint="Describe the tool in plain English, for example “Create a tool called lookup_order that needs order_id and email. Medium sensitivity.” I will show its name, required arguments and sensitivity before saving."
              onPickExample={(t) => { setNlText(t); setAnswers({}); }}
              submitLabel={editing?.mode === 'create' ? 'Ready to register' : 'Ready to save'} />
            {editing?.mode === 'edit' && <PlainHint>The tool's existing name and on/off status stay the same when you save from this tab. Use Advanced details to rename or enable/disable it.</PlainHint>}
          </div>
        ) : (
          <div className="flex flex-col gap-4">
            <PlainHint>This is the advanced view. Most tools can be registered faster on the Plain English tab.</PlainHint>
            <div className="grid gap-3 sm:grid-cols-2">
              <Field label="Tool name" hint="Lowercase letters, numbers and underscores (3–50 characters). This is the name agents use."><input value={form.name} onChange={(e) => setForm({ ...form, name: e.target.value })} placeholder="e.g. send_invoice" className="input font-mono" disabled={editing?.mode === 'edit'} required /></Field>
              <Field label="Sensitivity" hint="Higher sensitivity means stricter rules and more review."><select value={form.sensitivity} onChange={(e) => setForm({ ...form, sensitivity: e.target.value })} className="input !rounded-xl">{Object.entries(SENS).map(([k, v]) => <option key={k} value={k}>{v[1]}</option>)}</select></Field>
            </div>
            <Field label="Description" hint="A short plain-English explanation of what the tool does."><textarea value={form.description} onChange={(e) => setForm({ ...form, description: e.target.value })} rows={2} className="w-full rounded-xl border border-light-outline-variant bg-light-surface-container-low px-3.5 py-2.5 text-body-md focus:outline-none focus:ring-2 focus:ring-light-primary dark:border-dark-outline-variant dark:bg-dark-surface-container-low" /></Field>
            <Field label="What the caller must provide (required arguments)" hint="Separate argument names with commas. If any are missing, the gateway denies the request. Leave blank if the tool needs nothing."><input value={form.required_args} onChange={(e) => setForm({ ...form, required_args: e.target.value })} placeholder="customer_id, new_limit" className="input font-mono" /></Field>
            <details className="group rounded-xl border border-light-outline-variant bg-light-surface-container-low/50 dark:border-dark-outline-variant dark:bg-dark-surface-container-low/50">
              <summary className="flex cursor-pointer list-none items-center gap-1.5 px-3.5 py-3 font-label text-label-md hover:text-light-primary dark:hover:text-dark-primary">
                <ChevronDown size={15} className="transition group-open:rotate-180" />Argument JSON Schema (optional, for advanced users)
              </summary>
              <div className="border-t border-light-outline-variant px-3.5 py-3 dark:border-dark-outline-variant">
                <Field label="JSON Schema" hint="Only needed for strict type checking. When set, the gateway validates every call against it and denies on failure. Leave blank for the built-in checks.">
                  <textarea value={form.args_schema} onChange={(e) => setForm({ ...form, args_schema: e.target.value })} rows={4} spellCheck={false} placeholder={'{\n  "type": "object",\n  "properties": { "ticket_id": { "type": "string" } },\n  "required": ["ticket_id"]\n}'} className="w-full rounded-xl border border-light-outline-variant bg-light-surface-container-low px-3.5 py-2.5 font-mono text-[12px] focus:outline-none focus:ring-2 focus:ring-light-primary dark:border-dark-outline-variant dark:bg-dark-surface-container-low" />
                </Field>
              </div>
            </details>
            <label className="flex items-center gap-3 rounded-xl border border-light-outline-variant p-3 dark:border-dark-outline-variant"><Switch checked={form.is_enabled} onChange={(v) => setForm({ ...form, is_enabled: v })} label="Tool enabled" /><span><span className="block font-label text-label-md">Callable through the gateway</span><span className="block text-label-sm text-light-on-surface-variant dark:text-dark-on-surface-variant">Turn off to deny every call immediately.</span></span></label>
          </div>
        )}
        <Notice toneName="info">Handlers are local synthetic functions. Registering a new tool does not create an external integration.</Notice>
      </form>
    </Modal>

    <Modal open={!!confirm} onClose={() => setConfirm(null)} title={`Disable ${confirm?.name}?`} subtitle="This takes effect on the next request."
      footer={<><button onClick={() => setConfirm(null)} className="btn-ghost">Keep enabled</button><button onClick={() => toggle(confirm, false)} disabled={busy} className="inline-flex items-center gap-2 rounded-full bg-light-error px-4 py-2.5 text-label-md font-label text-white hover:opacity-90 disabled:opacity-60"><Ban size={15} />Disable tool</button></>}>
      <Notice toneName="warning">Assigned agents will receive <span className="font-mono">TOOL_DISABLED</span> and the handler will not be called. Pending approvals are re-evaluated before execution.</Notice>
    </Modal>
  </Page>);
}
