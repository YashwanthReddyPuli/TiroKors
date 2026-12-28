"""Immutable extracted resume snapshots."""

import sqlalchemy as sa
from alembic import op

revision = "0004_resumes"
down_revision = "0003_discovery"
branch_labels = depends_on = None


def upgrade():
    op.create_table(
        "resumes",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("name", sa.String(180), nullable=False),
        sa.Column("digest", sa.String(64), nullable=False, unique=True),
        sa.Column("content", sa.Text(), nullable=False),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
    )


def downgrade():
    op.drop_table("resumes")
