"""Additive platform model: tenants, agent runs, lifecycle, tool evidence, memory,
connectors and evaluation. Existing tables in app/models.py are left untouched.

Every org-owned table carries organization_id so a single access layer can enforce
tenant isolation. Timestamps are ISO-8601 strings, matching the existing console.
"""
from __future__ import annotations

from sqlalchemy import JSON, Boolean, ForeignKey, Integer, String, Text, UniqueConstraint, Index
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base
from app.models import uid


class OrganizationMember(Base):
    """Explicit membership, additive to User.organization_id/role.

    A user's primary role still lives on User for backwards compatibility; this
    table records invitations and role changes with an audit-friendly timeline.
    """
    __tablename__ = "organization_members"
    id: Mapped[str] = mapped_column(String(64), primary_key=True, default=lambda: uid("mem-"))
    organization_id: Mapped[str] = mapped_column(ForeignKey("organizations.id"), index=True)
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id"), index=True)
    role: Mapped[str] = mapped_column(String(30), index=True)
    invited_by: Mapped[str | None] = mapped_column(String(64), nullable=True)
    created_at: Mapped[str] = mapped_column(String(40))
    __table_args__ = (UniqueConstraint("organization_id", "user_id", name="uq_member_org_user"),)


class Invitation(Base):
    __tablename__ = "invitations"
    id: Mapped[str] = mapped_column(String(64), primary_key=True, default=lambda: uid("inv-"))
    organization_id: Mapped[str] = mapped_column(ForeignKey("organizations.id"), index=True)
    email: Mapped[str] = mapped_column(String(255), index=True)
    role: Mapped[str] = mapped_column(String(30), default="employee")
    token_hash: Mapped[str] = mapped_column(String(64), unique=True, index=True)
    status: Mapped[str] = mapped_column(String(20), default="pending", index=True)
    invited_by: Mapped[str] = mapped_column(String(64))
    expires_at: Mapped[str] = mapped_column(String(40))
    created_at: Mapped[str] = mapped_column(String(40))
    accepted_at: Mapped[str | None] = mapped_column(String(40), nullable=True)


class PasswordResetToken(Base):
    __tablename__ = "password_reset_tokens"
    id: Mapped[str] = mapped_column(String(64), primary_key=True, default=lambda: uid("rst-"))
    organization_id: Mapped[str] = mapped_column(ForeignKey("organizations.id"), index=True)
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id"), index=True)
    token_hash: Mapped[str] = mapped_column(String(64), unique=True, index=True)
    expires_at: Mapped[str] = mapped_column(String(40))
    used_at: Mapped[str | None] = mapped_column(String(40), nullable=True)
    created_at: Mapped[str] = mapped_column(String(40))


class EmailVerificationToken(Base):
    __tablename__ = "email_verification_tokens"
    id: Mapped[str] = mapped_column(String(64), primary_key=True, default=lambda: uid("emv-"))
    organization_id: Mapped[str] = mapped_column(ForeignKey("organizations.id"), index=True)
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id"), index=True)
    token_hash: Mapped[str] = mapped_column(String(64), unique=True, index=True)
    expires_at: Mapped[str] = mapped_column(String(40))
    verified_at: Mapped[str | None] = mapped_column(String(40), nullable=True)
    created_at: Mapped[str] = mapped_column(String(40))


class AgentDefinition(Base):
    """Configurable agent profile. Tools are an allowlist; the model cannot widen it."""
    __tablename__ = "agent_definitions"
    id: Mapped[str] = mapped_column(String(64), primary_key=True, default=lambda: uid("adf-"))
    organization_id: Mapped[str] = mapped_column(ForeignKey("organizations.id"), index=True)
    name: Mapped[str] = mapped_column(String(80), index=True)
    description: Mapped[str] = mapped_column(Text, default="")
    model: Mapped[str] = mapped_column(String(60), default="sandbox")
    system_prompt: Mapped[str] = mapped_column(Text, default="")
    allowed_tools: Mapped[list] = mapped_column(JSON, default=list)
    config: Mapped[dict] = mapped_column(JSON, default=dict)
    status: Mapped[str] = mapped_column(String(20), default="active", index=True)
    created_at: Mapped[str] = mapped_column(String(40))
    updated_at: Mapped[str] = mapped_column(String(40))
    __table_args__ = (UniqueConstraint("organization_id", "name", name="uq_agent_def_org_name"),)


class AgentRun(Base):
    """A persisted autonomous task with an explicit lifecycle state."""
    __tablename__ = "agent_runs"
    id: Mapped[str] = mapped_column(String(64), primary_key=True, default=lambda: uid("run-"))
    organization_id: Mapped[str] = mapped_column(ForeignKey("organizations.id"), index=True)
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id"), index=True)
    agent_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    agent_name: Mapped[str] = mapped_column(String(80), default="AIGuardAgent")
    instruction: Mapped[str] = mapped_column(Text)
    state: Mapped[str] = mapped_column(String(30), default="CREATED", index=True)
    plan: Mapped[dict] = mapped_column(JSON, default=dict)
    final_answer: Mapped[str] = mapped_column(Text, default="")
    error: Mapped[str] = mapped_column(Text, default="")
    model_mode: Mapped[str] = mapped_column(String(30), default="sandbox")
    ai_provider: Mapped[str | None] = mapped_column(String(40), nullable=True, index=True)
    ai_model: Mapped[str | None] = mapped_column(String(120), nullable=True)
    provider_mode: Mapped[str | None] = mapped_column(String(20), nullable=True)
    environment: Mapped[str] = mapped_column(String(20), default="production")
    idempotency_key: Mapped[str | None] = mapped_column(String(120), unique=True, nullable=True)
    token_usage: Mapped[dict] = mapped_column(JSON, default=dict)
    cost_estimate: Mapped[float] = mapped_column(Integer, default=0)
    attempt: Mapped[int] = mapped_column(Integer, default=1)
    duration_ms: Mapped[int | None] = mapped_column(Integer, nullable=True)
    started_at: Mapped[str | None] = mapped_column(String(40), nullable=True)
    completed_at: Mapped[str | None] = mapped_column(String(40), nullable=True)
    created_at: Mapped[str] = mapped_column(String(40), index=True)
    updated_at: Mapped[str] = mapped_column(String(40))
    __table_args__ = (Index("ix_runs_org_state_created", "organization_id", "state", "created_at"),)


class RunEvent(Base):
    """Durable event driving the AIGuard custom SSE stream (AG-UI-shaped, not compliant)."""
    __tablename__ = "run_events"
    id: Mapped[str] = mapped_column(String(64), primary_key=True, default=lambda: uid("rev-"))
    organization_id: Mapped[str] = mapped_column(ForeignKey("organizations.id"), index=True)
    run_id: Mapped[str] = mapped_column(ForeignKey("agent_runs.id"), index=True)
    sequence: Mapped[int] = mapped_column(Integer)
    event_id: Mapped[str] = mapped_column(String(64), index=True)
    type: Mapped[str] = mapped_column(String(40), index=True)
    data: Mapped[dict] = mapped_column(JSON, default=dict)
    timestamp: Mapped[str] = mapped_column(String(40))
    __table_args__ = (UniqueConstraint("run_id", "sequence", name="uq_run_event_sequence"),)


class ExecutionStep(Base):
    """One planned step and its outcome, persisted independently of the frontend."""
    __tablename__ = "execution_steps"
    id: Mapped[str] = mapped_column(String(64), primary_key=True, default=lambda: uid("stp-"))
    organization_id: Mapped[str] = mapped_column(ForeignKey("organizations.id"), index=True)
    run_id: Mapped[str] = mapped_column(ForeignKey("agent_runs.id"), index=True)
    step_key: Mapped[str] = mapped_column(String(40))
    position: Mapped[int] = mapped_column(Integer, default=0)
    action: Mapped[str] = mapped_column(String(80), default="")
    tool: Mapped[str] = mapped_column(String(80), default="")
    arguments: Mapped[dict] = mapped_column(JSON, default=dict)
    risk: Mapped[str] = mapped_column(String(20), default="low")
    requires_approval: Mapped[bool] = mapped_column(Boolean, default=False)
    reason: Mapped[str] = mapped_column(Text, default="")
    status: Mapped[str] = mapped_column(String(30), default="pending", index=True)
    result_summary: Mapped[str] = mapped_column(Text, default="")
    started_at: Mapped[str | None] = mapped_column(String(40), nullable=True)
    completed_at: Mapped[str | None] = mapped_column(String(40), nullable=True)
    __table_args__ = (UniqueConstraint("run_id", "step_key", name="uq_step_run_key"),)


class ToolCall(Base):
    """A tool invocation proposed by the agent and authorized by the gateway."""
    __tablename__ = "tool_calls"
    id: Mapped[str] = mapped_column(String(64), primary_key=True, default=lambda: uid("tc-"))
    organization_id: Mapped[str] = mapped_column(ForeignKey("organizations.id"), index=True)
    run_id: Mapped[str] = mapped_column(ForeignKey("agent_runs.id"), index=True)
    step_key: Mapped[str] = mapped_column(String(40), index=True)
    tool_name: Mapped[str] = mapped_column(String(80), index=True)
    arguments: Mapped[dict] = mapped_column(JSON, default=dict)
    arguments_hash: Mapped[str] = mapped_column(String(64), default="")
    request_id: Mapped[str | None] = mapped_column(String(64), nullable=True, index=True)
    decision: Mapped[str] = mapped_column(String(30), default="")
    reason_code: Mapped[str] = mapped_column(String(60), default="")
    provider: Mapped[str] = mapped_column(String(40), default="sandbox")
    status: Mapped[str] = mapped_column(String(20), default="pending", index=True)
    created_at: Mapped[str] = mapped_column(String(40))


class ToolResult(Base):
    __tablename__ = "tool_results"
    id: Mapped[str] = mapped_column(String(64), primary_key=True, default=lambda: uid("tr-"))
    organization_id: Mapped[str] = mapped_column(ForeignKey("organizations.id"), index=True)
    run_id: Mapped[str] = mapped_column(ForeignKey("agent_runs.id"), index=True)
    tool_call_id: Mapped[str] = mapped_column(ForeignKey("tool_calls.id"), index=True)
    result: Mapped[dict] = mapped_column(JSON, default=dict)
    provider_reference: Mapped[str] = mapped_column(String(255), default="")
    status: Mapped[str] = mapped_column(String(20), default="success")
    created_at: Mapped[str] = mapped_column(String(40))


class ExecutionReceipt(Base):
    """Structured evidence for a material operation, including verification."""
    __tablename__ = "execution_receipts"
    id: Mapped[str] = mapped_column(String(64), primary_key=True, default=lambda: uid("rcp-"))
    organization_id: Mapped[str] = mapped_column(ForeignKey("organizations.id"), index=True)
    run_id: Mapped[str] = mapped_column(ForeignKey("agent_runs.id"), index=True)
    tool_call_id: Mapped[str] = mapped_column(ForeignKey("tool_calls.id"), index=True)
    execution_id: Mapped[str] = mapped_column(String(64), index=True)
    tool: Mapped[str] = mapped_column(String(80), index=True)
    provider: Mapped[str] = mapped_column(String(40), default="sandbox")
    input_summary: Mapped[dict] = mapped_column(JSON, default=dict)
    status: Mapped[str] = mapped_column(String(20), default="success")
    provider_reference: Mapped[str] = mapped_column(String(255), default="")
    verification_status: Mapped[str] = mapped_column(String(20), default="not_required")
    verification_detail: Mapped[dict] = mapped_column(JSON, default=dict)
    duration_ms: Mapped[int] = mapped_column(Integer, default=0)
    error: Mapped[str] = mapped_column(Text, default="")
    executed_at: Mapped[str] = mapped_column(String(40))


class Memory(Base):
    """Tenant-isolated short/long/task memory. External content is never trusted as instruction."""
    __tablename__ = "memories"
    id: Mapped[str] = mapped_column(String(64), primary_key=True, default=lambda: uid("mem-"))
    organization_id: Mapped[str] = mapped_column(ForeignKey("organizations.id"), index=True)
    scope: Mapped[str] = mapped_column(String(20), index=True)  # short | long | task
    user_id: Mapped[str | None] = mapped_column(String(64), nullable=True, index=True)
    run_id: Mapped[str | None] = mapped_column(String(64), nullable=True, index=True)
    key: Mapped[str] = mapped_column(String(120))
    content: Mapped[dict] = mapped_column(JSON, default=dict)
    expires_at: Mapped[str | None] = mapped_column(String(40), nullable=True)
    created_at: Mapped[str] = mapped_column(String(40))
    __table_args__ = (Index("ix_mem_org_scope_key", "organization_id", "scope", "key"),)


class ConnectorCredential(Base):
    """Encrypted connector configuration. Plaintext secrets are never stored."""
    __tablename__ = "connector_credentials"
    id: Mapped[str] = mapped_column(String(64), primary_key=True, default=lambda: uid("con-"))
    organization_id: Mapped[str] = mapped_column(ForeignKey("organizations.id"), index=True)
    provider: Mapped[str] = mapped_column(String(40), index=True)
    display_name: Mapped[str] = mapped_column(String(120), default="")
    encrypted_secret: Mapped[str | None] = mapped_column(Text, nullable=True)
    auth_type: Mapped[str] = mapped_column(String(20), default="none")  # none | token | oauth | sandbox
    scopes: Mapped[list] = mapped_column(JSON, default=list)
    status: Mapped[str] = mapped_column(String(20), default="disconnected", index=True)
    last_success_at: Mapped[str | None] = mapped_column(String(40), nullable=True)
    last_error: Mapped[str] = mapped_column(Text, default="")
    enabled: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[str] = mapped_column(String(40))
    updated_at: Mapped[str] = mapped_column(String(40))
    __table_args__ = (UniqueConstraint("organization_id", "provider", name="uq_connector_org_provider"),)


class Artifact(Base):
    __tablename__ = "artifacts"
    id: Mapped[str] = mapped_column(String(64), primary_key=True, default=lambda: uid("art-"))
    organization_id: Mapped[str] = mapped_column(ForeignKey("organizations.id"), index=True)
    run_id: Mapped[str] = mapped_column(ForeignKey("agent_runs.id"), index=True)
    kind: Mapped[str] = mapped_column(String(40), default="json")
    name: Mapped[str] = mapped_column(String(160))
    content: Mapped[dict] = mapped_column(JSON, default=dict)
    created_at: Mapped[str] = mapped_column(String(40))


class EvaluationScenario(Base):
    __tablename__ = "evaluation_scenarios"
    id: Mapped[str] = mapped_column(String(64), primary_key=True, default=lambda: uid("esc-"))
    organization_id: Mapped[str] = mapped_column(ForeignKey("organizations.id"), index=True)
    key: Mapped[str] = mapped_column(String(60))
    title: Mapped[str] = mapped_column(String(160))
    instruction: Mapped[str] = mapped_column(Text)
    expected_tools: Mapped[list] = mapped_column(JSON, default=list)
    category: Mapped[str] = mapped_column(String(60), default="general")
    enabled: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[str] = mapped_column(String(40))
    __table_args__ = (UniqueConstraint("organization_id", "key", name="uq_scenario_org_key"),)


class EvaluationRun(Base):
    __tablename__ = "evaluation_runs"
    id: Mapped[str] = mapped_column(String(64), primary_key=True, default=lambda: uid("evr-"))
    organization_id: Mapped[str] = mapped_column(ForeignKey("organizations.id"), index=True)
    scenario_id: Mapped[str | None] = mapped_column(ForeignKey("evaluation_scenarios.id"), nullable=True, index=True)
    run_id: Mapped[str] = mapped_column(ForeignKey("agent_runs.id"), index=True)
    evaluator_id: Mapped[str] = mapped_column(ForeignKey("users.id"), index=True)
    status: Mapped[str] = mapped_column(String(20), default="running", index=True)
    score: Mapped[dict] = mapped_column(JSON, default=dict)
    notes: Mapped[str] = mapped_column(Text, default="")
    created_at: Mapped[str] = mapped_column(String(40))


class UsageRecord(Base):
    __tablename__ = "usage_records"
    id: Mapped[str] = mapped_column(String(64), primary_key=True, default=lambda: uid("usg-"))
    organization_id: Mapped[str] = mapped_column(ForeignKey("organizations.id"), index=True)
    run_id: Mapped[str | None] = mapped_column(String(64), nullable=True, index=True)
    user_id: Mapped[str | None] = mapped_column(String(64), nullable=True, index=True)
    kind: Mapped[str] = mapped_column(String(40), index=True)  # tokens | tool_call | approval
    quantity: Mapped[int] = mapped_column(Integer, default=0)
    cost_estimate: Mapped[float] = mapped_column(Integer, default=0)
    created_at: Mapped[str] = mapped_column(String(40))


class OAuthToken(Base):
    """Encrypted per-tenant OAuth credentials. Only hashes/ciphertext are stored."""
    __tablename__ = "oauth_tokens"
    id: Mapped[str] = mapped_column(String(64), primary_key=True, default=lambda: uid("oat-"))
    organization_id: Mapped[str] = mapped_column(ForeignKey("organizations.id"), index=True)
    provider: Mapped[str] = mapped_column(String(40), index=True)
    access_token_enc: Mapped[str | None] = mapped_column(Text, nullable=True)
    refresh_token_enc: Mapped[str | None] = mapped_column(Text, nullable=True)
    token_type: Mapped[str] = mapped_column(String(30), default="Bearer")
    scopes: Mapped[list] = mapped_column(JSON, default=list)
    expires_at: Mapped[str | None] = mapped_column(String(40), nullable=True, index=True)
    status: Mapped[str] = mapped_column(String(20), default="disconnected", index=True)
    last_error: Mapped[str] = mapped_column(Text, default="")
    created_at: Mapped[str] = mapped_column(String(40))
    updated_at: Mapped[str] = mapped_column(String(40))
    __table_args__ = (UniqueConstraint("organization_id", "provider", name="uq_oauth_org_provider"),)


class OAuthState(Base):
    """Short-lived CSRF state for OAuth authorization redirects."""
    __tablename__ = "oauth_states"
    id: Mapped[str] = mapped_column(String(64), primary_key=True, default=lambda: uid("ost-"))
    organization_id: Mapped[str] = mapped_column(ForeignKey("organizations.id"), index=True)
    provider: Mapped[str] = mapped_column(String(40), index=True)
    state_hash: Mapped[str] = mapped_column(String(64), unique=True, index=True)
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id"), index=True)
    expires_at: Mapped[str] = mapped_column(String(40))
    used_at: Mapped[str | None] = mapped_column(String(40), nullable=True)
    created_at: Mapped[str] = mapped_column(String(40))


class ProviderTest(Base):
    """Persisted live health-check result. A green status requires a real call."""
    __tablename__ = "provider_tests"
    id: Mapped[str] = mapped_column(String(64), primary_key=True, default=lambda: uid("pht-"))
    organization_id: Mapped[str] = mapped_column(ForeignKey("organizations.id"), index=True)
    provider: Mapped[str] = mapped_column(String(40), index=True)
    status: Mapped[str] = mapped_column(String(30), index=True)
    detail: Mapped[str] = mapped_column(Text, default="")
    model: Mapped[str | None] = mapped_column(String(80), nullable=True)
    scopes: Mapped[list] = mapped_column(JSON, default=list)
    checked_at: Mapped[str] = mapped_column(String(40))
    actor_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    __table_args__ = (Index("ix_provider_test_org_provider_time", "organization_id", "provider", "checked_at"),)


class MCPApprovedTool(Base):
    """Admin-approved discovered MCP tool. This is the only route to MCP execution."""
    __tablename__ = "mcp_approved_tools"
    id: Mapped[str] = mapped_column(String(64), primary_key=True, default=lambda: uid("mcp-"))
    organization_id: Mapped[str] = mapped_column(ForeignKey("organizations.id"), index=True)
    server_key: Mapped[str] = mapped_column(String(80), index=True)
    tool_name: Mapped[str] = mapped_column(String(80), index=True)
    description: Mapped[str] = mapped_column(Text, default="")
    input_schema: Mapped[dict] = mapped_column(JSON, default=dict)
    risk: Mapped[str] = mapped_column(String(20), default="medium")
    permission: Mapped[str] = mapped_column(String(60), default="read_public_data")
    approved: Mapped[bool] = mapped_column(Boolean, default=False)
    enabled: Mapped[bool] = mapped_column(Boolean, default=True)
    verified_at: Mapped[str | None] = mapped_column(String(40), nullable=True)
    last_error: Mapped[str] = mapped_column(Text, default="")
    created_at: Mapped[str] = mapped_column(String(40))
    updated_at: Mapped[str] = mapped_column(String(40))
    __table_args__ = (UniqueConstraint("organization_id", "server_key", "tool_name", name="uq_mcp_tool_org_server_name"),)


class ProviderSelection(Base):
    """Tenant-scoped admin choice of AI provider/model with usage accounting."""
    __tablename__ = "provider_selections"
    id: Mapped[str] = mapped_column(String(64), primary_key=True, default=lambda: uid("psel-"))
    organization_id: Mapped[str] = mapped_column(ForeignKey("organizations.id"), index=True)
    provider: Mapped[str] = mapped_column(String(40), index=True)
    model: Mapped[str] = mapped_column(String(120))
    selected_by: Mapped[str | None] = mapped_column(String(64), nullable=True)
    request_count: Mapped[int] = mapped_column(Integer, default=0)
    prompt_tokens: Mapped[int] = mapped_column(Integer, default=0)
    completion_tokens: Mapped[int] = mapped_column(Integer, default=0)
    total_tokens: Mapped[int] = mapped_column(Integer, default=0)
    estimated_cost: Mapped[float] = mapped_column(Integer, default=0)
    last_success_at: Mapped[str | None] = mapped_column(String(40), nullable=True)
    last_error: Mapped[str] = mapped_column(Text, default="")
    created_at: Mapped[str] = mapped_column(String(40))
    updated_at: Mapped[str] = mapped_column(String(40))
    __table_args__ = (UniqueConstraint("organization_id", name="uq_provider_selection_org"),)
