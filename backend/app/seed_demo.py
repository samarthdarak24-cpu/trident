"""Idempotent demo seed: ``python -m app.seed_demo``.

Safe to run repeatedly against an existing database. It never deletes records,
never rewrites the audit chain, and only inserts missing synthetic CRM rows,
the sandbox transfer tool/policy and the standard demo workspace.
"""
from __future__ import annotations

import json
import sys

from app.database import SessionLocal, init_db


def seed_demo() -> dict:
    init_db()
    from app.crm import SANDBOX_CUSTOMERS, ensure_customers
    from app.models import Customer, Organization, SandboxTransfer, ToolDefinition
    from app.services import ensure_agent_workspace, ensure_org_agent, seed_database

    db = SessionLocal()
    try:
        seeded = seed_database(db)
        ensure_agent_workspace(db)
        organizations = db.query(Organization).all()
        for org in organizations:
            ensure_org_agent(db, org.id)
        inserted_customers = 0
        for org in organizations:
            inserted_customers += ensure_customers(db, org.id)
        db.commit()
        return {
            "seeded_demo_org": seeded,
            "organizations": len(organizations),
            "customers_inserted": inserted_customers,
            "customers_total": db.query(Customer).count(),
            "sandbox_transfer_tool_present": bool(
                db.query(ToolDefinition).filter(ToolDefinition.name == "simulate_sandbox_transfer").first()
            ),
            "sandbox_ledger_entries": db.query(SandboxTransfer).count(),
            "expected_customers": [c["customer_id"] for c in SANDBOX_CUSTOMERS],
        }
    finally:
        db.close()


if __name__ == "__main__":
    result = seed_demo()
    json.dump(result, sys.stdout, indent=2, ensure_ascii=False)
    sys.stdout.write("\n")
