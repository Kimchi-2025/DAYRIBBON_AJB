from datetime import date, datetime

from sqlalchemy import (
    String, Integer, BigInteger, Float, Boolean, Date, DateTime, ForeignKey, Text, JSON, Index,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .config import TABLE_PREFIX as TBL
from .database import Base


def utcnow():
    return datetime.utcnow()


class Company(Base):
    __tablename__ = TBL + "companies"
    # DB 수준 중복 방지 — NULL(미등록)은 서로 다른 값으로 허용(SQLite·MySQL 공통)
    __table_args__ = (UniqueConstraint("business_number", name="uq_companies_business_number"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    # 신규 등록 기업은 빈 상태로 시작 (데모 기본값 없음 — 시드가 명시적으로 채움)
    name: Mapped[str] = mapped_column(String(200), default="")
    industry: Mapped[str] = mapped_column(String(100), default="")
    size: Mapped[str] = mapped_column(String(50), default="")
    # 사업자 유형 — corporation(법인사업자) | sole_proprietor(개인사업자)
    business_type: Mapped[str] = mapped_column(String(20), default="corporation")
    products: Mapped[str] = mapped_column(Text, default="")
    key_customers: Mapped[str] = mapped_column(Text, default="")
    export_countries: Mapped[str] = mapped_column(Text, default="")
    import_countries: Mapped[str] = mapped_column(Text, default="")
    raw_materials: Mapped[str] = mapped_column(Text, default="")
    export_import_ratio: Mapped[str] = mapped_column(String(50), default="")
    annual_revenue: Mapped[float] = mapped_column(Float, default=0)
    annual_raw_material_cost: Mapped[float] = mapped_column(Float, default=0)
    fx_settlement_ratio: Mapped[float] = mapped_column(Float, default=0)  # 외화 결제 비중
    interest_areas: Mapped[str] = mapped_column(Text, default="")
    risk_concerns: Mapped[str] = mapped_column(Text, default="")
    # 기업별 외부 AI(LLM) 전송 승인 — 미승인 시 실데이터를 외부 LLM에 보내지 않음
    allow_external_ai: Mapped[bool] = mapped_column(Boolean, default=False)
    # 사업자 인증 — 사업자등록번호는 기업 등록 시 필수, 법인등록번호는 법인만 선택 입력
    business_number: Mapped[str | None] = mapped_column(String(20), nullable=True)  # NULL = 미등록(기존 기업). unique 인덱스 대상
    corporate_number: Mapped[str] = mapped_column(String(20), default="")
    # 가입 승인 상태 — approved(정상 사업자 확인) / pending(확인 대기) / rejected(확인 실패)
    verification_status: Mapped[str] = mapped_column(String(20), default="pending")
    verification_note: Mapped[str] = mapped_column(String(300), default="")
    verified_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    # 진위확인 입력 정보 — 대표자명은 인증 목적 최소 수집 개인정보(마스킹 없이 필요 범위만 보관)
    representative_name: Mapped[str] = mapped_column(String(50), default="")
    opening_date: Mapped[str] = mapped_column(String(8), default="")  # yyyymmdd
    # 인증 경로 구분 — nts_validated(국세청 진위확인 통과) / legacy_granted(도입 이전 기존 기업)
    verification_method: Mapped[str] = mapped_column(String(20), default="")
    # 반복 인증 요청 제한용 — 마지막 검증 시도 시각
    last_verification_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)

    users = relationship("User", back_populates="company")
    financial_monthly = relationship("FinancialMonthly", back_populates="company", cascade="all, delete-orphan")
    products_data = relationship("ProductMonthly", back_populates="company", cascade="all, delete-orphan")
    customers_data = relationship("CustomerMonthly", back_populates="company", cascade="all, delete-orphan")
    material_purchases = relationship("MaterialPurchase", back_populates="company", cascade="all, delete-orphan")


class CompanyAnalysisSettings(Base):
    """기업별 분석 템플릿·목표·데이터 사용 설정."""

    __tablename__ = TBL + "company_analysis_settings"
    company_id: Mapped[int] = mapped_column(ForeignKey(TBL + "companies.id"), primary_key=True)
    sub_industry: Mapped[str] = mapped_column(String(100), default="")
    template_id: Mapped[str | None] = mapped_column(String(50), nullable=True)
    goals: Mapped[dict] = mapped_column(JSON, default=dict)
    risk_thresholds: Mapped[dict] = mapped_column(JSON, default=dict)
    data_preferences: Mapped[dict] = mapped_column(JSON, default=dict)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, onupdate=utcnow)


class User(Base):
    __tablename__ = TBL + "users"

    id: Mapped[int] = mapped_column(primary_key=True)
    # 현재 활성 기업. 회원가입 직후(기업 미소속)에는 NULL
    company_id: Mapped[int | None] = mapped_column(
        ForeignKey(TBL + "companies.id"), index=True, nullable=True)
    email: Mapped[str] = mapped_column(String(200), unique=True, index=True)
    password_hash: Mapped[str] = mapped_column(String(256))
    name: Mapped[str] = mapped_column(String(100))
    role: Mapped[str] = mapped_column(String(20), default="MEMBER")  # OWNER/ADMIN/MEMBER/VIEWER (활성 기업 기준)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)

    company = relationship("Company", back_populates="users")
    memberships = relationship("Membership", back_populates="user",
                               cascade="all, delete-orphan")


class Membership(Base):
    """사용자-기업 소속 관계 (사용자는 여러 기업 워크스페이스에 소속 가능)"""

    __tablename__ = TBL + "memberships"
    __table_args__ = (UniqueConstraint("user_id", "company_id", name="uq_membership"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey(TBL + "users.id"), index=True)
    company_id: Mapped[int] = mapped_column(ForeignKey(TBL + "companies.id"), index=True)
    role: Mapped[str] = mapped_column(String(20), default="MEMBER")  # OWNER/ADMIN/MEMBER/VIEWER
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)

    user = relationship("User", back_populates="memberships")
    company = relationship("Company")


class CompanyInvite(Base):
    """기업 사용자 초대. 초대 토큰은 해시로만 저장한다."""

    __tablename__ = TBL + "company_invites"

    id: Mapped[int] = mapped_column(primary_key=True)
    company_id: Mapped[int] = mapped_column(ForeignKey(TBL + "companies.id"), index=True)
    email: Mapped[str] = mapped_column(String(200), index=True)
    role: Mapped[str] = mapped_column(String(20), default="MEMBER")  # ADMIN/MEMBER/VIEWER (OWNER 초대 불가)
    token_hash: Mapped[str] = mapped_column(String(128), unique=True, index=True)
    status: Mapped[str] = mapped_column(String(20), default="pending")  # pending/accepted/expired/cancelled
    invited_by: Mapped[str] = mapped_column(String(100), default="")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)
    expires_at: Mapped[datetime] = mapped_column(DateTime)
    accepted_by: Mapped[str] = mapped_column(String(200), default="")


class PasswordResetToken(Base):
    """비밀번호 재설정 토큰 (해시 저장, 1회용). 이메일 발송 모듈 연동 대기 구조."""

    __tablename__ = TBL + "password_reset_tokens"

    token_hash: Mapped[str] = mapped_column(String(128), primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey(TBL + "users.id"), index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)
    expires_at: Mapped[datetime] = mapped_column(DateTime)
    used: Mapped[bool] = mapped_column(Boolean, default=False)


class AuthToken(Base):
    __tablename__ = TBL + "auth_tokens"

    token: Mapped[str] = mapped_column(String(128), primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey(TBL + "users.id"), index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)
    expires_at: Mapped[datetime] = mapped_column(DateTime)


class InternalDataRegistration:
    registered_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    registration_method: Mapped[str | None] = mapped_column(String(20), nullable=True)


class FinancialMonthly(InternalDataRegistration, Base):
    __tablename__ = TBL + "financial_monthly"

    id: Mapped[int] = mapped_column(primary_key=True)
    company_id: Mapped[int] = mapped_column(ForeignKey(TBL + "companies.id"), index=True)
    month: Mapped[str] = mapped_column(String(7), index=True)  # YYYY-MM
    revenue: Mapped[float] = mapped_column(Float, default=0)
    operating_profit: Mapped[float] = mapped_column(Float, default=0)
    raw_material_cost: Mapped[float] = mapped_column(Float, default=0)
    labor_cost: Mapped[float] = mapped_column(Float, default=0)
    other_cost: Mapped[float] = mapped_column(Float, default=0)
    export_amount: Mapped[float] = mapped_column(Float, default=0)
    import_amount: Mapped[float] = mapped_column(Float, default=0)
    fx_avg_rate: Mapped[float] = mapped_column(Float, default=0)  # 당월 평균 원/달러 환율
    # 확장 재무 항목 (전환 C KPI) — NULL은 "미입력"을 의미. 0으로 대체하지 않는다.
    net_income: Mapped[float | None] = mapped_column(Float, nullable=True)     # 순이익
    assets: Mapped[float | None] = mapped_column(Float, nullable=True)         # 자산총계
    liabilities: Mapped[float | None] = mapped_column(Float, nullable=True)    # 부채총계
    inventory: Mapped[float | None] = mapped_column(Float, nullable=True)      # 재고자산
    borrowings: Mapped[float | None] = mapped_column(Float, nullable=True)     # 차입금
    current_assets: Mapped[float | None] = mapped_column(Float, nullable=True)      # 유동자산
    current_liabilities: Mapped[float | None] = mapped_column(Float, nullable=True) # 유동부채
    customer_revenue_complete: Mapped[bool] = mapped_column(Boolean, default=False, server_default="0")

    company = relationship("Company", back_populates="financial_monthly")


class ProductMonthly(InternalDataRegistration, Base):
    __tablename__ = TBL + "product_monthly"

    id: Mapped[int] = mapped_column(primary_key=True)
    company_id: Mapped[int] = mapped_column(ForeignKey(TBL + "companies.id"), index=True)
    month: Mapped[str] = mapped_column(String(7), index=True)
    product_name: Mapped[str] = mapped_column(String(200))
    revenue: Mapped[float] = mapped_column(Float, default=0)
    cost: Mapped[float] = mapped_column(Float, default=0)

    company = relationship("Company", back_populates="products_data")


class CustomerMonthly(InternalDataRegistration, Base):
    __tablename__ = TBL + "customer_monthly"

    id: Mapped[int] = mapped_column(primary_key=True)
    company_id: Mapped[int] = mapped_column(ForeignKey(TBL + "companies.id"), index=True)
    month: Mapped[str] = mapped_column(String(7), index=True)
    customer_name: Mapped[str] = mapped_column(String(200))
    country: Mapped[str] = mapped_column(String(100), default="")
    revenue: Mapped[float] = mapped_column(Float, default=0)

    company = relationship("Company", back_populates="customers_data")


class MaterialPurchase(InternalDataRegistration, Base):
    __tablename__ = TBL + "material_purchases"

    id: Mapped[int] = mapped_column(primary_key=True)
    company_id: Mapped[int] = mapped_column(ForeignKey(TBL + "companies.id"), index=True)
    month: Mapped[str] = mapped_column(String(7), index=True)
    material_name: Mapped[str] = mapped_column(String(200))
    amount_krw: Mapped[float] = mapped_column(Float, default=0)
    currency: Mapped[str] = mapped_column(String(10), default="KRW")

    company = relationship("Company", back_populates="material_purchases")


class MarketSeries(Base):
    """환율/금리/지수/원자재 등 범용 시계열 데이터"""

    __tablename__ = TBL + "market_series"
    # 기업·시리즈·월 조합은 하나만 존재 (수집 upsert의 중복 차단 키)
    __table_args__ = (
        UniqueConstraint("company_id", "series_key", "month", name="uq_market_series"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    company_id: Mapped[int] = mapped_column(ForeignKey(TBL + "companies.id"), index=True, nullable=True)
    series_key: Mapped[str] = mapped_column(String(50), index=True)  # USD_KRW, BASE_RATE, KOSPI, ...
    series_name: Mapped[str] = mapped_column(String(200))
    unit: Mapped[str] = mapped_column(String(50), default="")
    source: Mapped[str] = mapped_column(String(200), default="(데모) 내부 생성 데이터")
    month: Mapped[str] = mapped_column(String(7), index=True)
    value: Mapped[float] = mapped_column(Float)


class NewsItem(Base):
    __tablename__ = TBL + "news_items"

    id: Mapped[int] = mapped_column(primary_key=True)
    company_id: Mapped[int] = mapped_column(ForeignKey(TBL + "companies.id"), index=True, nullable=True)
    title: Mapped[str] = mapped_column(String(500))
    summary: Mapped[str] = mapped_column(Text, default="")
    source: Mapped[str] = mapped_column(String(200), default="(데모) 산업 뉴스")
    link: Mapped[str] = mapped_column(String(500), default="")  # 원문 링크 — 실수집 뉴스 출처 표기·중복 차단 키
    category: Mapped[str] = mapped_column(String(50), default="산업동향")  # 반도체/정책/거시경제/공급망/환율 등
    sentiment: Mapped[str] = mapped_column(String(20), default="neutral")  # positive/negative/neutral
    relevance_score: Mapped[float] = mapped_column(Float, default=0)  # 0~100
    importance: Mapped[str] = mapped_column(String(20), default="보통")  # 높음/보통/낮음
    impact_on_company: Mapped[str] = mapped_column(Text, default="")
    why_relevant: Mapped[str] = mapped_column(Text, default="")
    published_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)
    is_demo: Mapped[bool] = mapped_column(Boolean, default=True)


class CompanyNewsScore(Base):
    """기업별 뉴스 관련성 — 공통 뉴스(company_id=NULL)와 기업을 연결.

    동일한 외부 뉴스를 기업 수만큼 복제하지 않고, 관련성 점수·중요도·
    영향 분석만 기업별로 저장한다.
    """

    __tablename__ = TBL + "company_news_scores"
    __table_args__ = (
        UniqueConstraint("company_id", "news_item_id", name="uq_company_news_score"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    company_id: Mapped[int] = mapped_column(ForeignKey(TBL + "companies.id"), index=True)
    news_item_id: Mapped[int] = mapped_column(ForeignKey(TBL + "news_items.id"), index=True)
    relevance_score: Mapped[float] = mapped_column(Float, default=0)
    importance: Mapped[str] = mapped_column(String(20), default="보통")
    impact_on_company: Mapped[str] = mapped_column(Text, default="")
    why_relevant: Mapped[str] = mapped_column(Text, default="")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)

    news_item = relationship("NewsItem")


class CollectorState(Base):
    """수집기별 스케줄·상태 — 마지막 성공 시각으로 최신성 판단."""

    __tablename__ = TBL + "collector_states"

    name: Mapped[str] = mapped_column(String(50), primary_key=True)
    enabled: Mapped[bool] = mapped_column(Boolean, default=True)
    interval_sec: Mapped[int] = mapped_column(Integer, default=6 * 3600)
    last_run_at: Mapped[datetime] = mapped_column(DateTime, nullable=True)
    last_success_at: Mapped[datetime] = mapped_column(DateTime, nullable=True)
    next_run_at: Mapped[datetime] = mapped_column(DateTime, nullable=True)
    last_error: Mapped[str] = mapped_column(Text, default="")
    cursor: Mapped[str] = mapped_column(String(200), default="")  # 증분 수집 위치


class CollectionRun(Base):
    """수집 실행 이력 — 실패 시 마지막 정상 데이터는 그대로 유지됨."""

    __tablename__ = TBL + "collection_runs"

    id: Mapped[int] = mapped_column(primary_key=True)
    collector: Mapped[str] = mapped_column(String(50), index=True)
    trigger: Mapped[str] = mapped_column(String(50), default="schedule")  # schedule/manual
    status: Mapped[str] = mapped_column(String(20), default="ok")  # ok/error
    series_count: Mapped[int] = mapped_column(Integer, default=0)
    news_count: Mapped[int] = mapped_column(Integer, default=0)
    error: Mapped[str] = mapped_column(Text, default="")
    started_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)
    finished_at: Mapped[datetime] = mapped_column(DateTime, nullable=True)


class LlmCall(Base):
    """LLM 호출 이력 — 비용·사용량 추적 (토큰 단위, 금액은 확정값 아님)."""

    __tablename__ = TBL + "llm_calls"

    id: Mapped[int] = mapped_column(primary_key=True)
    company_id: Mapped[int] = mapped_column(ForeignKey(TBL + "companies.id"), index=True, nullable=True)
    purpose: Mapped[str] = mapped_column(String(50), default="analysis")
    model: Mapped[str] = mapped_column(String(100), default="")
    prompt_tokens: Mapped[int] = mapped_column(Integer, default=0)
    completion_tokens: Mapped[int] = mapped_column(Integer, default=0)
    status: Mapped[str] = mapped_column(String(30), default="ok")  # ok/error/skipped_budget/fallback
    error: Mapped[str] = mapped_column(Text, default="")
    latency_ms: Mapped[int] = mapped_column(Integer, default=0)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, index=True)


class AnalysisJob(Base):
    """분석 작업 이력 — 자동 분석 트리거의 중복 방지와 상태 추적."""

    __tablename__ = TBL + "analysis_jobs"

    id: Mapped[int] = mapped_column(primary_key=True)
    company_id: Mapped[int] = mapped_column(ForeignKey(TBL + "companies.id"), index=True)
    trigger: Mapped[str] = mapped_column(String(50), default="manual")
    dedup_key: Mapped[str] = mapped_column(String(128), index=True)  # 트리거+데이터 서명
    status: Mapped[str] = mapped_column(String(20), default="done")  # done/failed/skipped
    result_count: Mapped[int] = mapped_column(Integer, default=0)
    error: Mapped[str] = mapped_column(Text, default="")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)
    finished_at: Mapped[datetime] = mapped_column(DateTime, nullable=True)


class AnalysisResult(Base):
    __tablename__ = TBL + "analysis_results"

    id: Mapped[int] = mapped_column(primary_key=True)
    company_id: Mapped[int] = mapped_column(ForeignKey(TBL + "companies.id"), index=True)
    analysis_type: Mapped[str] = mapped_column(String(20))  # growth / direction / risk
    title: Mapped[str] = mapped_column(String(300))
    summary: Mapped[str] = mapped_column(Text, default="")
    details: Mapped[dict] = mapped_column(JSON, default=dict)  # 수치/근거/데이터 목록 등
    data_sources: Mapped[str] = mapped_column(Text, default="")
    basis_date: Mapped[str] = mapped_column(String(20), default="")
    impact: Mapped[str] = mapped_column(Text, default="")
    uncertainty: Mapped[str] = mapped_column(Text, default="")
    suggestions: Mapped[str] = mapped_column(Text, default="")
    engine: Mapped[str] = mapped_column(String(50), default="rule-based-demo")
    status: Mapped[str] = mapped_column(String(20), default="검토 대기")  # 검토 대기/검토 중/수용/보류/미수용/처리 완료
    trigger: Mapped[str] = mapped_column(String(100), default="manual")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)
    reviewed_by: Mapped[str] = mapped_column(String(100), default="")
    reviewed_at: Mapped[datetime] = mapped_column(DateTime, nullable=True)


class SimulationRun(Base):
    __tablename__ = TBL + "simulation_runs"

    id: Mapped[int] = mapped_column(primary_key=True)
    company_id: Mapped[int] = mapped_column(ForeignKey(TBL + "companies.id"), index=True)
    created_by: Mapped[int] = mapped_column(ForeignKey(TBL + "users.id"))
    analysis_result_id: Mapped[int | None] = mapped_column(ForeignKey(TBL + "analysis_results.id"), nullable=True)
    strategy_id: Mapped[str | None] = mapped_column(String(100), nullable=True)
    kind: Mapped[str] = mapped_column(String(20))
    inputs: Mapped[dict] = mapped_column(JSON)
    result: Mapped[dict] = mapped_column(JSON)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)


class StrategyQuestionSet(Base):
    __tablename__ = TBL + "strategy_question_sets"
    analysis_result_id: Mapped[int] = mapped_column(ForeignKey(TBL + "analysis_results.id"), primary_key=True)
    company_id: Mapped[int] = mapped_column(ForeignKey(TBL + "companies.id"), index=True)
    questions: Mapped[list | None] = mapped_column(JSON(none_as_null=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)


class StrategyMeeting(Base):
    __tablename__ = TBL + "strategy_meetings"
    id: Mapped[int] = mapped_column(primary_key=True)
    company_id: Mapped[int] = mapped_column(ForeignKey(TBL + "companies.id"), index=True)
    analysis_result_id: Mapped[int] = mapped_column(ForeignKey(TBL + "analysis_results.id"))
    strategy_id: Mapped[str | None] = mapped_column(String(100), nullable=True)
    created_by: Mapped[int] = mapped_column(ForeignKey(TBL + "users.id"))
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)
    busy: Mapped[bool] = mapped_column(Boolean, default=False)
    # AI 안건 초안(draft + links) — 다른 PC·브라우저에서도 후속 조치 후보를 불러오기 위해 DB에 보관한다.
    agenda_draft: Mapped[dict | None] = mapped_column(JSON, nullable=True)


class MeetingSimulation(Base):
    __tablename__ = TBL + "meeting_simulations"

    meeting_id: Mapped[int] = mapped_column(ForeignKey(TBL + "strategy_meetings.id"), primary_key=True)
    simulation_id: Mapped[int] = mapped_column(ForeignKey(TBL + "simulation_runs.id"), primary_key=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)


class StrategyMessage(Base):
    __tablename__ = TBL + "strategy_messages"
    id: Mapped[int] = mapped_column(primary_key=True)
    meeting_id: Mapped[int] = mapped_column(ForeignKey(TBL + "strategy_meetings.id"), index=True)
    role: Mapped[str] = mapped_column(String(20))
    content: Mapped[str] = mapped_column(Text)
    status: Mapped[str] = mapped_column(String(20), default="complete")
    created_by: Mapped[int | None] = mapped_column(ForeignKey(TBL + "users.id"), nullable=True)
    metadata_json: Mapped[dict] = mapped_column(JSON, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)


class RiskAlert(Base):
    __tablename__ = TBL + "risk_alerts"

    id: Mapped[int] = mapped_column(primary_key=True)
    company_id: Mapped[int] = mapped_column(ForeignKey(TBL + "companies.id"), index=True)
    severity: Mapped[str] = mapped_column(String(10))  # 정상/관심/주의/위험/심각
    category: Mapped[str] = mapped_column(String(50), default="")
    title: Mapped[str] = mapped_column(String(300))
    message: Mapped[str] = mapped_column(Text, default="")
    related_type: Mapped[str] = mapped_column(String(50), default="")
    related_id: Mapped[int] = mapped_column(Integer, nullable=True)
    status: Mapped[str] = mapped_column(String(20), default="unread")  # unread/read/acknowledged/resolved(시스템 해소)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)


class Decision(Base):
    __tablename__ = TBL + "decisions"

    id: Mapped[int] = mapped_column(primary_key=True)
    company_id: Mapped[int] = mapped_column(ForeignKey(TBL + "companies.id"), index=True)
    analysis_result_id: Mapped[int] = mapped_column(ForeignKey(TBL + "analysis_results.id"), nullable=True)
    strategy_id: Mapped[str | None] = mapped_column(String(100))
    meeting_id: Mapped[int | None] = mapped_column(ForeignKey(TBL + "strategy_meetings.id", name="fk_decision_meeting"))
    simulation_id: Mapped[int | None] = mapped_column(ForeignKey(TBL + "simulation_runs.id", name="fk_decision_simulation"))
    title: Mapped[str] = mapped_column(String(300), default="", server_default="")
    execution_plan: Mapped[str | None] = mapped_column(Text)
    deleted_at: Mapped[datetime | None] = mapped_column(DateTime)
    status: Mapped[str] = mapped_column(String(20), default="검토 대기")
    decision: Mapped[str] = mapped_column(String(20), default="")  # 수용/보류/미수용
    reason: Mapped[str] = mapped_column(Text, default="")
    assignee: Mapped[str] = mapped_column(String(100), default="")
    due_date: Mapped[str] = mapped_column(String(20), default="")
    created_by: Mapped[str] = mapped_column(String(100), default="")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, onupdate=utcnow)

    follow_ups = relationship("FollowUp", back_populates="decision", cascade="all, delete-orphan")


class FollowUp(Base):
    __tablename__ = TBL + "follow_ups"

    id: Mapped[int] = mapped_column(primary_key=True)
    company_id: Mapped[int] = mapped_column(ForeignKey(TBL + "companies.id"), index=True)
    decision_id: Mapped[int] = mapped_column(ForeignKey(TBL + "decisions.id"), nullable=True)
    title: Mapped[str] = mapped_column(String(300))
    description: Mapped[str | None] = mapped_column(Text)
    result: Mapped[str | None] = mapped_column(Text)
    kpi: Mapped[str | None] = mapped_column(String(300))
    target: Mapped[str | None] = mapped_column(String(300))
    status: Mapped[str] = mapped_column(String(20), default="등록")  # 등록/진행 중/완료
    assignee: Mapped[str] = mapped_column(String(100), default="")
    due_date: Mapped[str] = mapped_column(String(20), default="")
    created_by: Mapped[str] = mapped_column(String(100), default="")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, onupdate=utcnow)

    decision = relationship("Decision", back_populates="follow_ups")


class Notification(Base):
    __tablename__ = TBL + "notifications"

    id: Mapped[int] = mapped_column(primary_key=True)
    company_id: Mapped[int] = mapped_column(ForeignKey(TBL + "companies.id"), index=True)
    user_id: Mapped[int] = mapped_column(ForeignKey(TBL + "users.id"), nullable=True)
    ntype: Mapped[str] = mapped_column(String(50), default="risk")  # risk/news/kpi/analysis/report/weekly
    title: Mapped[str] = mapped_column(String(300))
    message: Mapped[str] = mapped_column(Text, default="")
    is_read: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)


class NotificationSetting(Base):
    __tablename__ = TBL + "notification_settings"

    id: Mapped[int] = mapped_column(primary_key=True)
    company_id: Mapped[int] = mapped_column(ForeignKey(TBL + "companies.id"), unique=True)
    risk_alert: Mapped[bool] = mapped_column(Boolean, default=True)
    important_news: Mapped[bool] = mapped_column(Boolean, default=True)
    kpi_change: Mapped[bool] = mapped_column(Boolean, default=True)
    analysis_done: Mapped[bool] = mapped_column(Boolean, default=True)
    weekly_summary: Mapped[bool] = mapped_column(Boolean, default=True)
    email_enabled: Mapped[bool] = mapped_column(Boolean, default=True)
    kakao_enabled: Mapped[bool] = mapped_column(Boolean, default=False)
    email_address: Mapped[str] = mapped_column(String(200), default="")
    kakao_phone: Mapped[str] = mapped_column(String(50), default="")


class NotificationDelivery(Base):
    """알림 실발송 큐 — 인앱 Notification과 별도로 외부 채널 발송 상태를 관리."""
    __tablename__ = TBL + "notification_deliveries"

    id: Mapped[int] = mapped_column(primary_key=True)
    # 기업 미소속 사용자의 트랜잭셔널 발송(초대·비번 재설정)은 company 없이 기록된다
    company_id: Mapped[int | None] = mapped_column(
        ForeignKey(TBL + "companies.id"), index=True, nullable=True)
    notification_id: Mapped[int] = mapped_column(ForeignKey(TBL + "notifications.id"), nullable=True, index=True)
    channel: Mapped[str] = mapped_column(String(20))           # email / kakao
    address: Mapped[str] = mapped_column(String(200))          # 이메일 주소 또는 전화번호
    title: Mapped[str] = mapped_column(String(300))
    message: Mapped[str] = mapped_column(Text, default="")
    attachment_path: Mapped[str] = mapped_column(String(500), default="")  # PDF 등 첨부 파일 경로
    # pending(발송 대기·미설정 포함) / sent / failed(재시도 초과) / skipped(주소 없음)
    status: Mapped[str] = mapped_column(String(20), default="pending", index=True)
    attempts: Mapped[int] = mapped_column(Integer, default=0)
    last_error: Mapped[str] = mapped_column(Text, default="")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)
    sent_at: Mapped[datetime] = mapped_column(DateTime, nullable=True)


class UploadRecord(Base):
    __tablename__ = TBL + "upload_records"

    id: Mapped[int] = mapped_column(primary_key=True)
    company_id: Mapped[int] = mapped_column(ForeignKey(TBL + "companies.id"), index=True)
    filename: Mapped[str] = mapped_column(String(300))
    file_type: Mapped[str] = mapped_column(String(20))
    data_kind: Mapped[str] = mapped_column(String(50), default="financial_monthly")  # financial_monthly/product_monthly/customer_monthly/material_purchase
    status: Mapped[str] = mapped_column(String(20), default="검증 대기")  # 완료/오류/검증 대기
    row_count: Mapped[int] = mapped_column(Integer, default=0)
    inserted_count: Mapped[int | None] = mapped_column(Integer, nullable=True)
    updated_count: Mapped[int | None] = mapped_column(Integer, nullable=True)
    unchanged_count: Mapped[int | None] = mapped_column(Integer, nullable=True)
    error_count: Mapped[int | None] = mapped_column(Integer, nullable=True)
    warnings: Mapped[str] = mapped_column(Text, default="")
    error: Mapped[str] = mapped_column(Text, default="")
    uploaded_by: Mapped[str] = mapped_column(String(100), default="")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)


class InternalDataChange(Base):
    __tablename__ = TBL + "internal_data_changes"
    __table_args__ = (Index("ix_internal_data_changes_company_month_id", "company_id", "month", "id"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    company_id: Mapped[int] = mapped_column(ForeignKey(TBL + "companies.id"))
    month: Mapped[str] = mapped_column(String(7))
    data_kind: Mapped[str] = mapped_column(String(50))
    name: Mapped[str] = mapped_column(String(200), default="")
    action: Mapped[str] = mapped_column(String(20))
    method: Mapped[str] = mapped_column(String(20))
    fields: Mapped[dict] = mapped_column(JSON)
    changed_by: Mapped[str] = mapped_column(String(100))
    upload_id: Mapped[int | None] = mapped_column(ForeignKey(TBL + "upload_records.id"), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)


class FXSettlement(Base):
    __tablename__ = TBL + "fx_settlements"
    __table_args__ = (Index("ix_fx_settlements_company_due", "company_id", "due_on"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    company_id: Mapped[int] = mapped_column(ForeignKey(TBL + "companies.id"))
    counterparty: Mapped[str] = mapped_column(String(200))
    direction: Mapped[str] = mapped_column(String(10))
    currency: Mapped[str] = mapped_column(String(3))
    amount_minor: Mapped[int] = mapped_column(BigInteger)  # 통화 금액에 100을 곱한 정수
    due_on: Mapped[date] = mapped_column(Date)
    status: Mapped[str] = mapped_column(String(10))


class LoanBalance(Base):
    __tablename__ = TBL + "loan_balances"
    __table_args__ = (UniqueConstraint("company_id", "loan_ref", "as_of", name="uq_loan_balance_reference_date"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    company_id: Mapped[int] = mapped_column(ForeignKey(TBL + "companies.id"))
    loan_ref: Mapped[str] = mapped_column(String(60))
    lender: Mapped[str] = mapped_column(String(200))
    currency: Mapped[str] = mapped_column(String(3))
    balance_minor: Mapped[int] = mapped_column(BigInteger)
    rate_units: Mapped[int] = mapped_column(Integer)  # 연이율(%)에 10,000을 곱한 정수
    rate_type: Mapped[str] = mapped_column(String(10))
    as_of: Mapped[date] = mapped_column(Date)
    repricing_on: Mapped[date | None] = mapped_column(Date)


class MonthlyClose(Base):
    __tablename__ = TBL + "monthly_closes"
    __table_args__ = (Index("ix_monthly_closes_company_month", "company_id", "month", "id"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    company_id: Mapped[int] = mapped_column(ForeignKey(TBL + "companies.id"))
    month: Mapped[str] = mapped_column(String(7))
    revision: Mapped[str] = mapped_column(String(64))
    checklist: Mapped[dict] = mapped_column(JSON)
    confirmed_by_id: Mapped[int] = mapped_column(Integer)
    confirmed_by: Mapped[str] = mapped_column(String(100))
    confirmed_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)
    note: Mapped[str] = mapped_column(Text, default="")


class Report(Base):
    __tablename__ = TBL + "reports"

    id: Mapped[int] = mapped_column(primary_key=True)
    company_id: Mapped[int] = mapped_column(ForeignKey(TBL + "companies.id"), index=True)
    period: Mapped[str] = mapped_column(String(20))  # e.g. 2025-10
    title: Mapped[str] = mapped_column(String(300))
    content: Mapped[dict] = mapped_column(JSON, default=dict)
    pdf_path: Mapped[str] = mapped_column(String(500), default="")
    created_by: Mapped[str] = mapped_column(String(100), default="")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)


class CompanyErpConnection(Base):
    """기업별 외부 ERP 연결 — 인증 토큰은 Fernet 암호화 저장, 평문 금지."""
    __tablename__ = TBL + "company_erp_connections"

    id: Mapped[int] = mapped_column(primary_key=True)
    company_id: Mapped[int] = mapped_column(ForeignKey(TBL + "companies.id"), unique=True, index=True)
    service_name: Mapped[str] = mapped_column(String(100), default="external_erp")
    base_url: Mapped[str] = mapped_column(String(500))
    external_company_id: Mapped[str] = mapped_column(String(100))
    token_encrypted: Mapped[str] = mapped_column(Text)
    enabled: Mapped[bool] = mapped_column(Boolean, default=False)
    status: Mapped[str] = mapped_column(String(30), default="never_tested")
    last_checked_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    last_error: Mapped[str | None] = mapped_column(String(300), nullable=True)
    created_by: Mapped[int | None] = mapped_column(ForeignKey(TBL + "users.id"), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, onupdate=utcnow)


class AuditLog(Base):
    __tablename__ = TBL + "audit_logs"

    id: Mapped[int] = mapped_column(primary_key=True)
    # 기업 미등록 상태의 이벤트(회원가입·로그인 등)는 company 없이 기록된다
    company_id: Mapped[int | None] = mapped_column(
        ForeignKey(TBL + "companies.id"), index=True, nullable=True)
    user_id: Mapped[int] = mapped_column(Integer, nullable=True)
    user_name: Mapped[str] = mapped_column(String(100), default="(시스템)")
    user_role: Mapped[str] = mapped_column(String(20), default="")
    action: Mapped[str] = mapped_column(String(100), index=True)
    target_type: Mapped[str] = mapped_column(String(100), default="")
    target_id: Mapped[str] = mapped_column(String(50), default="")
    detail: Mapped[str] = mapped_column(Text, default="")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, index=True)


class DemoEvent(Base):
    """데모용 시장 이벤트 (실제 금융 데이터가 아닌 테스트 이벤트)"""

    __tablename__ = TBL + "demo_events"

    id: Mapped[int] = mapped_column(primary_key=True)
    company_id: Mapped[int] = mapped_column(ForeignKey(TBL + "companies.id"), index=True)
    event_key: Mapped[str] = mapped_column(String(50))
    description: Mapped[str] = mapped_column(String(300), default="")
    payload: Mapped[dict] = mapped_column(JSON, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)
