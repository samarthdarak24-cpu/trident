import { useMemo, useState } from 'react';
import { Link } from 'react-router-dom';
import { motion } from 'framer-motion';
import {
  Scale, Plus, ShieldCheck, Ban, Hourglass, CheckCircle2, FlaskConical, History, Pencil,
  SearchX, Lock, ArrowRight, AlertTriangle, GitBranch, Layers, Play, RotateCcw,
  Info, Sparkles, Wand2, Check,
} from 'lucide-react';
import { api, fmtDate } from '../lib/api';
import { useAuth } from '../context/AuthContext';
import {
  Page, Loading, ErrorBox, DecisionBadge, StatusPill, PageHeader, StatCard, Panel,
  SearchInput, Modal, Field, Notice, RoleNotice, Empty, Switch, DetailRow, useLoad, fadeUp,
} from '../components/ui';
import {
  useNlInterpreter, ExampleChips, InterpreterCard, PlainAdvancedTabs, PlainHint,
} from '../components/natural.jsx';

const EFFECTS = {
  DENY: ['bg-[#FEE2E2] text-[#B91C1C] dark:bg-[#3A1010] dark:text-[#FCA5A5]', Ban, 'Blocked'],
  ALLOW: ['bg-[#DCFCE7] text-[#15803D] dark:bg-[#0D2A19] dark:text-[#86EFAC]', CheckCircle2, 'Allowed'],
  REQUIRE_APPROVAL: ['bg-[#FEF9C3] text-[#A16207] dark:bg-[#33270A] dark:text-[#FDE047]', Hourglass, 'Needs approval'],
};
const FILTERS = [['ALL', 'All'], ['DENY', 'Deny'], ['REQUIRE_APPROVAL', 'Approval'], ['ALLOW', 'Allow']];
const PRECEDENCE = [
  ['1', 'Invalid identity, disabled agent, unknown tool or malformed arguments', 'DENY'],
  ['2', 'Tool is not assigned to this agent', 'DENY'],
  ['3', 'Explicit prohibition — bulk export or destructive action', 'DENY'],
  ['4', 'High-impact finance operation', 'APPROVAL'],
  ['5', 'Assigned read within scope', 'ALLOW'],
  ['6', 'Nothing matched — fail closed', 'DENY'],
];
const PRESET_ARGS = {
  'pol-bulk-export': { agent: 'OpsBot', tool: 'export_customer_records', args: { scope: 'all', count: 500, destination: 'external' }, text: 'OpsBot bulk exports all 500 customer records externally' },
  'pol-finance-approval': { agent: 'FinanceBot', tool: 'update_credit_limit', args: { customer_id: 'C-101', new_limit: 5000 }, text: 'FinanceBot changes the credit limit for customer C-101 to 5000' },
  'pol-destructive': { agent: 'OpsBot', tool: 'delete_user', args: { user_id: 'U-22' }, text: 'OpsBot deletes user U-22' },
  'pol-unassigned': { agent: 'SupportBot', tool: 'update_credit_limit', args: { customer_id: 'C-101', new_limit: 5000 }, text: 'SupportBot updates the credit limit for customer C-101 to 5000' },
  'pol-readonly': { agent: 'SupportBot', tool: 'get_ticket', args: { ticket_id: 'T-1001' }, text: 'SupportBot reads ticket T-1001' },
};
const POLICY_EXAMPLES = [
  'Block exports of more than 100 customer records',
  'Require approval when FinanceBot changes a credit limit above 5000',
  'Allow SupportBot to read tickets',
  'Deny user deletion',
  'Require approval for any agent exporting customer records externally',
];
const CONDITION_EXAMPLES = ['count is more than 50', 'destination is external', 'format is csv or json', 'subject contains invoice', 'customer_id is C-101'];
const TEST_REQUEST_EXAMPLES = [
  'SupportBot reads ticket T-1001',
  'OpsBot bulk exports all 500 customer records externally',
  'FinanceBot changes the credit limit for customer C-101 to 5000',
  'OpsBot deletes user U-22',
];
const EMPTY_POLICY_FORM = { name: '', effect: 'DENY', reason_code: 'CUSTOM_DRAFT', rationale: '', match_tool: '', match_agent: '', conditions: '' };

export default function Policies() {
  const { user } = useAuth();
  const isAdmin = ['admin', 'company_admin', 'platform_admin'].includes(user?.role);
  const { data, err, loading, reload } = useLoad(() => Promise.all([api.policies(), api.agents(), api.tools()]).then(([policies, agents, tools]) => ({ policies, agents, tools })));
  const [q, setQ] = useState('');
  const [filter, setFilter] = useState('ALL');
  const [editing, setEditing] = useState(null);
  const [form, setForm] = useState(EMPTY_POLICY_FORM);
  const [formMode, setFormMode] = useState('natural');
  const [nlText, setNlText] = useState('');
  const [policyAnswers, setPolicyAnswers] = useState({});
  const [condText, setCondText] = useState('');
  const [testing, setTesting] = useState(null);
  const [testForm, setTestForm] = useState({ agent: 'SupportBot', tool: 'get_ticket', args: '{\n  "ticket_id": "T-1001"\n}' });
  const [testMode, setTestMode] = useState('natural');
  const [testText, setTestText] = useState(PRESET_ARGS['pol-readonly'].text);
  const [testAnswers, setTestAnswers] = useState({});
  const [testResult, setTestResult] = useState(null);
  const [testErr, setTestErr] = useState('');
  const [history, setHistory] = useState(null);
  const [confirmToggle, setConfirmToggle] = useState(null);
  const [msg, setMsg] = useState(null);
  const [busy, setBusy] = useState('');

  const policyNl = useNlInterpreter({ kind: 'policy', text: nlText, answers: policyAnswers, enabled: !!editing && formMode === 'natural' });
  const policyNlReady = !policyNl.loading && !policyNl.error && !!policyNl.result?.payload && !policyNl.result.missing?.length && !policyNl.result.error;
  const condNl = useNlInterpreter({
    kind: 'policy-conditions', text: condText,
    extra: form.match_tool ? { tool_hint: form.match_tool } : {},
    enabled: !!editing && formMode === 'manual' && !editing?.policy?.core_rule,
  });
  const condNlReady = !condNl.loading && !condNl.error && !!condNl.result?.payload && !condNl.result.error;
  const testNl = useNlInterpreter({ kind: 'gateway', text: testText, answers: testAnswers, enabled: !!testing && testMode === 'natural' });
  const testNlReady = !testNl.loading && !testNl.error && !!testNl.result?.payload && !testNl.result.missing?.length && !testNl.result.error;

  const openCreate = () => {
    setEditing({ mode: 'create' }); setForm(EMPTY_POLICY_FORM);
    setFormMode('natural'); setNlText(''); setPolicyAnswers({}); setCondText(''); setMsg(null);
  };
  const openEdit = (p) => {
    setEditing({ mode: 'edit', policy: p });
    setForm({ name: p.name, effect: p.effect, reason_code: p.reason_code, rationale: p.rationale, match_tool: p.match_tool || '', match_agent: p.match_agent || '', conditions: p.conditions ? JSON.stringify(p.conditions, null, 2) : '' });
    setFormMode('manual'); setNlText(''); setPolicyAnswers({}); setCondText(''); setMsg(null);
  };
  const changeFormMode = (next) => {
    if (next === formMode) return;
    if (next === 'manual' && formMode === 'natural' && policyNlReady) {
      const p = policyNl.result.payload;
      setForm({
        name: p.name || '', effect: editing?.policy?.core_rule ? form.effect : (p.effect || 'DENY'),
        reason_code: p.reason_code || 'CUSTOM_DRAFT', rationale: p.rationale || '',
        match_tool: p.match_tool || '', match_agent: p.match_agent || '',
        conditions: p.conditions && Object.keys(p.conditions).length ? JSON.stringify(p.conditions, null, 2) : '',
      });
    }
    setMsg(null); setFormMode(next);
  };
  const answerPolicy = (field, value) => { setPolicyAnswers((a) => ({ ...a, [field]: value })); setMsg(null); };
  const applyConditions = () => {
    if (!condNlReady) return;
    setForm((f) => ({ ...f, conditions: JSON.stringify(condNl.result.payload.conditions, null, 2) }));
    setCondText('');
  };
  const save = async (e) => {
    e?.preventDefault?.();
    setMsg(null);
    let body;
    if (formMode === 'natural') {
      if (!policyNlReady) {
        setMsg({ type: 'error', text: policyNl.result?.error || 'Describe the rule in plain English first — I will show what I understood.' });
        return;
      }
      body = { ...policyNl.result.payload };
    } else {
      let conditions = {};
      if (form.conditions.trim()) {
        try { conditions = JSON.parse(form.conditions); }
        catch (x) { setMsg({ type: 'error', text: `I couldn't read the conditions JSON: ${x.message}` }); return; }
      }
      body = { ...form, match_tool: form.match_tool.trim(), match_agent: form.match_agent.trim(), conditions };
    }
    setBusy('save');
    try {
      if (editing.mode === 'create') {
        await api.createPolicy(body);
        setMsg({ type: 'success', text: body.is_enabled === true ? 'Rule created, versioned and enabled in the live evaluator.' : 'Rule created and saved as a draft. Enable it when you want it to affect gateway decisions.' });
      } else {
        await api.patchPolicy(editing.policy.id, body);
        setMsg({ type: 'success', text: body.is_enabled === true ? 'Rule updated and enabled in the live evaluator with a new version snapshot.' : 'Rule updated. A new version snapshot was recorded.' });
      }
      setEditing(null); reload();
    } catch (x) { setMsg({ type: 'error', text: x.message }); }
    finally { setBusy(''); }
  };
  const setEnabled = async (p, enabled) => {
    setBusy('toggle'); setMsg(null);
    try {
      await api.activatePolicy(p.id, enabled);
      setConfirmToggle(null);
      setMsg({ type: 'success', text: p.core_rule ? `${p.name} is now ${enabled ? 'active' : 'inactive'} in the live evaluator.` : `${p.name} was ${enabled ? 'enabled' : 'disabled'} and audited. ${enabled ? 'It applies where its matchers match.' : 'It no longer affects gateway decisions.'}` });
      reload();
    } catch (x) { setMsg({ type: 'error', text: x.message }); }
    finally { setBusy(''); }
  };
  const openTest = (p) => {
    const preset = PRESET_ARGS[p.id] || PRESET_ARGS['pol-readonly'];
    setTesting(p); setTestMode('natural'); setTestText(preset.text); setTestAnswers({});
    setTestForm({ agent: preset.agent, tool: preset.tool, args: JSON.stringify(preset.args, null, 2) });
    setTestResult(null); setTestErr('');
  };
  const changeTestText = (value) => { setTestText(value); setTestAnswers({}); setTestErr(''); setTestResult(null); };
  const changeTestMode = (next) => {
    if (next === testMode) return;
    if (next === 'manual' && testMode === 'natural' && testNlReady) {
      const p = testNl.result.payload;
      setTestForm({ agent: p.agent, tool: p.tool, args: JSON.stringify(p.args, null, 2) });
    }
    setTestErr(''); setTestResult(null); setTestMode(next);
  };
  const answerTest = (field, value) => { setTestAnswers((a) => ({ ...a, [field]: value })); setTestErr(''); setTestResult(null); };
  const runTest = async () => {
    setBusy('test'); setTestErr(''); setTestResult(null);
    let payload;
    if (testMode === 'natural') {
      if (!testNlReady) {
        setTestErr(testNl.result?.error || 'Describe the request in plain English first — I will show what I understood.');
        setBusy(''); return;
      }
      payload = testNl.result.payload;
    } else {
      let args;
      try {
        args = JSON.parse(testForm.args || '{}');
        if (!args || Array.isArray(args) || typeof args !== 'object') throw new Error('Arguments need to be a JSON object like {"ticket_id": "T-1001"}.');
      } catch (e) { setTestErr(`I couldn't read the arguments: ${e.message}`); setBusy(''); return; }
      payload = { agent: testForm.agent, tool: testForm.tool, args };
    }
    try { setTestResult(await api.testPolicy(testing.id, payload)); }
    catch (x) { setTestErr(x.message); }
    finally { setBusy(''); }
  };
  const rollback = async (p, version) => {
    setBusy('rollback');
    try { await api.rollbackPolicy(p.id, version); setMsg({ type: 'success', text: `Rolled ${p.name} back to v${version}. The rollback itself created a new version.` }); setHistory(null); reload(); }
    catch (x) { setMsg({ type: 'error', text: x.message }); }
    finally { setBusy(''); }
  };

  const filtered = useMemo(() => (data?.policies || []).filter((p) => (filter === 'ALL' || p.effect === filter) && `${p.name} ${p.rationale} ${p.reason_code}`.toLowerCase().includes(q.toLowerCase())), [data, q, filter]);
  const stats = useMemo(() => {
    const policies = data?.policies || [];
    return {
      total: policies.length, enabled: policies.filter((p) => p.is_enabled).length,
      deny: policies.filter((p) => p.effect === 'DENY').length,
      approval: policies.filter((p) => p.effect === 'REQUIRE_APPROVAL').length,
      core: policies.filter((p) => p.core_rule).length,
    };
  }, [data]);

  if (loading && !data) return <Page><Loading text="Loading the policy engine…" /></Page>;
  if (err) return <Page><ErrorBox e={err} onRetry={reload} /></Page>;

  return (<Page>
    <PageHeader icon={Scale} title="Policy Manager" toneName="amber"
      subtitle="Rules that decide whether an agent action is allowed, blocked or needs human approval. Describe a new rule in plain English on this page, check what it will do, then save it."
      chips={[
        <span key="core" className="chip bg-[#FFF3EE] text-[#C4421B] dark:bg-[#2A1610] dark:text-[#FFB199]"><ShieldCheck size={12} />{stats.core} core rules</span>,
        <span key="enabled" className="chip bg-[#DCFCE7] text-[#15803D] dark:bg-[#0D2A19] dark:text-[#86EFAC]">{stats.enabled} active</span>,
      ]}
      actions={<><Link to="/app/tests" className="btn-ghost"><FlaskConical size={15} />Test lab</Link>{isAdmin && <button onClick={openCreate} className="btn-dark"><Plus size={16} />New policy</button>}</>} />

    <RoleNotice role={user?.role}>
      {isAdmin ? 'Admin: activate, edit, test and roll back policies. Core rule behavior is implemented server-side and cannot be redefined by the browser.' : 'Your role can read and investigate policies. Editing, testing and activation require a Security Admin.'}
    </RoleNotice>

    {msg && !editing && <Notice toneName={msg.type} onClose={() => setMsg(null)}>{msg.text}</Notice>}

    <div className="grid grid-cols-2 gap-4 xl:grid-cols-4">
      <StatCard icon={Scale} label="Policies recorded" value={stats.total} sub="Core rules plus custom drafts" meta="Versioned" toneName="amber" spark={[1, 2, 3, stats.total]} />
      <StatCard icon={ShieldCheck} label="Active rules" value={stats.enabled} sub="Read by the evaluator" meta={`${stats.total ? Math.round(stats.enabled / stats.total * 100) : 0}%`} toneName="green" spark={[1, 2, stats.enabled]} />
      <StatCard icon={Ban} label="Deny rules" value={stats.deny} sub="Block before execution" meta="Fail closed" toneName="red" spark={[1, 1, stats.deny]} />
      <StatCard icon={Hourglass} label="Approval rules" value={stats.approval} sub="Pause for a human reviewer" meta="Human control" toneName="coral" to="/app/approvals" />
    </div>

    <motion.section {...fadeUp} transition={{ delay: .04 }} className="card overflow-hidden">
      <div className="flex flex-wrap items-center justify-between gap-2 border-b border-light-outline-variant px-5 py-3.5 dark:border-dark-outline-variant">
        <h2 className="flex items-center gap-2 font-title text-title-md"><GitBranch size={16} className="text-light-primary" />Decision precedence — evaluated top to bottom</h2>
        <span className="chip bg-light-surface-container text-light-on-surface-variant dark:bg-dark-surface-container dark:text-dark-on-surface-variant">No LLM in the decision path</span>
      </div>
      <div className="grid gap-2 p-4 md:grid-cols-2">
        {PRECEDENCE.map(([n, rule, outcome]) => (
          <div key={n} className="flex items-center gap-3 rounded-xl bg-light-surface-container-low px-3 py-2.5 dark:bg-dark-surface-container-low">
            <span className="flex h-7 w-7 shrink-0 items-center justify-center rounded-full bg-charcoal font-mono text-[11px] text-white dark:bg-dark-secondary dark:text-dark-on-secondary">{n}</span>
            <span className="flex-1 text-body-sm">{rule}</span>
            <span className={`chip shrink-0 ${outcome === 'DENY' ? 'bg-[#FEE2E2] text-[#B91C1C] dark:bg-[#3A1010] dark:text-[#FCA5A5]' : outcome === 'ALLOW' ? 'bg-[#DCFCE7] text-[#15803D] dark:bg-[#0D2A19] dark:text-[#86EFAC]' : 'bg-[#FEF9C3] text-[#A16207] dark:bg-[#33270A] dark:text-[#FDE047]'}`}>{outcome}</span>
          </div>
        ))}
      </div>
      <div className="border-t border-light-outline-variant px-5 py-3 text-body-sm text-light-on-surface-variant dark:border-dark-outline-variant dark:text-dark-on-surface-variant">
        <Info size={13} className="mr-1 inline" />If two rules seem to conflict, the earlier row wins; if nothing matches, the request is denied. This precedence is documented and covered by automated tests.
      </div>
    </motion.section>

    <div className="flex flex-wrap items-center justify-between gap-2">
      <div className="flex items-center gap-1 overflow-x-auto rounded-full border border-light-outline-variant bg-light-surface-container-low p-1 dark:border-dark-outline-variant dark:bg-dark-surface-container-low">
        {FILTERS.map(([k, l]) => <button key={k} onClick={() => setFilter(k)} className={`whitespace-nowrap rounded-full px-3 py-1.5 font-label text-label-md transition ${filter === k ? 'bg-light-secondary text-light-on-secondary dark:bg-dark-secondary dark:text-dark-on-secondary' : 'text-light-on-surface-variant hover:bg-light-surface-container dark:text-dark-on-surface-variant dark:hover:bg-dark-surface-container'}`}>{l}</button>)}
      </div>
      <SearchInput value={q} onChange={setQ} placeholder="Search policies…" />
    </div>

    <div className="grid gap-4 lg:grid-cols-2">
      {filtered.map((p, i) => {
        const [tone, Icon, label] = EFFECTS[p.effect] || EFFECTS.DENY;
        return (
          <motion.article key={p.id} {...fadeUp} transition={{ delay: i * .04 }} className={`card relative flex flex-col gap-3 p-4 transition hover:-translate-y-0.5 hover:border-light-primary/30 ${p.is_enabled ? '' : 'opacity-80'}`}>
            <div className="flex items-start gap-3">
              <span className={`flex h-10 w-10 shrink-0 items-center justify-center rounded-2xl ${tone}`}><Icon size={18} /></span>
              <div className="min-w-0 flex-1">
                <div className="flex flex-wrap items-center gap-1.5">
                  <span className={`chip ${tone}`}>{label}</span>
                  <span className={`chip ${p.core_rule ? 'bg-[#FFF3EE] text-[#C4421B] dark:bg-[#2A1610] dark:text-[#FFB199]' : 'bg-light-surface-container text-light-on-surface-variant dark:bg-dark-surface-container dark:text-dark-on-surface-variant'}`}>{p.core_rule ? 'Core · enforced' : (p.is_enabled && (p.match_tool || p.match_agent || p.conditions) ? 'Custom · enforced' : 'Custom draft')}</span>
                  <span className="ml-auto font-mono text-[10.5px] text-light-on-surface-variant dark:text-dark-on-surface-variant">v{p.version}</span>
                </div>
                <h3 className="mt-1.5 font-title text-title-md">{p.name}</h3>
                <p className="mt-0.5 text-body-sm text-light-on-surface-variant dark:text-dark-on-surface-variant">{p.rationale || 'No rationale recorded.'}</p>
              </div>
            </div>
            <div className="flex flex-wrap items-center gap-1.5">
              <span className="chip bg-light-surface-container-low font-mono text-[10px] text-light-on-surface-variant dark:bg-dark-surface-container dark:text-dark-on-surface-variant">{p.reason_code}</span>
              <span className="chip bg-light-surface-container-low text-[10px] text-light-on-surface-variant dark:bg-dark-surface-container dark:text-dark-on-surface-variant">updated {fmtDate(p.updated_at)}</span>
              {p.update_note && <span className="chip bg-light-surface-container-low text-[10px] text-light-on-surface-variant dark:bg-dark-surface-container dark:text-dark-on-surface-variant">{p.update_note}</span>}
            </div>
            <div className="flex flex-wrap items-center gap-2 rounded-xl bg-light-surface-container-low px-3 py-2.5 dark:bg-dark-surface-container-low">
              <span className="flex items-center gap-1.5 text-label-md font-label">{p.is_enabled ? <span className="h-1.5 w-1.5 rounded-full bg-emerald-500" /> : <span className="h-1.5 w-1.5 rounded-full bg-light-outline dark:bg-dark-outline" />}{p.is_enabled ? 'Active in evaluator' : 'Inactive'}</span>
              {isAdmin ? <span className="ml-auto flex items-center gap-2"><Switch checked={!!p.is_enabled} onChange={(v) => v ? setEnabled(p, true) : setConfirmToggle(p)} label={`Toggle ${p.name}`} disabled={!!busy} /></span> : <span className="ml-auto inline-flex items-center gap-1 text-label-sm text-light-on-surface-variant dark:text-dark-on-surface-variant"><Lock size={12} />Read only</span>}
            </div>
            <div className="mt-auto flex flex-wrap items-center gap-2 border-t border-light-outline-variant pt-3 dark:border-dark-outline-variant">
              {isAdmin && <button onClick={() => openTest(p)} className="inline-flex items-center gap-1 rounded-full border border-light-outline-variant px-2.5 py-1 text-label-sm hover:border-light-primary hover:text-light-primary dark:border-dark-outline-variant"><Play size={12} />Test rule</button>}
              <button onClick={() => setHistory(p)} className="inline-flex items-center gap-1 rounded-full border border-light-outline-variant px-2.5 py-1 text-label-sm hover:border-light-primary hover:text-light-primary dark:border-dark-outline-variant"><History size={12} />History ({p.versions?.length || 1})</button>
              {isAdmin && <button onClick={() => openEdit(p)} className="inline-flex items-center gap-1 rounded-full border border-light-outline-variant px-2.5 py-1 text-label-sm hover:border-light-primary hover:text-light-primary dark:border-dark-outline-variant"><Pencil size={12} />Edit</button>}
              <Link to="/app/gateway" className="ml-auto inline-flex items-center gap-1 text-label-sm font-label text-light-primary hover:underline">Try a request <ArrowRight size={13} /></Link>
            </div>
          </motion.article>
        );
      })}
    </div>

    {!filtered.length && <Empty icon={SearchX} title="No policies match" sub="Try a different effect filter or search term." action={isAdmin ? <button onClick={openCreate} className="btn-dark"><Plus size={15} />Create a draft</button> : null} />}

    <Panel icon={AlertTriangle} title="Honest scope of policy editing" subtitle="What changes behavior today — and what is stored for the next step." delay={.1}>
      <div className="grid gap-3 md:grid-cols-2">
        <div className="rounded-xl border border-[#BBF7D0] bg-[#F0FDF4] p-3.5 dark:border-[#14532D] dark:bg-[#0B2214]">
          <p className="flex items-center gap-1.5 font-label text-label-md text-[#166534] dark:text-[#86EFAC]"><CheckCircle2 size={15} />Live behavior</p>
          <ul className="mt-2 flex list-disc flex-col gap-1 pl-4 text-body-sm text-[#166534]/90 dark:text-[#86EFAC]/80">
            <li>Activating or deactivating the five core rules changes gateway decisions immediately.</li>
            <li>Every toggle, edit, test and rollback appends an audit event.</li>
            <li>Version snapshots preserve the prior state for rollback.</li>
          </ul>
        </div>
        <div className="rounded-xl border border-[#FDE68A] bg-[#FFFBEB] p-3.5 dark:border-[#713F12] dark:bg-[#2A2008]">
          <p className="flex items-center gap-1.5 font-label text-label-md text-[#92400E] dark:text-[#FDE047]"><AlertTriangle size={15} />How custom rules match</p>
          <ul className="mt-2 flex list-disc flex-col gap-1 pl-4 text-body-sm text-[#92400E]/90 dark:text-[#FDE047]/80">
            <li>A custom rule applies only when it is enabled and has at least one matcher (tool, agent) or condition.</li>
            <li>Precedence: custom <b>DENY</b> wins, then custom <b>REQUIRE_APPROVAL</b>, then custom <b>ALLOW</b> (only for tools already assigned to the agent).</li>
            <li>Tool assignment and the core prohibitions are checked before any custom ALLOW.</li>
            <li>The test panel shows the live evaluator's result, including your custom rules.</li>
          </ul>
        </div>
      </div>
    </Panel>

    {/* Create / edit */}
    <Modal open={!!editing} onClose={() => setEditing(null)} title={editing?.mode === 'create' ? 'Describe a new policy rule' : `Edit ${editing?.policy?.name || 'policy'}`} subtitle={editing?.mode === 'create' ? 'Tell me what should happen in normal English. I will show you the exact rule before it is saved as a version and recorded in the audit chain.' : 'Changes are saved as a new version and recorded in the audit chain.'} wide
      footer={<><button onClick={() => setEditing(null)} className="btn-ghost">Cancel</button><button onClick={save} disabled={busy === 'save' || (formMode === 'natural' ? !policyNlReady : !form.name.trim())} className="btn-dark disabled:opacity-60" aria-busy={busy === 'save'}>{busy === 'save' ? 'Saving…' : editing?.mode === 'create' ? (formMode === 'natural' && policyNl.result?.payload?.is_enabled ? 'Create and enable rule' : 'Save rule') : 'Save new version'}</button></>}>
      <form onSubmit={save} className="flex flex-col gap-4">
        {msg && <Notice toneName={msg.type} onClose={() => setMsg(null)}>{msg.text}</Notice>}

        {editing?.policy?.core_rule ? (
          <PlainHint>This is a built-in core rule. Its matching behavior is fixed by the evaluator, so you can only change its name and rationale here.</PlainHint>
        ) : (
          <PlainAdvancedTabs mode={formMode} onChange={changeFormMode} labels={['Plain English', 'Advanced details (JSON)']} />
        )}

        {formMode === 'natural' && !editing?.policy?.core_rule ? (
          <div className="flex flex-col gap-3">
            <label className="flex flex-col gap-1.5">
              <span className="font-label text-label-md">What should this rule do?</span>
              <textarea value={nlText} onChange={(e) => { setNlText(e.target.value); setPolicyAnswers({}); setMsg(null); }} rows={3} spellCheck
                placeholder="For example: Block exports of more than 100 customer records"
                className="w-full rounded-xl border border-light-outline-variant bg-light-surface-container-low px-3.5 py-2.5 text-body-md focus:outline-none focus:ring-2 focus:ring-light-primary dark:border-dark-outline-variant dark:bg-dark-surface-container-low" />
            </label>
            <ExampleChips examples={POLICY_EXAMPLES} onPick={(t) => { setNlText(t); setPolicyAnswers({}); setMsg(null); }} disabled={busy === 'save'} />
            <InterpreterCard result={policyNl.result} loading={policyNl.loading} error={policyNl.error} onRetry={policyNl.retry}
              answers={policyAnswers} onAnswer={answerPolicy}
              heading="What this rule will do"
              idleHint="Describe the rule in normal English, for example “Require approval when FinanceBot changes a credit limit above 5000”. I will show the action, target and conditions I understood."
              onPickExample={(t) => { setNlText(t); setPolicyAnswers({}); }}
              submitLabel={editing?.mode === 'create' && policyNl.result?.payload?.is_enabled ? 'Ready — will be enabled' : 'Ready to save'} />
            {editing?.mode === 'edit' && (
              <PlainHint>This updates the existing rule. Its on/off status stays the same unless you say “enable” in your description, or use the toggle on the policy card.</PlainHint>
            )}
          </div>
        ) : (
          <div className="flex flex-col gap-4">
            <Field label="Policy name"><input value={form.name} onChange={(e) => setForm({ ...form, name: e.target.value })} placeholder="e.g. Require approval for large exports" className="input" required /></Field>
            <div className="grid gap-3 sm:grid-cols-2">
              <Field label="What happens when it matches" hint={editing?.policy?.core_rule ? 'Core rule behavior is fixed in the evaluator. Use the activation toggle instead.' : 'This is what the gateway will do when the rule matches.'}>
                <select value={form.effect} onChange={(e) => setForm({ ...form, effect: e.target.value })} disabled={editing?.policy?.core_rule} className="input !rounded-xl disabled:opacity-60">{Object.keys(EFFECTS).map((k) => <option key={k} value={k}>{EFFECTS[k][2]}</option>)}</select>
              </Field>
              <Field label="Reason code (internal label)" hint="Used in audit records. Uppercase letters, numbers and underscores."><input value={form.reason_code} onChange={(e) => setForm({ ...form, reason_code: e.target.value.toUpperCase().replace(/[^A-Z0-9_]/g, '_') })} className="input font-mono" /></Field>
            </div>
            <div className="grid gap-3 sm:grid-cols-2">
              <Field label="Apply to tool (optional)" hint="A tool name like get_ticket, or a pattern like export_* for all export tools."><input value={form.match_tool} onChange={(e) => setForm({ ...form, match_tool: e.target.value })} placeholder="export_*" className="input font-mono" /></Field>
              <Field label="Apply to agent (optional)" hint="An agent name like SupportBot, or a pattern like *Bot for all bots."><input value={form.match_agent} onChange={(e) => setForm({ ...form, match_agent: e.target.value })} placeholder="*Bot" className="input font-mono" /></Field>
            </div>
            <Field label="Extra conditions (advanced JSON, optional)" hint='Only needed if you prefer exact JSON. Example: {"count": {"gt": 50}} means "count is more than 50". The helper below writes this for you.'>
              <textarea value={form.conditions} onChange={(e) => setForm({ ...form, conditions: e.target.value })} rows={3} spellCheck={false} placeholder={'{\n  "count": { "gt": 50 }\n}'} className="w-full rounded-xl border border-light-outline-variant bg-light-surface-container-low px-3.5 py-2.5 font-mono text-[12px] focus:outline-none focus:ring-2 focus:ring-light-primary dark:border-dark-outline-variant dark:bg-dark-surface-container-low" />
            </Field>
            {!editing?.policy?.core_rule && (
              <div className="flex flex-col gap-3 rounded-xl border border-light-outline-variant bg-light-surface-container-low/60 p-3.5 dark:border-dark-outline-variant dark:bg-dark-surface-container-low/60">
                <div>
                  <p className="flex items-center gap-1.5 font-label text-label-lg"><Wand2 size={14} className="text-light-primary dark:text-dark-primary" />Describe a condition in plain English</p>
                  <p className="mt-0.5 text-body-sm text-light-on-surface-variant dark:text-dark-on-surface-variant">Optional helper: type a condition and press “Use this condition” to add it above.</p>
                </div>
                <input value={condText} onChange={(e) => setCondText(e.target.value)} placeholder="For example: count is more than 50" aria-label="Describe a condition in plain English" className="input !rounded-xl" />
                <ExampleChips examples={CONDITION_EXAMPLES} onPick={setCondText} label="Condition examples" disabled={busy === 'save'} />
                {condNl.loading && <p className="flex items-center gap-1.5 text-label-sm text-light-on-surface-variant dark:text-dark-on-surface-variant"><span className="h-3.5 w-3.5 animate-spin rounded-full border-2 border-current border-t-transparent" />Understanding…</p>}
                {!condNl.loading && (condNl.error || condNl.result?.error) && <Notice toneName="warning">{condNl.error || condNl.result.error}</Notice>}
                {condNlReady && (
                  <div className="flex flex-wrap items-center justify-between gap-2 rounded-xl border border-[#A7F3E5] bg-[#E8FAF6]/70 px-3 py-2.5 dark:border-[#115E57] dark:bg-[#063B36]/40">
                    <div className="min-w-0">
                      <p className="text-body-sm font-label">{condNl.result.summary}</p>
                      {!!condNl.result.details?.length && <p className="text-label-sm text-light-on-surface-variant dark:text-dark-on-surface-variant">{condNl.result.details.map((d) => `${d.label}: ${d.value}`).join(' · ')}</p>}
                    </div>
                    <button type="button" onClick={applyConditions} className="inline-flex items-center gap-1.5 rounded-full bg-light-primary px-3 py-1.5 text-label-sm font-label text-white transition hover:opacity-90"><Check size={13} />Use this condition</button>
                  </div>
                )}
                {condNl.result?.assumptions?.length > 0 && condNlReady && <p className="text-label-sm text-light-on-surface-variant dark:text-dark-on-surface-variant">Defaults applied: {condNl.result.assumptions.join(' ')}</p>}
              </div>
            )}
            <Field label="Rationale"><textarea value={form.rationale} onChange={(e) => setForm({ ...form, rationale: e.target.value })} rows={3} placeholder="Why does this rule exist? (shown in the audit trail)" className="w-full rounded-xl border border-light-outline-variant bg-light-surface-container-low px-3.5 py-2.5 text-body-md focus:outline-none focus:ring-2 focus:ring-light-primary dark:border-dark-outline-variant dark:bg-dark-surface-container-low" /></Field>
            <Notice toneName={editing?.policy?.core_rule ? 'info' : 'warning'}>
              {editing?.policy?.core_rule ? 'Editing the name or rationale creates a new version. The deterministic behavior stays in the server evaluator.' : 'With a matcher or condition set, this rule is used by the evaluator once it is enabled. Without one it stays an inert, audited draft.'}
            </Notice>
          </div>
        )}
      </form>
    </Modal>

    {/* Test */}
    <Modal open={!!testing} onClose={() => setTesting(null)} title={`Test ${testing?.name || 'policy'}`} subtitle="Dry run only: describe a request in plain English. No request is stored and no tool is called." wide
      footer={<><button onClick={() => setTesting(null)} className="btn-ghost">Close</button><button onClick={runTest} disabled={busy === 'test' || (testMode === 'natural' && !testNlReady)} className="btn-dark disabled:opacity-60" aria-busy={busy === 'test'}>{busy === 'test' ? 'Evaluating…' : <><FlaskConical size={15} />Run dry run</>}</button></>}>
      {testing && <div className="flex flex-col gap-4">
        <PlainAdvancedTabs mode={testMode} onChange={changeTestMode} labels={['Plain English', 'Advanced details (JSON)']} />
        {testMode === 'natural' ? (
          <div className="flex flex-col gap-3">
            <label className="flex flex-col gap-1.5">
              <span className="font-label text-label-md">Describe a request to test</span>
              <textarea value={testText} onChange={(e) => changeTestText(e.target.value)} rows={2} spellCheck
                placeholder="For example: SupportBot reads ticket T-1001"
                className="w-full rounded-xl border border-light-outline-variant bg-light-surface-container-low px-3.5 py-2.5 text-body-md focus:outline-none focus:ring-2 focus:ring-light-primary dark:border-dark-outline-variant dark:bg-dark-surface-container-low" />
            </label>
            <ExampleChips examples={TEST_REQUEST_EXAMPLES} onPick={changeTestText} label="Try an example request" disabled={busy === 'test'} />
            <InterpreterCard result={testNl.result} loading={testNl.loading} error={testNl.error} onRetry={testNl.retry}
              answers={testAnswers} onAnswer={answerTest}
              heading="What I will test"
              idleHint="Describe the agent action you want to dry-run against this policy."
              onPickExample={changeTestText}
              submitLabel="Ready to dry-run" />
          </div>
        ) : (
          <div className="flex flex-col gap-3">
            <PlainHint>This is the advanced view. Most checks are easier to describe in plain English.</PlainHint>
            <div className="grid gap-3 sm:grid-cols-2">
              <Field label="Agent"><select value={testForm.agent} onChange={(e) => { setTestForm({ ...testForm, agent: e.target.value }); setTestResult(null); }} className="input !rounded-xl">{data.agents.map((a) => <option key={a.id} value={a.name}>{a.name}</option>)}</select></Field>
              <Field label="Tool"><select value={testForm.tool} onChange={(e) => { setTestForm({ ...testForm, tool: e.target.value }); setTestResult(null); }} className="input !rounded-xl">{data.tools.map((t) => <option key={t.id} value={t.name}>{t.name}</option>)}<option value="unknown_tool">unknown_tool</option></select></Field>
            </div>
            <Field label="Arguments (advanced JSON)"><textarea value={testForm.args} onChange={(e) => { setTestForm({ ...testForm, args: e.target.value }); setTestResult(null); }} rows={4} spellCheck={false} className="w-full rounded-xl border border-light-outline-variant bg-light-surface-container-low px-3.5 py-2.5 font-mono text-[12px] focus:outline-none focus:ring-2 focus:ring-light-primary dark:border-dark-outline-variant dark:bg-dark-surface-container-low" /></Field>
          </div>
        )}
        {testErr && <Notice toneName="error">{testErr}</Notice>}
        {testResult && <motion.div initial={{ opacity: 0, y: 8 }} animate={{ opacity: 1, y: 0 }} className="flex flex-col gap-2 rounded-xl border border-light-outline-variant p-4 dark:border-dark-outline-variant">
          <div className="flex flex-wrap items-center gap-2"><DecisionBadge d={testResult.decision.decision} /><span className="font-mono text-[11px] text-light-on-surface-variant dark:text-dark-on-surface-variant">{testResult.decision.reason_code}</span><span className="chip ml-auto bg-light-surface-container text-light-on-surface-variant dark:bg-dark-surface-container dark:text-dark-on-surface-variant">Tool not called</span></div>
          <p className="text-body-md">{testResult.decision.reason}</p>
          <div className="flex flex-wrap gap-2 text-label-sm text-light-on-surface-variant dark:text-dark-on-surface-variant"><span className="chip bg-light-surface-container-low font-mono dark:bg-dark-surface-container-low">{testResult.decision.policy_id} v{testResult.decision.policy_version}</span><span className={`chip ${testResult.matches_this_policy ? 'bg-[#DCFCE7] text-[#15803D] dark:bg-[#0D2A19] dark:text-[#86EFAC]' : 'bg-[#FEF9C3] text-[#A16207] dark:bg-[#33270A] dark:text-[#FDE047]'}`}>{testResult.matches_this_policy ? 'Ended at this policy' : 'Resolved at an earlier/different rule'}</span></div>
          <p className="text-body-sm text-light-on-surface-variant dark:text-dark-on-surface-variant">{testResult.note}</p>
        </motion.div>}
      </div>}
    </Modal>

    {/* History */}
    <Modal open={!!history} onClose={() => setHistory(null)} title={`Version history · ${history?.name || ''}`} subtitle="Snapshots are append-only. A rollback creates a new version, so history is never erased." wide>
      {history && <div className="flex flex-col gap-2">
        {(history.versions || []).slice().reverse().map((v) => {
          const [tone, Icon] = EFFECTS[v.effect] || EFFECTS.DENY;
          const current = v.version === history.version;
          return <div key={`${v.version}-${v.at}`} className={`flex flex-wrap items-center gap-3 rounded-xl border p-3 ${current ? 'border-light-primary/40 bg-[#FFF8F5] dark:bg-[#241410]' : 'border-light-outline-variant dark:border-dark-outline-variant'}`}>
            <span className={`flex h-9 w-9 items-center justify-center rounded-xl ${tone}`}><Icon size={15} /></span>
            <div className="min-w-0 flex-1"><p className="font-label text-label-md">v{v.version} · {v.name} {current && <span className="ml-1 chip bg-[#DCFCE7] text-[#15803D] dark:bg-[#0D2A19] dark:text-[#86EFAC]">current</span>}</p><p className="truncate text-label-sm text-light-on-surface-variant dark:text-dark-on-surface-variant">{v.rationale || 'No rationale'} · by {v.by || 'system'} · {fmtDate(v.at)}</p></div>
            <span className={`chip ${v.is_enabled ? 'bg-[#DCFCE7] text-[#15803D] dark:bg-[#0D2A19] dark:text-[#86EFAC]' : 'bg-light-surface-container text-light-on-surface-variant dark:bg-dark-surface-container dark:text-dark-on-surface-variant'}`}>{v.is_enabled ? 'enabled' : 'disabled'}</span>
            {isAdmin && !current && <button onClick={() => rollback(history, v.version)} disabled={busy === 'rollback'} className="inline-flex items-center gap-1 rounded-full border border-light-outline-variant px-2.5 py-1 text-label-sm hover:border-light-primary hover:text-light-primary disabled:opacity-50 dark:border-dark-outline-variant"><RotateCcw size={12} />Rollback</button>}
          </div>;
        })}
      </div>}
    </Modal>

    {/* Toggle confirm (disable only) */}
    <Modal open={!!confirmToggle} onClose={() => setConfirmToggle(null)} title={`Deactivate ${confirmToggle?.name}?`} subtitle={confirmToggle?.core_rule ? 'This changes live gateway behavior.' : 'This is an audited policy change.'}
      footer={<><button onClick={() => setConfirmToggle(null)} className="btn-ghost">Keep active</button><button onClick={() => setEnabled(confirmToggle, false)} disabled={!!busy} className="inline-flex items-center gap-2 rounded-full bg-light-error px-4 py-2.5 text-label-md font-label text-white hover:opacity-90 disabled:opacity-60"><Ban size={15} />Deactivate</button></>}>
      <Notice toneName="warning">{confirmToggle?.core_rule ? <>Deactivating a core rule can change decisions immediately. The evaluator will skip this rule and continue to the next one — or fail closed. Every change is audited.</> : confirmToggle?.is_enabled && (confirmToggle?.match_tool || confirmToggle?.match_agent || confirmToggle?.conditions) ? <>This custom rule is matching live traffic. Deactivating it changes gateway decisions immediately. The version is recorded and can be rolled back.</> : <>This custom draft has no matcher, so gateway behavior will not change. The version is still recorded.</>}</Notice>
    </Modal>
  </Page>);
}
