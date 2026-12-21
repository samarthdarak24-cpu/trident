"""Synthetic CRM: real database-backed demo customers (no real people/data).

The old fixtures returned a fixed ``Acme (synthetic)`` record for every lookup.
This module stores two clearly synthetic customers in the database and serves
``search_customer`` / ``get_customer_details`` from those rows, scoped per
organization. Seeding is idempotent.
"""
from __future__ import annotations

from sqlalchemy.orm import Session as DbSession

from app.core.utils import now
from app.models import Customer

SANDBOX_CUSTOMERS: list[dict] = [
    {
        "customer_id": "CUST-QA-1001",
        "name": "Aarav Mehta",
        "email": "aarav.mehta@example.test",
        "phone": "+91-90000-01001",
        "region": "West India",
        "tier": "premium",
        "credit_limit": 250000,
        "status": "active",
        "contacts": [
            {"name": "Aarav Mehta", "email": "aarav.mehta@example.test", "role": "Primary contact"},
        ],
    },
    {
        "customer_id": "CUST-QA-1002",
        "name": "Kavya Sharma",
        "email": "kavya.sharma@example.test",
        "phone": "+91-90000-01002",
        "region": "North India",
        "tier": "standard",
        "credit_limit": 120000,
        "status": "active",
        "contacts": [
            {"name": "Kavya Sharma", "email": "kavya.sharma@example.test", "role": "Primary contact"},
        ],
    },
]


def ensure_customers(db: DbSession, organization_id: str) -> int:
    """Idempotently upsert the synthetic QA customers for one organization."""
    created = 0
    stamp = now()
    for record in SANDBOX_CUSTOMERS:
        row = (
            db.query(Customer)
            .filter(Customer.organization_id == organization_id, Customer.customer_id == record["customer_id"])
            .first()
        )
        if row is None:
            row = Customer(
                organization_id=organization_id, customer_id=record["customer_id"],
                name=record["name"], email=record["email"], phone=record["phone"],
                region=record["region"], tier=record["tier"], credit_limit=record["credit_limit"],
                status=record["status"], contacts=record["contacts"],
                created_at=stamp, updated_at=stamp,
            )
            db.add(row)
            created += 1
        else:
            changed = False
            for field in ("name", "email", "phone", "region", "tier", "credit_limit", "status", "contacts"):
                if getattr(row, field) != record[field]:
                    setattr(row, field, record[field])
                    changed = True
            if changed:
                row.updated_at = stamp
    if created:
        db.flush()
    return created


def _session(db: DbSession | None):
    if db is not None:
        return db, False
    from app.database import SessionLocal

    return SessionLocal(), True


def _public(row: Customer) -> dict:
    return {
        "customer_id": row.customer_id,
        "name": row.name,
        "email": row.email,
        "phone": row.phone,
        "region": row.region,
        "tier": row.tier,
        "credit_limit": row.credit_limit,
        "status": row.status,
        "contacts": row.contacts or [],
        "synthetic": True,
        "data_source": "synthetic-crm",
    }


def search_customers(db: DbSession | None, organization_id: str, query: str, limit: int = 10) -> dict:
    session, owned = _session(db)
    try:
        ensure_customers(session, organization_id)
        needle = (query or "").strip().lower()
        rows = (
            session.query(Customer)
            .filter(Customer.organization_id == organization_id)
            .order_by(Customer.customer_id)
            .all()
        )
        matches = [
            {"customer_id": row.customer_id, "name": row.name, "region": row.region,
             "tier": row.tier, "status": row.status}
            for row in rows
            if not needle or needle in row.name.lower() or needle in row.customer_id.lower()
        ][:limit]
        if owned:
            session.commit()
        return {
            "query": query,
            "matches": matches,
            "count": len(matches),
            "data_source": "synthetic-crm",
            "note": "Synthetic CRM records only. No production customer data is present.",
        }
    finally:
        if owned:
            session.close()


def get_customer_details(db: DbSession | None, organization_id: str, customer_id: str) -> dict:
    session, owned = _session(db)
    try:
        ensure_customers(session, organization_id)
        row = (
            session.query(Customer)
            .filter(Customer.organization_id == organization_id, Customer.customer_id == str(customer_id).strip())
            .first()
        )
        if owned:
            session.commit()
        if not row:
            return {
                "customer_id": customer_id, "found": False,
                "error": f"No synthetic customer found with ID {customer_id}.",
                "data_source": "synthetic-crm",
            }
        return {"found": True, **_public(row)}
    finally:
        if owned:
            session.close()


def customer_fact_lines(result: dict) -> list[str]:
    """Extract grounded customer facts from a tool result for memory/final answers."""
    lines: list[str] = []
    if not isinstance(result, dict):
        return lines
    if result.get("customer_id") and result.get("name") and "found" in result:
        lines.append(
            f"Customer {result['customer_id']} is {result['name']}"
            + (f" ({result.get('tier')} tier, {result.get('region')}, credit limit {result.get('credit_limit')} INR)" if result.get("tier") else "")
        )
    for match in result.get("matches") or []:
        if isinstance(match, dict) and match.get("customer_id"):
            lines.append(f"Customer {match['customer_id']}: {match.get('name', '')}")
    return lines
