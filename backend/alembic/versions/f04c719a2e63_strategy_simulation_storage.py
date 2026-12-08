"""전략 회의 및 시뮬레이션 저장 스키마 추가."""

from alembic import op
import sqlalchemy as sa


revision = "f04c719a2e63"
down_revision = ("1eb2cb1c7776", "c82a4e1b79d0")
branch_labels = None
depends_on = None


def upgrade() -> None:
    # 분석과 월간 보고서는 기존 analysis_results와 reports의 JSON 열을 사용한다.
    op.create_table(
        "simulation_runs",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("company_id", sa.Integer(), sa.ForeignKey("companies.id"), nullable=False),
        sa.Column("created_by", sa.Integer(), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("analysis_result_id", sa.Integer(), sa.ForeignKey("analysis_results.id")),
        sa.Column("strategy_id", sa.String(100)),
        sa.Column("kind", sa.String(20), nullable=False),
        sa.Column("inputs", sa.JSON(), nullable=False),
        sa.Column("result", sa.JSON(), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
    )
    op.create_index("ix_simulation_runs_company_id", "simulation_runs", ["company_id"])
    op.create_table(
        "strategy_question_sets",
        sa.Column("analysis_result_id", sa.Integer(), sa.ForeignKey("analysis_results.id"), primary_key=True),
        sa.Column("company_id", sa.Integer(), sa.ForeignKey("companies.id"), nullable=False),
        sa.Column("questions", sa.JSON(none_as_null=True)),
        sa.Column("created_at", sa.DateTime(), nullable=False),
    )
    op.create_index("ix_strategy_question_sets_company_id", "strategy_question_sets", ["company_id"])
    op.create_table(
        "strategy_meetings",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("company_id", sa.Integer(), sa.ForeignKey("companies.id"), nullable=False),
        sa.Column("analysis_result_id", sa.Integer(), sa.ForeignKey("analysis_results.id"), nullable=False),
        sa.Column("strategy_id", sa.String(100)),
        sa.Column("created_by", sa.Integer(), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("busy", sa.Boolean(), nullable=False),
    )
    op.create_index("ix_strategy_meetings_company_id", "strategy_meetings", ["company_id"])
    op.create_table(
        "strategy_messages",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("meeting_id", sa.Integer(), sa.ForeignKey("strategy_meetings.id"), nullable=False),
        sa.Column("role", sa.String(20), nullable=False),
        sa.Column("content", sa.Text(), nullable=False),
        sa.Column("status", sa.String(20), nullable=False),
        sa.Column("created_by", sa.Integer(), sa.ForeignKey("users.id")),
        sa.Column("metadata_json", sa.JSON(), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
    )
    op.create_index("ix_strategy_messages_meeting_id", "strategy_messages", ["meeting_id"])
    op.create_table(
        "meeting_simulations",
        sa.Column("meeting_id", sa.Integer(), sa.ForeignKey("strategy_meetings.id"), primary_key=True),
        sa.Column("simulation_id", sa.Integer(), sa.ForeignKey("simulation_runs.id"), primary_key=True),
        sa.Column("created_at", sa.DateTime(), nullable=False),
    )


def downgrade() -> None:
    op.drop_table("meeting_simulations")
    op.drop_table("strategy_messages")
    op.drop_table("strategy_meetings")
    op.drop_table("strategy_question_sets")
    op.drop_table("simulation_runs")
