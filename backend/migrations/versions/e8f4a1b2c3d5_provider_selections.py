"""Add tenant-scoped AI provider selection and usage accounting.

Revision ID: e8f4a1b2c3d5
Revises: a1b2c3d4e5f6
"""
from __future__ import annotations

from alembic import op
import sqlalchemy as sa

revision = "e8f4a1b2c3d5"
down_revision = "a1b2c3d4e5f6"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("agent_runs", sa.Column("ai_provider", sa.String(40), nullable=True))
    op.add_column("agent_runs", sa.Column("ai_model", sa.String(120), nullable=True))
    op.add_column("agent_runs", sa.Column("provider_mode", sa.String(20), nullable=True))
    op.create_index("ix_agent_runs_ai_provider", "agent_runs", ["ai_provider"])

    op.create_table(
        "provider_selections",
        sa.Column("id", sa.String(64), primary_key=True),
        sa.Column("organization_id", sa.String(64), sa.ForeignKey("organizations.id"), nullable=False, index=True),
        sa.Column("provider", sa.String(40), nullable=False, index=True),
        sa.Column("model", sa.String(120), nullable=False),
        sa.Column("selected_by", sa.String(64), nullable=True),
        sa.Column("request_count", sa.Integer, nullable=False, default=0),
        sa.Column("prompt_tokens", sa.Integer, nullable=False, default=0),
        sa.Column("completion_tokens", sa.Integer, nullable=False, default=0),
        sa.Column("total_tokens", sa.Integer, nullable=False, default=0),
        sa.Column("estimated_cost", sa.Integer, nullable=False, default=0),
        sa.Column("last_success_at", sa.String(40), nullable=True),
        sa.Column("last_error", sa.Text, nullable=False, default=""),
        sa.Column("created_at", sa.String(40), nullable=False),
        sa.Column("updated_at", sa.String(40), nullable=False),
        sa.UniqueConstraint("organization_id", name="uq_provider_selection_org"),
    )


def downgrade() -> None:
    op.drop_table("provider_selections")
    op.drop_index("ix_agent_runs_ai_provider", table_name="agent_runs")
    op.drop_column("agent_runs", "provider_mode")
    op.drop_column("agent_runs", "ai_model")
    op.drop_column("agent_runs", "ai_provider")
