"""Relational domain model: organizations, identity, agents, tools, policies, gateway,
approvals, executions, audit chain, security tests, integrations and notifications."""
from __future__ import annotations

import uuid

from sqlalchemy import JSON, Boolean, ForeignKey, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base


def uid(prefix: str = "") -> str:
    return prefix + uuid.uuid4().hex[:8]


class Organization(Base):
    __tablename__ = "organizations"
    id: Mapped[str] = mapped_column(String(64), primary_key=True, default=lambda: uid("org-"))
    name: Mapped[str] = mapped_column(String(160), default="Demo organization")
    created_at: Mapped[str] = mapped_column(String(40))


class User(Base):
    __tablename__ = "users"
    id: Mapped[str] = mapped_column(String(64), primary_key=True, default=lambda: uid("usr-"))
    organization_id: Mapped[str] = mapped_column(ForeignKey("organizations.id"), index=True)
    email: Mapped[str] = mapped_column(String(255), unique=True, index=True)
    password_hash: Mapped[str] = mapped_column(String(255))
    display_name: Mapped[str] = mapped_column(String(120))
    role: Mapped[str] = mapped_column(String(20), index=True)  # admin | analyst | approver
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[str] = mapped_column(String(40))
    last_login_at: Mapped[str | None] = mapped_column(String(40), nullable=True)


class Session(Base):
    __tablename__ = "sessions"
    id: Mapped[str] = mapped_column(String(64), primary_key=True, default=lambda: uid("ses-"))
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id"), index=True)
    token_hash: Mapped[str] = mapped_column(String(64), unique=True, index=True)
    created_at: Mapped[str] = mapped_column(String(40))
    expires_at: Mapped[str] = mapped_column(String(40), index=True)
    revoked_at: Mapped[str | None] = mapped_column(String(40), nullable=True)
    ip: Mapped[str | None] = mapped_column(String(64), nullable=True)
    user_agent: Mapped[str | None] = mapped_column(String(255), nullable=True)


class Agent(Base):
    __tablename__ = "agents"
    id: Mapped[str] = mapped_column(String(64), primary_key=True, default=lambda: uid("agt-"))
    organization_id: Mapped[str] = mapped_column(ForeignKey("organizations.id"), index=True)
    name: Mapped[str] = mapped_column(String(80), index=True)
    description: Mapped[str] = mapped_column(String(300), default="")
    owner: Mapped[str] = mapped_column(String(120), default="")
    status: Mapped[str] = mapped_column(String(20), default="active")
    environment: Mapped[str] = mapped_column(String(30), default="demo")
    last_seen_at: Mapped[str | None] = mapped_column(String(40), nullable=True)
    created_at: Mapped[str] = mapped_column(String(40))
    permissions: Mapped[list[AgentToolPermission]] = relationship(back_populates="agent", cascade="all, delete-orphan")
    __table_args__ = (UniqueConstraint("organization_id", "name", name="uq_agent_org_name"),)


class ToolDefinition(Base):
    __tablename__ = "tool_definitions"
    id: Mapped[str] = mapped_column(String(64), primary_key=True, default=lambda: uid("tool-"))
    organization_id: Mapped[str] = mapped_column(ForeignKey("organizations.id"), index=True)
    name: Mapped[str] = mapped_column(String(50), index=True)
    description: Mapped[str] = mapped_column(String(300), default="")
    sensitivity: Mapped[str] = mapped_column(String(20), default="medium")
    required_args: Mapped[list] = mapped_column(JSON, default=list)
    args_schema: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    adapter_name: Mapped[str] = mapped_column(String(40), default="synthetic")
    is_enabled: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[str] = mapped_column(String(40))
    __table_args__ = (UniqueConstraint("organization_id", "name", name="uq_tool_org_name"),)


class AgentToolPermission(Base):
    __tablename__ = "agent_tool_permissions"
    id: Mapped[str] = mapped_column(String(64), primary_key=True, default=lambda: uid("perm-"))
    agent_id: Mapped[str] = mapped_column(ForeignKey("agents.id"), index=True)
    tool_name: Mapped[str] = mapped_column(String(50), index=True)
    agent: Mapped[Agent] = relationship(back_populates="permissions")
    __table_args__ = (UniqueConstraint("agent_id", "tool_name", name="uq_agent_tool"),)


class Policy(Base):
    __tablename__ = "policies"
    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    organization_id: Mapped[str] = mapped_column(ForeignKey("organizations.id"), index=True)
    name: Mapped[str] = mapped_column(String(160))
    effect: Mapped[str] = mapped_column(String(30), default="DENY")
    reason_code: Mapped[str] = mapped_column(String(60), default="CUSTOM_DRAFT")
    rationale: Mapped[str] = mapped_column(Text, default="")
    version: Mapped[int] = mapped_column(Integer, default=1)
    is_enabled: Mapped[bool] = mapped_column(Boolean, default=False)
    match_tool: Mapped[str | None] = mapped_column(String(80), nullable=True)
    match_agent: Mapped[str | None] = mapped_column(String(80), nullable=True)
    conditions: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    match_tool: Mapped[str | None] = mapped_column(String(80), nullable=True)
    match_agent: Mapped[str | None] = mapped_column(String(80), nullable=True)
    conditions: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    updated_at: Mapped[str] = mapped_column(String(40))
    update_note: Mapped[str] = mapped_column(String(200), default="")
    versions: Mapped[list[PolicyVersion]] = relationship(back_populates="policy", cascade="all, delete-orphan")


class PolicyVersion(Base):
    __tablename__ = "policy_versions"
    id: Mapped[str] = mapped_column(String(64), primary_key=True, default=lambda: uid("pver-"))
    policy_id: Mapped[str] = mapped_column(ForeignKey("policies.id"), index=True)
    version: Mapped[int] = mapped_column(Integer)
    name: Mapped[str] = mapped_column(String(160))
    effect: Mapped[str] = mapped_column(String(30))
    reason_code: Mapped[str] = mapped_column(String(60))
    rationale: Mapped[str] = mapped_column(Text, default="")
    is_enabled: Mapped[bool] = mapped_column(Boolean, default=False)
    match_tool: Mapped[str | None] = mapped_column(String(80), nullable=True)
    match_agent: Mapped[str | None] = mapped_column(String(80), nullable=True)
    conditions: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    at: Mapped[str] = mapped_column(String(40))
    by: Mapped[str] = mapped_column(String(120), default="system")
    policy: Mapped[Policy] = relationship(back_populates="versions")
    __table_args__ = (UniqueConstraint("policy_id", "version", "at", name="uq_policy_version_snapshot"),)


class ActionRequest(Base):
    __tablename__ = "action_requests"
    id: Mapped[str] = mapped_column(String(64), primary_key=True, default=lambda: uid("req-"))
    organization_id: Mapped[str] = mapped_column(ForeignKey("organizations.id"), index=True)
    agent_id: Mapped[str | None] = mapped_column(String(64), nullable=True, index=True)
    agent_name: Mapped[str] = mapped_column(String(80), index=True)
    tool_name: Mapped[str] = mapped_column(String(50), index=True)
    arguments: Mapped[dict] = mapped_column(JSON, default=dict)
    arguments_preview: Mapped[dict] = mapped_column(JSON, default=dict)
    arguments_hash: Mapped[str] = mapped_column(String(64))
    decision: Mapped[str] = mapped_column(String(30), index=True)
    reason_code: Mapped[str] = mapped_column(String(60))
    reason: Mapped[str] = mapped_column(Text, default="")
    policy_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    policy_version: Mapped[int | None] = mapped_column(Integer, nullable=True)
    status: Mapped[str] = mapped_column(String(30), index=True)
    created_at: Mapped[str] = mapped_column(String(40), index=True)
    completed_at: Mapped[str | None] = mapped_column(String(40), nullable=True)
    duration_ms: Mapped[int | None] = mapped_column(Integer, nullable=True)
    idempotency_key: Mapped[str | None] = mapped_column(String(100), unique=True, nullable=True)
    month: Mapped[str | None] = mapped_column(String(8), nullable=True, index=True)


class Approval(Base):
    __tablename__ = "approvals"
    id: Mapped[str] = mapped_column(String(64), primary_key=True, default=lambda: uid("apr-"))
    organization_id: Mapped[str] = mapped_column(ForeignKey("organizations.id"), index=True)
    action_request_id: Mapped[str] = mapped_column(ForeignKey("action_requests.id"), index=True)
    agent_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    agent_name: Mapped[str] = mapped_column(String(80))
    tool_name: Mapped[str] = mapped_column(String(50))
    arguments: Mapped[dict] = mapped_column(JSON, default=dict)
    arguments_preview: Mapped[dict] = mapped_column(JSON, default=dict)
    arguments_hash: Mapped[str] = mapped_column(String(64))
    status: Mapped[str] = mapped_column(String(20), default="pending", index=True)
    reason_code: Mapped[str] = mapped_column(String(60))
    policy_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    policy_version: Mapped[int | None] = mapped_column(Integer, nullable=True)
    risk: Mapped[str] = mapped_column(String(20), default="medium")
    expires_at: Mapped[str] = mapped_column(String(40), index=True)
    created_at: Mapped[str] = mapped_column(String(40))
    reviewed_by: Mapped[str | None] = mapped_column(String(120), nullable=True)
    reviewed_by_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    review_reason: Mapped[str] = mapped_column(Text, default="")
    reviewed_at: Mapped[str | None] = mapped_column(String(40), nullable=True)
    consumed_at: Mapped[str | None] = mapped_column(String(40), nullable=True)


class ExecutionRecord(Base):
    __tablename__ = "execution_records"
    id: Mapped[str] = mapped_column(String(64), primary_key=True, default=lambda: uid("exe-"))
    organization_id: Mapped[str] = mapped_column(ForeignKey("organizations.id"), index=True)
    action_request_id: Mapped[str] = mapped_column(ForeignKey("action_requests.id"), index=True)
    approval_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    tool_name: Mapped[str] = mapped_column(String(50), index=True)
    status: Mapped[str] = mapped_column(String(20), default="succeeded")
    result: Mapped[dict] = mapped_column(JSON, default=dict)
    invoked: Mapped[bool] = mapped_column(Boolean, default=True)
    duration_ms: Mapped[int] = mapped_column(Integer, default=0)
    created_at: Mapped[str] = mapped_column(String(40))


class AuditEvent(Base):
    __tablename__ = "audit_events"
    id: Mapped[str] = mapped_column(String(64), primary_key=True, default=lambda: uid("evt-"))
    organization_id: Mapped[str] = mapped_column(ForeignKey("organizations.id"), index=True)
    sequence_number: Mapped[int] = mapped_column(Integer, index=True)
    event_type: Mapped[str] = mapped_column(String(60), index=True)
    actor_type: Mapped[str] = mapped_column(String(20), default="system")
    actor_id: Mapped[str | None] = mapped_column(String(255), nullable=True)
    action_request_id: Mapped[str | None] = mapped_column(String(64), nullable=True, index=True)
    decision: Mapped[str | None] = mapped_column(String(20), nullable=True, index=True)
    reason_code: Mapped[str | None] = mapped_column(String(60), nullable=True)
    policy_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    policy_version: Mapped[int | None] = mapped_column(Integer, nullable=True)
    created_at: Mapped[str] = mapped_column(String(40))
    previous_hash: Mapped[str] = mapped_column(String(64))
    event_hash: Mapped[str] = mapped_column(String(64), index=True)
    __table_args__ = (UniqueConstraint("organization_id", "sequence_number", name="uq_audit_org_sequence"),)


class SecurityTestRun(Base):
    __tablename__ = "security_test_runs"
    id: Mapped[str] = mapped_column(String(64), primary_key=True, default=lambda: uid("run-"))
    organization_id: Mapped[str] = mapped_column(ForeignKey("organizations.id"), index=True)
    ran_by: Mapped[str] = mapped_column(String(120))
    ran_by_id: Mapped[str] = mapped_column(String(64))
    ran_at: Mapped[str] = mapped_column(String(40))
    duration_ms: Mapped[int] = mapped_column(Integer, default=0)
    passed: Mapped[int] = mapped_column(Integer, default=0)
    total: Mapped[int] = mapped_column(Integer, default=0)
    scenario_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    partial: Mapped[bool] = mapped_column(Boolean, default=False)
    results: Mapped[list[SecurityTestResult]] = relationship(back_populates="run", cascade="all, delete-orphan")


class SecurityTestResult(Base):
    __tablename__ = "security_test_results"
    id: Mapped[str] = mapped_column(String(64), primary_key=True, default=lambda: uid("res-"))
    run_id: Mapped[str] = mapped_column(ForeignKey("security_test_runs.id"), index=True)
    scenario_id: Mapped[str] = mapped_column(String(64))
    label: Mapped[str] = mapped_column(String(160))
    category: Mapped[str] = mapped_column(String(80))
    expected: Mapped[str] = mapped_column(String(40))
    actual: Mapped[str | None] = mapped_column(String(60), nullable=True)
    passed: Mapped[bool] = mapped_column(Boolean, default=False)
    reason_code: Mapped[str | None] = mapped_column(String(60), nullable=True)
    evidence: Mapped[dict] = mapped_column(JSON, default=dict)
    request_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    invocation_delta: Mapped[int] = mapped_column(Integer, default=0)
    duration_ms: Mapped[int] = mapped_column(Integer, default=0)
    run: Mapped[SecurityTestRun] = relationship(back_populates="results")


class AuditAnchor(Base):
    """Signed checkpoint of the audit chain head. Anchors make truncation or a
    full-chain rewrite detectable even if every hash is rebuilt."""
    __tablename__ = "audit_anchors"
    id: Mapped[str] = mapped_column(String(64), primary_key=True, default=lambda: uid("anc-"))
    organization_id: Mapped[str] = mapped_column(ForeignKey("organizations.id"), index=True)
    sequence_number: Mapped[int] = mapped_column(Integer)
    event_hash: Mapped[str] = mapped_column(String(64))
    created_at: Mapped[str] = mapped_column(String(40))
    created_by: Mapped[str] = mapped_column(String(120))
    note: Mapped[str] = mapped_column(String(200), default="")
    signature: Mapped[str] = mapped_column(String(64))
    __table_args__ = (UniqueConstraint("organization_id", "sequence_number", name="uq_anchor_org_sequence"),)


class IntegrationConfiguration(Base):
    __tablename__ = "integration_configurations"
    id: Mapped[str] = mapped_column(String(64), primary_key=True, default=lambda: uid("int-"))
    organization_id: Mapped[str] = mapped_column(ForeignKey("organizations.id"), index=True)
    name: Mapped[str] = mapped_column(String(80))
    kind: Mapped[str] = mapped_column(String(40))  # agt | mcp | openai
    config: Mapped[dict] = mapped_column(JSON, default=dict)
    enabled: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[str] = mapped_column(String(40))


class Notification(Base):
    __tablename__ = "notifications"
    id: Mapped[str] = mapped_column(String(64), primary_key=True, default=lambda: uid("ntf-"))
    organization_id: Mapped[str] = mapped_column(ForeignKey("organizations.id"), index=True)
    user_id: Mapped[str | None] = mapped_column(String(64), nullable=True, index=True)
    type: Mapped[str] = mapped_column(String(40), default="approval")
    title: Mapped[str] = mapped_column(String(160))
    body: Mapped[str] = mapped_column(Text, default="")
    read: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[str] = mapped_column(String(40))


class SimulatedEmail(Base):
    """Email-simulator outbox. Nothing is sent; this is the reviewable record."""
    __tablename__ = "simulated_emails"
    id: Mapped[str] = mapped_column(String(64), primary_key=True, default=lambda: uid("eml-"))
    organization_id: Mapped[str] = mapped_column(ForeignKey("organizations.id"), index=True)
    action_request_id: Mapped[str | None] = mapped_column(String(64), nullable=True, index=True)
    to_address: Mapped[str] = mapped_column(String(255))
    subject: Mapped[str] = mapped_column(String(255), default="")
    body: Mapped[str] = mapped_column(Text, default="")
    status: Mapped[str] = mapped_column(String(30), default="simulated")
    created_at: Mapped[str] = mapped_column(String(40))


class Customer(Base):
    """Synthetic CRM customer record. Scoped per organization; never real data."""
    __tablename__ = "customers"
    id: Mapped[str] = mapped_column(String(64), primary_key=True, default=lambda: uid("cus-"))
    organization_id: Mapped[str] = mapped_column(ForeignKey("organizations.id"), index=True)
    customer_id: Mapped[str] = mapped_column(String(64), index=True)
    name: Mapped[str] = mapped_column(String(160))
    email: Mapped[str] = mapped_column(String(255), default="")
    phone: Mapped[str] = mapped_column(String(40), default="")
    region: Mapped[str] = mapped_column(String(60), default="")
    tier: Mapped[str] = mapped_column(String(40), default="standard")
    credit_limit: Mapped[int] = mapped_column(Integer, default=0)
    status: Mapped[str] = mapped_column(String(30), default="active")
    contacts: Mapped[list] = mapped_column(JSON, default=list)
    created_at: Mapped[str] = mapped_column(String(40))
    updated_at: Mapped[str] = mapped_column(String(40))
    __table_args__ = (UniqueConstraint("organization_id", "customer_id", name="uq_customer_org_customer"),)


class SandboxTransfer(Base):
    """Strictly synthetic transfer ledger. No real money, no payment rail."""
    __tablename__ = "sandbox_transfers"
    id: Mapped[str] = mapped_column(String(64), primary_key=True, default=lambda: uid("txn-"))
    organization_id: Mapped[str] = mapped_column(ForeignKey("organizations.id"), index=True)
    transfer_id: Mapped[str] = mapped_column(String(64), index=True)
    action_request_id: Mapped[str | None] = mapped_column(String(64), nullable=True, index=True)
    approval_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    from_account: Mapped[str] = mapped_column(String(64))
    to_account: Mapped[str] = mapped_column(String(64))
    amount_paise: Mapped[int] = mapped_column(Integer)
    currency: Mapped[str] = mapped_column(String(8), default="INR")
    idempotency_key: Mapped[str] = mapped_column(String(120), index=True)
    status: Mapped[str] = mapped_column(String(30), default="posted")
    label: Mapped[str] = mapped_column(String(160), default="SANDBOX SIMULATION — NO REAL MONEY TRANSFERRED.")
    reference: Mapped[str] = mapped_column(String(255), default="")
    receipt_id: Mapped[str] = mapped_column(String(64), default="")
    created_at: Mapped[str] = mapped_column(String(40))
    __table_args__ = (UniqueConstraint("organization_id", "idempotency_key", name="uq_sandbox_transfer_org_idem"),)


class AgentThread(Base):
    """A persisted agent-workspace conversation."""
    __tablename__ = "agent_threads"
    id: Mapped[str] = mapped_column(String(64), primary_key=True, default=lambda: uid("thr-"))
    organization_id: Mapped[str] = mapped_column(ForeignKey("organizations.id"), index=True)
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id"), index=True)
    agent_name: Mapped[str] = mapped_column(String(80), default="WorkspaceBot")
    title: Mapped[str] = mapped_column(String(160), default="New session")
    created_at: Mapped[str] = mapped_column(String(40))
    updated_at: Mapped[str] = mapped_column(String(40))
    messages: Mapped[list[AgentThreadMessage]] = relationship(back_populates="thread", cascade="all, delete-orphan")


class AgentThreadMessage(Base):
    __tablename__ = "agent_thread_messages"
    id: Mapped[str] = mapped_column(String(64), primary_key=True, default=lambda: uid("msg-"))
    thread_id: Mapped[str] = mapped_column(ForeignKey("agent_threads.id"), index=True)
    role: Mapped[str] = mapped_column(String(20))  # user | assistant
    content: Mapped[str] = mapped_column(Text, default="")
    steps: Mapped[list] = mapped_column(JSON, default=list)
    model_mode: Mapped[str] = mapped_column(String(30), default="deterministic")
    created_at: Mapped[str] = mapped_column(String(40))
    thread: Mapped[AgentThread] = relationship(back_populates="messages")
