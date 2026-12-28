"""Keep the full ordered local comparison, including non-winning resumes."""

import sqlalchemy as sa
from alembic import op

revision = "0010_resume_rankings"
down_revision = "0009_password_auth"
branch_labels = depends_on = None


def upgrade():
    op.add_column("shortlist", sa.Column("reports", sa.JSON(), nullable=True))


def downgrade():
    op.drop_column("shortlist", "reports")
