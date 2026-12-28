"""Keep normalized listing details and discovery reports across restarts."""
import sqlalchemy as sa
from alembic import op

revision = "0003_discovery"
down_revision = "0002_sessions"
branch_labels = depends_on = None


def upgrade():
    op.add_column("opportunities", sa.Column("details", sa.JSON()))
    op.add_column("tasks", sa.Column("report", sa.JSON()))


def downgrade():
    op.drop_column("tasks", "report")
    op.drop_column("opportunities", "details")
