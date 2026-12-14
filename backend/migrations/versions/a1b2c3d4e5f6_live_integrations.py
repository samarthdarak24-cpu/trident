"""live integrations: OAuth tokens, provider health and approved MCP tools

Revision ID: a1b2c3d4e5f6
Revises: d7e9f1a2b3c4
Create Date: 2026-12-14
"""
from __future__ import annotations

from alembic import op
import sqlalchemy as sa

revision = "a1b2c3d4e5f6"
down_revision = "d7e9f1a2b3c4"
branch_labels = None
depends_on = None

J = sa.JSON()


def upgrade() -> None:
    op.create_table(
        "oauth_tokens",
        sa.Column("id", sa.String(64), primary_key=True),
        sa.Column("organization_id", sa.String(64), sa.ForeignKey("organizations.id"), nullable=False, index=True),
        sa.Column("provider", sa.String(40), nullable=False, index=True),
        sa.Column("access_token_enc", sa.Text, nullable=True),
        sa.Column("refresh_token_enc", sa.Text, nullable=True),
        sa.Column("token_type", sa.String(30), nullable=False),
        sa.Column("scopes", J, nullable=False),
        sa.Column("expires_at", sa.String(40), nullable=True, index=True),
        sa.Column("status", sa.String(20), nullable=False, index=True),
        sa.Column("last_error", sa.Text, nullable=False),
        sa.Column("created_at", sa.String(40), nullable=False),
        sa.Column("updated_at", sa.String(40), nullable=False),
        sa.UniqueConstraint("organization_id", "provider", name="uq_oauth_org_provider"),
    )
    op.create_table(
        "oauth_states",
        sa.Column("id", sa.String(64), primary_key=True),
        sa.Column("organization_id", sa.String(64), sa.ForeignKey("organizations.id"), nullable=False, index=True),
        sa.Column("provider", sa.String(40), nullable=False, index=True),
        sa.Column("state_hash", sa.String(64), nullable=False, unique=True, index=True),
        sa.Column("user_id", sa.String(64), sa.ForeignKey("users.id"), nullable=False, index=True),
        sa.Column("expires_at", sa.String(40), nullable=False),
        sa.Column("used_at", sa.String(40), nullable=True),
        sa.Column("created_at", sa.String(40), nullable=False),
    )
    op.create_table(
        "provider_tests",
        sa.Column("id", sa.String(64), primary_key=True),
        sa.Column("organization_id", sa.String(64), sa.ForeignKey("organizations.id"), nullable=False, index=True),
        sa.Column("provider", sa.String(40), nullable=False, index=True),
        sa.Column("status", sa.String(30), nullable=False, index=True),
        sa.Column("detail", sa.Text, nullable=False),
        sa.Column("model", sa.String(80), nullable=True),
        sa.Column("scopes", J, nullable=False),
        sa.Column("checked_at", sa.String(40), nullable=False),
        sa.Column("actor_id", sa.String(64), nullable=True),
    )
    op.create_index("ix_provider_test_org_provider_time", "provider_tests", ["organization_id", "provider", "checked_at"])
    op.create_table(
        "mcp_approved_tools",
        sa.Column("id", sa.String(64), primary_key=True),
        sa.Column("organization_id", sa.String(64), sa.ForeignKey("organizations.id"), nullable=False, index=True),
        sa.Column("server_key", sa.String(80), nullable=False, index=True),
        sa.Column("tool_name", sa.String(80), nullable=False, index=True),
        sa.Column("description", sa.Text, nullable=False),
        sa.Column("input_schema", J, nullable=False),
        sa.Column("risk", sa.String(20), nullable=False),
        sa.Column("permission", sa.String(60), nullable=False),
        sa.Column("approved", sa.Boolean, nullable=False),
        sa.Column("enabled", sa.Boolean, nullable=False),
        sa.Column("verified_at", sa.String(40), nullable=True),
        sa.Column("last_error", sa.Text, nullable=False),
        sa.Column("created_at", sa.String(40), nullable=False),
        sa.Column("updated_at", sa.String(40), nullable=False),
        sa.UniqueConstraint("organization_id", "server_key", "tool_name", name="uq_mcp_tool_org_server_name"),
    )


def downgrade() -> None:
    op.drop_table("mcp_approved_tools")
    op.drop_index("ix_provider_test_org_provider_time", table_name="provider_tests")
    op.drop_table("provider_tests")
    op.drop_table("oauth_states")
    op.drop_table("oauth_tokens")
