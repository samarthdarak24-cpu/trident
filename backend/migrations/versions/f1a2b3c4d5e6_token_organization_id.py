"""add organization_id to account token tables (model/migration alignment)

Revision ID: f1a2b3c4d5e6
Revises: e8f4a1b2c3d5
Create Date: 2026-12-15

The d7e9f1a2b3c4 migration created password_reset_tokens and
email_verification_tokens with a NOT NULL organization_id, but the ORM models
omitted the column, so inserts failed on PostgreSQL (SQLite dev databases
created via create_all simply lacked the column). This revision adds the
column where missing (SQLite dev DBs), backfills it from users, and leaves
PostgreSQL schemas (already correct) untouched.
"""
from __future__ import annotations

from alembic import op
import sqlalchemy as sa

revision = "f1a2b3c4d5e6"
down_revision = "e8f4a1b2c3d5"
branch_labels = None
depends_on = None

TABLES = ("password_reset_tokens", "email_verification_tokens")


def upgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    for table in TABLES:
        columns = {c["name"] for c in inspector.get_columns(table)}
        if "organization_id" in columns:
            continue
        with op.batch_alter_table(table) as batch_op:
            batch_op.add_column(
                sa.Column(
                    "organization_id",
                    sa.String(64),
                    sa.ForeignKey("organizations.id", name=f"fk_{table}_organization_id"),
                    nullable=True,
                )
            )
        op.execute(
            f"UPDATE {table} SET organization_id = "
            f"(SELECT organization_id FROM users WHERE users.id = {table}.user_id)"
        )
        op.execute(f"DELETE FROM {table} WHERE organization_id IS NULL")
        with op.batch_alter_table(table) as batch_op:
            batch_op.alter_column(
                "organization_id", existing_type=sa.String(64), nullable=False
            )
            batch_op.create_index(f"ix_{table}_organization_id", ["organization_id"])


def downgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    for table in TABLES:
        columns = {c["name"] for c in inspector.get_columns(table)}
        if "organization_id" not in columns:
            continue
        with op.batch_alter_table(table) as batch_op:
            batch_op.drop_index(f"ix_{table}_organization_id")
            batch_op.drop_column("organization_id")
