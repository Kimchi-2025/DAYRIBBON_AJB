import json
from pathlib import Path

from app.database import SessionLocal
from app.models import AnalysisResult, User

SNAPSHOT_ROOT = Path(__file__).resolve().parents[1] / "data" / "executive_analysis_contexts"


def test_ai_analysis_returns_snapshot_goals_and_registries(client, owner_headers):
    """화면 그래프 기준선은 저장 당시 스냅샷의 목표·임계값을 사용한다."""
    with SessionLocal() as db:
        owner = db.query(User).filter_by(email="owner@dayribbon.demo").one()
        folder = SNAPSHOT_ROOT / str(owner.company_id)
        folder.mkdir(parents=True, exist_ok=True)
        snapshot_file = folder / "pytest-snapshot-view.json"
        snapshot_file.write_text(json.dumps({
            "as_of": "2026-12-18",
            "goals": {"operating_margin": {"value": 9.0, "unit": "%"}},
            "risk_thresholds": {"max_customer_concentration": {"value": 30.0, "unit": "%"}},
            "evidence": {"financial": {"id": "financial:test", "value": {
                "trend": [{"month": "2026-10", "operating_margin_percent": 11.1},
                          {"month": "2026-11", "operating_margin_percent": 6.0}]}}},
        }), encoding="utf-8")
        record = AnalysisResult(company_id=owner.company_id, analysis_type="strategy", title="스냅샷 화면 검증",
            basis_date="2026-12-18", details={"report_schema_version": "1.2", "analysis": {
                "executive_summary": {"current_situation": "검증", "key_kpis": [], "evidence_ids": []}},
                "context_snapshot": f"data/executive_analysis_contexts/{owner.company_id}/pytest-snapshot-view.json"})
        db.add(record); db.commit(); aid = record.id
    try:
        body = client.get("/api/management-analysis/ai-analysis", headers=owner_headers,
                          params={"analysis_result_id": aid}).json()
        assert body["goals"]["operating_margin"]["value"] == 9.0
        assert body["risk_thresholds"]["max_customer_concentration"]["value"] == 30.0
        assert any(t["id"] == "table:financial" for t in body["table_registry"])
        assert any(c["id"] == "chart:financial:financial.trend" for c in body["chart_registry"])
    finally:
        snapshot_file.unlink(missing_ok=True)
