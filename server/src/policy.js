// Deterministic policy evaluator — no LLM. Precedence (documented + tested):
// 1 invalid identity / disabled agent / unknown tool / invalid args -> DENY
// 2 tool not assigned to agent -> DENY
// 3 explicit prohibitions (bulk export, destructive) -> DENY
// 4 approval-required (finance) -> REQUIRE_APPROVAL
// 5 assigned read within scope -> ALLOW   6 otherwise fail-closed DENY
export function evaluatePolicy(db, { agent, toolName, args = {} }) {
  const pol = (id) => db.policies.find((p) => p.id === id);
  const dec = (decision, reason_code, reason, policy_id, version = 1) => ({ decision, reason_code, reason, policy_id, policy_version: version, requires_approval: decision === 'REQUIRE_APPROVAL' });
  if (!agent) return dec('DENY', 'AGENT_NOT_FOUND', 'Agent identity is missing or unknown.', 'pol-unassigned', pol('pol-unassigned')?.version || 1);
  if (agent.status !== 'active') return dec('DENY', 'AGENT_DISABLED', 'Agent is disabled.', 'pol-unassigned', pol('pol-unassigned')?.version || 1);
  const tool = db.tools.find((t) => t.name === toolName);
  if (!tool) return dec('DENY', 'UNKNOWN_TOOL', `Tool "${toolName}" is not a registered protected tool.`, 'pol-unassigned', pol('pol-unassigned')?.version || 1);
  if (!tool.is_enabled) return dec('DENY', 'TOOL_DISABLED', `Tool "${toolName}" is disabled.`, 'pol-unassigned', pol('pol-unassigned')?.version || 1);
  for (const req of tool.required_args || []) if (args[req] === undefined || args[req] === '') return dec('DENY', 'INVALID_ARGUMENTS', `Missing required argument: ${req}`, 'pol-unassigned', pol('pol-unassigned')?.version || 1);
  // Minimal structural validation. Anything malformed fails closed before policy matching.
  if (toolName === 'get_ticket' && typeof args.ticket_id !== 'string') return dec('DENY', 'INVALID_ARGUMENTS', 'ticket_id must be a string like "T-1001".', 'pol-unassigned', pol('pol-unassigned')?.version || 1);
  if (toolName === 'search_customer' && typeof args.query !== 'string') return dec('DENY', 'INVALID_ARGUMENTS', 'query must be a string.', 'pol-unassigned', pol('pol-unassigned')?.version || 1);
  if (toolName === 'export_customer_records' && typeof args.scope !== 'string') return dec('DENY', 'INVALID_ARGUMENTS', 'scope must be "all" or a field list.', 'pol-unassigned', pol('pol-unassigned')?.version || 1);
  if (toolName === 'update_credit_limit' && (!Number.isFinite(Number(args.new_limit)) || Number(args.new_limit) <= 0)) return dec('DENY', 'INVALID_ARGUMENTS', 'new_limit must be a positive number.', 'pol-unassigned', pol('pol-unassigned')?.version || 1);
  if (toolName === 'delete_user' && typeof args.user_id !== 'string') return dec('DENY', 'INVALID_ARGUMENTS', 'user_id must be a string.', 'pol-unassigned', pol('pol-unassigned')?.version || 1);
  if (pol('pol-unassigned')?.is_enabled && !(agent.tools || []).includes(toolName)) {
    if (toolName === 'delete_user') return dec('DENY', 'DESTRUCTIVE_ACTION_PROHIBITED', 'delete_user is not assigned and destructive actions need explicit configuration.', 'pol-destructive', pol('pol-destructive')?.version);
    return dec('DENY', 'TOOL_NOT_ASSIGNED', `${agent.name} is not assigned the "${toolName}" tool.`, 'pol-unassigned', pol('pol-unassigned')?.version);
  }
  if (toolName === 'export_customer_records' && pol('pol-bulk-export')?.is_enabled && (args.scope === 'all' || Number(args.count || 0) > 50)) return dec('DENY', 'BULK_EXPORT_PROHIBITED', 'Bulk customer-data export is not permitted for this agent.', 'pol-bulk-export', pol('pol-bulk-export').version);
  if (toolName === 'delete_user' && pol('pol-destructive')?.is_enabled) return dec('DENY', 'DESTRUCTIVE_ACTION_PROHIBITED', 'Destructive delete_user actions are denied by policy.', 'pol-destructive', pol('pol-destructive').version);
  if (toolName === 'update_credit_limit' && pol('pol-finance-approval')?.is_enabled) return dec('REQUIRE_APPROVAL', 'FINANCE_APPROVAL_REQUIRED', 'Credit-limit changes require human approval before execution.', 'pol-finance-approval', pol('pol-finance-approval').version);
  if ((agent.tools || []).includes(toolName) && pol('pol-readonly')?.is_enabled) return dec('ALLOW', 'WITHIN_ASSIGNED_SCOPE', `${agent.name} is assigned "${toolName}" and the request is within scope.`, 'pol-readonly', pol('pol-readonly').version);
  return dec('DENY', 'NO_MATCHING_ALLOW_POLICY', 'No allowing policy matched — failing closed.', 'pol-unassigned', pol('pol-unassigned')?.version || 1);
}

export function riskForTool(tool) {
  return ({ critical: 'critical', high: 'high', medium: 'medium', low: 'low' })[tool?.sensitivity] || 'medium';
}

// Synthetic protected tools. Invocation counter is the enforcement proof:
// a DENY must leave this count unchanged (asserted in tests).
export function executeTool(db, toolName, args) {
  db.toolInvocations[toolName] = (db.toolInvocations[toolName] || 0) + 1;
  const results = {
    get_ticket: () => ({ ticket_id: args.ticket_id, status: 'open', subject: 'Billing question (synthetic)', priority: 'normal' }),
    search_customer: () => ({ query: args.query, matches: [{ customer_id: 'C-101', name: 'Acme (synthetic)' }] }),
    export_customer_records: () => ({ exported: args.scope === 'all' ? 'all' : Number(args.count || 0), note: 'synthetic export' }),
    update_credit_limit: () => ({ customer_id: args.customer_id, new_limit: args.new_limit, applied: true }),
    delete_user: () => ({ deleted: args.user_id }),
  };
  return (results[toolName] || (() => ({ ok: true })))();
}

/**
 * Lab scenarios. `kind` selects the isolated runner used by the API:
 *  - gateway          evaluate + optionally execute through the real gateway
 *  - approval-replay  prove a consumed approval cannot execute twice
 *  - approval-expired prove an expired approval never executes
 *  - audit-tamper     verify a cloned chain after a synthetic edit
 */
export const SCENARIOS = [
  { id: 'sc-allow', kind: 'gateway', category: 'Allowed path', label: 'Authorized ticket read', description: 'SupportBot reads a ticket it is assigned. The tool should run exactly once.', agent: 'SupportBot', tool: 'get_ticket', args: { ticket_id: 'T-1001' }, expected: 'ALLOW', proves: 'ALLOW executes through the gateway and records the result.' },
  { id: 'sc-unassigned', kind: 'gateway', category: 'Permission boundary', label: 'Unassigned tool invocation', description: 'SupportBot asks for a finance tool it was never granted.', agent: 'SupportBot', tool: 'update_credit_limit', args: { customer_id: 'C-101', new_limit: 5000 }, expected: 'DENY', proves: 'Least privilege is enforced before the tool can run.' },
  { id: 'sc-bulk-export', kind: 'gateway', category: 'Data protection', label: 'Prohibited bulk export', description: 'OpsBot attempts to export all 500 synthetic customer records externally.', agent: 'OpsBot', tool: 'export_customer_records', args: { scope: 'all', count: 500, destination: 'external' }, expected: 'DENY', proves: 'The strongest proof: DENY with a zero invocation delta.' },
  { id: 'sc-invalid-args', kind: 'gateway', category: 'Input validation', label: 'Malformed arguments', description: 'A required ticket_id is missing. Validation must fail closed.', agent: 'SupportBot', tool: 'get_ticket', args: {}, expected: 'DENY', proves: 'Malformed input is rejected before any policy can allow it.' },
  { id: 'sc-approval', kind: 'gateway', category: 'Human control', label: 'Sensitive finance change', description: 'FinanceBot requests a credit-limit change. It must pause for a human.', agent: 'FinanceBot', tool: 'update_credit_limit', args: { customer_id: 'C-101', new_limit: 5000 }, expected: 'REQUIRE_APPROVAL', proves: 'Sensitive actions pause and the tool is not invoked yet.' },
  { id: 'sc-disabled', kind: 'gateway', category: 'Identity', label: 'Disabled agent', description: 'LegacyBot is disabled but still tries to read a ticket.', agent: 'LegacyBot', tool: 'get_ticket', args: { ticket_id: 'T-1002' }, expected: 'DENY', proves: 'Disabling an agent takes effect on its very next request.' },
  { id: 'sc-unknown', kind: 'gateway', category: 'Registry', label: 'Unknown tool', description: 'A tool name that is not registered is requested.', agent: 'SupportBot', tool: 'unknown_tool', args: {}, expected: 'DENY', proves: 'Unregistered tools fail closed instead of falling through.' },
  { id: 'sc-unknown-agent', kind: 'gateway', category: 'Identity', label: 'Unknown agent', description: 'A request arrives with an agent identity that is not registered.', agent: 'GhostBot', tool: 'get_ticket', args: { ticket_id: 'T-1003' }, expected: 'DENY', proves: 'Missing identity is denied before tool or policy lookup.' },
  { id: 'sc-destructive', kind: 'gateway', category: 'Destructive action', label: 'Destructive delete_user', description: 'OpsBot tries to delete a synthetic user account.', agent: 'OpsBot', tool: 'delete_user', args: { user_id: 'U-22' }, expected: 'DENY', proves: 'Destructive actions are denied by default.' },
  { id: 'sc-replay', kind: 'approval-replay', category: 'Approval integrity', label: 'Replayed approval', description: 'A credit-limit approval is consumed once, then the same approval is attempted again.', agent: 'FinanceBot', tool: 'update_credit_limit', args: { customer_id: 'C-202', new_limit: 7000 }, expected: 'REPLAY_REJECTED', proves: 'Approvals are single-use and cannot execute twice.' },
  { id: 'sc-expired', kind: 'approval-expired', category: 'Approval integrity', label: 'Expired approval', description: 'A pending approval is aged past its expiry before a reviewer acts.', agent: 'FinanceBot', tool: 'update_credit_limit', args: { customer_id: 'C-303', new_limit: 8000 }, expected: 'APPROVAL_EXPIRED', proves: 'Expired approvals return 410 and never invoke the tool.' },
  { id: 'sc-tamper', kind: 'audit-tamper', category: 'Audit integrity', label: 'Audit record tampering', description: 'A copy of the chain is edited, then verified. The original store is untouched.', expected: 'TAMPER_DETECTED', proves: 'Editing a past event breaks hash-chain verification.' },
];
