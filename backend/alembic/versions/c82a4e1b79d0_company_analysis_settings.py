"""기업별 분석 설정 테이블 추가"""

from alembic import op
import sqlalchemy as sa


revision = "c82a4e1b79d0"
down_revision = "f325b8b31f4a"
branch_labels = None
depends_on = None


def upgrade() -> None:
    if not sa.inspect(op.get_bind()).has_table("company_analysis_settings"):
        op.create_table(
            "company_analysis_settings",
            sa.Column("company_id", sa.Integer(), nullable=False),
            sa.Column("sub_industry", sa.String(length=100), nullable=False),
            sa.Column("template_id", sa.String(length=50), nullable=True),
            sa.Column("goals", sa.JSON(), nullable=False),
            sa.Column("risk_thresholds", sa.JSON(), nullable=False),
            sa.Column("data_preferences", sa.JSON(), nullable=False),
            sa.Column("updated_at", sa.DateTime(), nullable=True),
            sa.ForeignKeyConstraint(["company_id"], ["companies.id"]),
            sa.PrimaryKeyConstraint("company_id"),
        )


def downgrade() -> None:
    if sa.inspect(op.get_bind()).has_table("company_analysis_settings"):
        op.drop_table("company_analysis_settings")
