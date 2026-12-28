"""Independent job-mail checkpoint and local shortlist cache."""

import sqlalchemy as sa
from alembic import op

revision = "0008_shortlist"
down_revision = "0007_worker_status"
branch_labels = depends_on = None


def upgrade():
    op.add_column("mail_connection", sa.Column("jobs_cursor", sa.JSON()))
    op.add_column("preferences", sa.Column("alerts_since", sa.DateTime(timezone=True)))
    op.create_table(
        "shortlist",
        sa.Column(
            "opportunity_id",
            sa.Uuid(),
            sa.ForeignKey("opportunities.id", ondelete="CASCADE"),
            primary_key=True,
        ),
        sa.Column(
            "resume_id", sa.Uuid(), sa.ForeignKey("resumes.id", ondelete="CASCADE"), nullable=False
        ),
        sa.Column("signature", sa.String(64), nullable=False),
        sa.Column("score", sa.Integer(), nullable=False),
        sa.Column("missing", sa.JSON(), nullable=False),
    )


def downgrade():
    op.drop_table("shortlist")
    op.drop_column("preferences", "alerts_since")
    op.drop_column("mail_connection", "jobs_cursor")
