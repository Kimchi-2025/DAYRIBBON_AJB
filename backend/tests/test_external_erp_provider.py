import json

import httpx
import pytest

from app import config
from app.models import CompanyAnalysisSettings


DATASETS = {
    "cash_accounts": {"area": "cash_flow", "priority": "P0", "status": "unsupported", "date_basis": "as_of", "note": None},
    "cash_flow_events": {"area": "cash_flow", "priority": "P0", "status": "unsupported", "date_basis": "event_date", "note": None},
    "orders": {"area": "orders", "priority": "P1", "status": "available", "date_basis": "order_date", "note": None},
    "order_lines": {"area": "orders", "priority": "P1", "status": "partial", "date_basis": "confirmed_date", "note": "remaining_qty=ordered_qty 상한 추정"},
    "deliveries": {"area": "orders", "priority": "P1", "status": "partial", "date_basis": "delivery_date", "note": "라인별 배송 및 수량 미확보"},
    "purchase_orders": {"area": "purchasing_inventory_bom", "priority": "P1", "status": "available", "date_basis": "order_date", "note": None},
    "receipts": {"area": "purchasing_inventory_bom", "priority": "P1", "status": "partial", "date_basis": "receipt_date", "note": "입고수량/품목 미확보"},
    "suppliers": {"area": "purchasing_inventory_bom", "priority": "P1", "status": "available", "date_basis": "as_of", "note": None},
    "inventory": {"area": "purchasing_inventory_bom", "priority": "P1", "status": "unsupported", "date_basis": "as_of", "note": None},
    "receivables": {"area": "lending_receivables_payables", "priority": "P1", "status": "available", "date_basis": "due_date", "note": None},
    "payables": {"area": "lending_receivables_payables", "priority": "P1", "status": "partial", "date_basis": "due_date", "note": "remaining_amount=total_amount 상한 추정"},
    "production_history": {"area": "production_quality_delivery", "priority": "P1", "status": "unsupported", "date_basis": "production_date", "note": None},
}


def _capabilities():
    return {
        "schema": "ai-erp-management-analysis-export",
        "version": 1,
        "company_id": "28",
        "source": "ERP",
        "provider": "ai_erp_platform",
        "generated_data": True,
        "note": "개발용 로컬 가상 데이터",
        "latest_as_of": "2026-12-10",
        "snapshot_supported": True,
        "snapshot_scope": "as_of_latest_only",
        "dataset_count": len(DATASETS),
        "area_count": 5,
        "datasets": DATASETS,
    }


def _snapshot():
    return {
        "schema": "ai-erp-management-analysis-export",
        "version": 1,
        "company_id": "28",
        "source": "ERP",
        "generated_data": True,
        "snapshot_id": "test-snapshot-1",
        "as_of_date": "2026-12-10",
        "observed_range": {"start": "2026-01-01", "end": "2026-12-10"},
        "forecast_range": {"start": "2026-12-11", "end": "2027-03-10"},
    }


def _order_rows():
    return [
        {"dataset_id": "orders", "order_id": "SO-1", "order_date": "2026-12-01", "customer_id": "C1", "customer_name": "테스트고객", "currency": "KRW", "status": "confirmed", "confirmed_date": "2026-12-01"},
        {"dataset_id": "order_lines", "order_line_id": "SO-1-1", "order_id": "SO-1", "product_id": "P1", "product_name": "테스트제품", "unit": "EA", "ordered_qty": 10, "remaining_qty": 10, "unit_price": 1000, "confirmed_date": "2026-12-01", "delivery_date": "2026-12-20"},
        {"dataset_id": "deliveries", "delivery_id": "DL-1", "order_id": "SO-1", "order_line_id": None, "delivered_qty": None, "planned_delivery_date": "2026-12-20", "actual_delivery_date": None, "delivery_date": None},
    ]


def make_transport(handler):
    return httpx.MockTransport(handler)


def install_mock_erp(monkeypatch, handler):
    real_client = httpx.Client

    def client_factory(*args, **kwargs):
        kwargs["transport"] = make_transport(handler)
        return real_client(*args, **kwargs)

    monkeypatch.setattr(httpx, "Client", client_factory)
    monkeypatch.setattr(config, "ERP_API_ENABLED", True)
    monkeypatch.setattr(config, "ERP_API_BASE_URL", "http://erp.local")
    monkeypatch.setattr(config, "ERP_API_TOKEN", "test-secret-token")
    monkeypatch.setattr(config, "ERP_API_COMPANY_ID", "28")
    monkeypatch.setattr(config, "IS_PROD", False)


def enable_erp_settings(db):
    settings = db.get(CompanyAnalysisSettings, 1) or CompanyAnalysisSettings(company_id=1)
    db.add(settings)
    settings.data_preferences = {"include_erp": True, "allow_generated_data": True}
    db.commit()


@pytest.fixture(autouse=True)
def restore_erp_preferences(db):
    yield
    settings = db.get(CompanyAnalysisSettings, 1)
    if settings:
        settings.data_preferences = {}
        db.commit()


def test_external_erp_summary_integration(client, db, owner_headers, monkeypatch):
    seen = {"auth": None, "snapshot": False, "areas": []}

    def handler(request):
        seen["auth"] = request.headers.get("authorization")
        assert request.url.params.get("company_id") == "28"
        path = request.url.path
        if path == "/api/erp/v1/capabilities":
            return httpx.Response(200, json=_capabilities())
        if path == "/api/erp/v1/snapshots/latest":
            seen["snapshot"] = True
            return httpx.Response(200, json=_snapshot())
        if path.startswith("/api/erp/v1/areas/"):
            area = path.rsplit("/", 1)[-1]
            seen["areas"].append(area)
            assert request.url.params.get("snapshot_id") == "test-snapshot-1"
            records = _order_rows() if area == "orders" else []
            return httpx.Response(200, json={
                "records": records,
                "pagination": {"offset": 0, "limit": 500, "total_filtered": len(records), "has_more": False, "next_offset": None},
                "metadata": {"area": area, "company_id": "28", "as_of_date": "2026-12-10", "generated_data": True, "datasets": {}},
            })
        return httpx.Response(404, json={"detail": "not found"})

    install_mock_erp(monkeypatch, handler)
    enable_erp_settings(db)

    response = client.get("/api/management-analysis/summary?include_external=false&refresh=true", headers=owner_headers)
    assert response.status_code == 200, response.text
    payload = response.json()
    encoded = json.dumps(payload, ensure_ascii=False)
    assert seen["auth"] == "Bearer test-secret-token"
    assert seen["snapshot"] is True
    assert "orders" in seen["areas"]
    assert "test-secret-token" not in encoded
    integration = payload["erp_integration"]
    assert integration["provider"] == "external_erp"
    assert integration["generated_data"] is True
    assert integration["snapshot_as_of"] == "2026-12-10"
    assert integration["datasets"]["order_lines"]["status"] == "partial"
    assert integration["datasets"]["cash_accounts"]["status"] == "unsupported"
    assert payload["order_backlog"]["generated_data"] is True
    assert payload["order_backlog"]["status"] in {"partial", "error"}
    assert any("remaining_qty" in item or "부분 지원" in item for item in payload["order_backlog"]["limitations"])
    assert payload["sales"]["value"]["delivery_metrics_note"]
    assert payload["cash_flow"]["base"]["status"] == "unavailable"


def test_external_erp_authentication_failure_is_reported_without_token(client, db, owner_headers, monkeypatch):
    def handler(request):
        return httpx.Response(401, json={"detail": "인증 실패"})

    install_mock_erp(monkeypatch, handler)
    enable_erp_settings(db)
    response = client.get("/api/management-analysis/summary?include_external=false&refresh=true", headers=owner_headers)
    assert response.status_code == 200, response.text
    payload = response.json()
    assert payload["erp_integration"]["status"] == "error"
    assert payload["erp_integration"]["error_reason"] == "authentication_failed"
    assert "test-secret-token" not in json.dumps(payload, ensure_ascii=False)
