"""Create SAFE, clearly tagged QA test data in the synthetic sandbox ledger.

    python -m scripts.qa_seed --run-id QA-20261221-01

Only synthetic ledger rows are created; no real money, no emails, no exports and
no audit-chain edits. Every row's idempotency_key is prefixed ``qa-<run-id>-``
so ``qa_cleanup.py`` can remove exactly these rows and nothing else. Repeated
runs with the same run id are idempotent.
"""
from __future__ import annotations

import argparse
import json
import re
import sys

from app.database import init_db

RUN_ID = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_-]{2,48}$")


def qa_prefix(run_id: str) -> str:
    if not RUN_ID.fullmatch(run_id or ""):
        raise ValueError("run-id must be 3-49 chars: letters, digits, '-' or '_' only")
    return f"qa-{run_id}-"


def seed(run_id: str) -> dict:
    init_db()
    from app.crm import ensure_customers
    from app.database import SessionLocal
    from app.models import SandboxTransfer
    from app.sandbox import execute_sandbox_transfer
    from app.services import ensure_agent_workspace, seed_database

    prefix = qa_prefix(run_id)
    created: list[dict] = []
    with SessionLocal() as db:
        # On an empty database the standard idempotent bootstrap must exist first
        # (organization foreign key). On a live database these are no-ops.
        seed_database(db)
        ensure_agent_workspace(db)
        ensure_customers(db, "org-1")
        for index, (amount, source, target) in enumerate((
            (125000, "DEMO-ACC-1001", "DEMO-ACC-1002"),
            (75000, "DEMO-ACC-1002", "DEMO-ACC-1001"),
        ), start=1):
            key = f"{prefix}{index}"
            if db.query(SandboxTransfer).filter(
                SandboxTransfer.idempotency_key == key
            ).first():
                created.append({"idempotency_key": key, "already_present": True})
                continue
            result = execute_sandbox_transfer(
                {
                    "from_account": source, "to_account": target,
                    "amount_paise": amount, "currency": "INR",
                    "idempotency_key": key, "reference": f"QA seed {run_id}",
                },
                "org-1", db=db,
            )
            created.append({"idempotency_key": key, "already_present": False, "receipt_id": result["receipt_id"]})
        db.commit()
    return {"run_id": run_id, "prefix": prefix, "items": created, "synthetic_only": True}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run-id", required=True)
    args = parser.parse_args()
    json.dump(seed(args.run_id), sys.stdout, indent=2)
    sys.stdout.write("\n")
