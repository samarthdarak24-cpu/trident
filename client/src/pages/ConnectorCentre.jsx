import { useRef, useState } from 'react';
import { CheckCircle2, KeyRound, Plug, RefreshCw, ShieldCheck, Unplug, Wrench, XCircle } from 'lucide-react';
import { api, fmtDate } from '../lib/api';
import { Page, PageHeader, Panel, Notice, Loading, ErrorBox, useLoad } from '../components/ui';

const TONE = {
  connected: 'bg-[#DCFCE7] text-[#15803D] dark:bg-[#0D2A19] dark:text-[#86EFAC]',
  connected_tested: 'bg-[#DCFCE7] text-[#15803D] dark:bg-[#0D2A19] dark:text-[#86EFAC]',
  available: 'bg-[#DDF4FB] text-[#0F766E] dark:bg-[#0B2F3B] dark:text-[#77D1FF]',
  disconnected: 'bg-light-surface-container text-light-on-surface-variant dark:bg-dark-surface-container',
  error: 'bg-[#FEE2E2] text-[#B91C1C] dark:bg-[#3A1010] dark:text-[#FCA5A5]',
  configured: 'bg-[#FEF9C3] text-[#A16207] dark:bg-[#33270A] dark:text-[#FDE047]',
  configured_untested: 'bg-[#FEF9C3] text-[#A16207] dark:bg-[#33270A] dark:text-[#FDE047]',
  authentication_failure: 'bg-[#FEE2E2] text-[#B91C1C] dark:bg-[#3A1010] dark:text-[#FCA5A5]',
  rate_limit: 'bg-[#FEF9C3] text-[#A16207] dark:bg-[#33270A] dark:text-[#FDE047]',
  service_unavailable: 'bg-[#FEE2E2] text-[#B91C1C] dark:bg-[#3A1010] dark:text-[#FCA5A5]',
  sandbox_planner_active: 'bg-[#FEF9C3] text-[#A16207] dark:bg-[#33270A] dark:text-[#FDE047]',
  'not-implemented': 'bg-light-surface-container text-light-on-surface-variant dark:bg-dark-surface-container',
};

export default function ConnectorCentre() {
  const connectors = useLoad(() => api.connectors(), [], 8000);
  const registry = useLoad(() => api.toolRegistry(), [], 0);
  const [testing, setTesting] = useState(null); const [result, setResult] = useState(null); const [err, setErr] = useState(null);
  const [secretFor, setSecretFor] = useState(null); const [secret, setSecret] = useState('');
  const failedAction = useRef(null);
  // Every action clears the previous failure and records itself so "Try again"
  // can re-run the exact operation that failed instead of merely reloading data.
  const run = async (fn) => { setErr(null); failedAction.current = null; try { await fn(); } catch (e) { failedAction.current = () => run(fn); setErr(e); } };

  const test = async (p) => { setTesting(p); setResult(null); await run(async () => { const r = await api.testConnector(p); setResult({ provider: p, ...r }); connectors.reload(); }); setTesting(null); };
  const connect = async (p) => { await run(async () => { await api.connect({ provider: p, display_name: p, secret, auth_type: 'token' }); setSecret(''); setSecretFor(null); connectors.reload(); }); };
  const disconnect = async (p) => { await run(async () => { await api.disconnect(p); connectors.reload(); }); };
  const googleConnect = async () => { await run(async () => { const r = await api.googleOAuthStart(); window.location.href = r.authorization_url; }); };
  const mcpDiscover = async () => { await run(async () => { const r = await api.mcpDiscover(); setResult({ provider: 'mcp', ok: true, detail: `Discovered ${r.tools?.length || 0} tool(s); none executable until approved.` }); connectors.reload(); }); };
  const mcpApprove = async (toolName) => { await run(async () => { await api.mcpApprove(toolName, { risk: 'medium', permission: 'read_public_data', approved: true, enabled: true }); setResult({ provider: 'mcp', ok: true, detail: `Approved MCP tool ${toolName} for governed execution.` }); connectors.reload(); registry.reload(); }); };

  return <Page>
    <PageHeader icon={Plug} title="Integration centre" toneName="teal"
      subtitle="Connect business services. Connection status reflects configuration and live tests only — nothing is presented as connected without evidence."
      chips={[<span className="chip" key="enc">Encrypted credentials</span>, <span className="chip" key="scope">Tenant-scoped</span>]} />
    {err && <ErrorBox e={err} title="That action didn't go through"
      onRetry={failedAction.current ? () => failedAction.current() : connectors.reload} />}
    {connectors.error && <ErrorBox e={connectors.error} title="We couldn't load the integrations" onRetry={connectors.reload} />}
    {registry.error && <ErrorBox e={registry.error} title="We couldn't load the tool registry" onRetry={registry.reload} />}
    {result && <Notice toneName={result.ok ? 'success' : 'error'}>{result.provider}: {result.detail}</Notice>}

    <div className="grid gap-gutter-lg lg:grid-cols-2">
      {connectors.loading && !connectors.data ? <Loading /> : connectors.data?.items?.map((c) => <Panel key={c.provider} icon={Plug} title={c.name} subtitle={c.description}
        actions={<span className={`chip ${TONE[c.status] || TONE.disconnected}`}>{c.status}</span>}>
        {c.implemented === false && <p className="mb-2 rounded-lg bg-light-surface-container-low px-2.5 py-1.5 text-label-sm text-light-on-surface-variant dark:bg-dark-surface-container-low dark:text-dark-on-surface-variant">Not implemented in this build — configuring credentials cannot create a connection.</p>}
        <div className="flex flex-wrap gap-2 text-label-sm">
          <span className="chip">auth: {c.authentication}</span>
          {c.live_ready && <span className="chip">live API reachable without credentials</span>}
          {c.oauth_required && <span className="chip">OAuth 2.0</span>}
          {c.last_success_at && <span className="chip">tested {fmtDate(c.last_success_at)}</span>}
        </div>
        {!!c.scopes?.length && <p className="mt-2 text-label-sm">Scopes: {c.scopes.map(s => <span key={s} className="chip mr-1 text-[10px]">{s.split('/').pop()}</span>)}</p>}
        {c.last_error && <p className="mt-2 text-body-sm text-light-error">{c.last_error}</p>}
        {c.last_test?.detail && <p className="mt-2 text-label-sm">Last health check: {c.last_test.detail} ({fmtDate(c.last_test.checked_at)})</p>}
        {c.tools?.length > 0 && <div className="mt-2 flex flex-wrap gap-1">{c.tools.map((t) => <span key={t.name} className="chip font-mono text-[10px]">{t.name}<span className="ml-1 opacity-60">{t.risk}</span></span>)}</div>}
        {!!c.approved_tools?.length && <p className="mt-2 text-label-sm">Approved tools: {c.approved_tools.map(t => <span key={t} className="chip mr-1 font-mono text-[10px]">{t}</span>)}</p>}
        {!!c.discovered_tools?.length && <div className="mt-2 flex flex-wrap items-center gap-1.5 text-label-sm"><span>Discovered MCP tools:</span>{c.discovered_tools.map(t => <span key={t.name} className="inline-flex items-center gap-1"><span className="chip font-mono text-[10px]">{t.name} {t.approved ? '✓' : 'unapproved'}</span>{!t.approved && <button onClick={() => mcpApprove(t.name)} className="chip border-light-primary text-light-primary hover:bg-light-primary hover:text-white text-[10px]">Approve</button>}</span>)}</div>}
        <p className="mt-2 text-body-sm text-light-on-surface-variant dark:text-dark-on-surface-variant">{c.secret_hint}</p>
        <div className="mt-3 flex flex-wrap gap-2">
          <button onClick={() => test(c.provider)} disabled={testing === c.provider} className="chip inline-flex items-center gap-1 hover:border-light-primary"><RefreshCw size={12} />{testing === c.provider ? 'Testing…' : 'Test connection'}</button>
          {c.provider === 'google_workspace' && <button onClick={googleConnect} className="chip inline-flex items-center gap-1 hover:border-light-primary"><KeyRound size={12} />Connect Google OAuth</button>}
          {c.provider === 'mcp' && <button onClick={mcpDiscover} className="chip inline-flex items-center gap-1 hover:border-light-primary"><Wrench size={12} />Discover MCP tools</button>}
          {c.implemented !== false && <button onClick={() => setSecretFor(secretFor === c.provider ? null : c.provider)} className="chip inline-flex items-center gap-1 hover:border-light-primary"><KeyRound size={12} />{c.configured ? 'Update credential' : 'Configure'}</button>}
          {c.configured && <button onClick={() => disconnect(c.provider)} className="chip inline-flex items-center gap-1 hover:border-light-primary"><Unplug size={12} /> Disconnect</button>}
        </div>
        {secretFor === c.provider && <div className="mt-3 flex flex-col gap-2 rounded-xl border border-light-outline-variant p-3 dark:border-dark-outline-variant">
          <input type="password" value={secret} onChange={(e) => setSecret(e.target.value)} placeholder="Access token or credential (stored encrypted)" className="input" />
          <div className="flex gap-2"><button onClick={() => connect(c.provider)} className="btn-dark">Save encrypted</button><button onClick={() => setSecretFor(null)} className="chip">Cancel</button></div>
        </div>}
      </Panel>)}
    </div>

    <Panel icon={Wrench} title="Governed tool registry" subtitle="Every tool declares a JSON schema, permission, risk and verification method">
      {registry.loading && !registry.data ? <Loading /> : <div className="overflow-x-auto"><table className="w-full text-body-sm"><thead><tr className="border-b border-light-outline-variant text-left text-label-sm uppercase text-light-on-surface-variant dark:border-dark-outline-variant"><th className="py-2">Tool</th><th>Provider</th><th>Risk</th><th>Verification</th><th>Type</th></tr></thead>
        <tbody>{registry.data?.tools?.map((t) => <tr key={t.name} className="border-b border-light-outline-variant/60 last:border-0 dark:border-dark-outline-variant/60"><td className="py-2 font-mono text-[11px]">{t.name}</td><td>{t.provider}</td><td>{t.risk}</td><td>{t.verification}</td><td>{t.synthetic ? <span className="chip text-[10px]">sandbox</span> : <span className="chip bg-[#DCFCE7] text-[#15803D] text-[10px]">real API</span>}</td></tr>)}</tbody>
      </table></div>}
    </Panel>
    <Notice toneName="info"><ShieldCheck size={14} className="inline" /> Credentials are encrypted at rest and never returned to the browser. Google Workspace requires OAuth credentials. Slack is <b>not implemented</b> in this build — it is a placeholder row and cannot be connected by configuring a token.</Notice>
  </Page>;
}
