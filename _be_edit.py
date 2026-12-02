# 백엔드 진위확인 강화 일괄 수정 — 실행 후 삭제
import io, os

base = os.path.join(os.path.dirname(__file__), 'backend')

# ── 1) models.py — 대표자명·개업일자·인증 방식·마지막 검증 시각 ──
p = os.path.join(base, 'app', 'models.py')
s = io.open(p, encoding='utf-8').read()
old = """    verification_status: Mapped[str] = mapped_column(String(20), default="pending")
    verification_note: Mapped[str] = mapped_column(String(300), default="")
    verified_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)"""
new = """    verification_status: Mapped[str] = mapped_column(String(20), default="pending")
    verification_note: Mapped[str] = mapped_column(String(300), default="")
    verified_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    # 진위확인 입력 정보 — 대표자명은 인증 목적 최소 수집 개인정보(마스킹 없이 필요 범위만 보관)
    representative_name: Mapped[str] = mapped_column(String(50), default="")
    opening_date: Mapped[str] = mapped_column(String(8), default="")  # yyyymmdd
    # 인증 경로 구분 — nts_validated(국세청 진위확인 통과) / legacy_granted(도입 이전 기존 기업)
    verification_method: Mapped[str] = mapped_column(String(20), default="")
    # 반복 인증 요청 제한용 — 마지막 검증 시도 시각
    last_verification_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)"""
assert old in s, 'models'
io.open(p, 'w', encoding='utf-8').write(s.replace(old, new))
print('1. models 완료')

# ── 2) 마이그레이션 생성 ──
mig = '''"""companies 진위확인 입력·인증 경로 컬럼 — representative_name/opening_date/verification_method/last_verification_at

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
'''
io.open(os.path.join(base, 'alembic', 'versions', 'b7e2f4a1c509_company_verification_details.py'), 'w', encoding='utf-8').write(mig)
print('2. 마이그레이션 완료')

# ── 3) schemas.py — 필수 입력 + 수정 스키마 ──
p = os.path.join(base, 'app', 'schemas.py')
s = io.open(p, encoding='utf-8').read()
old = """class CompanyCreate(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    business_number: str = Field(min_length=10, max_length=20)
    corporate_number: str = ""
"""
new = """class CompanyCreate(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    business_number: str = Field(min_length=10, max_length=20)
    representative_name: str = Field(min_length=1, max_length=50)
    opening_date: str = Field(min_length=8, max_length=10)  # yyyymmdd / yyyy-mm-dd
    corporate_number: str = ""
"""
assert old in s, 'schema create'
s = s.replace(old, new)
# CompanyUpdate 내용 확인 — 없으면 추가
if 'representative_name' not in s.split('class CompanyUpdate')[1][:600]:
    old = s[s.index('class CompanyUpdate'):]
    # CompanyUpdate의 필드 목록에 선택 항목 추가 — business_number 라인 뒤에 삽입
    import re
    m = re.search(r'(class CompanyUpdate\(BaseModel\):\n(?:.*\n)*?)(    business_number[^\n]*\n)', s)
    assert m, 'schema update anchor'
    s = s.replace(m.group(2), m.group(2) + '    representative_name: str | None = None\n    opening_date: str | None = None\n', 1)
io.open(p, 'w', encoding='utf-8').write(s)
print('3. schemas 완료')
