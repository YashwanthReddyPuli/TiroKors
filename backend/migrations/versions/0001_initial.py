"""Initial source, opportunity, preference and task metadata.

Revision ID: 0001_initial
"""

import sqlalchemy as sa
from alembic import op

revision = "0001_initial"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "sources",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("provider", sa.String(64), nullable=False),
        sa.Column("external_key", sa.String(250), nullable=False),
        sa.Column("display_name", sa.String(250), nullable=False),
        sa.Column("policy_status", sa.String(32), nullable=False),
        sa.Column("enabled", sa.Boolean(), nullable=False),
        sa.Column("config", sa.JSON(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.UniqueConstraint("provider", "external_key"),
    )
    op.create_table(
        "opportunities",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("title", sa.String(300), nullable=False),
        sa.Column("company", sa.String(250), nullable=False),
        sa.Column("location", sa.String(250)),
        sa.Column("country_code", sa.String(2)),
        sa.Column("employment_type", sa.String(50)),
        sa.Column("description", sa.Text()),
        sa.Column("apply_url", sa.Text()),
        sa.Column("lifecycle", sa.String(32), nullable=False),
        sa.Column("posted_at", sa.DateTime(timezone=True)),
        sa.Column("first_seen_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("last_seen_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )
    op.create_index(
        "ix_opportunities_lifecycle_first_seen", "opportunities", ["lifecycle", "first_seen_at"]
    )
    op.create_table(
        "opportunity_sources",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("source_id", sa.Uuid(), sa.ForeignKey("sources.id", ondelete="RESTRICT"), nullable=False),
        sa.Column(
            "opportunity_id", sa.Uuid(),
            sa.ForeignKey("opportunities.id", ondelete="RESTRICT"), nullable=False
        ),
        sa.Column("external_id", sa.String(300), nullable=False),
        sa.Column("original_url", sa.Text()),
        sa.Column("last_seen_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.UniqueConstraint("source_id", "external_id"),
    )
    op.create_index("ix_opportunity_sources_opportunity", "opportunity_sources", ["opportunity_id"])
    op.create_table(
        "preferences",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("settings", sa.JSON(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.CheckConstraint("id = 1", name="ck_preferences_single_owner"),
    )
    op.create_table(
        "tasks",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("kind", sa.String(80), nullable=False),
        sa.Column("status", sa.String(32), nullable=False),
        sa.Column("payload", sa.JSON(), nullable=False),
        sa.Column("idempotency_key", sa.String(250), nullable=False, unique=True),
        sa.Column("attempts", sa.Integer(), nullable=False),
        sa.Column("run_after", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("lease_until", sa.DateTime(timezone=True)),
        sa.Column("error_summary", sa.Text()),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )
    op.create_index("ix_tasks_due", "tasks", ["status", "run_after"])


def downgrade() -> None:
    op.drop_table("tasks")
    op.drop_table("preferences")
    op.drop_table("opportunity_sources")
    op.drop_table("opportunities")
    op.drop_table("sources")
