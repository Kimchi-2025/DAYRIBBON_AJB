"""companies 진위확인 입력·인증 경로 컬럼 — representative_name/opening_date/verification_method/last_verification_at

기존 기업은 verification_method='legacy_granted'로 구분 — 도입 이전 승인 상태 보존.
"""
import sqlalchemy as sa
from alembic import op

revision = "b7e2f4a1c509"
down_revision = "a5c1d2e3f407"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("companies", sa.Column("representative_name", sa.String(50), nullable=False, server_default=""))
    op.add_column("companies", sa.Column("opening_date", sa.String(8), nullable=False, server_default=""))
    op.add_column("companies", sa.Column("verification_method", sa.String(20), nullable=False, server_default="legacy_granted"))
    op.add_column("companies", sa.Column("last_verification_at", sa.DateTime(), nullable=True))


def downgrade() -> None:
    with op.batch_alter_table("companies") as batch:
        batch.drop_column("last_verification_at")
        batch.drop_column("verification_method")
        batch.drop_column("opening_date")
        batch.drop_column("representative_name")
