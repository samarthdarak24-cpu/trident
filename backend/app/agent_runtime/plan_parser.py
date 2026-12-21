"""Strict, defensive parsing of model-produced execution plans.

The model is an untrusted proposer. Everything it returns is parsed as DATA:

* code fences, leading prose and trailing text are stripped by extracting the
  first balanced JSON object (string/escape aware);
* the object is validated with Pydantic models instead of ad-hoc ``dict.get``;
* field aliases are normalised (``objective``/``task``/``goal``, ``args``/``arguments``);
* malformed step arguments (non-object, unparsable JSON string, non-string tool)
  are rejected so they can never reach the gateway;
* a failure raises :class:`PlanParseError` with a precise, bounded message that
  callers use for a bounded repair retry (max 2) and for honest error reporting.
"""
from __future__ import annotations

import json
import re
from typing import Any

from pydantic import BaseModel, ConfigDict, Field, ValidationError, field_validator, model_validator

MAX_REPAIR_ATTEMPTS = 2
MAX_PLAN_CHARS = 200_000

_FENCE = re.compile(r"```(?:json|JSON)?\s*(.*?)```", re.S)


class PlanParseError(ValueError):
    """The model output could not be turned into a valid plan."""

    def __init__(self, message: str, *, stage: str = "parse", details: str = ""):
        super().__init__(message)
        self.stage = stage
        self.details = details[:400]


def extract_json_object(text: str) -> dict:
    """Return the first balanced JSON object found in *text*.

    Handles ```json fences, prose before/after the object, and braces inside
    strings/escapes. Raises PlanParseError when no valid JSON object exists.
    """
    if not isinstance(text, str) or not text.strip():
        raise PlanParseError("Model returned empty content.", stage="extract")
    raw = text.strip()
    if len(raw) > MAX_PLAN_CHARS:
        raise PlanParseError("Model output exceeded the safe size limit.", stage="extract")
    candidates: list[str] = []
    fence = _FENCE.search(raw)
    if fence:
        candidates.append(fence.group(1).strip())
    candidates.append(raw)
    # Direct parse first (fast path).
    for candidate in candidates:
        try:
            payload = json.loads(candidate)
        except (json.JSONDecodeError, ValueError):
            payload = None
        if isinstance(payload, dict):
            return payload
    # Balanced-brace scan for prose-wrapped objects.
    for candidate in candidates:
        start = candidate.find("{")
        while start != -1:
            depth = 0
            in_string = False
            escape = False
            for index in range(start, len(candidate)):
                ch = candidate[index]
                if in_string:
                    if escape:
                        escape = False
                    elif ch == "\\":
                        escape = True
                    elif ch == '"':
                        in_string = False
                    continue
                if ch == '"':
                    in_string = True
                elif ch == "{":
                    depth += 1
                elif ch == "}":
                    depth -= 1
                    if depth == 0:
                        try:
                            payload = json.loads(candidate[start:index + 1])
                        except (json.JSONDecodeError, ValueError):
                            payload = None
                        if isinstance(payload, dict):
                            return payload
                        break
            start = candidate.find("{", start + 1)
    raise PlanParseError("Model returned invalid JSON (no parsable JSON object).", stage="extract")


def _as_bool(value: Any) -> bool:
    if isinstance(value, bool):
        return value
    if isinstance(value, (int, float)):
        return bool(value)
    if isinstance(value, str):
        return value.strip().lower() in ("true", "1", "yes", "y")
    return False


class PlannedStep(BaseModel):
    model_config = ConfigDict(extra="ignore")

    action: str = ""
    tool: str = ""
    arguments: dict[str, Any] = Field(default_factory=dict)
    risk: str | None = None
    requires_approval: bool = False
    reason: str = ""

    @model_validator(mode="before")
    @classmethod
    def _aliases(cls, data: Any) -> Any:
        if not isinstance(data, dict):
            raise ValueError("Each step must be a JSON object.")
        out = dict(data)
        tool = out.get("tool", out.get("tool_name", out.get("name")))
        out["tool"] = "" if tool is None else tool
        action = out.get("action", out.get("description", out.get("title", "")))
        out["action"] = "" if action is None else action
        args = out.get("arguments", out.get("args", out.get("parameters", out.get("input", {}))))
        if isinstance(args, str):
            stripped = args.strip()
            if not stripped:
                args = {}
            else:
                try:
                    args = json.loads(stripped)
                except (json.JSONDecodeError, ValueError) as exc:
                    raise ValueError(f"arguments is not valid JSON: {exc}") from exc
        if args is None:
            args = {}
        if not isinstance(args, dict):
            raise ValueError("arguments must be a JSON object.")
        out["arguments"] = args
        reason = out.get("reason", out.get("rationale", ""))
        out["reason"] = "" if reason is None else reason
        out["requires_approval"] = _as_bool(out.get("requires_approval", False))
        risk = out.get("risk")
        out["risk"] = str(risk).strip().lower() if risk is not None else None
        return out

    @field_validator("action", "reason")
    @classmethod
    def _coerce_text(cls, value: Any) -> str:
        return "" if value is None else str(value)

    @field_validator("tool")
    @classmethod
    def _coerce_tool(cls, value: Any) -> str:
        if value is None:
            return ""
        if not isinstance(value, (str, int, float)):
            raise ValueError("tool must be a string.")
        return str(value).strip()


class PlanPayload(BaseModel):
    model_config = ConfigDict(extra="ignore")

    objective: str = ""
    steps: list[PlannedStep] = Field(default_factory=list)
    notes: str = ""

    @model_validator(mode="before")
    @classmethod
    def _aliases(cls, data: Any) -> Any:
        if not isinstance(data, dict):
            raise ValueError("Model plan must be a JSON object.")
        out = dict(data)
        if "steps" not in out and isinstance(out.get("plan"), list):
            out["steps"] = out["plan"]
        if "steps" not in out and isinstance(out.get("actions"), list):
            out["steps"] = out["actions"]
        if "steps" not in out:
            raise ValueError("Model plan must contain a 'steps' array.")
        if not isinstance(out["steps"], list):
            raise ValueError("Model plan 'steps' must be an array.")
        objective = out.get("objective", out.get("task", out.get("goal", "")))
        out["objective"] = "" if objective is None else str(objective)
        notes = out.get("notes", out.get("note", ""))
        out["notes"] = "" if notes is None else str(notes)
        return out


def parse_plan_text(text: str, *, max_steps: int = 8) -> dict:
    """Parse model text into the internal plan dict.

    Returns ``{"task", "steps", "notes"}``. Raises :class:`PlanParseError` when
    the payload is not a valid plan or a step carries malformed arguments.
    """
    payload = extract_json_object(text)
    try:
        model = PlanPayload.model_validate(payload)
    except (ValidationError, ValueError) as exc:
        detail = ""
        if isinstance(exc, ValidationError):
            detail = "; ".join(
                f"{'.'.join(str(p) for p in err.get('loc', ()))}: {err.get('msg', '')}"
                for err in exc.errors()[:4]
            )
        raise PlanParseError(f"Model plan failed schema validation: {detail or exc}", stage="validate", details=detail) from exc
    steps: list[dict] = []
    notes = model.notes[:1000]
    for step in model.steps[:max_steps]:
        if not step.tool:
            notes = (notes + " Ignored a step without a tool name.").strip()[:1000]
            continue
        steps.append({
            "id": f"step_{len(steps) + 1}",
            "action": (step.action or step.tool)[:120],
            "tool": step.tool,
            "arguments": step.arguments,
            "risk": step.risk if step.risk in ("low", "medium", "high", "critical") else "medium",
            "requires_approval": step.requires_approval,
            "reason": step.reason[:600],
        })
    return {"task": model.objective[:1000], "steps": steps, "notes": notes}
