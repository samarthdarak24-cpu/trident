const B = (import.meta.env.VITE_API_URL || '') + '/api/v1';
// Transient gateway failures (Render free-tier spin-up, proxy restarts) return a
// non-JSON 502/503/504 before the API ever sees the request. Safe GETs retry
// with backoff so a cold start does not surface as a page error.
const TRANSIENT_STATUS = new Set([502, 503, 504]);
const RETRY_DELAYS_MS = [3000, 6000, 12000, 20000];
const sleep = (ms) => new Promise((resolve) => setTimeout(resolve, ms));
const TOKEN_KEY = 'ag_session_token';
function getToken() { try { return localStorage.getItem(TOKEN_KEY) || sessionStorage.getItem(TOKEN_KEY) || ''; } catch { return ''; } }
function setToken(t) {
  try {
    if (t) {
      localStorage.setItem(TOKEN_KEY, t);
      sessionStorage.setItem(TOKEN_KEY, t);
    } else {
      localStorage.removeItem(TOKEN_KEY);
      sessionStorage.removeItem(TOKEN_KEY);
    }
  } catch { /* ignore */ }
}
let refreshInFlight = null;

async function singleFlightRefresh() {
  if (!refreshInFlight) {
    refreshInFlight = fetch(B + '/auth/refresh', {
      method: 'POST',
      credentials: 'include',
      headers: { 'Content-Type': 'application/json', ...(getToken() ? { Authorization: `Bearer ${getToken()}` } : {}) },
    })
      .then(async (r) => {
        if (!r.ok) return false;
        const j = await r.json().catch(() => ({}));
        if (j?.token) setToken(j.token);
        return true;
      })
      .catch(() => false)
      .finally(() => { refreshInFlight = null; });
  }
  return refreshInFlight;
}

async function req(path, opt = {}, allowRefresh = true) {
  const idempotent = !opt.method || opt.method.toUpperCase() === 'GET' || opt.method.toUpperCase() === 'HEAD';
  for (let attempt = 0; ; attempt += 1) {
    let r;
    const tok = getToken();
    const headers = { 'Content-Type': 'application/json', ...(tok ? { Authorization: `Bearer ${tok}` } : {}), ...(opt.headers || {}) };
    try {
      r = await fetch(B + path, { credentials: 'include', ...opt, headers, body: opt.body ? JSON.stringify(opt.body) : undefined });
    } catch (networkError) {
      if (idempotent && attempt < RETRY_DELAYS_MS.length) { await sleep(RETRY_DELAYS_MS[attempt]); continue; }
      throw networkError;
    }
    const t = await r.text(); let j; try { j = JSON.parse(t); } catch { j = { raw: t }; }
    if (!r.ok) {
      if (r.status === 401 && allowRefresh && !path.startsWith('/auth/login') && path !== '/auth/refresh' && path !== '/auth/logout' && path !== '/auth/logout-all') {
        const refreshed = await singleFlightRefresh();
        if (refreshed) return req(path, opt, false);
      }
      if (r.status === 401 && path !== '/auth/login') setToken('');
      if (idempotent && TRANSIENT_STATUS.has(r.status) && attempt < RETRY_DELAYS_MS.length) { await sleep(RETRY_DELAYS_MS[attempt]); continue; }
      const e = new Error(j.error || `Request failed (${r.status})`);
      e.status = r.status; e.data = j; throw e;
    }
    if (j?.token && (path === '/auth/login' || path === '/auth/demo-login' || path === '/auth/evaluator-login' || path === '/auth/refresh')) setToken(j.token);
    if (path === '/auth/logout' || path === '/auth/logout-all') setToken('');
    return j;
  }
}
export const api = {
  health: () => req('/system/health'),
  me: () => req('/auth/me'), login: (email, password) => req('/auth/login', { method: 'POST', body: { email, password } }),
  demoLogin: (role) => req('/auth/demo-login', { method: 'POST', body: { role } }), refreshSession: () => req('/auth/refresh', { method: 'POST' }, false), logout: () => req('/auth/logout', { method: 'POST' }),
  updateProfile: (b) => req('/auth/profile', { method: 'PATCH', body: b }),
  changePassword: (b) => req('/auth/password', { method: 'POST', body: b }),
  summary: () => req('/dashboard/summary'), trends: () => req('/dashboard/trends'), activity: () => req('/dashboard/activity'),
  agents: () => req('/agents'), agentStatistics: () => req('/agents/statistics'), createAgent: (b) => req('/agents', { method: 'POST', body: b }), patchAgent: (id, b) => req(`/agents/${id}`, { method: 'PATCH', body: b }),
  tools: () => req('/tools'), createTool: (b) => req('/tools', { method: 'POST', body: b }), patchTool: (id, b) => req(`/tools/${id}`, { method: 'PATCH', body: b }),
  policies: () => req('/policies'), createPolicy: (b) => req('/policies', { method: 'POST', body: b }), patchPolicy: (id, b) => req(`/policies/${id}`, { method: 'PATCH', body: b }),
  policyVersions: (id) => req(`/policies/${id}/versions`), testPolicy: (id, b) => req(`/policies/${id}/test`, { method: 'POST', body: b }), activatePolicy: (id, enabled) => req(`/policies/${id}/activate`, { method: 'POST', body: { is_enabled: enabled } }), rollbackPolicy: (id, version) => req(`/policies/${id}/rollback`, { method: 'POST', body: { version } }),
  demo: (b) => req('/gateway/demo', { method: 'POST', body: b }), execute: (b) => req('/gateway/execute', { method: 'POST', body: b }), evaluate: (b) => req('/gateway/evaluate', { method: 'POST', body: b }),
  agentIntegrations: () => req('/ai-agents'), runLangGraph: (b) => req('/ai-agents/langgraph/run', { method: 'POST', body: b }),
  workspace: () => req('/workspace'), threads: () => req('/workspace/threads'), thread: (id) => req(`/workspace/threads/${id}`),
  createThread: (b) => req('/workspace/threads', { method: 'POST', body: b }), patchThread: (id, b) => req(`/workspace/threads/${id}`, { method: 'PATCH', body: b }), deleteThread: (id) => req(`/workspace/threads/${id}`, { method: 'DELETE' }),
  sendMessage: (id, content) => req(`/workspace/threads/${id}/messages`, { method: 'POST', body: { content } }),
  retryThread: (id) => req(`/workspace/threads/${id}/retry`, { method: 'POST' }),
  emails: () => req('/workspace/emails'), integrations: () => req('/integrations'),
  requests: (q = '') => req(`/action-requests${q}`), request: (id) => req(`/action-requests/${id}`),
  approvals: (q = '') => req(`/approvals${q}`), approval: (id) => req(`/approvals/${id}`),
  approve: (id, reason) => req(`/approvals/${id}/approve`, { method: 'POST', body: { reason } }), reject: (id, reason) => req(`/approvals/${id}/reject`, { method: 'POST', body: { reason } }),
  audit: (q = '') => req(`/audit/events${q}`), auditEvent: (id) => req(`/audit/events/${id}`), verify: () => req('/audit/verify', { method: 'POST' }),
  report: () => req('/reports/summary'), exportData: (format) => req('/reports/export', { method: 'POST', body: { format } }),
  scenarios: () => req('/security-tests/scenarios'), runTests: (scenarioId) => req('/security-tests/run', { method: 'POST', body: scenarioId ? { scenario_id: scenarioId } : {} }),
  testRuns: () => req('/security-tests/runs'), testRun: (id) => req(`/security-tests/runs/${id}`),
  users: () => req('/users'), createUser: (b) => req('/users', { method: 'POST', body: b }), patchUser: (id, b) => req(`/users/${id}`, { method: 'PATCH', body: b }),

  // Natural-language interpretation (read-only: nothing is saved or executed).
  interpretGateway: (b) => req('/nl/interpret/gateway', { method: 'POST', body: b }),
  interpretPolicy: (b) => req('/nl/interpret/policy', { method: 'POST', body: b }),
  interpretConditions: (b) => req('/nl/interpret/policy-conditions', { method: 'POST', body: b }),
  interpretTool: (b) => req('/nl/interpret/tool', { method: 'POST', body: b }),
  interpretAgent: (b) => req('/nl/interpret/agent', { method: 'POST', body: b }),

  // --- autonomous agent platform ---------------------------------------
  register: (b) => req('/auth/register', { method: 'POST', body: b }),
  forgotPassword: (b) => req('/auth/forgot-password', { method: 'POST', body: b }),
  resetPassword: (b) => req('/auth/reset-password', { method: 'POST', body: b }),
  verifyEmail: (b) => req('/auth/verify-email', { method: 'POST', body: b }),
  evaluatorLogin: () => req('/auth/evaluator-login', { method: 'POST' }),
  submitTask: (b) => req('/runs', { method: 'POST', body: b }),
  runs: (q = '') => req(`/runs${q}`), run: (id) => req(`/runs/${id}`),
  runEvents: (id) => req(`/runs/${id}/events`), runEvidence: (id) => req(`/runs/${id}/evidence`),
  cancelRun: (id) => req(`/runs/${id}/cancel`, { method: 'POST' }),
  connectors: () => req('/connectors'), testConnector: (p) => req(`/connectors/${p}/test`, { method: 'POST' }),
  connect: (b) => req('/connectors/connect', { method: 'POST', body: b }),
  disconnect: (p) => req(`/connectors/${p}/disconnect`, { method: 'POST' }),
  toolRegistry: () => req('/connectors/registry/tools'),
  providers: () => req('/providers'), testProvider: (p) => req(`/providers/${p}/test`, { method: 'POST' }),
  selectProvider: (b) => req('/providers/select', { method: 'PUT', body: b }),
  providerUsage: () => req('/providers/usage'),
  resendTestSend: (b) => req('/providers/resend/test-send', { method: 'POST', body: b }),
  googleOAuthStart: () => req('/connectors/google_workspace/oauth/start'),
  googleRevoke: () => req('/connectors/google_workspace/revoke', { method: 'POST' }),
  googleRefresh: () => req('/connectors/google_workspace/refresh', { method: 'POST' }),
  mcpDiscover: () => req('/connectors/mcp/discover', { method: 'POST' }),
  mcpTools: () => req('/connectors/mcp/tools'),
  mcpApprove: (name, b) => req(`/connectors/mcp/tools/${name}/approve`, { method: 'POST', body: b }),
  evalScenarios: () => req('/evaluations/scenarios'),
  runScenario: (k) => req(`/evaluations/scenarios/${k}/run`, { method: 'POST' }),
  evalCustom: (instruction) => req('/evaluations/custom', { method: 'POST', body: { instruction } }),
  evalRuns: () => req('/evaluations/runs'), evalReset: () => req('/evaluations/reset', { method: 'POST' }),
  evalEvidence: (id) => req(`/evaluations/evidence/${id}`),
  adminCompanies: () => req('/admin/companies'), adminUsers: () => req('/admin/users'),
  adminHealth: () => req('/admin/health'), adminAgents: () => req('/admin/agents'),
  team: () => req('/auth/team'), teamCreate: (b) => req('/auth/team/create', { method: 'POST', body: b }),
  runStreamUrl: (id) => B + `/events/runs/${id}`,
};
export const fmtDate = (s) => s ? new Date(s).toLocaleString([], { day: '2-digit', month: 'short', year: 'numeric', hour: '2-digit', minute: '2-digit' }) : '—';
export const fmtDay = (s) => s ? new Date(s).toLocaleDateString([], { day: '2-digit', month: 'short' }) : '—';
export const pct = (n, d) => d ? Math.round((n / d) * 100) : 0;
