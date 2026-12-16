from app.models import CompanyAnalysisSettings, Notification, RiskAlert
from app.services import analysis_engine
from app.services.analysis_engine import _management_risk_candidates, _record_risk_candidate, detect_risks


def _enable_v5(db):
    settings = db.get(CompanyAnalysisSettings, 1)
    if settings is None:
        settings = CompanyAnalysisSettings(company_id=1)
        db.add(settings)
    prefs = dict(settings.data_preferences or {})
    prefs.update({"include_erp": True, "allow_generated_data": True, "erp_source": "demo"})
    settings.data_preferences = prefs
    db.commit()


def test_v5_management_risks_and_alert_apis(client, owner_headers, db, monkeypatch):
    _enable_v5(db)
    response = client.get("/api/management-analysis/summary?include_external=false&as_of=2026-12-18",
                          headers=owner_headers)
    assert response.status_code == 200, response.text
    summary = response.json()
    assert summary["erp_source"]["version"] == "5.0.0"
    assert summary["erp_source"]["generated_data"] is True
    assert (summary["as_of"], summary["erp_snapshot_as_of"]) == ("2026-12-18", "2026-12-17")
    m02 = next(row for row in summary["inventory"]["value"] if row["material_id"] == "M02")
    assert m02["scenarios"]["confirmed"]["maximum_shortage_qty"] > 0
    assert m02["scenarios"]["all_planned"]["maximum_shortage_qty"] > m02["scenarios"]["confirmed"]["maximum_shortage_qty"]
    assert summary["cash_flow"]["base"]["value"]["minimum_balance"] < 0

    monkeypatch.setattr(analysis_engine, "_queue_email_if_enabled", lambda *args: None)
    detect_risks(db, 1, trigger="test")
    db.commit()
    erp_alerts = db.query(RiskAlert).filter(
        RiskAlert.company_id == 1, RiskAlert.related_type.startswith("risk:erp:")
    ).all()
    assert any("현금" in row.title for row in erp_alerts)
    assert any("M02" in row.message and "확정 수요" in row.message for row in erp_alerts)
    assert any("M02" in row.message and "계획 수요" in row.message for row in erp_alerts)

    listed = client.get("/api/alerts", headers=owner_headers).json()["items"]
    visible = [row for row in listed if row["related_type"].startswith("risk:erp:")]
    assert visible and all(row["basis_date"] is None for row in visible)
    notifications = client.get("/api/notifications", headers=owner_headers).json()["items"]
    assert any(row["title"].startswith("위험 알림: ERP 위험:") for row in notifications)

    cash = next(row for row in visible if row["related_type"] == "risk:erp:cash")
    assert client.patch(f"/api/alerts/{cash['id']}", headers=owner_headers,
                        json={"status": "acknowledged"}).status_code == 200
    db.expire_all()
    before_alerts = db.query(RiskAlert).filter_by(company_id=1, related_type="risk:erp:cash").count()
    before_notifications = db.query(Notification).filter(
        Notification.company_id == 1, Notification.title.startswith("위험 알림: ERP 위험:")
    ).count()
    detect_risks(db, 1, trigger="test")
    db.commit()
    db.expire_all()
    refreshed = db.query(RiskAlert).filter_by(company_id=1, related_type="risk:erp:cash").order_by(RiskAlert.id.desc()).first()
    assert db.query(RiskAlert).filter_by(company_id=1, related_type="risk:erp:cash").count() == before_alerts
    assert refreshed.status == "acknowledged"
    assert db.query(Notification).filter(
        Notification.company_id == 1, Notification.title.startswith("위험 알림: ERP 위험:")
    ).count() == before_notifications


def test_risk_dedup_worsening_and_no_data_alert(db):
    candidate = {"related_type": "risk:erp:test:stable", "severity": "주의", "category": "재고·자재 부족",
                 "title": "ERP 위험: 자재 부족", "message": "대상 M02"}
    first = _record_risk_candidate(db, 1, candidate)
    db.flush()
    first.status = "acknowledged"
    repeated = _record_risk_candidate(db, 1, {**candidate, "message": "갱신"})
    assert repeated is None and first.status == "acknowledged" and first.message == "갱신"
    worsened = _record_risk_candidate(db, 1, {**candidate, "severity": "위험"})
    db.flush()
    assert worsened is not None and worsened.status == "unread"
    notifications = db.query(Notification).filter_by(company_id=1).count()
    improved = _record_risk_candidate(db, 1, {**candidate, "severity": "주의"})
    db.flush()
    assert improved is None and worsened.severity == "주의" and worsened.status == "unread"
    assert db.query(Notification).filter_by(company_id=1).count() == notifications

    normal = {"company_id": 1, "as_of": "2026-12-18", "erp_snapshot_as_of": "2026-12-17",
              "erp_source": {"provider": "demo_erp", "generated_data": True, "selected_source": "demo"},
              "cash_flow": {name: {"status": "partial", "value": {"minimum_balance": 100,
                  "first_cash_shortage": None, "first_below_minimum": None}} for name in ("confirmed", "base", "investment")},
              "inventory": {"status": "partial", "value": [{"material_id": "M", "safety_shortage_qty": 0,
                  "scenarios": {"confirmed": {"maximum_shortage_qty": 0}, "all_planned": {"maximum_shortage_qty": 0}}}]},
              "liquidity": {"status": "partial", "value": {"receivables": {"status": "available", "overdue_items": []},
                  "payables": {"status": "available", "overdue_items": []}}}}
    assert _management_risk_candidates(normal) == []
    insufficient = {**normal, "cash_flow": {}, "inventory": {"status": "unavailable", "value": None},
                    "liquidity": {"status": "unavailable", "value": None}}
    assert _management_risk_candidates(insufficient) == []
