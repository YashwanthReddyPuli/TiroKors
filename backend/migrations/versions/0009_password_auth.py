"""Single-owner password authentication, recovery codes, and session metadata."""

import uuid

import sqlalchemy as sa
from alembic import op

revision = "0009_password_auth"
down_revision = "0008_shortlist"
branch_labels = depends_on = None


def upgrade():
    op.create_table(
        "owner_auth",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("password_hash", sa.Text(), nullable=False),
        sa.Column("setup_completed", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("pending_ack_digest", sa.String(64), nullable=True),
        sa.Column("failed_attempts", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("cooldown_until", sa.DateTime(timezone=True), nullable=True),
        sa.Column("last_login_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "password_updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.CheckConstraint("id = 1", name="ck_owner_auth_single_owner"),
    )

    op.create_table(
        "owner_recovery_codes",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("code_digest", sa.String(64), nullable=False, unique=True),
        sa.Column("used_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
    )

    op.add_column("owner_sessions", sa.Column("id", sa.Uuid(), nullable=True))
    op.add_column("owner_sessions", sa.Column("device_label", sa.String(120), nullable=True))
    op.add_column(
        "owner_sessions",
        sa.Column("remember_device", sa.Boolean(), nullable=False, server_default=sa.false()),
    )
    op.add_column(
        "owner_sessions",
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )
    op.add_column(
        "owner_sessions",
        sa.Column("last_seen_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )

    conn = op.get_bind()
    rows = conn.execute(sa.text("SELECT digest FROM owner_sessions WHERE id IS NULL")).fetchall()
    for (digest_val,) in rows:
        conn.execute(
            sa.text("UPDATE owner_sessions SET id = :sid WHERE digest = :dig"),
            {"sid": uuid.uuid4(), "dig": digest_val},
        )

    op.alter_column("owner_sessions", "id", nullable=False)
    op.create_unique_constraint("uq_owner_sessions_id", "owner_sessions", ["id"])


def downgrade():
    op.drop_constraint("uq_owner_sessions_id", "owner_sessions", type_="unique")
    op.drop_column("owner_sessions", "last_seen_at")
    op.drop_column("owner_sessions", "created_at")
    op.drop_column("owner_sessions", "remember_device")
    op.drop_column("owner_sessions", "device_label")
    op.drop_column("owner_sessions", "id")
    op.drop_table("owner_recovery_codes")
    op.drop_table("owner_auth")
