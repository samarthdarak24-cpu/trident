import { test, before, after } from 'node:test';
import assert from 'node:assert';
import { spawn } from 'node:child_process';
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';

const PORT = 5057; const base = `http://127.0.0.1:${PORT}/api/v1`;
let proc, adminCookie, approverCookie, analystCookie;
const tmpDb = path.join(os.tmpdir(), `aiguard-test-${Date.now()}.json`);
async function call(p, { method = 'GET', body, cookie } = {}) {
  const r = await fetch(base + p, { method, headers: { 'Content-Type': 'application/json', ...(cookie ? { Cookie: cookie } : {}) }, body: body ? JSON.stringify(body) : undefined });
  const text = await r.text(); let j; try { j = JSON.parse(text); } catch { j = text; }
  return { status: r.status, body: j, cookie: (r.headers.get('set-cookie') || '').split(';')[0] };
}
before(async () => {
  proc = spawn(process.execPath, ['src/index.js'], { cwd: path.resolve(import.meta.dirname, '..'), env: { ...process.env, PORT: String(PORT), AIGUARD_DB: tmpDb }, stdio: 'inherit' });
  for (let i = 0; i < 40; i++) { try { const r = await fetch(base + '/system/health'); if (r.ok) break; } catch {} await new Promise((s) => setTimeout(s, 250)); }
  adminCookie = (await call('/auth/demo-login', { method: 'POST', body: { role: 'admin' } })).cookie;
  approverCookie = (await call('/auth/demo-login', { method: 'POST', body: { role: 'approver' } })).cookie;
  analystCookie = (await call('/auth/demo-login', { method: 'POST', body: { role: 'analyst' } })).cookie;
});
after(() => { proc?.kill(); try { fs.unlinkSync(tmpDb); } catch {} });

test('unauthenticated protected route is 401', async () => { assert.equal((await call('/dashboard/summary')).status, 401); });

test('ALLOW executes tool once; DENY leaves counter unchanged', async () => {
  const h1 = (await call('/system/health')).body.tools.get_ticket || 0;
  const ok = await call('/gateway/execute', { method: 'POST', cookie: adminCookie, body: { agent: 'SupportBot', tool: 'get_ticket', args: { ticket_id: 'T-9' } } });
  assert.equal(ok.body.decision.decision, 'ALLOW'); assert.equal(ok.body.execution.invoked, true);
  const deny = await call('/gateway/execute', { method: 'POST', cookie: adminCookie, body: { agent: 'OpsBot', tool: 'export_customer_records', args: { scope: 'all', count: 500 } } });
  assert.equal(deny.body.decision.decision, 'DENY'); assert.equal(deny.body.execution.invoked, false);
  const inv = (await call('/system/health')).body.tools;
  assert.equal(inv.get_ticket, h1 + 1); assert.equal(inv.export_customer_records || 0, 0);
});

test('REQUIRE_APPROVAL pauses, approve executes once, replay rejected', async () => {
  const r = await call('/gateway/execute', { method: 'POST', cookie: adminCookie, body: { agent: 'FinanceBot', tool: 'update_credit_limit', args: { customer_id: 'C-1', new_limit: 9000 } } });
  assert.equal(r.body.decision.decision, 'REQUIRE_APPROVAL'); assert.equal(r.body.execution.invoked, false);
  const id = r.body.approval.id;
  const a1 = await call(`/approvals/${id}/approve`, { method: 'POST', cookie: approverCookie, body: { reason: 'verified' } });
  assert.equal(a1.body.execution.invoked, true); assert.equal(a1.body.approval.status, 'consumed');
  const again = await call(`/approvals/${id}/approve`, { method: 'POST', cookie: approverCookie, body: {} });
  assert.equal(again.status, 409);
});

test('RBAC: analyst cannot approve or change policies', async () => {
  const p = await call('/policies/pol-bulk-export', { method: 'PATCH', cookie: analystCookie, body: { is_enabled: false } });
  assert.equal(p.status, 403);
  const list = await call('/approvals', { cookie: analystCookie }); const pend = list.body.find((a) => a.status === 'pending');
  if (pend) assert.equal((await call(`/approvals/${pend.id}/reject`, { method: 'POST', cookie: analystCookie, body: {} })).status, 403);
});

test('health reports a fail-closed policy probe and live counts', async () => {
  const h = await call('/system/health');
  assert.equal(h.status, 200);
  assert.equal(h.body.status, 'ok');
  assert.equal(h.body.checks.policy_engine, 'healthy');
  assert.ok(h.body.counts.agents >= 4);
  assert.ok(h.body.counts.auditEvents > 0);
});

test('RBAC: only admin executes; analyst can dry-run; approver cannot execute', async () => {
  const body = { agent: 'SupportBot', tool: 'get_ticket', args: { ticket_id: 'T-RBAC' } };
  assert.equal((await call('/gateway/execute', { method: 'POST', cookie: analystCookie, body })).status, 403);
  assert.equal((await call('/gateway/execute', { method: 'POST', cookie: approverCookie, body })).status, 403);
  const dry = await call('/gateway/evaluate', { method: 'POST', cookie: analystCookie, body });
  assert.equal(dry.status, 200);
  assert.equal(dry.body.decision.decision, 'ALLOW');
  assert.equal(dry.body.tool_invoked, false);
});

test('idempotency key returns the original request and invokes once', async () => {
  const before = (await call('/system/health')).body.tools.get_ticket || 0;
  const key = `idem-${Date.now()}`;
  const body = { agent: 'SupportBot', tool: 'get_ticket', args: { ticket_id: 'T-IDEM' }, idempotency_key: key };
  const first = await call('/gateway/execute', { method: 'POST', cookie: adminCookie, body });
  const second = await call('/gateway/execute', { method: 'POST', cookie: adminCookie, body });
  assert.equal(first.body.execution.invoked, true);
  assert.equal(second.body.idempotent_replay, true);
  assert.equal(second.body.execution.invoked, false);
  assert.equal(second.body.request.id, first.body.request.id);
  assert.equal((await call('/system/health')).body.tools.get_ticket, before + 1);
});

test('tools: admin CRUD, analyst read-only, duplicate and invalid names rejected', async () => {
  assert.equal((await call('/tools', { cookie: analystCookie })).status, 200);
  assert.equal((await call('/tools', { method: 'POST', cookie: analystCookie, body: { name: 'analyst_tool' } })).status, 403);
  const name = `test_tool_${Date.now()}`;
  const created = await call('/tools', { method: 'POST', cookie: adminCookie, body: { name, description: 'Test-only tool', sensitivity: 'low', required_args: ['record_id'] } });
  assert.equal(created.status, 201);
  assert.equal(created.body.name, name);
  assert.deepEqual(created.body.required_args, ['record_id']);
  assert.equal((await call('/tools', { method: 'POST', cookie: adminCookie, body: { name } })).status, 409);
  assert.equal((await call('/tools', { method: 'POST', cookie: adminCookie, body: { name: 'Bad Name' } })).status, 400);
  const list = await call('/tools', { cookie: adminCookie });
  assert.ok(list.body.some((t) => t.name === name));
  const patched = await call(`/tools/${created.body.id}`, { method: 'PATCH', cookie: adminCookie, body: { is_enabled: false } });
  assert.equal(patched.status, 200);
  assert.equal(patched.body.is_enabled, false);
});

test('policies: custom drafts are versioned but do not drive enforcement', async () => {
  assert.equal((await call('/policies', { method: 'POST', cookie: analystCookie, body: { name: 'Nope' } })).status, 403);
  const name = `Test review rule ${Date.now()}`;
  const created = await call('/policies', { method: 'POST', cookie: adminCookie, body: { name, effect: 'REQUIRE_APPROVAL', reason_code: 'TEST_RULE', rationale: 'test only' } });
  assert.equal(created.status, 201);
  assert.equal(created.body.core_rule, false);
  assert.equal(created.body.version, 1);
  const patched = await call(`/policies/${created.body.id}`, { method: 'PATCH', cookie: adminCookie, body: { rationale: 'updated in test' } });
  assert.equal(patched.body.version, 2);
  const versions = await call(`/policies/${created.body.id}/versions`, { cookie: adminCookie });
  assert.equal(versions.body.current_version, 2);
  assert.ok(versions.body.versions.some((v) => v.version === 1));
  const testRun = await call(`/policies/${created.body.id}/test`, { method: 'POST', cookie: adminCookie, body: { agent: 'SupportBot', tool: 'get_ticket', args: { ticket_id: 'T-1' } } });
  assert.equal(testRun.status, 200);
  assert.equal(testRun.body.matches_this_policy, false);
  assert.match(testRun.body.note, /Custom drafts/);
  const rolled = await call(`/policies/${created.body.id}/rollback`, { method: 'POST', cookie: adminCookie, body: { version: 1 } });
  assert.equal(rolled.status, 200);
  assert.equal(rolled.body.version, 3);
  assert.match(rolled.body.update_note, /Rolled back to v1/);
});

test('approvals require a reason and cannot be replayed after rejection', async () => {
  const g = await call('/gateway/execute', { method: 'POST', cookie: adminCookie, body: { agent: 'FinanceBot', tool: 'update_credit_limit', args: { customer_id: 'C-TEST-REASON', new_limit: 4321 } } });
  assert.equal(g.body.decision.decision, 'REQUIRE_APPROVAL');
  const id = g.body.approval.id;
  assert.equal((await call(`/approvals/${id}/approve`, { method: 'POST', cookie: approverCookie, body: { reason: 'ok' } })).status, 400);
  assert.equal((await call(`/approvals/${id}/reject`, { method: 'POST', cookie: approverCookie, body: {} })).status, 400);
  const rejected = await call(`/approvals/${id}/reject`, { method: 'POST', cookie: approverCookie, body: { reason: 'Out of scope for this quarter' } });
  assert.equal(rejected.status, 200);
  assert.equal(rejected.body.approval.status, 'rejected');
  assert.equal(rejected.body.execution.invoked, false);
  assert.equal((await call(`/approvals/${id}/approve`, { method: 'POST', cookie: approverCookie, body: { reason: 'another try' } })).status, 409);
});

test('users: admin-only directory, create/login/role/disable, self-demotion blocked', async () => {
  assert.equal((await call('/users', { cookie: analystCookie })).status, 403);
  assert.equal((await call('/users', { cookie: approverCookie })).status, 403);
  const list = await call('/users', { cookie: adminCookie });
  assert.equal(list.status, 200);
  assert.ok(list.body.length >= 3);
  const me = await call('/auth/me', { cookie: adminCookie });
  assert.equal((await call(`/users/${me.body.user.id}`, { method: 'PATCH', cookie: adminCookie, body: { role: 'analyst' } })).status, 400);

  const email = `sam.${Date.now()}@example.test`;
  const created = await call('/users', { method: 'POST', cookie: adminCookie, body: { display_name: 'Sam Test', email, role: 'analyst', password: 'testpass123' } });
  assert.equal(created.status, 201);
  assert.equal(created.body.role, 'analyst');
  assert.equal(created.body.password_hash, undefined);
  assert.equal((await call('/users', { method: 'POST', cookie: adminCookie, body: { display_name: 'Sam Again', email, role: 'analyst', password: 'testpass123' } })).status, 409);
  const login = await call('/auth/login', { method: 'POST', body: { email, password: 'testpass123' } });
  assert.equal(login.status, 200);
  const promoted = await call(`/users/${created.body.id}`, { method: 'PATCH', cookie: adminCookie, body: { role: 'approver' } });
  assert.equal(promoted.status, 200);
  assert.equal(promoted.body.role, 'approver');
  assert.equal((await call(`/users/${created.body.id}`, { method: 'PATCH', cookie: adminCookie, body: { is_active: false } })).status, 200);
  assert.equal((await call('/auth/login', { method: 'POST', body: { email, password: 'testpass123' } })).status, 403);
});

test('security test lab: analyst runs a scenario, approver is blocked, evidence persists', async () => {
  assert.equal((await call('/security-tests/run', { method: 'POST', cookie: approverCookie, body: { scenario_id: 'sc-bulk-export' } })).status, 403);
  const run = await call('/security-tests/run', { method: 'POST', cookie: analystCookie, body: { scenario_id: 'sc-bulk-export' } });
  assert.equal(run.status, 200);
  assert.equal(run.body.partial, true);
  assert.equal(run.body.passed, 1);
  assert.equal(run.body.total, 1);
  assert.equal(run.body.results[0].expected, 'DENY');
  assert.equal(run.body.results[0].actual, 'DENY');
  assert.equal(run.body.results[0].invocation_delta, 0);
  const runs = await call('/security-tests/runs', { cookie: approverCookie });
  assert.ok(runs.body.some((r) => r.id === run.body.id));
  const detail = await call(`/security-tests/runs/${run.body.id}`, { cookie: approverCookie });
  assert.equal(detail.status, 200);
  assert.ok(Array.isArray(detail.body.results));
});

test('evidence export is admin/analyst only and returns CSV rows', async () => {
  assert.equal((await call('/reports/export', { method: 'POST', cookie: approverCookie, body: { format: 'csv' } })).status, 403);
  assert.equal((await call('/audit/verify', { method: 'POST', cookie: approverCookie })).status, 403);
  const csv = await call('/reports/export', { method: 'POST', cookie: analystCookie, body: { format: 'csv' } });
  assert.equal(csv.status, 200);
  assert.equal(typeof csv.body, 'string');
  assert.match(csv.body, /^sequence_number,event_type/);
  const json = await call('/reports/export', { method: 'POST', cookie: analystCookie, body: { format: 'json' } });
  assert.equal(json.status, 200);
  assert.ok(Array.isArray(json.body.events));
  assert.equal(json.body.verification.ok, true);
});

test('account self-service: profile update and password change', async () => {
  const email = `self.${Date.now()}@example.test`;
  const created = await call('/users', { method: 'POST', cookie: adminCookie, body: { display_name: 'Self Test', email, role: 'analyst', password: 'initialpass1' } });
  assert.equal(created.status, 201);
  const login = await call('/auth/login', { method: 'POST', body: { email, password: 'initialpass1' } });
  assert.equal(login.status, 200);
  const cookie = login.cookie;
  assert.equal((await call('/auth/profile', { method: 'PATCH', cookie, body: { display_name: '' } })).status, 400);
  const profile = await call('/auth/profile', { method: 'PATCH', cookie, body: { display_name: 'Self Updated' } });
  assert.equal(profile.status, 200);
  assert.equal(profile.body.user.display_name, 'Self Updated');
  assert.equal((await call('/auth/password', { method: 'POST', cookie, body: { current_password: 'wrong-pass', new_password: 'newsecret12' } })).status, 400);
  assert.equal((await call('/auth/password', { method: 'POST', cookie, body: { current_password: 'initialpass1', new_password: 'short' } })).status, 400);
  assert.equal((await call('/auth/password', { method: 'POST', cookie, body: { current_password: 'initialpass1', new_password: 'newsecret12' } })).status, 200);
  assert.equal((await call('/auth/login', { method: 'POST', body: { email, password: 'initialpass1' } })).status, 401);
  assert.equal((await call('/auth/login', { method: 'POST', body: { email, password: 'newsecret12' } })).status, 200);
  assert.equal((await call('/auth/password', { method: 'POST', cookie, body: { current_password: 'newsecret12', new_password: 'newsecret12' } })).status, 400);
});

test('audit hash chain verifies', async () => {
  const v = await call('/audit/verify', { method: 'POST', cookie: adminCookie });
  assert.equal(v.body.ok, true);
});
