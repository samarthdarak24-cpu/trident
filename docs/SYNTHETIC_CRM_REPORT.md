# Synthetic CRM Report (BUG 2)

## Observed bug
`get_customer_details` and `search_customer` returned hard-coded fixtures:
`Acme (synthetic)`, `C-101` / `C-202`, `Beta Industries (synthetic)`, credit limit
25000, APAC. Live evidence: receipt `exe-b7ff8fc5` on the ALLOW scenario. No
customer table existed, so the "CRM" was not database-backed.

## Implementation
| File | Change |
|------|--------|
| `backend/app/models.py` | New `Customer` table (`customers`), org-scoped with unique `(organization_id, customer_id)`; fields: name, email, phone, region, tier, credit_limit (integer INR), status, contacts (JSON), timestamps. |
| `backend/app/crm.py` (new) | `SANDBOX_CUSTOMERS` fixtures, `ensure_customers` (idempotent upsert), `search_customers`, `get_customer_details`, `customer_fact_lines`. All queries filter by `organization_id`. |
| `backend/app/governance.py` | `execute_tool` / `dispatch_tool` now accept `db` and pass it through; customer tools read the CRM instead of returning constants. |
| `backend/app/services.py` | `seed_database`, `ensure_agent_workspace`, `ensure_org_agent` call `ensure_customers` idempotently; both gateway execution paths pass `db` to `dispatch_tool`. |
| `backend/app/agent_runtime/planner.py` | Local planner default customer ID is `CUST-QA-1001`; explicit `CUST-*-NNNN` or `C-NNN` IDs route to `get_customer_details` instead of a generic search; `search_customer` derives a clean query from the clause. |
| `backend/app/seed_demo.py` (new) | `python -m app.seed_demo`: idempotent standard seed + CRM + sandbox tool/policy bootstrap for every organization. |
| `backend/app/tools/registry.py` | Registry descriptions now say "synthetic CRM customers"; tool schema unchanged (fail-closed). |

## Seeded synthetic customers
| ID | Name | Region | Tier | Credit limit |
|----|------|--------|------|--------------|
| `CUST-QA-1001` | Aarav Mehta | West India | premium | INR 250,000 |
| `CUST-QA-1002` | Kavya Sharma | North India | standard | INR 120,000 |

All emails use `example.test` (reserved example domain). No real people/data.

## Observed tool output (local regression run)
- `get_customer_details {"customer_id":"CUST-QA-1001"}` → `ALLOW`, `{name: "Aarav Mehta", data_source: "synthetic-crm", synthetic: true, ...}`
- `get_customer_details {"customer_id":"CUST-QA-1002"}` → `ALLOW`, `{name: "Kavya Sharma", ...}`
- `search_customer {"query":"Kavya"}` → `matches[0].customer_id == "CUST-QA-1002"` and **no** `Acme` string in the result.
- An unknown ID returns `{"found": false, "error": "No synthetic customer found with ID ..."}` — never a fabricated record.

## Idempotence evidence
`python -m app.seed_demo` twice on a fresh DB:
1st run `{"seeded_demo_org": true, "customers_total": 2, "sandbox_transfer_tool_present": true}`,
2nd run `{"seeded_demo_org": false, "customers_total": 2, ...}`. No duplicates, no destructive reseed.

Tests: `test_synthetic_crm_returns_db_backed_customers`, `test_customer_seed_is_idempotent`
in `backend/tests/test_repair_regressions.py`. The customer-creation tool was **not**
added because the spec's scenarios only require reading/looking up customers; adding
a write path would widen the attack surface with no test requirement.
