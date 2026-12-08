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
COPY demo_data/hanbit_semiconductor/v4 /demo_data/hanbit_semiconductor/v4

ENV DATABASE_URL=sqlite:////data/dayribbon.db \
    SEED_DEMO=0 \
    DEMO_EVENTS_ENABLED=0 \
    AUTO_ANALYSIS_INTERVAL_SEC=600

VOLUME /data
EXPOSE 8000

CMD ["sh", "-c", "alembic upgrade head && uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8000}"]
