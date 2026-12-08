"""companies 사업자 인증 컬럼 — business_number/corporate_number/verification_status

기존 기업은 approved로 간주(운영·데모 계정 잠금 방지).
"""
import sqlalchemy as sa
from alembic import op

revision = "a5c1d2e3f407"
down_revision = "f325b8b31f4a"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("companies", sa.Column("business_number", sa.String(20), nullable=False, server_default=""))
    op.add_column("companies", sa.Column("corporate_number", sa.String(20), nullable=False, server_default=""))
    op.add_column("companies", sa.Column("verification_status", sa.String(20), nullable=False, server_default="approved"))
    op.add_column("companies", sa.Column("verification_note", sa.String(300), nullable=False, server_default=""))
    op.add_column("companies", sa.Column("verified_at", sa.DateTime(), nullable=True))


def downgrade() -> None:
    with op.batch_alter_table("companies") as batch:
        batch.drop_column("verified_at")
        batch.drop_column("verification_note")
        batch.drop_column("verification_status")
        batch.drop_column("corporate_number")
        batch.drop_column("business_number")
