# dayribbon backend — FastAPI + SQLite (TiDB 전환 시 DATABASE_URL만 교체)
FROM python:3.12-slim

WORKDIR /app

# 보고서 PDF 한글 출력용 나눔고딕 (report_service._font_path 탐색 경로와 일치)
RUN apt-get update && apt-get install -y --no-install-recommends fonts-nanum \
    && rm -rf /var/lib/apt/lists/*

COPY backend/requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY backend/app ./app
COPY backend/alembic.ini ./
COPY backend/alembic ./alembic
# ERP 시연 데이터 패키지(v1~v5 전체 — 선택은 ERP_DEMO_VERSION env)
COPY demo_data/hanbit_semiconductor /demo_data/hanbit_semiconductor

ENV DATABASE_URL=sqlite:////data/dayribbon.db \
    SEED_DEMO=0 \
    DEMO_EVENTS_ENABLED=0 \
    AUTO_ANALYSIS_INTERVAL_SEC=600

VOLUME /data
EXPOSE 8000

# 테이블 생성은 앱 시작 시 create_all이 담당한다 — 공용 TiDB의 기존
# alembic_version과 무관하게 우리 테이블(TABLE_PREFIX)만 만든다.
CMD ["sh", "-c", "uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8000}"]
