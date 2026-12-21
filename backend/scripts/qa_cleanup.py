"""Selective, evidence-first cleanup of QA-only synthetic ledger rows.

    python -m scripts.qa_cleanup --run-id QA-20261221-01            # dry run
    python -m scripts.qa_cleanup --run-id QA-20261221-01 --apply     # remove only those rows

Safety rules:
* requires an exact QA run id (no wildcards, no "all", no empty value);
* touches ONLY ``sandbox_transfers`` rows whose idempotency_key starts with
  ``qa-<run-id>-``;
* never deletes action requests, approvals, execution records or audit events —
  the append-only audit chain stays intact;
* default is a dry run that lists every affected row; ``--apply`` is explicit.
"""
from __future__ import annotations

import argparse
import json
import sys

from app.database import init_db
from scripts.qa_seed import qa_prefix


def cleanup(run_id: str, apply: bool = False) -> dict:
    init_db()
    from app.database import SessionLocal
    from app.models import SandboxTransfer

    prefix = qa_prefix(run_id)
    with SessionLocal() as db:
        rows = (
            db.query(SandboxTransfer)
            .filter(SandboxTransfer.idempotency_key.like(prefix + "%"))
            .all()
        )
        listed = [
            {"id": r.id, "transfer_id": r.transfer_id, "idempotency_key": r.idempotency_key,
             "amount_paise": r.amount_paise, "created_at": r.created_at}
            for r in rows
        ]
        deleted = 0
        if apply and rows:
            deleted = (
                db.query(SandboxTransfer)
                .filter(SandboxTransfer.idempotency_key.like(prefix + "%"))
                .delete(synchronize_session=False)
            )
            db.commit()
    return {
        "run_id": run_id, "prefix": prefix, "matched": len(listed),
        "deleted": deleted, "applied": apply, "items": listed,
        "untouched": ["action_requests", "approvals", "execution_records", "audit_events", "customers"],
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run-id", required=True)
    parser.add_argument("--apply", action="store_true")
    args = parser.parse_args()
    json.dump(cleanup(args.run_id, args.apply), sys.stdout, indent=2)
    sys.stdout.write("\n")
