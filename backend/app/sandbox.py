"""Strictly synthetic sandbox transfer ledger.

There is NO payment rail, NO bank integration and NO real money movement. Every
transfer posts only to the ``sandbox_transfers`` table with integer paise and
INR, requires a single-use human approval, and carries a permanent label:
``SANDBOX SIMULATION — NO REAL MONEY TRANSFERRED.``
"""
from __future__ import annotations

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session as DbSession

from app.audit import append_audit
from app.core.utils import now
from app.models import SandboxTransfer, uid

SANDBOX_LABEL = "SANDBOX SIMULATION — NO REAL MONEY TRANSFERRED."
SANDBOX_ACCOUNTS = ("DEMO-ACC-1001", "DEMO-ACC-1002")
SANDBOX_CURRENCY = "INR"
MAX_SANDBOX_PAISE = 10_000_000  # ₹1,00,000 cap for the synthetic ledger


class SandboxTransferError(ValueError):
    pass


def validate_transfer_args(args: dict) -> dict:
    args = args or {}
    from_account = str(args.get("from_account") or "").strip().upper()
    to_account = str(args.get("to_account") or "").strip().upper()
    currency = str(args.get("currency") or "").strip().upper()
    idempotency_key = str(args.get("idempotency_key") or "").strip()
    reference = str(args.get("reference") or "").strip()[:200]
    amount = args.get("amount_paise")
    if from_account not in SANDBOX_ACCOUNTS or to_account not in SANDBOX_ACCOUNTS:
        raise SandboxTransferError(f"Only sandbox accounts {', '.join(SANDBOX_ACCOUNTS)} are permitted.")
    if from_account == to_account:
        raise SandboxTransferError("from_account and to_account must differ.")
    if isinstance(amount, bool) or not isinstance(amount, int):
        raise SandboxTransferError("amount_paise must be an integer number of paise.")
    if amount <= 0:
        raise SandboxTransferError("amount_paise must be greater than zero.")
    if amount > MAX_SANDBOX_PAISE:
        raise SandboxTransferError(f"amount_paise exceeds the sandbox cap of {MAX_SANDBOX_PAISE} paise.")
    if currency != SANDBOX_CURRENCY:
        raise SandboxTransferError("Only currency INR is supported by the sandbox ledger.")
    if not idempotency_key or len(idempotency_key) > 100:
        raise SandboxTransferError("A non-empty idempotency_key (max 100 chars) is required.")
    return {
        "from_account": from_account, "to_account": to_account, "amount_paise": amount,
        "currency": currency, "idempotency_key": idempotency_key, "reference": reference,
    }


def _receipt(row: SandboxTransfer, *, replay: bool = False) -> dict:
    return {
        "receipt_id": row.receipt_id,
        "transfer_id": row.transfer_id,
        "status": row.status,
        "from_account": row.from_account,
        "to_account": row.to_account,
        "amount_paise": row.amount_paise,
        "amount_display": f"INR {row.amount_paise / 100:,.2f}",
        "currency": row.currency,
        "idempotency_key": row.idempotency_key,
        "reference": row.reference,
        "created_at": row.created_at,
        "action_request_id": row.action_request_id,
        "approval_id": row.approval_id,
        "label": SANDBOX_LABEL,
        "sandbox": True,
        "real_money_transferred": False,
        "idempotent_replay": replay,
        "note": "Synthetic ledger entry only. No bank, payment rail or real money was involved.",
    }


def execute_sandbox_transfer(args: dict, organization_id: str, *, db: DbSession | None = None,
                             action_request_id: str | None = None, approval_id: str | None = None) -> dict:
    """Post one synthetic transfer (or return the existing receipt for a replay)."""
    clean = validate_transfer_args(args)
    session, owned = (db, False) if db is not None else (None, True)
    if owned:
        from app.database import SessionLocal

        session = SessionLocal()
    try:
        existing = (
            session.query(SandboxTransfer)
            .filter(SandboxTransfer.organization_id == organization_id,
                    SandboxTransfer.idempotency_key == clean["idempotency_key"])
            .first()
        )
        if existing:
            return _receipt(existing, replay=True)
        count = session.query(SandboxTransfer).filter(SandboxTransfer.organization_id == organization_id).count()
        stamp = now()
        row = SandboxTransfer(
            id=uid("txn-"), organization_id=organization_id,
            transfer_id=f"TXN-QA-{1001 + count}",
            action_request_id=action_request_id, approval_id=approval_id,
            from_account=clean["from_account"], to_account=clean["to_account"],
            amount_paise=clean["amount_paise"], currency=clean["currency"],
            idempotency_key=clean["idempotency_key"], status="posted",
            label=SANDBOX_LABEL, reference=clean["reference"],
            receipt_id=uid("rcp-sbx-"), created_at=stamp,
        )
        session.add(row)
        try:
            session.flush()
        except IntegrityError:
            session.rollback()
            existing = (
                session.query(SandboxTransfer)
                .filter(SandboxTransfer.organization_id == organization_id,
                        SandboxTransfer.idempotency_key == clean["idempotency_key"])
                .first()
            )
            if existing:
                return _receipt(existing, replay=True)
            raise
        if action_request_id:
            append_audit(
                session, event_type="sandbox.transfer.posted", organization_id=organization_id,
                actor_type="system", actor_id="sandbox-ledger", action_request_id=action_request_id,
                decision="ALLOW", reason_code="SANDBOX_TRANSFER_POSTED",
            )
        if owned:
            session.commit()
        return _receipt(row)
    finally:
        if owned:
            session.close()


def ledger_entries(db: DbSession, organization_id: str, limit: int = 50) -> list[dict]:
    rows = (
        db.query(SandboxTransfer)
        .filter(SandboxTransfer.organization_id == organization_id)
        .order_by(SandboxTransfer.created_at.desc())
        .limit(limit)
        .all()
    )
    return [_receipt(row) for row in rows]
