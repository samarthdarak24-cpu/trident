"""Retention cleanup for AIGuard.

Default mode is a dry run. Pass --apply to delete expired ephemeral records.
Pass --include-runs to also delete old completed/failed/cancelled runs and their
child evidence (irreversible — take a backup first).
"""
from __future__ import annotations

import argparse
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.core.config import settings  # noqa: E402
from app.core.utils import now  # noqa: E402
from app.database import SessionLocal  # noqa: E402
from app.models import Approval  # noqa: E402
from app.models_platform import (  # noqa: E402
    AgentRun, Artifact, EmailVerificationToken, ExecutionReceipt, ExecutionStep,
    OAuthState, PasswordResetToken, ProviderTest, RunEvent, ToolCall, ToolResult,
)


def _cutoff(days: int) -> datetime:
    return datetime.now(timezone.utc) - timedelta(days=days)


def main() -> None:
    parser = argparse.ArgumentParser(description="AIGuard retention cleanup")
    parser.add_argument("--days", type=int, default=settings.retention_days)
    parser.add_argument("--apply", action="store_true", help="Actually delete rows")
    parser.add_argument("--include-runs", action="store_true", help="Also delete old terminal runs and evidence")
    args = parser.parse_args()
    cutoff = _cutoff(args.days)
    counts: dict[str, int] = {}

    with SessionLocal() as db:
        for label, model, field in (
            ("password_reset_tokens", PasswordResetToken, "expires_at"),
            ("email_verification_tokens", EmailVerificationToken, "expires_at"),
            ("oauth_states", OAuthState, "expires_at"),
            ("provider_tests", ProviderTest, "checked_at"),
        ):
            query = db.query(model).filter(getattr(model, field) < cutoff.isoformat())
            counts[label] = query.count()
            if args.apply:
                query.delete(synchronize_session=False)

        approvals = db.query(Approval).filter(
            Approval.status.in_(("consumed", "rejected", "expired")),
            Approval.created_at < cutoff.isoformat(),
        )
        counts["approvals"] = approvals.count()
        if args.apply:
            approvals.delete(synchronize_session=False)

        if args.include_runs:
            runs = db.query(AgentRun).filter(
                AgentRun.state.in_(("COMPLETED", "FAILED", "CANCELLED")),
                AgentRun.created_at < cutoff.isoformat(),
            ).all()
            counts["agent_runs"] = len(runs)
            if args.apply:
                for run in runs:
                    call_ids = [c.id for c in db.query(ToolCall).filter(ToolCall.run_id == run.id).all()]
                    for cid in call_ids:
                        db.query(ExecutionReceipt).filter(ExecutionReceipt.tool_call_id == cid).delete(synchronize_session=False)
                        db.query(ToolResult).filter(ToolResult.tool_call_id == cid).delete(synchronize_session=False)
                    db.query(RunEvent).filter(RunEvent.run_id == run.id).delete(synchronize_session=False)
                    db.query(ToolCall).filter(ToolCall.run_id == run.id).delete(synchronize_session=False)
                    db.query(ExecutionStep).filter(ExecutionStep.run_id == run.id).delete(synchronize_session=False)
                    db.query(Artifact).filter(Artifact.run_id == run.id).delete(synchronize_session=False)
                db.query(AgentRun).filter(AgentRun.id.in_([r.id for r in runs])).delete(synchronize_session=False)
        if args.apply:
            db.commit()

    print(f"mode={'apply' if args.apply else 'dry-run'} cutoff={cutoff.isoformat()} generated={now()}")
    for key, value in counts.items():
        print(f"{key}: {value}")


if __name__ == "__main__":
    main()
