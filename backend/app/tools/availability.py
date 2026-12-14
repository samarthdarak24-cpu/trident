"""Tenant-aware tool availability for the planner and execution runtime."""
from __future__ import annotations

from sqlalchemy.orm import Session as DbSession

from app.tools.dynamic import names as dynamic_names
from app.tools.registry import tool_names


def available_tool_names(db: DbSession, organization_id: str | None) -> list[str]:
    """Static registry plus tools explicitly approved/connected for this tenant."""
    names = set(tool_names(include_synthetic=True))
    names.update(dynamic_names(organization_id))
    return sorted(names)
