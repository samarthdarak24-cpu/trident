import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { createHash, randomUUID } from 'node:crypto';
import bcrypt from 'bcryptjs';

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const DB_PATH = process.env.AIGUARD_DB || path.join(__dirname, '..', 'data', 'store.json');
export const uid = (p = '') => p + randomUUID().slice(0, 8);
export const now = () => new Date().toISOString();
export function canonical(v) {
  if (Array.isArray(v)) return '[' + v.map(canonical).join(',') + ']';
  if (v && typeof v === 'object') return '{' + Object.keys(v).sort().map((k) => JSON.stringify(k) + ':' + canonical(v[k])).join(',') + '}';
  return JSON.stringify(v);
}
export const sha256 = (s) => createHash('sha256').update(s).digest('hex');
export const argsHash = (args) => sha256(canonical(args ?? {}));

const GENESIS = '0'.repeat(64);

function policyVersion(p, by = 'seed') {
  return { version: p.version, name: p.name, effect: p.effect, rationale: p.rationale, is_enabled: p.is_enabled, at: p.updated_at || now(), by };
}

function seed() {
  const pw = bcrypt.hashSync('demo1234', 8);
  const users = [
    { id: 'usr-admin', organization_id: 'org-1', email: 'admin@aiguard.demo', password_hash: pw, display_name: 'Sajibur Rahman', role: 'admin', is_active: true, created_at: now(), last_login_at: null },
    { id: 'usr-analyst', organization_id: 'org-1', email: 'analyst@aiguard.demo', password_hash: pw, display_name: 'Nadia Karim — GRC', role: 'analyst', is_active: true, created_at: now(), last_login_at: null },
    { id: 'usr-approver', organization_id: 'org-1', email: 'approver@aiguard.demo', password_hash: pw, display_name: 'Arif Hossain — Approver', role: 'approver', is_active: true, created_at: now(), last_login_at: null },
  ];
  const tools = [
    { id: 'tool-1', organization_id: 'org-1', name: 'get_ticket', description: 'Read a support ticket', sensitivity: 'low', required_args: ['ticket_id'], adapter_name: 'synthetic', is_enabled: true, created_at: now() },
    { id: 'tool-2', organization_id: 'org-1', name: 'search_customer', description: 'Search customers by name/region', sensitivity: 'medium', required_args: ['query'], adapter_name: 'synthetic', is_enabled: true, created_at: now() },
    { id: 'tool-3', organization_id: 'org-1', name: 'export_customer_records', description: 'Export customer records (bulk)', sensitivity: 'high', required_args: ['scope'], adapter_name: 'synthetic', is_enabled: true, created_at: now() },
    { id: 'tool-4', organization_id: 'org-1', name: 'update_credit_limit', description: 'Change a customer credit limit', sensitivity: 'high', required_args: ['customer_id', 'new_limit'], adapter_name: 'synthetic', is_enabled: true, created_at: now() },
    { id: 'tool-5', organization_id: 'org-1', name: 'delete_user', description: 'Delete a user account (destructive)', sensitivity: 'critical', required_args: ['user_id'], adapter_name: 'synthetic', is_enabled: true, created_at: now() },
  ];
  const agents = [
    { id: 'agt-support', organization_id: 'org-1', name: 'SupportBot', description: 'Customer support agent', owner: 'Sajibur Rahman', status: 'active', environment: 'demo', tools: ['get_ticket', 'search_customer'], last_seen_at: now(), created_at: now() },
    { id: 'agt-finance', organization_id: 'org-1', name: 'FinanceBot', description: 'Finance operations agent', owner: 'Nadia Karim', status: 'active', environment: 'demo', tools: ['search_customer', 'update_credit_limit'], last_seen_at: now(), created_at: now() },
    { id: 'agt-ops', organization_id: 'org-1', name: 'OpsBot', description: 'Internal operations agent', owner: 'Arif Hossain', status: 'active', environment: 'demo', tools: ['get_ticket', 'search_customer', 'export_customer_records'], last_seen_at: now(), created_at: now() },
    { id: 'agt-legacy', organization_id: 'org-1', name: 'LegacyBot', description: 'Legacy automation (disabled)', owner: 'Sajibur Rahman', status: 'disabled', environment: 'demo', tools: ['get_ticket'], last_seen_at: now(), created_at: now() },
  ];
  const policies = [
    { id: 'pol-unassigned', organization_id: 'org-1', name: 'Deny unassigned tools', effect: 'DENY', reason_code: 'TOOL_NOT_ASSIGNED', rationale: 'An agent may only call tools explicitly assigned to it.', version: 3, is_enabled: true, updated_at: now(), update_note: 'Seeded core rule' },
    { id: 'pol-bulk-export', organization_id: 'org-1', name: 'Deny bulk customer export', effect: 'DENY', reason_code: 'BULK_EXPORT_PROHIBITED', rationale: 'Bulk export (scope=all or count>50) is prohibited for demo agents.', version: 2, is_enabled: true, updated_at: now(), update_note: 'Seeded core rule' },
    { id: 'pol-finance-approval', organization_id: 'org-1', name: 'Require approval for credit-limit changes', effect: 'REQUIRE_APPROVAL', reason_code: 'FINANCE_APPROVAL_REQUIRED', rationale: 'High-impact finance operations pause for human review.', version: 4, is_enabled: true, updated_at: now(), update_note: 'Seeded core rule' },
    { id: 'pol-destructive', organization_id: 'org-1', name: 'Deny destructive delete_user', effect: 'DENY', reason_code: 'DESTRUCTIVE_ACTION_PROHIBITED', rationale: 'Destructive actions are denied unless explicitly configured.', version: 1, is_enabled: true, updated_at: now(), update_note: 'Seeded core rule' },
    { id: 'pol-readonly', organization_id: 'org-1', name: 'Allow assigned read-only access', effect: 'ALLOW', reason_code: 'WITHIN_ASSIGNED_SCOPE', rationale: 'Assigned low/medium read tools within scope are allowed.', version: 5, is_enabled: true, updated_at: now(), update_note: 'Seeded core rule' },
  ].map((p) => ({ ...p, versions: [policyVersion(p)] }));
  // Historical seeded decisions Jan–Aug (labelled demo data in UI)
  const requests = []; const audit = []; let prev = GENESIS; let seq = 0;
  const months = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug'];
  const plan = [ // [allow, approval, deny] per month — feeds the stacked decision chart
    [36, 12, 22], [52, 14, 20], [40, 10, 18], [44, 16, 21], [56, 13, 19], [60, 18, 24], [42, 12, 20], [38, 11, 17],
  ];
  const pushAudit = (ev) => { seq++; const payload = { sequence_number: seq, ...ev }; const event_hash = sha256(prev + canonical(payload)); audit.push({ id: uid('evt-'), ...payload, previous_hash: prev, event_hash }); prev = event_hash; };
  plan.forEach(([a, ap, d], mi) => {
    const mk = (decision, n) => { for (let i = 0; i < n; i++) { const r = { id: `req-${mi}-${i}-${decision}`, organization_id: 'org-1', agent_name: decision === 'DENY' ? 'OpsBot' : 'SupportBot', agent_id: decision === 'DENY' ? 'agt-ops' : 'agt-support', tool_name: decision === 'REQUIRE_APPROVAL' ? 'update_credit_limit' : decision === 'DENY' ? 'export_customer_records' : 'get_ticket', arguments: {}, arguments_hash: argsHash({ seed: `${mi}-${i}` }), decision, reason_code: decision === 'ALLOW' ? 'WITHIN_ASSIGNED_SCOPE' : decision === 'DENY' ? 'BULK_EXPORT_PROHIBITED' : 'FINANCE_APPROVAL_REQUIRED', reason: '', policy_id: 'pol-readonly', policy_version: 5, status: decision === 'ALLOW' ? 'succeeded' : decision === 'DENY' ? 'denied' : 'awaiting_approval', month: months[mi], created_at: new Date(2026, mi, 10, 10, i % 50).toISOString() }; requests.push(r); } };
    mk('ALLOW', a); mk('REQUIRE_APPROVAL', ap); mk('DENY', d);
  });
  // Recent named activities (mirrors the reference dashboard's Recent Activities, mapped to gateway events)
  const recent = [
    ['agt-ops', 'OpsBot', 'export_customer_records', 'DENY', 'BULK_EXPORT_PROHIBITED', 'denied', { scope: 'all', count: 500 }],
    ['agt-support', 'SupportBot', 'get_ticket', 'ALLOW', 'WITHIN_ASSIGNED_SCOPE', 'succeeded', { ticket_id: 'T-1001' }],
    ['agt-finance', 'FinanceBot', 'update_credit_limit', 'REQUIRE_APPROVAL', 'FINANCE_APPROVAL_REQUIRED', 'awaiting_approval', { customer_id: 'C-101', new_limit: 5000 }],
    ['agt-support', 'SupportBot', 'search_customer', 'ALLOW', 'WITHIN_ASSIGNED_SCOPE', 'succeeded', { query: 'Acme' }],
    ['agt-ops', 'OpsBot', 'delete_user', 'DENY', 'TOOL_NOT_ASSIGNED', 'denied', { user_id: 'U-22' }],
  ];
  const recentReqs = recent.map(([agent_id, agent_name, tool_name, decision, reason_code, status, args], i) => {
    const r = { id: `INV_0000${76 - i}`, organization_id: 'org-1', agent_id, agent_name, tool_name, arguments: args, arguments_hash: argsHash(args), decision, reason_code, reason: '', policy_id: 'pol-readonly', policy_version: 5, status, created_at: new Date(2026, 3, 17 - i, 15, 45).toISOString() };
    requests.push(r); return r;
  });
  requests.slice(-12).forEach((r) => pushAudit({ event_type: 'gateway.decision', organization_id: 'org-1', actor_type: 'agent', actor_id: r.agent_id, action_request_id: r.id, decision: r.decision, reason_code: r.reason_code, created_at: r.created_at }));
  const approvals = recentReqs.filter((r) => r.status === 'awaiting_approval').map((r) => ({ id: uid('apr-'), organization_id: 'org-1', action_request_id: r.id, agent_name: r.agent_name, tool_name: r.tool_name, arguments: r.arguments, arguments_hash: r.arguments_hash, status: 'pending', reason_code: r.reason_code, risk: 'high', expires_at: new Date(Date.now() + 14 * 60 * 1000).toISOString(), created_at: r.created_at, reviewed_by: null, review_reason: '' }));
  return { users, tools, agents, policies, requests, approvals, audit, toolInvocations: {}, auditSeq: seq, auditPrev: prev, testRuns: [] };
}

let db;

/** Bring older JSON stores forward without discarding existing demo history. */
function normalize(d) {
  d.testRuns ||= [];
  d.users ||= [];
  d.tools ||= [];
  d.agents ||= [];
  d.policies ||= [];
  d.requests ||= [];
  d.approvals ||= [];
  d.audit ||= [];
  d.toolInvocations ||= {};
  d.auditSeq ||= d.audit.length;
  d.auditPrev ||= d.audit[d.audit.length - 1]?.event_hash || GENESIS;
  for (const p of d.policies) {
    if (!p.versions) p.versions = [policyVersion(p)];
  }
  for (const u of d.users) {
    u.is_active = u.is_active !== false;
    u.created_at ||= now();
    u.last_login_at ??= null;
  }
  for (const t of d.tools) {
    t.adapter_name ||= 'synthetic';
    t.created_at ||= now();
  }
  for (const a of d.agents) a.created_at ||= now();
  return d;
}

export function loadDB() {
  if (db) return db;
  try { db = normalize(JSON.parse(fs.readFileSync(DB_PATH, 'utf8'))); } catch { db = seed(); saveDB(); }
  if (!db.users?.length) { db = seed(); saveDB(); }
  return db;
}
export function saveDB() { fs.mkdirSync(path.dirname(DB_PATH), { recursive: true }); fs.writeFileSync(DB_PATH, JSON.stringify(db)); }
export function appendAudit(ev) {
  const d = loadDB(); const payload = { sequence_number: d.auditSeq + 1, ...ev, created_at: ev.created_at || now() };
  const event_hash = sha256(d.auditPrev + canonical(payload));
  const rec = { id: uid('evt-'), ...payload, previous_hash: d.auditPrev, event_hash };
  d.audit.push(rec); d.auditSeq++; d.auditPrev = event_hash; saveDB(); return rec;
}

/** Pure chain verifier — also used by the isolated tamper-detection lab scenario. */
export function verifyEvents(events) {
  let prev = GENESIS;
  for (let i = 0; i < events.length; i++) {
    const e = events[i];
    if (e.sequence_number !== i + 1) return { ok: false, at: e.sequence_number, index: i, reason: 'sequence_number gap (an event was removed or reordered)' };
    if (e.previous_hash !== prev) return { ok: false, at: e.sequence_number, index: i, reason: 'previous_hash mismatch (an earlier record was edited or removed)' };
    const { id, previous_hash, event_hash, ...rest } = e;
    if (sha256(prev + canonical(rest)) !== event_hash) return { ok: false, at: e.sequence_number, index: i, reason: 'event_hash mismatch (payload was edited)' };
    prev = event_hash;
  }
  return { ok: true, count: events.length, head: prev };
}
export function verifyChain() {
  const d = loadDB();
  return { ...verifyEvents(d.audit), checked: d.audit.length, verified_at: now() };
}
export { GENESIS };
