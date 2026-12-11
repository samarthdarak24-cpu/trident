"""Security testing lab: bounded scenarios executed through the real gateway,
with persisted evidence."""
from __future__ import annotations

import time

from fastapi import APIRouter, Depends
from sqlalchemy import desc
from sqlalchemy.orm import Session as DbSession

from app.audit import append_audit
from app.core.exceptions import ApiError
from app.core.security import require_roles
from app.core.utils import now
from app.database import get_db
from app.governance import SCENARIOS
from app.models import SecurityTestResult, SecurityTestRun, User
from app.schemas import TestRunIn
from app.serializers import test_run_dict
from app.services import run_scenario

router = APIRouter(prefix="/security-tests", tags=["security-tests"])


@router.get("/scenarios")
def scenarios(_user: User = Depends(require_roles("admin", "analyst", "approver"))):
    return SCENARIOS


@router.post("/run")
def run_tests(body: TestRunIn, user: User = Depends(require_roles("admin", "analyst")), db: DbSession = Depends(get_db)):
    chosen = [s for s in SCENARIOS if s["id"] == body.scenario_id] if body.scenario_id else list(SCENARIOS)
    if not chosen:
        raise ApiError(404, "Unknown scenario id.")
    started = time.perf_counter()
    results = [run_scenario(db, scenario, user) for scenario in chosen]
    passed = sum(1 for r in results if r["pass"])
    run = SecurityTestRun(
        organization_id="org-1", ran_by=user.display_name, ran_by_id=user.id,
        ran_at=now(), duration_ms=max(0, round((time.perf_counter() - started) * 1000)),
        passed=passed, total=len(results), scenario_id=body.scenario_id or None,
        partial=bool(body.scenario_id),
    )
    db.add(run)
    db.flush()
    for result in results:
        db.add(SecurityTestResult(
            run_id=run.id, scenario_id=result["id"], label=result["label"],
            category=result["category"], expected=result["expected"], actual=result["actual"],
            passed=bool(result["pass"]), reason_code=result["reason_code"],
            evidence=result["evidence"], request_id=result["request_id"],
            invocation_delta=result["invocation_delta"], duration_ms=result["duration_ms"],
        ))
    append_audit(
        db, event_type="security_tests.run", organization_id="org-1", actor_type="user",
        actor_id=user.id, decision="ALLOW" if passed == len(results) else "DENY",
        reason_code="ALL_SCENARIOS_PASSED" if passed == len(results) else "SCENARIO_FAILURES",
    )
    db.commit()
    db.refresh(run)
    return test_run_dict(run)


@router.get("/runs")
def list_runs(user: User = Depends(require_roles("admin", "analyst", "approver")), db: DbSession = Depends(get_db)):
    return [test_run_dict(r, include_results=False) for r in db.query(SecurityTestRun).order_by(desc(SecurityTestRun.ran_at)).all()]


@router.get("/runs/{run_id}")
def get_run(run_id: str, user: User = Depends(require_roles("admin", "analyst", "approver")), db: DbSession = Depends(get_db)):
    run = db.get(SecurityTestRun, run_id)
    if not run:
        raise ApiError(404, "Test run not found")
    return test_run_dict(run)
