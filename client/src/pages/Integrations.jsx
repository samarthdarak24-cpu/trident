import { Link } from 'react-router-dom';
import { motion } from 'framer-motion';
import {
  Plug, RefreshCw, ShieldCheck, ShieldAlert, Radio, Bot, Scale, Database, Mail,
  FileDown, FileWarning, Search, LockKeyhole, CheckCircle2, XCircle, Clock3,
  Activity, Server, KeyRound, ExternalLink, Layers, ScrollText, Ban, Gauge,
} from 'lucide-react';
import { api, fmtDate } from '../lib/api';
import {
  Page, Loading, ErrorBox, PageHeader, Panel, useLoad, fadeUp, TONE_CHIP,
} from '../components/ui';
import { useLiveRefresh } from '../context/LiveContext';

const STATUS_TONE = {
  ready: 'bg-[#DCFCE7] text-[#15803D] dark:bg-[#0D2A19] dark:text-[#86EFAC]',
  enforcing: 'bg-[#DCFCE7] text-[#15803D] dark:bg-[#0D2A19] dark:text-[#86EFAC]',
  valid: 'bg-[#DCFCE7] text-[#15803D] dark:bg-[#0D2A19] dark:text-[#86EFAC]',
  'guard-active': 'bg-[#DCFCE7] text-[#15803D] dark:bg-[#0D2A19] dark:text-[#86EFAC]',
  optional: 'bg-[#FEF9C3] text-[#A16207] dark:bg-[#33270A] dark:text-[#FDE047]',
  'optional-adapter': 'bg-[#FEF9C3] text-[#A16207] dark:bg-[#33270A] dark:text-[#FDE047]',
  unavailable: 'bg-[#FEE2E2] text-[#B91C1C] dark:bg-[#3A1010] dark:text-[#FCA5A5]',
  invalid: 'bg-[#FEE2E2] text-[#B91C1C] dark:bg-[#3A1010] dark:text-[#FCA5A5]',
  'not-installed': 'bg-light-surface-container text-light-on-surface-variant dark:bg-dark-surface-container dark:text-dark-on-surface-variant',
  configured: 'bg-[#DDF4FB] text-[#0F766E] dark:bg-[#0B2F3B] dark:text-[#77D1FF]',
};

const SENSITIVITY = {
  low: 'bg-[#DCFCE7] text-[#15803D] dark:bg-[#0D2A19] dark:text-[#86EFAC]',
  medium: 'bg-[#FEF9C3] text-[#A16207] dark:bg-[#33270A] dark:text-[#FDE047]',
  high: 'bg-[#FFEDE8] text-[#C4421B] dark:bg-[#3B1409] dark:text-[#FFB199]',
  critical: 'bg-[#FEE2E2] text-[#B91C1C] dark:bg-[#3A1010] dark:text-[#FCA5A5]',
};

function StatusPill({ status }) {
  return <span className={`chip ${STATUS_TONE[status] || STATUS_TONE['not-installed']}`}>{String(status || 'unknown').replaceAll('-', ' ')}</span>;
}

function IntegrationCard({ item, delay = 0 }) {
  return (
    <motion.article {...fadeUp} transition={{ delay }} className="card flex flex-col gap-3 p-4">
      <header className="flex items-start justify-between gap-2">
        <div className="min-w-0">
          <p className="font-label text-label-lg">{item.name}</p>
          <p className="text-label-sm uppercase tracking-wide text-light-on-surface-variant dark:text-dark-on-surface-variant">{item.category || item.kind || 'integration'}</p>
        </div>
        <StatusPill status={item.status} />
      </header>
      <div className="flex flex-wrap items-center gap-x-3 gap-y-1 text-label-sm text-light-on-surface-variant dark:text-dark-on-surface-variant">
        {item.version && <span className="font-mono text-[10.5px]">v{item.version}</span>}
        {item.mode && <span className="font-mono text-[10.5px]">{item.mode}</span>}
        {item.repo && <a href={`https://github.com/${item.repo}`} target="_blank" rel="noreferrer" className="inline-flex items-center gap-0.5 font-mono text-[10.5px] hover:text-light-primary">{item.repo}<ExternalLink size={9} /></a>}
        {item.license && <span className="chip !px-2 !py-0 bg-light-surface-container text-[9.5px] dark:bg-dark-surface-container">{item.license}</span>}
        {item.counter != null && <span className="chip !px-2 !py-0 bg-light-surface-container text-[9.5px] dark:bg-dark-surface-container">{item.counter} recorded</span>}
        {item.authoritative != null && <span className="chip !px-2 !py-0 bg-light-surface-container text-[9.5px] dark:bg-dark-surface-container">{item.authoritative ? 'authoritative' : 'advisory only'}</span>}
      </div>
      {item.detail && <p className="text-body-sm text-light-on-surface-variant dark:text-dark-on-surface-variant">{item.detail}</p>}
      {item.credentials && (
        <div className="flex flex-wrap gap-1.5">
          {Object.entries(item.credentials).map(([key, present]) => (
            <span key={key} className={`chip !px-2 !py-0.5 text-[9.5px] ${present ? 'bg-[#DCFCE7] text-[#15803D] dark:bg-[#0D2A19] dark:text-[#86EFAC]' : 'bg-light-surface-container text-light-on-surface-variant dark:bg-dark-surface-container dark:text-dark-on-surface-variant'}`}>
              <KeyRound size={9} />{key}: {present ? 'present' : 'absent'}
            </span>
          ))}
        </div>
      )}
      {item.operations?.length > 0 && (
        <div className="mt-auto flex flex-wrap gap-1 border-t border-light-outline-variant pt-2.5 dark:border-dark-outline-variant">
          {item.operations.map((operation) => <span key={operation} className="chip !px-2 !py-0.5 bg-light-surface-container-low font-mono text-[9.5px] text-light-on-surface-variant dark:bg-dark-surface-container dark:text-dark-on-surface-variant">{operation}</span>)}
        </div>
      )}
    </motion.article>
  );
}

export default function Integrations() {
  const { data, err, loading, reload } = useLoad(() => api.integrations(), [], 0);
  useLiveRefresh(reload);

  if (loading && !data) return <Page><Loading text="Checking installed SDKs and live counters…" /></Page>;
  if (err) return <Page><ErrorBox e={err} onRetry={reload} /></Page>;

  const native = (data.policy_engines || []).find((engine) => engine.id === 'native');
  const external = data.external_integrations || { count: 0, items: [] };

  return (<Page>
    <PageHeader icon={Plug} toneName="copper" title="Integrations"
      subtitle="What is actually installed, configured and enforcing in this deployment. Presence checks and live counters only — secret values never leave the server."
      chips={[
        <span key="frameworks" className="chip bg-light-surface-container text-light-on-surface-variant dark:bg-dark-surface-container dark:text-dark-on-surface-variant"><Bot size={12} />{data.frameworks?.length || 0} agent integrations</span>,
        <span key="policies" className="chip bg-light-surface-container text-light-on-surface-variant dark:bg-dark-surface-container dark:text-dark-on-surface-variant"><Scale size={12} />{native?.policies?.enabled || 0} policies enforcing</span>,
        <span key="audit" className={`chip ${data.audit?.status === 'valid' ? STATUS_TONE.ready : STATUS_TONE.invalid}`}><ScrollText size={12} />audit {data.audit?.status}</span>,
        <span key="external" className="chip bg-light-surface-container text-light-on-surface-variant dark:bg-dark-surface-container dark:text-dark-on-surface-variant"><LockKeyhole size={12} />{external.count} external configured</span>,
      ]}
      actions={<button onClick={reload} className="btn-ghost"><RefreshCw size={15} />Re-check now</button>} />

    <motion.div {...fadeUp}>
      <div className="flex flex-wrap items-center gap-x-5 gap-y-2 rounded-xl border border-light-outline-variant bg-light-surface-container-lowest px-4 py-3 text-body-sm text-light-on-surface-variant dark:border-dark-outline-variant dark:bg-dark-surface-container-lowest dark:text-dark-on-surface-variant">
        <span className="flex items-center gap-1.5"><ShieldCheck size={14} className="text-emerald-600" /><b className="text-light-on-surface dark:text-dark-on-surface">Server-side enforcement</b></span>
        <span className="flex items-center gap-1.5"><KeyRound size={14} />{data.secrets_policy}</span>
        <span className="ml-auto flex items-center gap-1.5"><Clock3 size={13} />checked {data.checked_at ? fmtDate(data.checked_at) : 'just now'}</span>
      </div>
    </motion.div>

    <section className="flex flex-col gap-3">
      <header><h2 className="flex items-center gap-2 font-title text-title-lg"><Bot size={18} className="text-light-primary" />Agent frameworks</h2><p className="mt-0.5 text-body-sm text-light-on-surface-variant dark:text-dark-on-surface-variant">A framework proposes calls. It never receives authorization from AIGuard.</p></header>
      <div className="grid gap-4 md:grid-cols-2 xl:grid-cols-3">
        {(data.frameworks || []).map((item, i) => <IntegrationCard key={item.id} item={item} delay={i * 0.03} />)}
      </div>
    </section>

    <section className="flex flex-col gap-3">
      <header><h2 className="flex items-center gap-2 font-title text-title-lg"><Scale size={18} className="text-light-primary" />Policy engines</h2><p className="mt-0.5 text-body-sm text-light-on-surface-variant dark:text-dark-on-surface-variant">One authoritative evaluator. Optional engines can only add a second guard.</p></header>
      <div className="grid gap-4 md:grid-cols-2 xl:grid-cols-3">
        {(data.policy_engines || []).map((item, i) => (
          <IntegrationCard key={item.id} item={{
            ...item,
            category: item.authoritative ? 'Authoritative enforcement' : 'Optional secondary guard',
            mode: item.policies ? `${item.policies.enabled}/${item.policies.total} enabled` : undefined,
            operations: item.policies ? [`${item.policies.explicit_deny} explicit deny`, `${item.policies.require_approval} approval rules`] : undefined,
          }} delay={i * 0.03} />
        ))}
      </div>
    </section>

    <section className="flex flex-col gap-3">
      <header><h2 className="flex items-center gap-2 font-title text-title-lg"><Layers size={18} className="text-light-primary" />Protected adapters</h2><p className="mt-0.5 text-body-sm text-light-on-surface-variant dark:text-dark-on-surface-variant">Synthetic implementations. Denied calls never reach these adapters.</p></header>
      <div className="grid gap-4 md:grid-cols-2 xl:grid-cols-4">
        {(data.adapters || []).map((item, i) => {
          const Icon = item.id === 'crm-synthetic' ? Search : item.id === 'email-simulator' ? Mail : item.id === 'export-simulator' ? FileDown : FileWarning;
          return (
            <motion.article key={item.id} {...fadeUp} transition={{ delay: i * 0.03 }} className="card flex flex-col gap-2.5 p-4">
              <header className="flex items-start justify-between gap-2">
                <span className={`flex h-9 w-9 items-center justify-center rounded-xl ${TONE_CHIP[i % 2 ? 'teal' : 'green']}`}><Icon size={17} /></span>
                <StatusPill status={item.status} />
              </header>
              <div>
                <p className="font-label text-label-lg">{item.name}</p>
                <p className="text-label-sm uppercase tracking-wide text-light-on-surface-variant dark:text-dark-on-surface-variant">{item.category}</p>
              </div>
              <p className="text-body-sm text-light-on-surface-variant dark:text-dark-on-surface-variant">{item.detail}</p>
              <div className="mt-auto flex flex-wrap gap-1 border-t border-light-outline-variant pt-2.5 dark:border-dark-outline-variant">
                {item.operations.map((operation) => <span key={operation} className="chip !px-2 !py-0.5 bg-light-surface-container-low font-mono text-[9.5px] text-light-on-surface-variant dark:bg-dark-surface-container dark:text-dark-on-surface-variant">{operation}</span>)}
              </div>
            </motion.article>
          );
        })}
      </div>
    </section>

    <div className="grid items-start gap-4 lg:grid-cols-12">
      <Panel icon={Activity} title="Live infrastructure" subtitle="Real transports and integrity checks in this process." className="lg:col-span-5" delay={0.05}>
        <div className="flex flex-col gap-3">
          <div className="rounded-xl border border-light-outline-variant p-3 dark:border-dark-outline-variant">
            <div className="flex items-center justify-between gap-2"><p className="flex items-center gap-1.5 font-label text-label-md"><Radio size={14} className="text-emerald-600" />Server-Sent Events</p><StatusPill status={data.live_events?.status} /></div>
            <p className="mt-1 font-mono text-[10.5px] text-light-on-surface-variant dark:text-dark-on-surface-variant">{data.live_events?.endpoint}</p>
            <p className="mt-1 text-body-sm text-light-on-surface-variant dark:text-dark-on-surface-variant">{data.live_events?.detail}</p>
          </div>
          <div className="rounded-xl border border-light-outline-variant p-3 dark:border-dark-outline-variant">
            <div className="flex items-center justify-between gap-2"><p className="flex items-center gap-1.5 font-label text-label-md"><ScrollText size={14} className="text-[#9A5B10]" />Audit chain</p><StatusPill status={data.audit?.status} /></div>
            <p className="mt-1 text-body-sm text-light-on-surface-variant dark:text-dark-on-surface-variant">{data.audit?.checked ?? 0} events checked · {data.audit?.anchors ?? 0} signed anchors</p>
            <p className="mt-1 text-[10.5px] text-light-on-surface-variant dark:text-dark-on-surface-variant">{data.audit?.detail}</p>
          </div>
          <div className="rounded-xl border border-light-outline-variant p-3 dark:border-dark-outline-variant">
            <div className="flex items-center justify-between gap-2"><p className="flex items-center gap-1.5 font-label text-label-md"><Database size={14} className="text-[#0F766E]" />Database</p><StatusPill status={data.database?.status} /></div>
            <p className="mt-1 text-body-sm text-light-on-surface-variant dark:text-dark-on-surface-variant">{data.database?.engine} · {data.database?.agents} agents · {data.database?.tools} tools · {data.database?.policies} policies</p>
            <p className="mt-1 text-[10.5px] text-light-on-surface-variant dark:text-dark-on-surface-variant">SQLite locally; the SQLAlchemy layer supports PostgreSQL through DATABASE_URL.</p>
          </div>
        </div>
      </Panel>

      <Panel icon={Layers} title="Tool registry" subtitle="Every tool is explicit, typed and assigned through an agent identity." className="lg:col-span-7" delay={0.08}
        actions={<span className="chip bg-light-surface-container text-light-on-surface-variant dark:bg-dark-surface-container dark:text-dark-on-surface-variant"><Gauge size={12} />{data.invocations ? Object.keys(data.invocations).length : 0} tools with calls</span>}>
        <div className="w-full overflow-x-auto rounded-xl border border-light-outline-variant dark:border-dark-outline-variant">
          <table className="w-full min-w-[560px] border-collapse text-left">
            <thead className="bg-light-surface-container-low dark:bg-dark-surface-container-low"><tr>
              <th className="lbl">Tool</th><th className="lbl">Sensitivity</th><th className="lbl">Adapter</th><th className="lbl">Assigned agents</th><th className="lbl">Invocations</th><th className="lbl">Enabled</th>
            </tr></thead>
            <tbody className="divide-y divide-light-outline-variant dark:divide-dark-outline-variant">
              {(data.protected_tools || []).map((tool) => (
                <tr key={tool.id} className="transition hover:bg-light-surface-container-low dark:hover:bg-dark-surface-container-low">
                  <td className="cell"><span className="font-mono text-[11.5px]">{tool.name}</span><p className="mt-0.5 max-w-[230px] truncate text-[10.5px] text-light-on-surface-variant dark:text-dark-on-surface-variant">{tool.description}</p></td>
                  <td className="cell"><span className={`chip !px-2 !py-0.5 text-[9.5px] ${SENSITIVITY[tool.sensitivity] || SENSITIVITY.medium}`}>{tool.sensitivity}</span></td>
                  <td className="cell font-mono text-[10.5px] text-light-on-surface-variant dark:text-dark-on-surface-variant">{tool.adapter_name}</td>
                  <td className="cell text-[10.5px] text-light-on-surface-variant dark:text-dark-on-surface-variant">{(tool.assigned_agents || []).join(', ') || '—'}</td>
                  <td className="cell font-mono text-[11px] tabular-nums">{tool.invocations}</td>
                  <td className="cell">{tool.is_enabled ? <span className="inline-flex items-center gap-1 text-[11px] text-emerald-700 dark:text-emerald-300"><CheckCircle2 size={12} />yes</span> : <span className="inline-flex items-center gap-1 text-[11px] text-red-700 dark:text-red-300"><XCircle size={12} />no</span>}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        <div className="mt-3 flex flex-wrap items-center justify-between gap-2 text-label-sm text-light-on-surface-variant dark:text-dark-on-surface-variant">
          <span className="flex items-center gap-1.5"><ShieldAlert size={13} />Synthetic data only. No production customer records are present.</span>
          <Link to="/app/tools" className="font-label text-light-primary hover:underline">Manage tools →</Link>
        </div>
      </Panel>
    </div>

    <Panel icon={LockKeyhole} title="External integrations" subtitle="Disabled until deliberately configured and scoped." delay={0.1}
      actions={<span className="chip bg-light-surface-container text-light-on-surface-variant dark:bg-dark-surface-container dark:text-dark-on-surface-variant">{external.count} configured</span>}>
      {external.items?.length ? (
        <div className="grid gap-3 md:grid-cols-2">
          {external.items.map((item) => (
            <div key={item.id} className="rounded-xl border border-light-outline-variant p-3 dark:border-dark-outline-variant">
              <div className="flex items-center justify-between gap-2"><p className="font-label text-label-md">{item.name}</p><StatusPill status={item.enabled ? 'configured' : 'not-installed'} /></div>
              <p className="mt-0.5 font-mono text-[10.5px] text-light-on-surface-variant dark:text-dark-on-surface-variant">{item.kind} · {item.id}</p>
              <pre className="mt-2 max-h-32 overflow-auto rounded-lg bg-light-surface-container-low p-2 font-mono text-[10px] dark:bg-dark-surface-container-low">{JSON.stringify(item.config, null, 2)}</pre>
            </div>
          ))}
        </div>
      ) : (
        <div className="flex flex-col items-start gap-3 rounded-xl border border-dashed border-light-outline-variant p-5 dark:border-dark-outline-variant sm:flex-row sm:items-center">
          <span className="flex h-11 w-11 shrink-0 items-center justify-center rounded-2xl bg-[#FDF1D9] text-[#9A5B10] dark:bg-[#3A2A0C] dark:text-[#FCD34D]"><Server size={20} /></span>
          <div className="min-w-0 flex-1">
            <p className="font-label text-label-lg">No external side effects are connected</p>
            <p className="mt-0.5 text-body-sm text-light-on-surface-variant dark:text-dark-on-surface-variant">{external.note}</p>
          </div>
          <Link to="/app/settings" className="btn-ghost shrink-0"><LockKeyhole size={15} />Configuration guidance</Link>
        </div>
      )}
      <div className="mt-3 grid gap-2 sm:grid-cols-2">
        <div className="rounded-xl bg-light-surface-container-low p-3 text-body-sm text-light-on-surface-variant dark:bg-dark-surface-container-low dark:text-dark-on-surface-variant"><b className="text-light-on-surface dark:text-dark-on-surface">Credential rule:</b> keys live in server environment variables. The browser receives only present/absent booleans.</div>
        <div className="rounded-xl bg-light-surface-container-low p-3 text-body-sm text-light-on-surface-variant dark:bg-dark-surface-container-low dark:text-dark-on-surface-variant"><b className="text-light-on-surface dark:text-dark-on-surface">Adapter rule:</b> a new integration must register typed tools, assign grants and pass the same gateway. There is no side-channel invocation route.</div>
      </div>
    </Panel>
  </Page>);
}
