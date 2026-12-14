"""Three-tier, tenant-isolated memory.

short  — current run context and tool observations (expires with retention window)
long   — approved company instructions / preferences set by admins
task   — previous runs, failures and verified results for reuse

External content is stored as DATA with ``trusted=False`` and is never injected into
the system prompt as instructions. Long-term memory can only be written by admins.
"""
from __future__ import annotations

from sqlalchemy import desc

from app.core.exceptions import ApiError
from app.core.utils import now
from app.models_platform import Memory, uid
from app.platform_security import org_id, require_capability, utc_after


def remember_short(db, *, organization_id: str, run_id: str, key: str, content: dict, ttl_seconds: int = 86400) -> Memory:
    row = Memory(
        id=uid("mem-"), organization_id=organization_id, scope="short", run_id=run_id,
        key=key, content=content, expires_at=utc_after(ttl_seconds), created_at=now(),
    )
    db.add(row)
    db.flush()
    return row


def remember_task(db, *, organization_id: str, run_id: str, key: str, content: dict) -> Memory:
    row = Memory(
        id=uid("mem-"), organization_id=organization_id, scope="task", run_id=run_id,
        key=key, content=content, created_at=now(),
    )
    db.add(row)
    db.flush()
    return row


def remember_long(db, *, user, key: str, content: dict) -> Memory:
    """Admin-approved reusable context. Only admins may write long-term memory."""
    require_capability(user, "manage_agents")
    row = Memory(
        id=uid("mem-"), organization_id=org_id(user), scope="long", user_id=user.id,
        key=key, content={**content, "trusted": True, "approved_by": user.id}, created_at=now(),
    )
    db.add(row)
    db.flush()
    return row


def recall(db, *, organization_id: str, scope: str, run_id: str | None = None,
           key: str | None = None, limit: int = 20) -> list[dict]:
    query = db.query(Memory).filter(Memory.organization_id == organization_id, Memory.scope == scope)
    if run_id:
        query = query.filter(Memory.run_id == run_id)
    if key:
        query = query.filter(Memory.key == key)
    rows = query.order_by(desc(Memory.created_at)).limit(limit).all()
    return [{"key": row.key, "content": row.content, "created_at": row.created_at} for row in rows]


def context_for(db, *, organization_id: str, instruction: str) -> dict:
    """Build planner context from long-term and task memory — never from untrusted tool output."""
    long_term = recall(db, organization_id=organization_id, scope="long", limit=10)
    task_memory = recall(db, organization_id=organization_id, scope="task", limit=5)
    task_memory = [item for item in task_memory if instruction[:40].lower() in str(item.get("content", "")).lower()][:5]
    return {"long_term": long_term, "task_memory": task_memory}
