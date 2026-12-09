"""의사결정 연결 및 후속 조치 기록."""
from alembic import op
import sqlalchemy as sa

revision = "bf4e7d8c2a61"
down_revision = "f04c719a2e63"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column("decisions", sa.Column("title", sa.String(300), nullable=False, server_default=""))
    op.add_column("decisions", sa.Column("strategy_id", sa.String(100)))
    op.add_column("decisions", sa.Column("execution_plan", sa.Text()))
    if op.get_context().dialect.name == "sqlite":
        # 참조 중인 후속 조치가 있어도 의사결정 테이블을 재생성하지 않는다.
        op.execute("ALTER TABLE decisions ADD COLUMN meeting_id INTEGER CONSTRAINT fk_decision_meeting REFERENCES strategy_meetings(id)")
        op.execute("ALTER TABLE decisions ADD COLUMN simulation_id INTEGER CONSTRAINT fk_decision_simulation REFERENCES simulation_runs(id)")
    else:
        op.add_column("decisions", sa.Column("meeting_id", sa.Integer()))
        op.add_column("decisions", sa.Column("simulation_id", sa.Integer()))
        op.create_foreign_key("fk_decision_meeting", "decisions", "strategy_meetings", ["meeting_id"], ["id"])
        op.create_foreign_key("fk_decision_simulation", "decisions", "simulation_runs", ["simulation_id"], ["id"])
    for name, kind in (("description", sa.Text()), ("result", sa.Text()), ("kpi", sa.String(300)), ("target", sa.String(300))):
        op.add_column("follow_ups", sa.Column(name, kind))


def downgrade():
    for name in ("target", "kpi", "result", "description"):
        op.drop_column("follow_ups", name)
    if op.get_context().dialect.name != "sqlite":
        op.drop_constraint("fk_decision_simulation", "decisions", type_="foreignkey")
        op.drop_constraint("fk_decision_meeting", "decisions", type_="foreignkey")
    for name in ("simulation_id", "meeting_id", "execution_plan", "strategy_id", "title"):
        op.drop_column("decisions", name)
