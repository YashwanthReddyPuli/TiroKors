"""Last worker check-in, without credentials or destinations."""

import sqlalchemy as sa
from alembic import op

revision = "0007_worker_status"
down_revision = "0006_notices"
branch_labels = depends_on = None


def upgrade():
    op.create_table(
        "worker_status",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("checked_at", sa.DateTime(timezone=True), nullable=False),
        *(
            sa.Column(name, sa.Boolean, nullable=False)
            for name in ("auto_discovery", "telegram", "email", "gemini", "groq", "openai")
        ),
    )


def downgrade():
    op.drop_table("worker_status")
