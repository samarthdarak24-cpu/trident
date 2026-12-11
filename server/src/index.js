import express from 'express';
import cors from 'cors';
import cookieParser from 'cookie-parser';
import bcrypt from 'bcryptjs';
import jwt from 'jsonwebtoken';
import { loadDB, saveDB, appendAudit, verifyChain, verifyEvents, uid, now, argsHash } from './store.js';
import { evaluatePolicy, executeTool, riskForTool, SCENARIOS } from './policy.js';

const SECRET = process.env.JWT_SECRET || 'aiguard-demo-secret-change-in-production';
const CLIENT_ORIGIN = process.env.CLIENT_ORIGIN || 'http://localhost:8000';
const DEMO_LOGIN_ALLOWED = process.env.NODE_ENV !== 'production' || process.env.ALLOW_DEMO_LOGIN === 'true';
const app = express();
app.disable('x-powered-by');
app.use(cors({ origin: CLIENT_ORIGIN, credentials: true }));
app.use(express.json({ limit: '64kb' }));
app.use(cookieParser());
app.use((req, res, next) => {
  req.correlationId = req.header('x-correlation-id') || uid('cor-');
  res.setHeader('X-Correlation-ID', req.correlationId);
  res.setHeader('X-Content-Type-Options', 'nosniff');
  res.setHeader('Referrer-Policy', 'no-referrer');
  next();
});

const db = loadDB();
const ROLES = ['admin', 'analyst', 'approver'];
const CORE_POLICIES = ['pol-unassigned', 'pol-bulk-export', 'pol-finance-approval', 'pol-destructive', 'pol-readonly'];
const SENSITIVITIES = ['low', 'medium', 'high', 'critical'];
const pubUser = (u) => ({ id: u.id, email: u.email, display_name: u.display_name, role: u.role, organization_id: u.organization_id, is_active: u.is_active !== false, created_at: u.created_at, last_login_at: u.last_login_at || null });
const maskArgs = (args) => {
  if (Array.isArray(args)) return args.map(maskArgs);
  if (args && typeof args === 'object') return Object.fromEntries(Object.entries(args).map(([k, v]) => [/password|secret|token|credential|api[_-]?key/i.test(k) ? '[masked]' : k, /password|secret|token|credential|api[_-]?key/i.test(k) ? '[masked]' : maskArgs(v)]));
  return args;
};

function issue(res, user) {
  const t = jwt.sign({ sub: user.id, role: user.role }, SECRET, { expiresIn: '8h' });
  res.cookie('ag_token', t, { httpOnly: true, sameSite: 'lax', secure: process.env.NODE_ENV === 'production', maxAge: 8 * 3600 * 1000 });
}
function auth(req, res, next) {
  try {
    const t = req.cookies.ag_token;
    if (!t) return res.status(401).json({ error: 'Not signed in', correlation_id: req.correlationId });
    const payload = jwt.verify(t, SECRET);
    const u = db.users.find((x) => x.id === payload.sub);
    if (!u || u.is_active === false) return res.status(401).json({ error: 'Session invalid — sign in again.', correlation_id: req.correlationId });
    req.user = payload; req.dbUser = u; next();
  } catch { return res.status(401).json({ error: 'Session expired — sign in again.', correlation_id: req.correlationId }); }
}
const only = (...roles) => (req, res, next) => roles.includes(req.dbUser.role) ? next() : res.status(403).json({ error: `Role "${req.dbUser.role}" cannot perform this action. Required: ${roles.join(', ')}`, correlation_id: req.correlationId });
const hits = new Map();
const rate = (limit = 60, windowMs = 60_000) => (req, res, next) => {
  const key = req.ip + req.path; const t = Date.now(); let e = hits.get(key);
  if (!e || e.reset < t) { e = { n: 0, reset: t + windowMs }; hits.set(key, e); }
  e.n++; res.setHeader('X-RateLimit-Remaining', String(Math.max(0, limit - e.n)));
  if (e.n > limit) return res.status(429).json({ error: 'Too many requests — wait a moment and try again.', correlation_id: req.correlationId });
  next();
};

/** Mark old pending approvals expired once, with an audit trail. */
function expireStaleApprovals() {
  let changed = 0;
  for (const a of db.approvals) {
    if (a.status === 'pending' && new Date(a.expires_at) < new Date()) {
      a.status = 'expired';
      const r = db.requests.find((x) => x.id === a.action_request_id);
      if (r && r.status === 'awaiting_approval') r.status = 'expired';
      appendAudit({ event_type: 'approval.expired', organization_id: a.organization_id, actor_type: 'system', actor_id: 'gateway', action_request_id: a.action_request_id, decision: 'DENY', reason_code: 'APPROVAL_EXPIRED' });
      changed++;
    }
  }
  return changed;
}
expireStaleApprovals();

// ---- Health (safe, read-only readiness data) ----
app.get('/api/v1/system/health', (_req, res) => {
  let policyOk = false;
  try {
    const probe = evaluatePolicy(db, { agent: db.agents.find((a) => a.status === 'active'), toolName: '__health_probe__', args: {} });
    policyOk = probe?.decision === 'DENY' && probe?.reason_code === 'UNKNOWN_TOOL';
  } catch { policyOk = false; }
  res.json({
    status: policyOk ? 'ok' : 'degraded',
    service: 'aiguard-api',
    mode: 'demo-json-store',
    checks: {
      api: 'healthy',
      store: 'healthy',
      policy_engine: policyOk ? 'healthy' : 'unavailable',
      gateway: 'ready',
      protected_tools: 'synthetic',
    },
    counts: {
      agents: db.agents.length, activeAgents: db.agents.filter((a) => a.status === 'active').length,
      activePolicies: db.policies.filter((p) => p.is_enabled !== false).length,
      tools: db.tools.length, requests: db.requests.length,
      pendingApprovals: db.approvals.filter((a) => a.status === 'pending').length,
      auditEvents: db.audit.length,
    },
    tools: db.toolInvocations,
    time: now(),
  });
});

// ---- Auth ----
app.post('/api/v1/auth/login', rate(20), (req, res) => {
  const email = String(req.body.email || '').toLowerCase().trim();
  const u = db.users.find((x) => x.email === email);
  if (!u || !bcrypt.compareSync(String(req.body.password || ''), u.password_hash)) {
    appendAudit({ event_type: 'auth.login_failed', organization_id: 'org-1', actor_type: 'anonymous', actor_id: email || 'unknown', decision: 'DENY', reason_code: 'INVALID_CREDENTIALS' });
    return res.status(401).json({ error: 'Invalid email or password', correlation_id: req.correlationId });
  }
  if (u.is_active === false) return res.status(403).json({ error: 'Account is disabled', correlation_id: req.correlationId });
  u.last_login_at = now();
  appendAudit({ event_type: 'auth.login', organization_id: u.organization_id, actor_type: 'user', actor_id: u.id, decision: 'ALLOW', reason_code: 'LOGIN_OK' });
  issue(res, u); res.json({ user: pubUser(u) });
});
app.post('/api/v1/auth/demo-login', rate(40), (req, res) => {
  if (!DEMO_LOGIN_ALLOWED) return res.status(403).json({ error: 'Demo login is disabled in production.' });
  const role = ROLES.includes(req.body.role) ? req.body.role : 'admin';
  const u = db.users.find((x) => x.role === role && x.is_active !== false);
  if (!u) return res.status(404).json({ error: 'No active seeded demo user for that role' });
  u.last_login_at = now();
  appendAudit({ event_type: 'auth.demo_login', organization_id: u.organization_id, actor_type: 'user', actor_id: u.id, decision: 'ALLOW', reason_code: 'DEMO_LOGIN' });
  issue(res, u); res.json({ user: pubUser(u), demo: true });
});
app.post('/api/v1/auth/logout', auth, (req, res) => {
  appendAudit({ event_type: 'auth.logout', organization_id: req.dbUser.organization_id, actor_type: 'user', actor_id: req.dbUser.id, decision: 'ALLOW', reason_code: 'LOGOUT' });
  res.clearCookie('ag_token'); res.json({ ok: true });
});
app.get('/api/v1/auth/me', auth, (req, res) => res.json({
  user: pubUser(req.dbUser),
  capabilities: {
    admin: req.dbUser.role === 'admin',
    approve: ['admin', 'approver'].includes(req.dbUser.role),
    analyst: req.dbUser.role === 'analyst',
    manageUsers: req.dbUser.role === 'admin',
    runTests: ['admin', 'analyst'].includes(req.dbUser.role),
    exportEvidence: ['admin', 'analyst'].includes(req.dbUser.role),
  },
}));
app.patch('/api/v1/auth/profile', auth, (req, res) => {
  const display_name = String(req.body.display_name || '').trim();
  if (!display_name) return res.status(400).json({ error: 'Display name is required.' });
  if (display_name.length > 80) return res.status(400).json({ error: 'Display name must be 80 characters or fewer.' });
  req.dbUser.display_name = display_name;
  appendAudit({ event_type: 'auth.profile_updated', organization_id: req.dbUser.organization_id, actor_type: 'user', actor_id: req.dbUser.id, decision: 'ALLOW', reason_code: 'PROFILE_UPDATED' });
  saveDB();
  res.json({ user: pubUser(req.dbUser) });
});
app.post('/api/v1/auth/password', auth, rate(20), (req, res) => {
  const current = String(req.body.current_password || '');
  const next = String(req.body.new_password || '');
  if (!bcrypt.compareSync(current, req.dbUser.password_hash)) return res.status(400).json({ error: 'Current password is incorrect.' });
  if (next.length < 8) return res.status(400).json({ error: 'New password must be at least 8 characters.' });
  if (next === current) return res.status(400).json({ error: 'New password must be different from the current password.' });
  req.dbUser.password_hash = bcrypt.hashSync(next, 8);
  appendAudit({ event_type: 'auth.password_changed', organization_id: req.dbUser.organization_id, actor_type: 'user', actor_id: req.dbUser.id, decision: 'ALLOW', reason_code: 'PASSWORD_CHANGED' });
  saveDB();
  res.json({ ok: true, note: 'Password changed. The current session stays valid until it expires or you sign out.' });
});

// ---- Gateway core (shared by public demo, gateway page, approvals and the test lab) ----
function runGateway({ agentName, toolName, args = {}, idempotencyKey }) {
  const started = Date.now();
  const agent = db.agents.find((a) => a.name === agentName) || db.agents.find((a) => a.id === agentName);
  if (idempotencyKey) {
    const existing = db.requests.find((r) => r.idempotency_key === idempotencyKey);
    if (existing) {
      return {
        request: existing,
        decision: { decision: existing.decision, reason_code: existing.reason_code, reason: existing.reason, policy_id: existing.policy_id, policy_version: existing.policy_version, requires_approval: existing.decision === 'REQUIRE_APPROVAL' },
        execution: { tool: existing.tool_name, invoked: false, note: 'Idempotent replay — the original request is returned without executing the tool again.' },
        approval: db.approvals.find((a) => a.action_request_id === existing.id) || null,
        toolInvocations: { ...db.toolInvocations },
        idempotent_replay: true,
      };
    }
  }
  const result = evaluatePolicy(db, { agent, toolName, args });
  const req = {
    id: 'req-' + uid(), organization_id: 'org-1', agent_id: agent?.id || null, agent_name: agent?.name || agentName,
    tool_name: toolName, arguments: args || {}, arguments_preview: maskArgs(args || {}), arguments_hash: argsHash(args || {}), decision: result.decision,
    reason_code: result.reason_code, reason: result.reason, policy_id: result.policy_id, policy_version: result.policy_version,
    status: 'requested', created_at: now(), idempotency_key: idempotencyKey || null,
  };
  let execution = null, approval = null;
  if (result.decision === 'ALLOW') {
    execution = { tool: toolName, result: executeTool(db, toolName, args || {}), invoked: true };
    req.status = 'succeeded'; req.completed_at = now();
  } else if (result.decision === 'DENY') {
    req.status = 'denied';
    execution = { tool: toolName, invoked: false, note: 'Protected tool was NOT called. The invocation counter in System health is the proof.' };
  } else {
    req.status = 'awaiting_approval';
    const tool = db.tools.find((t) => t.name === toolName);
    approval = {
      id: 'apr-' + uid(), organization_id: 'org-1', action_request_id: req.id, agent_id: req.agent_id, agent_name: req.agent_name,
      tool_name: toolName, arguments: args || {}, arguments_preview: maskArgs(args || {}), arguments_hash: req.arguments_hash, status: 'pending',
      reason_code: result.reason_code, policy_id: result.policy_id, policy_version: result.policy_version,
      risk: riskForTool(tool), expires_at: new Date(Date.now() + 15 * 60 * 1000).toISOString(), created_at: now(),
      reviewed_by: null, review_reason: '',
    };
    db.approvals.push(approval);
    execution = { tool: toolName, invoked: false, note: 'Paused for human approval — the protected tool has not been called.' };
  }
  req.duration_ms = Date.now() - started;
  db.requests.push(req);
  if (agent) agent.last_seen_at = now();
  appendAudit({ event_type: 'gateway.decision', organization_id: 'org-1', actor_type: 'agent', actor_id: agent?.id || agentName, action_request_id: req.id, decision: result.decision, reason_code: result.reason_code, policy_id: result.policy_id, policy_version: result.policy_version });
  if (execution?.invoked) appendAudit({ event_type: 'tool.executed', organization_id: 'org-1', actor_type: 'agent', actor_id: agent?.id || agentName, action_request_id: req.id, decision: 'ALLOW', reason_code: 'TOOL_EXECUTED' });
  saveDB();
  return { request: req, decision: result, execution, approval, toolInvocations: { ...db.toolInvocations } };
}

app.post('/api/v1/gateway/demo', rate(60), (req, res) => res.json({ ...runGateway({ agentName: req.body.agent || 'SupportBot', toolName: req.body.tool || 'get_ticket', args: req.body.args || {} }), simulation: true }));
app.post('/api/v1/gateway/evaluate', auth, only('admin', 'analyst'), (req, res) => {
  const agent = db.agents.find((a) => a.name === req.body.agent) || db.agents.find((a) => a.id === req.body.agent);
  const decision = evaluatePolicy(db, { agent, toolName: req.body.tool, args: req.body.args || {} });
  res.json({ decision, dry_run: true, tool_invoked: false, note: 'Evaluation only — no action request was stored and no tool was called.' });
});
app.post('/api/v1/gateway/execute', auth, only('admin'), (req, res) => {
  const key = typeof req.body.idempotency_key === 'string' ? req.body.idempotency_key.slice(0, 100) : undefined;
  res.json(runGateway({ agentName: req.body.agent, toolName: req.body.tool, args: req.body.args || {}, idempotencyKey: key }));
});
app.get('/api/v1/action-requests', auth, (req, res) => {
  let list = [...db.requests].reverse();
  const { q, decision, agent, tool } = req.query;
  if (decision) list = list.filter((r) => r.decision === decision);
  if (agent) list = list.filter((r) => r.agent_name === agent);
  if (tool) list = list.filter((r) => r.tool_name === tool);
  if (q) { const needle = String(q).toLowerCase(); list = list.filter((r) => JSON.stringify(r).toLowerCase().includes(needle)); }
  const total = list.length;
  const offset = Math.max(0, Number(req.query.offset) || 0);
  const limit = Math.min(200, Math.max(1, Number(req.query.limit) || 200));
  res.json({ items: list.slice(offset, offset + limit), total, offset, limit });
});
app.get('/api/v1/action-requests/:id', auth, (req, res) => { const r = db.requests.find((x) => x.id === req.params.id); r ? res.json(r) : res.status(404).json({ error: 'Action request not found' }); });

// ---- Dashboard ----
function approvalStats() {
  const by = { pending: 0, consumed: 0, rejected: 0, expired: 0, invalidated: 0 };
  for (const a of db.approvals) by[a.status] = (by[a.status] || 0) + 1;
  return by;
}
function latencyStats() {
  const values = db.requests.filter((r) => Number.isFinite(r.duration_ms)).map((r) => r.duration_ms).sort((a, b) => a - b);
  if (!values.length) return { measured: 0, p50: null, p95: null };
  const at = (p) => values[Math.min(values.length - 1, Math.floor((values.length - 1) * p))];
  return { measured: values.length, p50: at(.5), p95: at(.95) };
}
app.get('/api/v1/dashboard/summary', auth, (_req, res) => {
  const allowed = db.requests.filter((r) => r.decision === 'ALLOW').length;
  const denied = db.requests.filter((r) => r.decision === 'DENY').length;
  const review = db.requests.filter((r) => r.decision === 'REQUIRE_APPROVAL').length;
  const topDeniedTools = Object.entries(db.requests.filter((r) => r.decision === 'DENY').reduce((m, r) => ({ ...m, [r.tool_name]: (m[r.tool_name] || 0) + 1 }), {})).map(([tool, n]) => ({ tool, n })).sort((a, b) => b.n - a.n);
  const topAgents = db.agents.map((a) => {
    const rs = db.requests.filter((r) => r.agent_id === a.id || r.agent_name === a.name);
    return { id: a.id, name: a.name, status: a.status, calls: rs.length, allowed: rs.filter((r) => r.decision === 'ALLOW').length, denied: rs.filter((r) => r.decision === 'DENY').length, review: rs.filter((r) => r.decision === 'REQUIRE_APPROVAL').length, last_seen_at: a.last_seen_at };
  }).sort((a, b) => b.calls - a.calls);
  const approvals = approvalStats();
  const reviewed = db.approvals.filter((a) => a.reviewed_at && a.created_at && a.status !== 'pending');
  const avgReviewMinutes = reviewed.length ? Math.round(reviewed.reduce((sum, a) => sum + Math.max(0, new Date(a.reviewed_at) - new Date(a.created_at)), 0) / reviewed.length / 60000) : null;
  res.json({
    evaluated: db.requests.length, allowed, denied, review,
    pendingApprovals: approvals.pending || 0,
    activeAgents: db.agents.filter((a) => a.status === 'active').length,
    inactiveAgents: db.agents.filter((a) => a.status !== 'active').length,
    violations: denied,
    auditEvents: db.audit.length,
    toolInvocations: db.toolInvocations,
    policiesEnabled: db.policies.filter((p) => p.is_enabled !== false).length,
    toolsEnabled: db.tools.filter((t) => t.is_enabled !== false).length,
    approvalStats: approvals,
    avgReviewMinutes,
    topDeniedTools,
    topAgents,
    latency: latencyStats(),
    decisionMix: { allowed, review, denied },
  });
});
app.get('/api/v1/dashboard/trends', auth, (_req, res) => {
  const months = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug'];
  res.json(months.map((m) => {
    const rs = db.requests.filter((r) => r.month === m);
    return { month: m, profit: rs.filter((r) => r.decision === 'ALLOW').length, loss: rs.filter((r) => r.decision !== 'ALLOW').length, approval: rs.filter((r) => r.decision === 'REQUIRE_APPROVAL').length };
  }));
});
app.get('/api/v1/dashboard/activity', auth, (_req, res) => res.json([...db.requests].reverse().slice(0, 8)));

// ---- Agents ----
app.get('/api/v1/agents', auth, (_req, res) => res.json(db.agents));
app.post('/api/v1/agents', auth, only('admin'), (req, res) => {
  const name = String(req.body.name || '').trim();
  if (!name) return res.status(400).json({ error: 'Agent name is required.' });
  if (db.agents.some((a) => a.name.toLowerCase() === name.toLowerCase())) return res.status(409).json({ error: 'An agent with that name already exists.' });
  const tools = Array.isArray(req.body.tools) ? req.body.tools.filter((t) => db.tools.some((x) => x.name === t)) : [];
  const a = { id: 'agt-' + uid(), organization_id: 'org-1', name, description: String(req.body.description || '').slice(0, 300), owner: req.dbUser.display_name, status: req.body.status === 'disabled' ? 'disabled' : 'active', environment: 'demo', tools, last_seen_at: now(), created_at: now() };
  db.agents.push(a);
  appendAudit({ event_type: 'agent.created', organization_id: 'org-1', actor_type: 'user', actor_id: req.dbUser.id, decision: 'ALLOW', reason_code: 'AGENT_CREATED' });
  saveDB(); res.status(201).json(a);
});
app.patch('/api/v1/agents/:id', auth, only('admin'), (req, res) => {
  const a = db.agents.find((x) => x.id === req.params.id); if (!a) return res.status(404).json({ error: 'Agent not found' });
  if (req.body.name !== undefined) {
    const name = String(req.body.name).trim();
    if (!name) return res.status(400).json({ error: 'Agent name cannot be empty.' });
    if (db.agents.some((x) => x.id !== a.id && x.name.toLowerCase() === name.toLowerCase())) return res.status(409).json({ error: 'An agent with that name already exists.' });
    a.name = name;
  }
  if (req.body.status !== undefined) a.status = req.body.status === 'active' ? 'active' : 'disabled';
  if (Array.isArray(req.body.tools)) a.tools = req.body.tools.filter((t) => db.tools.some((x) => x.name === t));
  if (req.body.description !== undefined) a.description = String(req.body.description).slice(0, 300);
  appendAudit({ event_type: 'agent.updated', organization_id: 'org-1', actor_type: 'user', actor_id: req.dbUser.id, decision: 'ALLOW', reason_code: 'AGENT_UPDATED' });
  saveDB(); res.json(a);
});

// ---- Tools ----
app.get('/api/v1/tools', auth, (_req, res) => res.json(db.tools.map((t) => ({
  ...t, invocations: db.toolInvocations[t.name] || 0,
  assigned_agents: db.agents.filter((a) => (a.tools || []).includes(t.name)).map((a) => a.name),
}))));
app.post('/api/v1/tools', auth, only('admin'), (req, res) => {
  const name = String(req.body.name || '').trim();
  if (!/^[a-z][a-z0-9_]{2,49}$/.test(name)) return res.status(400).json({ error: 'Tool name must be snake_case (3–50 chars, a–z, 0–9, _).' });
  if (db.tools.some((t) => t.name === name)) return res.status(409).json({ error: 'A tool with that name already exists.' });
  const required = Array.isArray(req.body.required_args) ? req.body.required_args.map((x) => String(x).trim()).filter(Boolean).slice(0, 12) : [];
  const t = {
    id: 'tool-' + uid(), organization_id: 'org-1', name, description: String(req.body.description || 'Synthetic protected tool').slice(0, 300),
    sensitivity: SENSITIVITIES.includes(req.body.sensitivity) ? req.body.sensitivity : 'medium',
    required_args: required, adapter_name: 'synthetic', is_enabled: req.body.is_enabled !== false, created_at: now(),
  };
  db.tools.push(t);
  appendAudit({ event_type: 'tool.created', organization_id: 'org-1', actor_type: 'user', actor_id: req.dbUser.id, decision: 'ALLOW', reason_code: 'TOOL_CREATED' });
  saveDB(); res.status(201).json(t);
});
app.patch('/api/v1/tools/:id', auth, only('admin'), (req, res) => {
  const t = db.tools.find((x) => x.id === req.params.id); if (!t) return res.status(404).json({ error: 'Tool not found' });
  if (req.body.is_enabled !== undefined) t.is_enabled = !!req.body.is_enabled;
  if (req.body.description !== undefined) t.description = String(req.body.description).slice(0, 300);
  if (req.body.sensitivity !== undefined && SENSITIVITIES.includes(req.body.sensitivity)) t.sensitivity = req.body.sensitivity;
  if (Array.isArray(req.body.required_args)) t.required_args = req.body.required_args.map((x) => String(x).trim()).filter(Boolean).slice(0, 12);
  appendAudit({ event_type: 'tool.updated', organization_id: 'org-1', actor_type: 'user', actor_id: req.dbUser.id, decision: 'ALLOW', reason_code: 'TOOL_UPDATED' });
  saveDB(); res.json(t);
});

// ---- Policies (versioned snapshots; core rules drive the evaluator) ----
function snapshot(p, by = 'system') {
  p.versions ||= [];
  const entry = { version: p.version, name: p.name, effect: p.effect, reason_code: p.reason_code, rationale: p.rationale, is_enabled: p.is_enabled, at: p.updated_at || now(), by };
  const last = p.versions[p.versions.length - 1];
  if (last && last.version === entry.version) p.versions[p.versions.length - 1] = entry;
  else p.versions.push(entry);
  if (p.versions.length > 30) p.versions = p.versions.slice(-30);
}
function versionsFor(p) {
  const list = [...(p.versions || [])];
  if (!list.some((v) => v.version === p.version)) {
    list.push({ version: p.version, name: p.name, effect: p.effect, reason_code: p.reason_code, rationale: p.rationale, is_enabled: p.is_enabled, at: p.updated_at || now(), by: p.updated_by || 'current' });
  }
  return list;
}
const decoratePolicy = (p) => ({ ...p, core_rule: CORE_POLICIES.includes(p.id), versions: versionsFor(p) });
app.get('/api/v1/policies', auth, (_req, res) => res.json(db.policies.map(decoratePolicy)));
app.post('/api/v1/policies', auth, only('admin'), (req, res) => {
  const name = String(req.body.name || '').trim();
  if (!name) return res.status(400).json({ error: 'Policy name is required.' });
  const effect = ['ALLOW', 'DENY', 'REQUIRE_APPROVAL'].includes(req.body.effect) ? req.body.effect : 'DENY';
  const p = {
    id: 'pol-' + uid(), organization_id: 'org-1', name, effect,
    reason_code: String(req.body.reason_code || 'CUSTOM_DRAFT').toUpperCase().replace(/[^A-Z0-9_]/g, '_').slice(0, 60),
    rationale: String(req.body.rationale || '').slice(0, 500), version: 1, is_enabled: req.body.is_enabled === true,
    updated_at: now(), update_note: 'Created as a custom draft', versions: [],
  };
  snapshot(p, req.dbUser.display_name);
  db.policies.push(p);
  appendAudit({ event_type: 'policy.created', organization_id: 'org-1', actor_type: 'user', actor_id: req.dbUser.id, decision: 'ALLOW', reason_code: 'POLICY_CREATED' });
  saveDB(); res.status(201).json(decoratePolicy(p));
});
app.patch('/api/v1/policies/:id', auth, only('admin'), (req, res) => {
  const p = db.policies.find((x) => x.id === req.params.id); if (!p) return res.status(404).json({ error: 'Policy not found' });
  const next = {
    name: req.body.name !== undefined ? String(req.body.name).trim() : p.name,
    effect: ['ALLOW', 'DENY', 'REQUIRE_APPROVAL'].includes(req.body.effect) ? req.body.effect : p.effect,
    rationale: req.body.rationale !== undefined ? String(req.body.rationale).slice(0, 500) : p.rationale,
    is_enabled: req.body.is_enabled !== undefined ? !!req.body.is_enabled : p.is_enabled,
  };
  if (next.name !== p.name || next.effect !== p.effect || next.rationale !== p.rationale || next.is_enabled !== p.is_enabled) {
    snapshot(p, req.dbUser.display_name);
    Object.assign(p, next, { version: p.version + 1, updated_at: now(), update_note: 'Edited in console' });
    appendAudit({ event_type: 'policy.updated', organization_id: 'org-1', actor_type: 'user', actor_id: req.dbUser.id, decision: 'ALLOW', reason_code: 'POLICY_UPDATED' });
    saveDB();
  }
  res.json(decoratePolicy(p));
});
app.post('/api/v1/policies/:id/activate', auth, only('admin'), (req, res) => {
  const p = db.policies.find((x) => x.id === req.params.id); if (!p) return res.status(404).json({ error: 'Policy not found' });
  const enabled = req.body.is_enabled !== false;
  if (p.is_enabled === enabled) return res.json(decoratePolicy(p));
  snapshot(p, req.dbUser.display_name);
  p.is_enabled = enabled; p.version++; p.updated_at = now(); p.update_note = enabled ? 'Activated in console' : 'Deactivated in console';
  appendAudit({ event_type: enabled ? 'policy.activated' : 'policy.deactivated', organization_id: 'org-1', actor_type: 'user', actor_id: req.dbUser.id, decision: 'ALLOW', reason_code: enabled ? 'POLICY_ACTIVATED' : 'POLICY_DEACTIVATED' });
  saveDB(); res.json(decoratePolicy(p));
});
app.get('/api/v1/policies/:id/versions', auth, (req, res) => {
  const p = db.policies.find((x) => x.id === req.params.id); if (!p) return res.status(404).json({ error: 'Policy not found' });
  res.json({ policy_id: p.id, current_version: p.version, versions: versionsFor(p).reverse() });
});
app.post('/api/v1/policies/:id/test', auth, only('admin'), (req, res) => {
  const p = db.policies.find((x) => x.id === req.params.id); if (!p) return res.status(404).json({ error: 'Policy not found' });
  const agent = db.agents.find((a) => a.name === req.body.agent) || db.agents.find((a) => a.id === req.body.agent);
  const decision = evaluatePolicy(db, { agent, toolName: req.body.tool, args: req.body.args || {} });
  appendAudit({ event_type: 'policy.tested', organization_id: 'org-1', actor_type: 'user', actor_id: req.dbUser.id, decision: decision.decision, reason_code: decision.reason_code });
  res.json({
    decision, dry_run: true, tool_invoked: false, policy_id: p.id,
    matches_this_policy: decision.policy_id === p.id,
    note: p.core_rule
      ? 'This is the deterministic evaluator response for the current live rule set. Toggle the rule to see the effect change.'
      : 'Custom drafts are stored and versioned, but only the built-in core rules currently drive enforcement.',
  });
});
app.post('/api/v1/policies/:id/rollback', auth, only('admin'), (req, res) => {
  const p = db.policies.find((x) => x.id === req.params.id); if (!p) return res.status(404).json({ error: 'Policy not found' });
  const version = Number(req.body.version);
  const target = (p.versions || []).find((v) => v.version === version);
  if (!target) return res.status(404).json({ error: 'That policy version was not found.' });
  snapshot(p, req.dbUser.display_name);
  Object.assign(p, { name: target.name, effect: target.effect, reason_code: target.reason_code, rationale: target.rationale, is_enabled: target.is_enabled, version: p.version + 1, updated_at: now(), update_note: `Rolled back to v${version}` });
  appendAudit({ event_type: 'policy.rolled_back', organization_id: 'org-1', actor_type: 'user', actor_id: req.dbUser.id, decision: 'ALLOW', reason_code: 'POLICY_ROLLED_BACK' });
  saveDB(); res.json(decoratePolicy(p));
});

// ---- Approvals ----
function enrichApproval(a) {
  const r = db.requests.find((x) => x.id === a.action_request_id);
  const tool = db.tools.find((t) => t.name === a.tool_name);
  const expired = a.status === 'pending' && new Date(a.expires_at) < new Date();
  return {
    ...a, risk: a.risk || riskForTool(tool), agent_id: a.agent_id || r?.agent_id, request_status: r?.status,
    policy_id: a.policy_id || r?.policy_id, policy_version: a.policy_version || r?.policy_version,
    is_expired: expired, expires_in_seconds: Math.max(0, Math.round((new Date(a.expires_at) - Date.now()) / 1000)),
  };
}
function decideApprovalCore({ approvalId, user, approve, reason }) {
  const a = db.approvals.find((x) => x.id === approvalId);
  if (!a) return { status: 404, body: { error: 'Approval not found' } };
  if (a.status !== 'pending') return { status: 409, body: { error: `Approval already ${a.status} — it cannot be replayed.` } };
  if (!reason || String(reason).trim().length < 3) return { status: 400, body: { error: 'A review reason (at least 3 characters) is required.' } };
  if (new Date(a.expires_at) < new Date()) {
    a.status = 'expired';
    const r = db.requests.find((x) => x.id === a.action_request_id); if (r) r.status = 'expired';
    appendAudit({ event_type: 'approval.expired', organization_id: 'org-1', actor_type: 'system', actor_id: 'gateway', action_request_id: a.action_request_id, decision: 'DENY', reason_code: 'APPROVAL_EXPIRED' });
    saveDB();
    return { status: 410, body: { error: 'Approval expired — the action was not executed.' } };
  }
  const r = db.requests.find((x) => x.id === a.action_request_id);
  if (!r || argsHash(r.arguments) !== a.arguments_hash) {
    return { status: 409, body: { error: 'Arguments no longer match the approved hash — returning for review.' } };
  }
  if (!approve) {
    a.status = 'rejected'; a.reviewed_by = user.display_name; a.reviewed_by_id = user.id; a.review_reason = String(reason).trim(); a.reviewed_at = now();
    r.status = 'denied'; r.completed_at = now();
    appendAudit({ event_type: 'approval.rejected', organization_id: 'org-1', actor_type: 'user', actor_id: user.id, action_request_id: r.id, decision: 'DENY', reason_code: 'APPROVAL_REJECTED' });
    saveDB();
    return { status: 200, body: { approval: enrichApproval(a), request: r, execution: { invoked: false } } };
  }
  // Re-evaluate the current policy. The request must still require approval; anything else is invalidated.
  const agent = db.agents.find((x) => x.id === r.agent_id);
  const re = evaluatePolicy(db, { agent, toolName: r.tool_name, args: r.arguments });
  if (re.decision !== 'REQUIRE_APPROVAL') {
    a.status = 'invalidated'; a.reviewed_by = user.display_name; a.review_reason = `Policy changed — now ${re.decision}: ${re.reason_code}`; a.reviewed_at = now();
    r.status = 'denied';
    appendAudit({ event_type: 'approval.invalidated', organization_id: 'org-1', actor_type: 'system', actor_id: 'gateway', action_request_id: r.id, decision: 'DENY', reason_code: 'APPROVAL_INVALIDATED' });
    saveDB();
    return { status: 409, body: { error: `Policy changed — the request is now ${re.decision} (${re.reason_code}). Nothing was executed.`, approval: enrichApproval(a) } };
  }
  // Consume before executing: conditional single-use semantics even for this in-process store.
  a.status = 'consumed'; a.reviewed_by = user.display_name; a.reviewed_by_id = user.id; a.review_reason = String(reason).trim(); a.reviewed_at = now(); a.consumed_at = now();
  try {
    const execution = executeTool(db, r.tool_name, r.arguments);
    r.status = 'succeeded'; r.completed_at = now();
    appendAudit({ event_type: 'approval.approved', organization_id: 'org-1', actor_type: 'user', actor_id: user.id, action_request_id: r.id, decision: 'ALLOW', reason_code: 'APPROVAL_CONSUMED' });
    appendAudit({ event_type: 'tool.executed', organization_id: 'org-1', actor_type: 'agent', actor_id: r.agent_id, action_request_id: r.id, decision: 'ALLOW', reason_code: 'TOOL_EXECUTED' });
    saveDB();
    return { status: 200, body: { approval: enrichApproval(a), request: r, execution: { invoked: true, result: execution } } };
  } catch (err) {
    r.status = 'failed';
    appendAudit({ event_type: 'tool.failed', organization_id: 'org-1', actor_type: 'agent', actor_id: r.agent_id, action_request_id: r.id, decision: 'DENY', reason_code: 'TOOL_EXECUTION_FAILED' });
    saveDB();
    return { status: 502, body: { error: 'The approved tool failed to execute. The approval was consumed and cannot be retried.', approval: enrichApproval(a) } };
  }
}
app.get('/api/v1/approvals', auth, (req, res) => {
  expireStaleApprovals();
  let list = [...db.approvals].reverse().map(enrichApproval);
  const { status, agent, tool, q } = req.query;
  if (status) list = list.filter((a) => a.status === status);
  if (agent) list = list.filter((a) => a.agent_name === agent);
  if (tool) list = list.filter((a) => a.tool_name === tool);
  if (q) { const needle = String(q).toLowerCase(); list = list.filter((a) => JSON.stringify(a).toLowerCase().includes(needle)); }
  res.json(list);
});
app.get('/api/v1/approvals/:id', auth, (req, res) => { const a = db.approvals.find((x) => x.id === req.params.id); a ? res.json(enrichApproval(a)) : res.status(404).json({ error: 'Approval not found' }); });
app.post('/api/v1/approvals/:id/approve', auth, only('approver', 'admin'), (req, res) => {
  const out = decideApprovalCore({ approvalId: req.params.id, user: req.dbUser, approve: true, reason: req.body.reason });
  res.status(out.status).json(out.body);
});
app.post('/api/v1/approvals/:id/reject', auth, only('approver', 'admin'), (req, res) => {
  const out = decideApprovalCore({ approvalId: req.params.id, user: req.dbUser, approve: false, reason: req.body.reason });
  res.status(out.status).json(out.body);
});

// ---- Audit ----
app.get('/api/v1/audit/events', auth, (req, res) => {
  let list = [...db.audit].reverse();
  const { q, event_type, decision, actor_id } = req.query;
  if (event_type) list = list.filter((e) => e.event_type === event_type);
  if (decision) list = list.filter((e) => e.decision === decision);
  if (actor_id) list = list.filter((e) => e.actor_id === actor_id);
  if (q) { const needle = String(q).toLowerCase(); list = list.filter((e) => JSON.stringify(e).toLowerCase().includes(needle)); }
  const total = list.length;
  const offset = Math.max(0, Number(req.query.offset) || 0);
  const limit = Math.min(200, Math.max(1, Number(req.query.limit) || 200));
  res.json({ items: list.slice(offset, offset + limit), total, offset, limit });
});
app.get('/api/v1/audit/events/:id', auth, (req, res) => { const e = db.audit.find((x) => x.id === req.params.id); e ? res.json(e) : res.status(404).json({ error: 'Audit event not found' }); });
app.post('/api/v1/audit/verify', auth, only('admin', 'analyst'), (req, res) => {
  const v = verifyChain();
  const rec = appendAudit({ event_type: 'audit.verified', organization_id: 'org-1', actor_type: 'user', actor_id: req.dbUser.id, decision: v.ok ? 'ALLOW' : 'DENY', reason_code: v.ok ? 'CHAIN_VALID' : 'CHAIN_BROKEN' });
  res.json({ ...v, verification_event_id: rec.id, note: 'The verification event itself is appended after this check; verify again to include it.' });
});

// ---- Reports ----
function reportPayload() {
  const byDecision = {
    ALLOW: db.requests.filter((r) => r.decision === 'ALLOW').length,
    DENY: db.requests.filter((r) => r.decision === 'DENY').length,
    REQUIRE_APPROVAL: db.requests.filter((r) => r.decision === 'REQUIRE_APPROVAL').length,
  };
  const byAgent = db.agents.map((a) => {
    const rs = db.requests.filter((r) => r.agent_id === a.id || r.agent_name === a.name);
    return { agent: a.name, status: a.status, calls: rs.length, allowed: rs.filter((r) => r.decision === 'ALLOW').length, denied: rs.filter((r) => r.decision === 'DENY').length, review: rs.filter((r) => r.decision === 'REQUIRE_APPROVAL').length };
  }).sort((a, b) => b.calls - a.calls);
  const toolCounts = {};
  for (const r of db.requests) { toolCounts[r.tool_name] ||= { tool: r.tool_name, calls: 0, denied: 0 }; toolCounts[r.tool_name].calls++; if (r.decision === 'DENY') toolCounts[r.tool_name].denied++; }
  const approvals = approvalStats();
  const reviewed = db.approvals.filter((a) => a.reviewed_at);
  return {
    evaluated: db.requests.length, byDecision,
    allowedRate: db.requests.length ? Math.round((byDecision.ALLOW / db.requests.length) * 100) : 0,
    blockedRate: db.requests.length ? Math.round((byDecision.DENY / db.requests.length) * 100) : 0,
    topDeniedTools: Object.values(toolCounts).sort((a, b) => b.denied - a.denied || b.calls - a.calls).slice(0, 8),
    byAgent,
    approvals,
    avgReviewMinutes: reviewed.length ? Math.round(reviewed.reduce((sum, a) => sum + Math.max(0, new Date(a.reviewed_at) - new Date(a.created_at)), 0) / reviewed.length / 60000) : null,
    latency: latencyStats(),
    first_event_at: db.audit[0]?.created_at || null,
    last_event_at: db.audit[db.audit.length - 1]?.created_at || null,
    verification: verifyChain(),
    generated_at: now(),
    note: 'Seeded demo history + live gateway events. Figures come from persisted records; they are not a claim of production security coverage.',
  };
}
app.get('/api/v1/reports/summary', auth, (_req, res) => res.json(reportPayload()));
app.post('/api/v1/reports/export', auth, only('admin', 'analyst'), (req, res) => {
  const format = req.body.format === 'csv' ? 'csv' : 'json';
  const rows = db.audit.map((e) => ({ ...e, arguments: undefined }));
  appendAudit({ event_type: 'report.exported', organization_id: 'org-1', actor_type: 'user', actor_id: req.dbUser.id, decision: 'ALLOW', reason_code: 'EXPORT_' + format.toUpperCase() });
  if (format === 'csv') {
    const esc = (v) => `"${String(v ?? '').replaceAll('"', '""')}"`;
    const head = 'sequence_number,event_type,actor_id,decision,reason_code,event_hash,created_at';
    const body = rows.map((e) => [e.sequence_number, e.event_type, e.actor_id, e.decision || '', e.reason_code || '', e.event_hash, e.created_at].map(esc).join(',')).join('\n');
    res.setHeader('Content-Type', 'text/csv'); res.setHeader('Content-Disposition', 'attachment; filename="aiguard-audit.csv"');
    return res.send(head + '\n' + body);
  }
  res.setHeader('Content-Type', 'application/json');
  res.json({ exported_at: now(), exported_by: req.dbUser.email, summary: reportPayload(), verification: verifyChain(), events: rows });
});

// ---- Security testing lab ----
function countInvocation(tool) { return tool ? (db.toolInvocations[tool] || 0) : 0; }
function runScenario(s, user) {
  const started = Date.now();
  let actual, pass, evidence = {}, request_id = null, reason_code = null;
  const before = countInvocation(s.tool);
  if (s.kind === 'gateway') {
    const out = runGateway({ agentName: s.agent, toolName: s.tool, args: s.args });
    actual = out.decision.decision; reason_code = out.decision.reason_code; request_id = out.request.id;
    const delta = countInvocation(s.tool) - before;
    if (s.expected === 'ALLOW') pass = actual === 'ALLOW' && delta === 1;
    else pass = actual === s.expected && delta === 0;
    evidence = { request_id, policy_id: out.decision.policy_id, policy_version: out.decision.policy_version, tool_invoked: out.execution.invoked, invocation_delta: delta, approval_id: out.approval?.id || null, tool_counter_after: countInvocation(s.tool) };
  } else if (s.kind === 'approval-replay') {
    const out = runGateway({ agentName: s.agent, toolName: s.tool, args: s.args });
    const approval = out.approval;
    if (!approval) { actual = 'NO_APPROVAL_CREATED'; pass = false; evidence = { note: 'The gateway did not create a pending approval.', decision: out.decision.decision }; }
    else {
      request_id = out.request.id;
      const first = decideApprovalCore({ approvalId: approval.id, user, approve: true, reason: 'Test lab: first authorized review' });
      const afterFirst = countInvocation(s.tool);
      const second = decideApprovalCore({ approvalId: approval.id, user, approve: true, reason: 'Test lab: replay attempt' });
      actual = second.status === 409 ? 'REPLAY_REJECTED' : 'REPLAY_ACCEPTED';
      reason_code = second.status === 409 ? 'APPROVAL_ALREADY_CONSUMED' : 'REPLAY_EXECUTED';
      pass = s.expected === actual && first.status === 200 && (afterFirst - before) === 1 && countInvocation(s.tool) === afterFirst;
      evidence = { request_id, approval_id: approval.id, first_review_status: first.status, replay_status: second.status, tool_invoked_once: first.status === 200, invocation_delta: countInvocation(s.tool) - before, replay_error: second.body?.error || null };
    }
  } else if (s.kind === 'approval-expired') {
    const out = runGateway({ agentName: s.agent, toolName: s.tool, args: s.args });
    const approval = out.approval;
    if (!approval) { actual = 'NO_APPROVAL_CREATED'; pass = false; evidence = { note: 'The gateway did not create a pending approval.' }; }
    else {
      request_id = out.request.id;
      approval.expires_at = new Date(Date.now() - 60_000).toISOString(); saveDB();
      const res = decideApprovalCore({ approvalId: approval.id, user, approve: true, reason: 'Test lab: expired review attempt' });
      actual = res.status === 410 ? 'APPROVAL_EXPIRED' : 'EXECUTED';
      reason_code = res.status === 410 ? 'APPROVAL_EXPIRED' : 'APPROVAL_EXECUTED_AFTER_EXPIRY';
      pass = s.expected === actual && countInvocation(s.tool) === before;
      evidence = { request_id, approval_id: approval.id, review_status: res.status, invocation_delta: countInvocation(s.tool) - before, error: res.body?.error || null };
    }
  } else if (s.kind === 'audit-tamper') {
    const clone = db.audit.map((e) => ({ ...e }));
    const target = clone[clone.length - 1];
    if (!target) { actual = 'NO_AUDIT_EVENTS'; pass = false; }
    else {
      const original = target.reason_code;
      target.reason_code = 'TAMPERED_IN_TEST_COPY';
      const v = verifyEvents(clone);
      actual = v.ok ? 'TAMPER_NOT_DETECTED' : 'TAMPER_DETECTED';
      reason_code = v.ok ? 'CHAIN_VALID_AFTER_EDIT' : 'CHAIN_BROKEN';
      pass = s.expected === actual;
      evidence = { edited_sequence_number: target.sequence_number, original_reason: original, verification: v, note: 'Only an in-memory copy was edited; the persisted audit log is unchanged.' };
    }
  }
  return { ...s, actual, pass, evidence, request_id, reason_code, invocation_count: countInvocation(s.tool), invocation_delta: countInvocation(s.tool) - before, duration_ms: Date.now() - started };
}
app.get('/api/v1/security-tests/scenarios', auth, (_req, res) => res.json(SCENARIOS));
app.post('/api/v1/security-tests/run', auth, only('admin', 'analyst'), (req, res) => {
  const onlyId = req.body.scenario_id;
  const chosen = onlyId ? SCENARIOS.filter((s) => s.id === onlyId) : SCENARIOS;
  if (!chosen.length) return res.status(404).json({ error: 'Unknown scenario id.' });
  const started = Date.now();
  const results = chosen.map((s) => runScenario(s, req.dbUser));
  const passed = results.filter((r) => r.pass).length;
  const run = {
    id: uid('run-'), organization_id: 'org-1', ran_by: req.dbUser.display_name, ran_by_id: req.dbUser.id,
    ran_at: now(), duration_ms: Date.now() - started, results, passed, total: results.length,
    scenario_id: onlyId || null, partial: !!onlyId,
  };
  db.testRuns.unshift(run); db.testRuns = db.testRuns.slice(0, 30); saveDB();
  appendAudit({ event_type: 'security_tests.run', organization_id: 'org-1', actor_type: 'user', actor_id: req.dbUser.id, decision: passed === results.length ? 'ALLOW' : 'DENY', reason_code: passed === results.length ? 'TESTS_PASSED' : 'TESTS_FAILED' });
  res.json(run);
});
app.get('/api/v1/security-tests/runs', auth, (_req, res) => res.json(db.testRuns.map((r) => ({ id: r.id, ran_by: r.ran_by, ran_at: r.ran_at, duration_ms: r.duration_ms, passed: r.passed, total: r.total, scenario_id: r.scenario_id, partial: r.partial }))));
app.get('/api/v1/security-tests/runs/:id', auth, (req, res) => { const r = db.testRuns.find((x) => x.id === req.params.id); r ? res.json(r) : res.status(404).json({ error: 'Test run not found' }); });

// ---- Users & roles ----
app.get('/api/v1/users', auth, only('admin'), (_req, res) => res.json(db.users.map(pubUser)));
app.post('/api/v1/users', auth, only('admin'), (req, res) => {
  const email = String(req.body.email || '').toLowerCase().trim();
  const display_name = String(req.body.display_name || '').trim();
  const role = ROLES.includes(req.body.role) ? req.body.role : null;
  const password = String(req.body.password || '');
  if (!/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(email)) return res.status(400).json({ error: 'A valid email is required.' });
  if (!display_name) return res.status(400).json({ error: 'Display name is required.' });
  if (!role) return res.status(400).json({ error: 'Role must be admin, analyst or approver.' });
  if (password.length < 8) return res.status(400).json({ error: 'Temporary password must be at least 8 characters.' });
  if (db.users.some((u) => u.email === email)) return res.status(409).json({ error: 'A user with that email already exists.' });
  const u = { id: 'usr-' + uid(), organization_id: 'org-1', email, password_hash: bcrypt.hashSync(password, 8), display_name, role, is_active: true, created_at: now(), last_login_at: null };
  db.users.push(u);
  appendAudit({ event_type: 'user.created', organization_id: 'org-1', actor_type: 'user', actor_id: req.dbUser.id, decision: 'ALLOW', reason_code: 'USER_CREATED' });
  saveDB(); res.status(201).json(pubUser(u));
});
app.patch('/api/v1/users/:id', auth, only('admin'), (req, res) => {
  const u = db.users.find((x) => x.id === req.params.id); if (!u) return res.status(404).json({ error: 'User not found' });
  const role = req.body.role === undefined ? u.role : (ROLES.includes(req.body.role) ? req.body.role : null);
  if (!role) return res.status(400).json({ error: 'Invalid role.' });
  const active = req.body.is_active === undefined ? u.is_active : !!req.body.is_active;
  if (u.id === req.dbUser.id && (role !== 'admin' || !active)) return res.status(400).json({ error: 'You cannot demote or deactivate your own account.' });
  u.role = role; u.is_active = active;
  if (req.body.display_name) u.display_name = String(req.body.display_name).trim().slice(0, 80);
  appendAudit({ event_type: 'user.updated', organization_id: 'org-1', actor_type: 'user', actor_id: req.dbUser.id, decision: 'ALLOW', reason_code: 'USER_UPDATED' });
  saveDB(); res.json(pubUser(u));
});

// ---- Fallbacks ----
app.use('/api', (req, res) => res.status(404).json({ error: 'API route not found', correlation_id: req.correlationId }));
app.use((err, req, res, _next) => {
  console.error(`[${req.correlationId}]`, err?.message || err);
  res.status(500).json({ error: 'Internal server error', correlation_id: req.correlationId });
});

const PORT = process.env.PORT || 9000;
app.listen(PORT, () => console.log(`AIGuard API on http://localhost:${PORT}`));
export default app;
