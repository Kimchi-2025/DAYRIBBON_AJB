"""기업별 ERP 연결 테이블 — 인증 토큰 암호화 저장

Revision ID: a1b2c3d4e5f6
Revises: f325b8b31f4a
Create Date: 2026-12-17
"""
from alembic import op
import sqlalchemy as sa

revision = "a1b2c3d4e5f6"
down_revision = "cef3d127a9b4"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "company_erp_connections",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("company_id", sa.Integer(), sa.ForeignKey("companies.id"), nullable=False),
        sa.Column("service_name", sa.String(100), nullable=False, server_default="external_erp"),
        sa.Column("base_url", sa.String(500), nullable=False),
        sa.Column("external_company_id", sa.String(100), nullable=False),
        sa.Column("token_encrypted", sa.Text(), nullable=False),
        sa.Column("enabled", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("status", sa.String(30), nullable=False, server_default="never_tested"),
        sa.Column("last_checked_at", sa.DateTime(), nullable=True),
        sa.Column("last_error", sa.String(300), nullable=True),
        sa.Column("created_by", sa.Integer(), sa.ForeignKey("users.id"), nullable=True),
        sa.Column("created_at", sa.DateTime(), nullable=True),
        sa.Column("updated_at", sa.DateTime(), nullable=True),
    )
    op.create_index("ix_company_erp_connections_company_id", "company_erp_connections",
                    ["company_id"], unique=True)


def downgrade():
    op.drop_index("ix_company_erp_connections_company_id", table_name="company_erp_connections")
    op.drop_table("company_erp_connections")
