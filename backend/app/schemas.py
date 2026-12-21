"""Pydantic request models. Loose by design (the UI sends partial patches),
strict about types and lengths."""
from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field


class Loose(BaseModel):
    model_config = ConfigDict(extra="ignore")


class LoginIn(Loose):
    email: str = ""
    password: str = ""


class DemoLoginIn(Loose):
    role: str = "admin"


class GatewayCallIn(Loose):
    agent: str = ""
    tool: str = ""
    args: dict = Field(default_factory=dict)
    idempotency_key: str | None = None


class ApprovalIn(Loose):
    reason: str = ""


class AgentIn(Loose):
    name: str = ""
    description: str = ""
    status: str = "active"
    tools: list[str] | None = None


class AgentPatch(Loose):
    name: str | None = None
    description: str | None = None
    status: str | None = None
    tools: list[str] | None = None


class ToolIn(Loose):
    name: str = ""
    description: str = ""
    sensitivity: str = "medium"
    required_args: list[str] = Field(default_factory=list)
    args_schema: dict | None = None
    is_enabled: bool = True


class ToolPatch(Loose):
    description: str | None = None
    sensitivity: str | None = None
    required_args: list[str] | None = None
    args_schema: dict | None = None
    is_enabled: bool | None = None


class PolicyIn(Loose):
    name: str = ""
    effect: str = "DENY"
    reason_code: str = "CUSTOM_DRAFT"
    rationale: str = ""
    is_enabled: bool = False
    match_tool: str | None = None
    match_agent: str | None = None
    conditions: dict | None = None


class PolicyPatch(Loose):
    name: str | None = None
    effect: str | None = None
    rationale: str | None = None
    is_enabled: bool | None = None
    match_tool: str | None = None
    match_agent: str | None = None
    conditions: dict | None = None


class PolicyTestIn(Loose):
    agent: str = ""
    tool: str = ""
    args: dict = Field(default_factory=dict)


class ActivateIn(Loose):
    is_enabled: bool = True


class RollbackIn(Loose):
    version: int = 1


class UserIn(Loose):
    display_name: str = ""
    email: str = ""
    role: str = "analyst"
    password: str = ""


class UserPatch(Loose):
    role: str | None = None
    is_active: bool | None = None
    display_name: str | None = None


class ProfileIn(Loose):
    display_name: str = ""


class PasswordIn(Loose):
    current_password: str = ""
    new_password: str = ""


class TestRunIn(Loose):
    scenario_id: str | None = None


class NotificationPatch(Loose):
    read: bool = True


class NLInterpretIn(Loose):
    text: str = ""
    answers: dict | None = None
    tool_hint: str | None = None


class AnchorIn(Loose):
    note: str = ""
