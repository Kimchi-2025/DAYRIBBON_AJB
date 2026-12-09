"""기존 의사결정 기록을 보존하는 논리 삭제."""
from alembic import op
import sqlalchemy as sa

revision = "cef3d127a9b4"
down_revision = "bf4e7d8c2a61"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column("decisions", sa.Column("deleted_at", sa.DateTime(), nullable=True))


def downgrade():
    op.drop_column("decisions", "deleted_at")
