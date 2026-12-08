"""내부 실적 등록과 파일 업로드 회귀 테스트."""
import io

import pytest


def test_product_upload_validates_each_row_and_previews_exact_updates(client, owner_headers):
    """누락 식별값은 파일 전체를 막고 갱신 전후 값은 미리보기와 일치한다."""
    kind = "product_monthly"
    month = "2097-02"
    records = f"/api/financial/records/{kind}"
    assert client.post(records, headers=owner_headers, json={
        "month": month, "product_name": "제품 A", "revenue": 100, "cost": 50,
    }).status_code == 200

    def submit(suffix, csv, token=None):
        form = {"data_kind": kind}
        if token is not None:
            form["preview_token"] = token
        return client.post("/api/financial/upload" + suffix, headers=owner_headers, data=form,
                           files={"file": ("products.csv", csv.encode(), "text/csv")})

    header = "월,제품명,매출,원가\n"
    valid = header + f"{month},제품 A,150,55\n{month},001,200,50\n"
    invalid = valid + f"{month},,300,50\n"
    rejected = submit("/preview", invalid).json()
    assert not rejected["can_confirm"]
    assert rejected["error_count"] == 1
    assert rejected["errors"][0]["row"] == 4
    assert rejected["errors"][0]["fields"][0]["field"] == "product_name"
    assert submit("", invalid).status_code == 400

    before = client.get(records, params={"month": month}, headers=owner_headers).json()
    assert [(row["product_name"], row["revenue"]) for row in before] == [("제품 A", 100)]
    assert before[0]["registration_method"] == "manual"

    preview = submit("/preview", valid).json()
    assert preview["data_kind"] == kind
    assert (preview["inserted"], preview["updated"], preview["error_count"]) == (1, 1, 0)
    assert preview["changes"][0]["fields"]["revenue"] == {"before": 100, "after": 150}
    assert submit("", valid, preview["preview_token"]).status_code == 200
    rows = client.get(records, params={"month": month}, headers=owner_headers).json()
    assert {row["product_name"]: row["revenue"] for row in rows} == {"제품 A": 150, "001": 200}
    assert all(row["registration_method"] == "upload" and row["registered_at"] for row in rows)
    summary = client.get("/api/financial/summary", params={"month": month}, headers=owner_headers).json()
    assert summary[kind]["count"] == 2
    assert summary[kind]["registration_method"] == "upload"
    assert summary["financial_monthly"]["count"] == 0
    assert summary["customer_monthly"]["count"] == 0
    assert summary["material_purchase"]["count"] == 0

    history = client.get("/api/financial/uploads", headers=owner_headers).json()
    recent = [entry for entry in history if entry["filename"] == "products.csv"]
    assert (recent[0]["inserted"], recent[0]["updated"], recent[0]["error_count"]) == (1, 1, 0)
    assert recent[1]["error_count"] == 1


def test_upload_rejects_stale_preview_and_invalid_values(client, owner_headers):
    """미리보기 이후의 수정을 덮어쓰지 않고 잘못된 월·금액을 행 오류로 돌려준다."""
    path = "/api/financial/upload"
    month = "2097-03"
    payload = f"month,revenue,operating_profit\n{month},200,20\n"
    files = {"file": ("financial.csv", payload.encode(), "text/csv")}
    preview = client.post(path + "/preview", headers=owner_headers, files=files).json()
    assert preview["can_confirm"]
    assert client.post("/api/financial/monthly", headers=owner_headers, json={
        "month": month, "revenue": 300, "operating_profit": 30,
    }).status_code == 200
    confirm = client.post(path, headers=owner_headers, files=files,
                          data={"preview_token": preview["preview_token"]})
    assert confirm.status_code == 409
    rows = client.get("/api/financial/monthly", params={"month": month}, headers=owner_headers).json()
    assert rows[0]["revenue"] == 300

    invalid = b"month,revenue,operating_profit\n2097-13,NaN,20\n2097-04,100,inf\n"
    preview = client.post(path + "/preview", headers=owner_headers,
                          files={"file": ("invalid.csv", invalid, "text/csv")}).json()
    assert not preview["can_confirm"]
    assert preview["error_count"] == 2
    assert {issue["field"] for issue in preview["errors"][0]["fields"]} == {"month", "revenue"}
    assert preview["errors"][1]["fields"][0]["field"] == "operating_profit"


@pytest.mark.parametrize(("kind", "required", "payload"), [
    ("financial_monthly", "revenue", {"revenue": 0, "operating_profit": -10}),
    ("product_monthly", "cost", {"product_name": " 검증 제품 ", "revenue": 0, "cost": 0}),
    ("customer_monthly", "revenue", {"customer_name": " 검증 거래처 ", "revenue": 0}),
    ("material_purchase", "amount_krw", {"material_name": " 검증 원자재 ", "amount_krw": 0}),
])
def test_manual_required_values(client, owner_headers, kind, required, payload):
    route = "/api/financial/monthly" if kind == "financial_monthly" else f"/api/financial/records/{kind}"
    month = "2094-09"
    payload = {"month": month, **payload}
    identity = {"product_monthly": "product_name", "customer_monthly": "customer_name",
                "material_purchase": "material_name"}.get(kind)
    invalid = [{key: value for key, value in payload.items() if key != required},
               {**payload, "month": "2094-00"}, {**payload, "month": "2094-9"}]
    invalid += [{**payload, required: value} for value in ("", " ", "문자", "NaN", "1e999", None, True)]
    if identity:
        invalid.append({**payload, identity: "  "})
    for body in invalid:
        assert client.post(route, json=body, headers=owner_headers).status_code == 400
    assert client.get(route, params={"month": month}, headers=owner_headers).json() == []
    assert client.post(route, json=payload, headers=owner_headers).status_code == 200
    row, = client.get(route, params={"month": month}, headers=owner_headers).json()
    assert row[required] == 0
    if identity:
        assert row[identity] == payload[identity].strip()
    else:
        assert row["operating_profit"] == -10


def test_upload_counts_physical_rows_and_rejects_invalid_amounts_atomically(client, owner_headers, viewer_headers):
    from app.database import SessionLocal
    from app.models import AuditLog

    path = "/api/financial/upload"
    kind = "product_monthly"
    month = "2094-08"
    head = "월,제품명,매출,원가\n"
    first = f'{month},"제품\nA",0,10\n'
    duplicate = f'{month},"제품\nA",0,10\n'
    invalid = f"{month},B,문자,10\n{month},C,,10\n{month},D,NaN,10\n{month},E,1,000,10\n"
    conflict = f'{month},"제품\nA",100,10\n'

    def files(csv):
        return {"file": ("cp949-validation.csv", csv.encode("cp949"), "text/csv")}

    form = {"data_kind": kind}
    rejected = client.post(path + "/preview", data=form, files=files(head + first + duplicate + invalid + conflict),
                           headers=owner_headers).json()
    assert (rejected["row_count"], rejected["duplicate_count"], rejected["error_count"]) == (7, 1, 5)
    assert [(issue["row"], issue["fields"][0]["field"]) for issue in rejected["errors"]] == [
        (6, "revenue"), (7, "revenue"), (8, "revenue"), (9, "열 개수"), (10, "product_name"),
    ]
    assert not rejected["can_confirm"]
    denied = client.post(path, data=form, files=files(head + first + invalid), headers=owner_headers)
    assert denied.status_code == 400 and "4행 매출액" in denied.json()["detail"]
    records = f"/api/financial/records/{kind}"
    assert client.get(records, params={"month": month}, headers=owner_headers).json() == []
    history = client.get("/api/financial/uploads", headers=owner_headers).json()
    failed = next(item for item in history if item["filename"] == "cp949-validation.csv")
    assert (failed["status"], failed["row_count"], failed["error_count"]) == ("오류", 5, 4)
    with SessionLocal() as db:
        assert db.query(AuditLog).filter_by(action="DATA_UPLOAD_FAIL", target_id=str(failed["id"])).count() == 1

    corrected = head + first + duplicate
    for endpoint in (path + "/preview", path):
        assert client.post(endpoint, data=form, files=files(corrected), headers=viewer_headers).status_code == 403
        assert client.post(endpoint, params={"data_kind": "financial_monthly"}, data=form,
                           files=files(corrected), headers=owner_headers).status_code == 400
    preview = client.post(path + "/preview", data=form, files=files(corrected), headers=owner_headers).json()
    assert (preview["row_count"], preview["inserted"], preview["duplicate_count"]) == (2, 1, 1)
    confirm = {**form, "preview_token": preview["preview_token"]}
    different_bytes = corrected.replace("\n", "\r\n")
    assert client.post(path, data=confirm, files=files(different_bytes), headers=owner_headers).status_code == 409
    assert client.post(path, data=confirm, files=files(corrected), headers=owner_headers).status_code == 200
    row, = client.get(records, params={"month": month}, headers=owner_headers).json()
    assert row["revenue"] == 0


def test_dashboard_and_analysis_refresh_after_internal_data_changes(client, owner_headers):
    from app.utils import month_range

    account = client.post("/api/auth/register", json={
        "email": "internal-refresh@test.dev", "password": "password123", "name": "갱신 검증",
    })
    assert account.status_code == 200
    headers = {"Authorization": f"Bearer {account.json()['token']}"}
    assert client.post("/api/companies", headers=headers, json={"business_number": "8800000115", "representative_name": "테스트", "opening_date": "20200101", "name": "갱신 검증 기업"}).status_code == 200
    prior, month = month_range(2)
    base = "/api/financial"

    def dashboard():
        return client.get("/api/dashboard", headers=headers).json()

    def analysis_count():
        return len(client.get("/api/analysis", headers=headers).json()["items"])

    def direct(endpoint, values):
        response = client.post(base + endpoint, json=values, headers=headers)
        assert response.status_code == 200, response.text
        return response.json()

    assert not dashboard()["has_data"]
    assert direct("/monthly", {"month": prior, "revenue": 800, "operating_profit": 80})["pipeline"]["new_analyses"] == 3
    assert dashboard()["kpis"]["revenue"] == 800
    assert analysis_count() == 3

    files = {"file": ("refresh.csv", f"month,revenue,operating_profit\n{month},1200,-50\n".encode(), "text/csv")}
    confirm = client.post(base + "/upload", files=files, headers=headers)
    assert confirm.status_code == 200 and confirm.json()["pipeline"]["new_analyses"] == 3
    result = dashboard()
    assert result["kpis"]["operating_profit"] == -50 and result["kpis"]["revenue"] == 1200
    assert any(row["month"] == month and row["revenue"] == 1200 for row in result["monthly"])
    assert analysis_count() == 6

    direct("/records/product_monthly", {"month": month, "product_name": "검증 제품", "revenue": 1200, "cost": 900})
    direct("/records/customer_monthly", {"month": month, "customer_name": "검증 거래처", "revenue": 1200})
    assert dashboard()["product_margin"][0]["margin"] == 25
    assert dashboard()["customer_concentration"] == [{"name": "검증 거래처", "share": 100}]
    assert analysis_count() == 6
    assert client.delete(base + "/monthly/" + month, headers=headers).status_code == 200
    assert dashboard()["kpis"]["revenue"] == 800
    assert analysis_count() == 6
    assert client.post("/api/analysis/run", headers=headers).json()["new_analyses"] == 3
    assert analysis_count() == 9
    other = client.get(base + "/uploads", headers=owner_headers).json()
    assert not any(item["filename"] == "refresh.csv" for item in other)


@pytest.mark.parametrize(("kind", "headers", "field", "value"), [
    ("financial_monthly", ["기준 월 (YYYY-MM)", "매출액 (원)", "영업이익 (원)", "원자재비 (원)",
                           "인건비 (원)", "기타비용 (원)", "수출액 (원화 환산)", "수입액 (원화 환산)",
                           "월평균 원/달러 환율 (원/USD)", "순이익 (원)", "자산총계 (원)", "부채총계 (원)", "재고자산 (원)",
                           "차입금 (원)", "유동자산 (원)", "유동부채 (원)"], "revenue", 9000000000),
    ("product_monthly", ["기준 월 (YYYY-MM)", "제품명", "매출액 (원)", "원가 (원)"], "product_name", "예시 제품"),
    ("customer_monthly", ["기준 월 (YYYY-MM)", "거래처명", "국가", "매출액 (원)"], "customer_name", "예시 거래처"),
    ("material_purchase", ["기준 월 (YYYY-MM)", "원자재명", "구매 금액 (원화 환산)", "결제 통화"], "currency", "USD"),
])
def test_upload_template_round_trip(client, owner_headers, kind, headers, field, value):
    from openpyxl import load_workbook

    path = "/api/financial"
    params = {} if kind == "financial_monthly" else {"data_kind": kind}
    response = client.get(path + "/template", params=params, headers=owner_headers)
    assert response.status_code == 200
    book = load_workbook(io.BytesIO(response.content))
    assert book.sheetnames == ["데이터 입력", "입력 안내", "데모 입력 예시"]
    sheet = book["데이터 입력"]
    assert [cell.value for cell in sheet[1]] == headers
    assert sheet.max_row == 1
    example = [cell.value for cell in book["데모 입력 예시"][2]]
    month = "2094-11"
    sheet.append([month, *example[1:]])
    workbook = io.BytesIO()
    book.save(workbook)
    files = {"file": (f"{kind}.xlsx", workbook.getvalue(), response.headers["content-type"])}
    preview = client.post(path + "/upload/preview", data={"data_kind": kind}, files=files, headers=owner_headers)
    assert preview.status_code == 200
    assert preview.json()["data_kind"] == kind
    assert preview.json()["preview"][0][field] == value
    confirmed = client.post(path + "/upload", files=files, headers=owner_headers,
                            data={"data_kind": kind, "preview_token": preview.json()["preview_token"]})
    assert confirmed.status_code == 200, confirmed.text
    assert confirmed.json()["inserted"] == 1
    route = "/monthly" if kind == "financial_monthly" else f"/records/{kind}"
    rows = client.get(path + route, params={"month": month}, headers=owner_headers).json()
    assert len(rows) == 1 and rows[0][field] == value


def test_extended_monthly_fields_keep_team_kpi_values(client, owner_headers):
    month = "2005-08"
    monthly = "/api/financial/monthly"
    financial = {"month": month, "revenue": 800, "operating_profit": -20}
    extended = {
        "net_income": -30, "assets": 2000, "liabilities": 1200, "inventory": 100,
        "borrowings": 600, "current_assets": 800, "current_liabilities": 200,
    }
    owner = {"headers": owner_headers}
    saved = client.post(monthly, json={**financial, **extended}, **owner)
    assert saved.status_code == 200, saved.text
    csv = f"월,매출,영업이익,순이익,재고\n{month},900,-20,,120\n"
    files = {"file": ("extended.csv", csv.encode(), "text/csv")}
    preview = client.post("/api/financial/upload/preview", files=files, **owner).json()
    assert preview["updated"] == 1 and preview["can_confirm"]
    confirmed = client.post("/api/financial/upload", files=files, **owner,
                            data={"preview_token": preview["preview_token"]})
    assert confirmed.status_code == 200, confirmed.text
    row, = client.get(monthly, params={"month": month}, **owner).json()
    assert {field: row[field] for field in extended} == {**extended, "inventory": 120}
    assert row["revenue"] == 900

    cleared = client.post(monthly, json={**financial, "net_income": None}, **owner)
    assert cleared.status_code == 200, cleared.text
    row, = client.get(monthly, params={"month": month}, **owner).json()
    assert row["net_income"] is None and row["assets"] == 2000
