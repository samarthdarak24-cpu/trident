"""autonomous agent platform: tenants, runs, lifecycle, tools, receipts, memory, evaluator

Revision ID: d7e9f1a2b3c4
Revises: cb399ded1da6
Create Date: 2026-12-14
"""
from __future__ import annotations

from alembic import op
import sqlalchemy as sa

revision = "d7e9f1a2b3c4"
down_revision = "cb399ded1da6"
branch_labels = None
depends_on = None

J = sa.JSON()


def _base(name, extra):
    op.create_table(
        name,
        sa.Column("id", sa.String(64), primary_key=True),
        sa.Column("organization_id", sa.String(64), sa.ForeignKey("organizations.id"), nullable=False, index=True),
        *extra,
    )


def upgrade() -> None:
    op.create_table("organization_members",
        sa.Column("id", sa.String(64), primary_key=True),
        sa.Column("organization_id", sa.String(64), sa.ForeignKey("organizations.id"), nullable=False),
        sa.Column("user_id", sa.String(64), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("role", sa.String(30), nullable=False),
        sa.Column("invited_by", sa.String(64), nullable=True),
        sa.Column("created_at", sa.String(40), nullable=False),
        sa.UniqueConstraint("organization_id", "user_id", name="uq_member_org_user"),
    )
    op.create_table("invitations",
        sa.Column("id", sa.String(64), primary_key=True),
        sa.Column("organization_id", sa.String(64), sa.ForeignKey("organizations.id"), nullable=False),
        sa.Column("email", sa.String(255), nullable=False),
        sa.Column("role", sa.String(30), nullable=False),
        sa.Column("token_hash", sa.String(64), nullable=False, unique=True),
        sa.Column("status", sa.String(20), nullable=False),
        sa.Column("invited_by", sa.String(64), nullable=False),
        sa.Column("expires_at", sa.String(40), nullable=False),
        sa.Column("created_at", sa.String(40), nullable=False),
        sa.Column("accepted_at", sa.String(40), nullable=True),
    )
    for table, user_fk in (("password_reset_tokens", True), ("email_verification_tokens", True)):
        _base(table, [
            sa.Column("user_id", sa.String(64), sa.ForeignKey("users.id"), nullable=False),
            sa.Column("token_hash", sa.String(64), nullable=False, unique=True),
            sa.Column("expires_at", sa.String(40), nullable=False),
            sa.Column("used_at" if "reset" in table else "verified_at", sa.String(40), nullable=True),
            sa.Column("created_at", sa.String(40), nullable=False),
        ])
    op.create_table("agent_definitions",
        sa.Column("id", sa.String(64), primary_key=True),
        sa.Column("organization_id", sa.String(64), sa.ForeignKey("organizations.id"), nullable=False),
        sa.Column("name", sa.String(80), nullable=False),
        sa.Column("description", sa.Text, nullable=False),
        sa.Column("model", sa.String(60), nullable=False),
        sa.Column("system_prompt", sa.Text, nullable=False),
        sa.Column("allowed_tools", J, nullable=False),
        sa.Column("config", J, nullable=False),
        sa.Column("status", sa.String(20), nullable=False),
        sa.Column("created_at", sa.String(40), nullable=False),
        sa.Column("updated_at", sa.String(40), nullable=False),
        sa.UniqueConstraint("organization_id", "name", name="uq_agent_def_org_name"),
    )
    op.create_table("agent_runs",
        sa.Column("id", sa.String(64), primary_key=True),
        sa.Column("organization_id", sa.String(64), sa.ForeignKey("organizations.id"), nullable=False),
        sa.Column("user_id", sa.String(64), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("agent_id", sa.String(64), nullable=True),
        sa.Column("agent_name", sa.String(80), nullable=False),
        sa.Column("instruction", sa.Text, nullable=False),
        sa.Column("state", sa.String(30), nullable=False),
        sa.Column("plan", J, nullable=False),
        sa.Column("final_answer", sa.Text, nullable=False),
        sa.Column("error", sa.Text, nullable=False),
        sa.Column("model_mode", sa.String(30), nullable=False),
        sa.Column("environment", sa.String(20), nullable=False),
        sa.Column("idempotency_key", sa.String(120), nullable=True, unique=True),
        sa.Column("token_usage", J, nullable=False),
        sa.Column("cost_estimate", sa.Integer, nullable=False),
        sa.Column("attempt", sa.Integer, nullable=False),
        sa.Column("duration_ms", sa.Integer, nullable=True),
        sa.Column("started_at", sa.String(40), nullable=True),
        sa.Column("completed_at", sa.String(40), nullable=True),
        sa.Column("created_at", sa.String(40), nullable=False),
        sa.Column("updated_at", sa.String(40), nullable=False),
    )
    op.create_table("run_events",
        sa.Column("id", sa.String(64), primary_key=True),
        sa.Column("organization_id", sa.String(64), sa.ForeignKey("organizations.id"), nullable=False),
        sa.Column("run_id", sa.String(64), sa.ForeignKey("agent_runs.id"), nullable=False),
        sa.Column("sequence", sa.Integer, nullable=False),
        sa.Column("event_id", sa.String(64), nullable=False),
        sa.Column("type", sa.String(40), nullable=False),
        sa.Column("data", J, nullable=False),
        sa.Column("timestamp", sa.String(40), nullable=False),
        sa.UniqueConstraint("run_id", "sequence", name="uq_run_event_sequence"),
    )
    op.create_table("execution_steps",
        sa.Column("id", sa.String(64), primary_key=True),
        sa.Column("organization_id", sa.String(64), sa.ForeignKey("organizations.id"), nullable=False),
        sa.Column("run_id", sa.String(64), sa.ForeignKey("agent_runs.id"), nullable=False),
        sa.Column("step_key", sa.String(40), nullable=False),
        sa.Column("position", sa.Integer, nullable=False),
        sa.Column("action", sa.String(80), nullable=False),
        sa.Column("tool", sa.String(80), nullable=False),
        sa.Column("arguments", J, nullable=False),
        sa.Column("risk", sa.String(20), nullable=False),
        sa.Column("requires_approval", sa.Boolean, nullable=False),
        sa.Column("reason", sa.Text, nullable=False),
        sa.Column("status", sa.String(30), nullable=False),
        sa.Column("result_summary", sa.Text, nullable=False),
        sa.Column("started_at", sa.String(40), nullable=True),
        sa.Column("completed_at", sa.String(40), nullable=True),
        sa.UniqueConstraint("run_id", "step_key", name="uq_step_run_key"),
    )
    op.create_table("tool_calls",
        sa.Column("id", sa.String(64), primary_key=True),
        sa.Column("organization_id", sa.String(64), sa.ForeignKey("organizations.id"), nullable=False),
        sa.Column("run_id", sa.String(64), sa.ForeignKey("agent_runs.id"), nullable=False),
        sa.Column("step_key", sa.String(40), nullable=False),
        sa.Column("tool_name", sa.String(80), nullable=False),
        sa.Column("arguments", J, nullable=False),
        sa.Column("arguments_hash", sa.String(64), nullable=False),
        sa.Column("request_id", sa.String(64), nullable=True),
        sa.Column("decision", sa.String(30), nullable=False),
        sa.Column("reason_code", sa.String(60), nullable=False),
        sa.Column("provider", sa.String(40), nullable=False),
        sa.Column("status", sa.String(20), nullable=False),
        sa.Column("created_at", sa.String(40), nullable=False),
    )
    op.create_table("tool_results",
        sa.Column("id", sa.String(64), primary_key=True),
        sa.Column("organization_id", sa.String(64), sa.ForeignKey("organizations.id"), nullable=False),
        sa.Column("run_id", sa.String(64), sa.ForeignKey("agent_runs.id"), nullable=False),
        sa.Column("tool_call_id", sa.String(64), sa.ForeignKey("tool_calls.id"), nullable=False),
        sa.Column("result", J, nullable=False),
        sa.Column("provider_reference", sa.String(255), nullable=False),
        sa.Column("status", sa.String(20), nullable=False),
        sa.Column("created_at", sa.String(40), nullable=False),
    )
    op.create_table("execution_receipts",
        sa.Column("id", sa.String(64), primary_key=True),
        sa.Column("organization_id", sa.String(64), sa.ForeignKey("organizations.id"), nullable=False),
        sa.Column("run_id", sa.String(64), sa.ForeignKey("agent_runs.id"), nullable=False),
        sa.Column("tool_call_id", sa.String(64), sa.ForeignKey("tool_calls.id"), nullable=False),
        sa.Column("execution_id", sa.String(64), nullable=False),
        sa.Column("tool", sa.String(80), nullable=False),
        sa.Column("provider", sa.String(40), nullable=False),
        sa.Column("input_summary", J, nullable=False),
        sa.Column("status", sa.String(20), nullable=False),
        sa.Column("provider_reference", sa.String(255), nullable=False),
        sa.Column("verification_status", sa.String(20), nullable=False),
        sa.Column("verification_detail", J, nullable=False),
        sa.Column("duration_ms", sa.Integer, nullable=False),
        sa.Column("error", sa.Text, nullable=False),
        sa.Column("executed_at", sa.String(40), nullable=False),
    )
    op.create_table("memories",
        sa.Column("id", sa.String(64), primary_key=True),
        sa.Column("organization_id", sa.String(64), sa.ForeignKey("organizations.id"), nullable=False),
        sa.Column("scope", sa.String(20), nullable=False),
        sa.Column("user_id", sa.String(64), nullable=True),
        sa.Column("run_id", sa.String(64), nullable=True),
        sa.Column("key", sa.String(120), nullable=False),
        sa.Column("content", J, nullable=False),
        sa.Column("expires_at", sa.String(40), nullable=True),
        sa.Column("created_at", sa.String(40), nullable=False),
    )
    op.create_table("connector_credentials",
        sa.Column("id", sa.String(64), primary_key=True),
        sa.Column("organization_id", sa.String(64), sa.ForeignKey("organizations.id"), nullable=False),
        sa.Column("provider", sa.String(40), nullable=False),
        sa.Column("display_name", sa.String(120), nullable=False),
        sa.Column("encrypted_secret", sa.Text, nullable=True),
        sa.Column("auth_type", sa.String(20), nullable=False),
        sa.Column("scopes", J, nullable=False),
        sa.Column("status", sa.String(20), nullable=False),
        sa.Column("last_success_at", sa.String(40), nullable=True),
        sa.Column("last_error", sa.Text, nullable=False),
        sa.Column("enabled", sa.Boolean, nullable=False),
        sa.Column("created_at", sa.String(40), nullable=False),
        sa.Column("updated_at", sa.String(40), nullable=False),
        sa.UniqueConstraint("organization_id", "provider", name="uq_connector_org_provider"),
    )
    op.create_table("artifacts",
        sa.Column("id", sa.String(64), primary_key=True),
        sa.Column("organization_id", sa.String(64), sa.ForeignKey("organizations.id"), nullable=False),
        sa.Column("run_id", sa.String(64), sa.ForeignKey("agent_runs.id"), nullable=False),
        sa.Column("kind", sa.String(40), nullable=False),
        sa.Column("name", sa.String(160), nullable=False),
        sa.Column("content", J, nullable=False),
        sa.Column("created_at", sa.String(40), nullable=False),
    )
    op.create_table("evaluation_scenarios",
        sa.Column("id", sa.String(64), primary_key=True),
        sa.Column("organization_id", sa.String(64), sa.ForeignKey("organizations.id"), nullable=False),
        sa.Column("key", sa.String(60), nullable=False),
        sa.Column("title", sa.String(160), nullable=False),
        sa.Column("instruction", sa.Text, nullable=False),
        sa.Column("expected_tools", J, nullable=False),
        sa.Column("category", sa.String(60), nullable=False),
        sa.Column("enabled", sa.Boolean, nullable=False),
        sa.Column("created_at", sa.String(40), nullable=False),
        sa.UniqueConstraint("organization_id", "key", name="uq_scenario_org_key"),
    )
    op.create_table("evaluation_runs",
        sa.Column("id", sa.String(64), primary_key=True),
        sa.Column("organization_id", sa.String(64), sa.ForeignKey("organizations.id"), nullable=False),
        sa.Column("scenario_id", sa.String(64), sa.ForeignKey("evaluation_scenarios.id"), nullable=True),
        sa.Column("run_id", sa.String(64), sa.ForeignKey("agent_runs.id"), nullable=False),
        sa.Column("evaluator_id", sa.String(64), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("status", sa.String(20), nullable=False),
        sa.Column("score", J, nullable=False),
        sa.Column("notes", sa.Text, nullable=False),
        sa.Column("created_at", sa.String(40), nullable=False),
    )
    op.create_table("usage_records",
        sa.Column("id", sa.String(64), primary_key=True),
        sa.Column("organization_id", sa.String(64), sa.ForeignKey("organizations.id"), nullable=False),
        sa.Column("run_id", sa.String(64), nullable=True),
        sa.Column("user_id", sa.String(64), nullable=True),
        sa.Column("kind", sa.String(40), nullable=False),
        sa.Column("quantity", sa.Integer, nullable=False),
        sa.Column("cost_estimate", sa.Integer, nullable=False),
        sa.Column("created_at", sa.String(40), nullable=False),
    )


def downgrade() -> None:
    for table in ("usage_records", "evaluation_runs", "evaluation_scenarios", "artifacts",
                  "connector_credentials", "memories", "execution_receipts", "tool_results",
                  "tool_calls", "execution_steps", "run_events", "agent_runs", "agent_definitions",
                  "email_verification_tokens", "password_reset_tokens", "invitations", "organization_members"):
        op.drop_table(table)
