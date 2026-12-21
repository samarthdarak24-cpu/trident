import { useCallback, useRef, useState } from 'react';
import { Activity, Bot, CheckCircle2, CircleAlert, Clock3, CloudOff, PlugZap, RefreshCw, ShieldCheck } from 'lucide-react';
import { api, fmtDate } from '../lib/api';
import { Page, PageHeader, Panel, Notice, Loading, Empty, ErrorBox, useLoad } from '../components/ui';

const STATUS_META = {
  connected_tested: ['Connected and tested', 'text-[#15803D]', 'bg-[#DCFCE7] dark:bg-[#0D2A19]', CheckCircle2],
  configured_untested: ['Configured, not tested', 'text-[#A16207]', 'bg-[#FEF9C3] dark:bg-[#33270A]', Clock3],
  disconnected: ['Disconnected', 'text-zinc-500', 'bg-light-surface-container dark:bg-dark-surface-container', CloudOff],
  authentication_failure: ['Authentication failure', 'text-[#B91C1C]', 'bg-[#FEE2E2] dark:bg-[#3A1010]', CircleAlert],
  rate_limit: ['Rate limit', 'text-[#A16207]', 'bg-[#FEF9C3] dark:bg-[#33270A]', Clock3],
  service_unavailable: ['Service unavailable', 'text-[#B91C1C]', 'bg-[#FEE2E2] dark:bg-[#3A1010]', CircleAlert],
  sandbox_planner_active: ['Sandbox planner active', 'text-[#A16207]', 'bg-[#FEF9C3] dark:bg-[#33270A]', Bot],
};

function StatusChip({ status }) {
  const [label, tone, bg, Icon] = STATUS_META[status] || STATUS_META.disconnected;
  return <span className={`chip inline-flex items-center gap-1 ${tone} ${bg}`}><Icon size={12} />{label}</span>;
}

export default function ProviderStatus() {
  const data = useLoad(() => api.providers(), [], 10000);
  const [busy, setBusy] = useState('');
  const [message, setMessage] = useState(null);
  const [error, setError] = useState(null);
  const failedAction = useRef(null);

  const act = async (key, fn) => {
    setBusy(key); setError(null); setMessage(null); failedAction.current = null;
    try { const r = await fn(); setMessage(r); data.reload(); }
    catch (e) { failedAction.current = () => act(key, fn); setError(e); }
    finally { setBusy(''); }
  };

  const providers = data.data?.providers || [];
  const gemini = providers.find(p => p.provider === 'gemini');
  const mcp = providers.find(p => p.provider === 'mcp');
  const aiProviders = data.data?.ai_providers || [];
  const [selectedModels, setSelectedModels] = useState({});
  const [testEmail, setTestEmail] = useState('');

  return <Page>
    <PageHeader icon={PlugZap} title="Provider status" toneName="cyan"
      subtitle="Live status is earned by a real health check. Keys alone are never shown as connected."
      chips={[<span className="chip" key="honest">Honest states</span>, <span className="chip" key="tenant">Tenant scoped</span>]}
      actions={<button className="chip inline-flex items-center gap-1" onClick={() => data.reload()}><RefreshCw size={13} /> Refresh</button>} />

    <Notice toneName="info">Sandbox planning is shown as <b>Sandbox planner active</b>, never as live Gemini. A provider becomes <b>Connected and tested</b> only after a successful persisted live call.</Notice>
    {error && <ErrorBox e={error} title="That action didn't go through"
      onRetry={failedAction.current ? () => failedAction.current() : () => { setError(null); data.reload(); }} />}
    {message && <Notice toneName={message.ok === false ? 'warning' : 'success'}>{message.detail || message.note || 'Action completed.'}</Notice>}
    {data.loading && !data.data ? <Loading /> : !providers.length ? <Empty title="No provider data" sub="The provider status endpoint returned no records." /> : (
      <div className="grid gap-4 lg:grid-cols-2">
        {providers.map(p => <Panel key={p.provider} icon={p.provider === 'gemini' ? Bot : ShieldCheck} title={p.provider}
          subtitle={p.model || p.authentication || 'Provider'} actions={<StatusChip status={p.status} />}>
          <div className="space-y-2 text-body-sm">
            <p>{p.detail}</p>
            <div className="flex flex-wrap gap-1">{p.scopes?.map(s => <span className="chip text-[10px]" key={s}>{s}</span>)}</div>
            <p className="text-label-sm text-light-on-surface-variant">Available tools: {p.tools?.length || p.approved_tools?.length || 0} · Last test: {fmtDate(p.last_test?.checked_at)}</p>
            {p.last_test?.detail && p.last_test.detail !== p.detail && <p className="text-label-sm">Last result: {p.last_test.detail}</p>}
            <div className="flex flex-wrap gap-2 pt-1">
              <button disabled={busy === p.provider} className="chip inline-flex items-center gap-1 disabled:opacity-50"
                onClick={() => act(p.provider, () => api.testProvider(p.provider))}><Activity size={13} /> Test connection</button>
              {p.provider === 'google_workspace' && <>
                {p.configured ? (
                  <button disabled={busy === 'google'} className="chip inline-flex items-center gap-1" onClick={() => act('google', () => api.googleOAuthStart())}>
                    <CloudOff size={13} /> {p.status === 'disconnected' ? 'Connect Google' : 'Reconnect Google'}
                  </button>
                ) : (
                  <span className="chip text-label-sm text-light-on-surface-variant" title="Set GOOGLE_CLIENT_ID, GOOGLE_CLIENT_SECRET and GOOGLE_REDIRECT_URI to enable Google sign-in.">Connect Google — not configured</span>
                )}
                {/* Token maintenance only makes sense once an OAuth token exists.
                    Showing these when disconnected produced a confusing 404. */}
                {p.status !== 'disconnected' && <>
                  <button disabled={busy === 'google'} className="chip" onClick={() => act('google', () => api.googleRefresh())}>Refresh token</button>
                  <button disabled={busy === 'google'} className="chip" onClick={() => act('google', () => api.googleRevoke())}>Revoke</button>
                </>}
              </>}
            </div>
          </div>
        </Panel>)}
      </div>
    )}

    {aiProviders.length > 0 && <Panel icon={Bot} title="AI provider selection"
      subtitle={data.data?.free_only_mode ? 'FREE_ONLY_MODE is on — paid models are rejected' : 'Free-only mode is off'}
      actions={<span className="chip">Active: {data.data?.active_provider || 'none'}</span>}>
      <div className="space-y-3 text-body-sm">
        {aiProviders.map(p => <div key={p.provider} className="rounded-lg border border-light-outline-variant p-3 dark:border-dark-outline-variant">
          <div className="flex flex-wrap items-center gap-2">
            <b>{p.provider}</b>
            {p.active && <span className="chip text-[10px]">ACTIVE</span>}
            <StatusChip status={p.status} />
            {p.confirmed_free && <span className="chip text-[10px]">FREE</span>}
            {p.provider === 'ollama' && <span className="chip text-[10px]">LOCAL</span>}
          </div>
          <p className="mt-1 font-mono text-label-sm">{p.model}</p>
          <p className="text-label-sm text-light-on-surface-variant">{p.detail}</p>
          <p className="text-label-sm">Requests: {p.request_count} · Tokens: {p.total_tokens} · Cost: {p.estimated_cost}</p>
          {p.last_test?.checked_at && <p className="text-label-sm text-light-on-surface-variant">Last persisted test: {p.last_test.status} · {fmtDate(p.last_test.checked_at)}{p.last_test.detail && p.last_test.detail !== p.detail ? ` · ${p.last_test.detail}` : ''}</p>}
          {p.catalogue_fetched_at && <p className="text-label-sm text-light-on-surface-variant">Model catalogue refreshed: {fmtDate(p.catalogue_fetched_at)}{p.catalogue_stale ? ' (stale — refresh pending)' : ''}</p>}
          <div className="mt-2 flex flex-wrap items-center gap-2">
            <button disabled={busy === `test-${p.provider}`} className="chip inline-flex items-center gap-1 disabled:opacity-50"
              onClick={() => act(`test-${p.provider}`, () => api.testProvider(p.provider))}><Activity size={13} /> Test connection</button>
            {p.configured === false ? (
              <span className="chip text-label-sm text-light-on-surface-variant" title={`Configure ${p.provider} credentials to select it as the live provider.`}>Use this provider — not configured</span>
            ) : (
              <button disabled={busy === `select-${p.provider}`} className="chip inline-flex items-center gap-1 disabled:opacity-50"
                onClick={() => act(`select-${p.provider}`, () => api.selectProvider({ provider: p.provider, model: selectedModels[p.provider] || p.model }))}>
                Use this provider
              </button>
            )}
            {p.provider === 'openrouter' && p.available_models?.length > 0 && (
              <select className="chip" value={selectedModels[p.provider] || ''} onChange={e => setSelectedModels(m => ({ ...m, [p.provider]: e.target.value }))}>
                <option value="">Use default: {p.model}</option>
                {p.available_models.slice(0, 25).map(m => <option key={m} value={m}>{m}</option>)}
              </select>
            )}
          </div>
        </div>)}
        <div className="flex flex-wrap items-center gap-2">
          {data.data?.providers?.find(p => p.provider === 'resend')?.configured ? <>
            <input className="chip" placeholder="Verified recipient for Resend test" value={testEmail} onChange={e => setTestEmail(e.target.value)} />
            <button disabled={busy === 'resend-test' || !testEmail} className="chip disabled:opacity-50"
              onClick={() => act('resend-test', () => api.resendTestSend({ to: testEmail }))}>Send Resend test email</button>
          </> : (
            <span className="chip text-label-sm text-light-on-surface-variant" title="Set RESEND_API_KEY and RESEND_FROM_EMAIL to enable test email delivery.">Resend test email — not configured</span>
          )}
        </div>
      </div>
    </Panel>}

    {gemini && <Panel icon={Bot} title="Gemini planning mode"
      subtitle="Model provider and execution mode are reported separately from tool providers">
      <p className="text-body-sm">Mode: <b>{gemini.mode}</b> · Model: <span className="font-mono">{gemini.model}</span> · Configured: {String(gemini.configured)}</p>
      <p className="mt-1 text-label-sm text-light-on-surface-variant">{gemini.note}</p>
    </Panel>}

    {mcp && <Panel icon={PlugZap} title="MCP discovered tools"
      subtitle="Discovery never grants execution permission"
      actions={<button disabled={busy === 'mcp'} className="chip inline-flex items-center gap-1" onClick={() => act('mcp', () => api.mcpDiscover())}><PlugZap size={13} /> Discover</button>}>
      {!mcp.discovered_tools?.length ? <Empty title="No MCP tools" sub="Configure MCP_SERVER_COMMAND and run discovery." /> :
        <div className="space-y-2">{mcp.discovered_tools.map(t => <div key={t.name} className="flex flex-wrap items-center gap-2 rounded-lg border border-light-outline-variant p-2 text-body-sm dark:border-dark-outline-variant">
          <span className="font-mono">{t.name}</span><span className="chip text-[10px]">{t.risk}</span>
          <span className="chip text-[10px]">{t.approved && t.enabled ? 'Approved' : 'Unapproved'}</span>
          {!t.approved && <button disabled={busy === t.name} className="chip ml-auto" onClick={() => act(t.name, () => api.mcpApprove(t.name, { risk: t.risk, permission: t.permission, approved: true, enabled: true }))}>Approve</button>}
        </div>)}</div>}
    </Panel>}
  </Page>;
}
