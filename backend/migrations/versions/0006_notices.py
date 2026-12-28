"""Private mail connection and durable notices."""

import sqlalchemy as sa
from alembic import op

revision = "0006_notices"
down_revision = "0005_applications"
branch_labels = depends_on = None


def upgrade():
    op.create_table(
        "mail_connection",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("encrypted", sa.Text, nullable=False),
        sa.Column("cursor", sa.String(120)),
    )
    op.create_table(
        "notices",
        sa.Column("key", sa.String(200), primary_key=True),
        sa.Column("message", sa.Text, nullable=False),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.Column("delivery", sa.JSON, nullable=False),
    )


def downgrade():
    op.drop_table("notices")
    op.drop_table("mail_connection")
