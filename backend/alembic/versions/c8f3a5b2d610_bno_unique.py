"""companies.business_number NULL 정규화 + DB 수준 중복 방지(unique 인덱스)

- 빈 문자열('')은 NULL로 변환 — 미등록 상태를 표준 표현으로 정규화(기업 데이터 자체는 보존)
- unique 인덱스는 NULL을 서로 다른 값으로 취급(SQLite·MySQL/TiDB 공통) — 미등록 기업 여러 개 가능
- 기존 중복이 발견되면 자동 삭제하지 않고 경고 후 인덱스 생성을 건너뜀 — 수동 정리 대상
"""
import sqlalchemy as sa
from alembic import op

revision = "c8f3a5b2d610"
down_revision = "b7e2f4a1c509"
branch_labels = None
depends_on = None


def upgrade() -> None:
    bind = op.get_bind()
    # 1) 빈 문자열 -> NULL 정규화
    bind.execute(sa.text("UPDATE companies SET business_number = NULL WHERE business_number = ''"))
    # 2) 기존 중복 검사 — 발견 시 삭제하지 않고 보고(경고) 후 인덱스 생성 건너뜀
    dup_rows = bind.execute(sa.text(
        "SELECT business_number, COUNT(*) AS cnt FROM companies "
        "WHERE business_number IS NOT NULL GROUP BY business_number HAVING cnt > 1"
    )).fetchall()
    if dup_rows:
        print(f"[마이그레이션 경고] 중복 사업자번호 {len(dup_rows)}건 발견 — 자동 삭제하지 않습니다. "
              f"인덱스 생성을 건너뛰니 수동 정리 후 재적용하세요: {[r[0][:3] + '***' for r in dup_rows]}")
        return
    # 3) nullable 전환 + unique 인덱스
    with op.batch_alter_table("companies") as batch:
        batch.alter_column("business_number", existing_type=sa.String(20), nullable=True)
    op.create_index("uq_companies_business_number", "companies", ["business_number"], unique=True)


def downgrade() -> None:
    op.drop_index("uq_companies_business_number", table_name="companies")
    bind = op.get_bind()
    bind.execute(sa.text("UPDATE companies SET business_number = '' WHERE business_number IS NULL"))
    with op.batch_alter_table("companies") as batch:
        batch.alter_column("business_number", existing_type=sa.String(20), nullable=False, server_default="")
