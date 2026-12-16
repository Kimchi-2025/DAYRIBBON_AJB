"""공통 대응 긴급도·우선순위(response_priority) — 결정론적 표시 데이터 검증.

한빛세미텍 실측이 아닌 일반화된 가상 fixture로 판단 기준을 검증한다.
원본 분석·스냅샷 불변, 중요도≠긴급도, 자료 부족≠정상이 핵심 계약이다.
"""
from copy import deepcopy

from app.services.report_editor import _build_registries
from app.services.response_priority import assess_response_priority, tables_from_management_summary
from app.routers.reports import _with_response_priority


def _tables(**named):
    return [{"id": f"table:{k}", "name": k, "data": v} for k, v in named.items()]


def _material(name, confirmed_shortage=None, planned_shortage=None, confirmed_need=None, planned_need=None):
    def scenario(shortage, need):
        return {"first_shortage": {"date": shortage[0], "shortage_qty": shortage[1]} if shortage else None,
                "procurement_timing": {"normal_order_needed_by": need, "deadline_passed": bool(need and need < "2026-12-18")}}
    return {"material_id": name, "material_name": name, "unit": "kg",
            "scenarios": {"confirmed": scenario(confirmed_shortage, confirmed_need),
                          "all_planned": scenario(planned_shortage, planned_need)}}


def _base_tables():
    """일반화된 최소 데이터 — 실제 기업 수치와 무관하다."""
    return _tables(
        financial={"trend": [{"month": "2026-09", "revenue": 1000, "operating_margin_percent": 10.0},
                             {"month": "2026-10", "revenue": 995, "operating_margin_percent": 6.0}],
                   "customers": [{"name": "가상고객", "concentration_percent": 55.0}]},
        sales={"monthly_confirmed": [{"month": "2026-10", "currency": "KRW", "current_amount": 980}]},
        production={"monthly": [{"month": "2026-10", "attainment_percent": 100.0, "yield_percent": 99.0}]},
        cash_flow={"base": {"minimum_balance": -50, "minimum_date": "2027-01-10",
                            "first_cash_shortage": "2027-01-10", "first_below_minimum": "2027-01-05"},
                   "confirmed": {"minimum_balance": 800, "minimum_date": "2027-01-08"},
                   "investment": {"minimum_balance": -900, "first_below_minimum": "2027-01-02"}},
        detected_risks={"items": [
            {"subject": "미래 현금 부족", "category": "현금흐름", "severity": "위험",
             "expected_date": "2027-01-10", "scenario": "기본 전망", "scenario_key": "base",
             "related_type": "cash_flow"},
            {"subject": "알파자재 확정 수요 부족", "category": "재고·자재 부족", "severity": "위험",
             "expected_date": "2026-12-20", "scenario": "확정 수요", "scenario_key": "confirmed",
             "related_type": "material"},
            {"subject": "베타자재 계획 수요 부족", "category": "재고·자재 부족", "severity": "관심",
             "expected_date": "2027-02-01", "scenario": "계획 포함", "scenario_key": "all_planned",
             "related_type": "material"},
            {"subject": "원화 연체 채권", "category": "매출채권", "severity": "주의",
             "expected_date": "2026-11-30", "scenario": "확정 거래", "scenario_key": "confirmed",
             "related_type": "receivable"},
        ]},
        inventory=[_material("알파자재", confirmed_shortage=("2026-12-20", 10.0), confirmed_need="2026-11-15"),
                   _material("베타자재", planned_shortage=("2027-02-01", 5.0), planned_need="2027-01-18")],
        foreign_exposure={"settlements": [
            {"side": "payable", "currency": "USD", "settlement_date": "2027-01-15", "amount": 100},
            {"side": "receivable", "currency": "USD", "settlement_date": "2027-03-01", "amount": 100}]},
        finance_event_analysis={"status": "available", "count": 0, "events": []},
    )


def _analysis():
    return {
        "executive_summary": {"key_kpis": [
            {"name": "매출", "status": "목표 소폭 미달", "evidence_ids": ["financial:1"]},
            {"name": "영업이익률", "status": "목표 미달", "evidence_ids": ["financial:1"]},
            {"name": "13주 최저 현금", "status": "위험", "evidence_ids": ["cash_flow:1"]},
            {"name": "해석 불가 KPI", "status": "특이", "evidence_ids": ["external_environment:1"]}]},
        "key_issues": [
            {"issue_id": "T1", "title": "미래 현금 부족", "importance": "high",
             "facts": ["기본 전망 최저 잔액이 음수다"], "evidence_ids": ["cash_flow:1"]},
            {"issue_id": "T2", "title": "영업이익률 하락", "importance": "high",
             "facts": ["영업이익률이 목표보다 낮다"], "evidence_ids": ["financial:1"]},
            {"issue_id": "T3", "title": "알파자재 수급 차질", "importance": "medium",
             "facts": ["확정 수요 대비 알파자재 부족"], "evidence_ids": ["inventory:1"]},
            {"issue_id": "T4", "title": "설비 투자 집행 여부", "importance": "high",
             "facts": ["투자 포함 시나리오에서 현금 미달"], "evidence_ids": ["cash_flow:1"]},
            {"issue_id": "T5", "title": "외화 결제 일정 불일치", "importance": "medium",
             "facts": ["외화 지급이 수취보다 빠르다"], "evidence_ids": ["foreign_exposure:1"]}],
        "strategies": [
            {"strategy_id": "U1", "name": "조기 수금 협상", "priority": "high", "timing": "즉시",
             "issue_ids": ["T1"], "problem": "현금 부족 대비", "actions": ["수금 독려"], "evidence_ids": ["cash_flow:1"]},
            {"strategy_id": "U2", "name": "원가 구조 점검", "priority": "high", "timing": "분기 내",
             "issue_ids": ["T2"], "problem": "수익성 악화", "actions": ["원가 분석"], "evidence_ids": ["financial:1"]},
            {"strategy_id": "U3", "name": "연결 이슈 없는 전략", "priority": "medium", "timing": "추후",
             "problem": "기타", "actions": ["검토"], "evidence_ids": []}]}


GOALS = {"monthly_revenue": {"value": 1000}, "operating_margin": {"value": 9.0},
         "new_orders": {"value": 1000}, "production_attainment": {"value": 100},
         "yield": {"value": 98.0}, "on_time_delivery": {"value": 98.0}, "minimum_operating_cash": {"value": 100}}
THRESHOLDS = {"max_customer_concentration": {"value": 30, "period": "rolling_3_months"}}


def assess(**kw):
    return assess_response_priority(kw.get("tables", _base_tables()), kw.get("goals", GOALS),
                                    kw.get("thresholds", THRESHOLDS), kw.get("analysis", _analysis()),
                                    kw.get("as_of", "2026-12-18"))


# 1) 경미한 목표 미달과 심각한 위험을 구분한다.
def test_minor_miss_vs_severe_risk():
    rp = assess()
    assert rp["kpis"]["매출"]["level"] == "observe"          # 0.5% 미달
    assert rp["kpis"]["영업이익률"]["level"] == "priority"   # 33% 미달
    assert rp["kpis"]["13주 최저 현금"]["level"] == "urgent"  # 탐지 위험 '위험'


# 2) 중요도가 같아도 근거가 다르면 대응 긴급도는 달라진다.
def test_same_importance_different_urgency():
    rp = assess()
    assert rp["issues"]["T1"]["level"] == "urgent"   # high + 탐지 '위험'
    assert rp["issues"]["T2"]["level"] == "priority"  # high + 목표 대폭 미달
    assert rp["issues"]["T4"]["level"] == "priority"  # high + 조건부(미집행 투자) 시나리오


# 3) 대응 기한 경과는 긴급으로 올리고, 조건부(계획 수요)는 확정 위험보다 낮게 본다.
def test_deadline_passed_and_conditional():
    rp = assess()
    assert rp["issues"]["T3"]["level"] == "urgent"
    assert rp["issues"]["T3"]["deadline"] == "2026-11-15"   # 대응 기한 = 정상 발주 필요일(발생일 아님)
    assert rp["issues"]["T3"]["occurrence"] == "2026-12-20"  # 발생 예정일은 별도 필드
    assert rp["issues"]["T3"]["deadline_passed"] is True  # 발주 필요일 11-15 경과
    assert rp["issues"]["T3"]["respond_now"] is True
    sig = {s["signal_id"]: s for s in rp["signals"]}
    assert any(s["signal_id"] == "risk:material" and s["conditional"] for s in rp["signals"])
    assert "정상 발주 필요일 2026-11-15" in sig["risk:material"]["reason"] or \
           "정상 발주 필요일 2027-01-18" in sig["risk:material"]["reason"]
    assert rp["metrics"]["material_shortage"]["level"] == "urgent"  # 확정 시나리오 기준


# 4) 자료 부족은 정상으로 보이면 안 된다.
def test_insufficient_is_not_normal():
    rp = assess()
    assert rp["kpis"]["해석 불가 KPI"]["level"] == "insufficient"
    assert rp["kpis"]["해석 불가 KPI"]["level"] != "ok"


# 5) 원본 분석·위험 등급·스냅샷을 변경하지 않는다.
def test_inputs_are_not_mutated():
    tables, analysis = _base_tables(), _analysis()
    before_t, before_a = deepcopy(tables), deepcopy(analysis)
    assess_response_priority(tables, GOALS, THRESHOLDS, analysis, "2026-12-18")
    assert tables == before_t and analysis == before_a


# 6) AI 분석과 CEO 보고서는 동일 계산을 공유한다 — 기존 저장본도 조회 시 같은 결과.
def test_report_view_uses_same_assessment():
    context = {"table_registry": _base_tables(), "goals": GOALS, "risk_thresholds": THRESHOLDS,
               "analysis_as_of": "2026-12-18", "analysis_result": {"analysis": _analysis()}}
    content = {"report_type": "monthly_management", "report": {}, "report_context": context}
    out = _with_response_priority(content)
    assert out["response_priority"]["issues"] == assess()["issues"]
    assert content is not out and "response_priority" not in content  # 원본 content 불변


# 7·10) 최저일은 시나리오 요약(일별 산출) 값이며 주간 그래프 날짜와 별개다 — 요약 기준일을 그대로 인용한다.
#      현금 부족일은 '발생 예정일'이며 저장된 별도 대응 기한이 없으면 deadline으로 표시하지 않는다.
def test_cash_deadline_uses_summary_date_not_weekly():
    tables = _base_tables()
    tables.append({"id": "chart:cash_flow:cash_flow.base.weekly", "name": "cash_flow.base.weekly",
                   "data": [{"date": "2027-01-11", "balance": -50}]})  # 주간 말은 다른 날짜
    rp = assess(tables=tables)
    assert rp["metrics"]["cash"]["occurrence"] == "2027-01-10"  # 요약·탐지 위험의 일별 기준일(발생일)
    assert rp["metrics"]["cash"]["deadline"] is None  # 저장된 대응 기한은 없다(발생일을 기한으로 오인 금지)


# 9) 채권 집중도에 매출 집중도 경고 기준을 적용하지 않는다 — 신호는 매출 데이터만 본다.
def test_concentration_uses_revenue_share_only():
    tables = _tables(liquidity={"receivables": {"counterparty_concentration": [
        {"counterparty_name": "가상고객", "share_percent": 99.0, "currency": "KRW"}]}})
    rp = assess_response_priority(tables, {}, THRESHOLDS, {"key_issues": []}, "2026-12-18")
    assert not any(s["signal_id"] == "concentration" for s in rp["signals"])
    rp = assess()  # 매출 집중도 55% > 기준 30%
    conc = next(s for s in rp["signals"] if s["signal_id"] == "concentration")
    assert "매출 비중" in conc["reason"] and "3개월 집계" in conc["reason"]


# 11) 외부 지표의 관측 기간과 분석 기준일을 구분한다.
def test_external_observation_period_in_registry():
    snapshot = {"evidence": {
        "external_environment": {"id": "external_environment:1", "as_of": "2026-12-18",
                                 "status": "available", "source": ["Finance"],
                                 "value": {"indicators": [
                                     {"name": "FX", "observation_date": "2026-11-19", "value": 1},
                                     {"name": "GDP", "observation_date": "2025-01-01", "value": 1}]}},
        "finance_event_analysis": {"id": "finance_event_analysis:1", "period": {"end": "2026-12-18"},
                                   "status": "available",
                                   "value": {"status": "available", "count": 0, "events": []}}}}
    evidence_registry, *_ = _build_registries(snapshot, {}, 1)
    evidence = {e["name"]: e for e in evidence_registry}
    ext = evidence["external_environment"]
    assert ext["observation_period"] == {"from": "2025-01-01", "to": "2026-11-19"}
    assert ext["period"] == ext["observation_period"]
    assert ext["analysis_as_of"] == "2026-12-18"  # 분석 기준일은 별도 보존


# 12) 외부 사건 0건은 '조회됨·연결 자료 없음'이며 정상 판정이 아니다.
def test_no_linked_events_state():
    snapshot = {"evidence": {
        "finance_event_analysis": {"id": "finance_event_analysis:1", "period": {"end": "2026-12-18"},
                                   "status": "available",
                                   "value": {"status": "available", "count": 0, "events": []}}}}
    evidence_registry, *_ = _build_registries(snapshot, {}, 1)
    item = evidence_registry[0]
    assert item["link_state"] == "queried_no_linked_events" and item["linked_event_count"] == 0
    rp = assess()
    assert rp["metrics"]["external_events"]["level"] == "observe"  # 정상(ok)이 아니다


# 13) 확정/계획 수요의 정상 발주 필요일은 별개다.
def test_per_scenario_order_deadlines():
    rp = assess()
    reasons = [s["reason"] for s in rp["signals"] if s["signal_id"] == "risk:material"]
    assert any("2026-11-15" in r for r in reasons) and any("2027-01-18" in r for r in reasons)


# 14) 과거 저장본 호환 — response_priority가 없던 저장본도 표시 데이터를 파생한다.
def test_legacy_content_compatibility():
    assert _with_response_priority({"report_context": {}}) == {"report_context": {}}
    assert _with_response_priority(None) is None
    content = {"report_context": {"table_registry": _base_tables(), "goals": GOALS,
                                  "risk_thresholds": THRESHOLDS, "analysis_as_of": "2026-12-18",
                                  "analysis_result": {"analysis": _analysis()}}}
    assert _with_response_priority(deepcopy(content))["response_priority"]["kpis"]
    already = dict(content, response_priority={"kpis": {"x": 1}})
    assert _with_response_priority(already)["response_priority"] == {"kpis": {"x": 1}}  # 저장본 우선


# 전략 — 자체 문구 매칭 우선, 없으면 연결 이슈 긴급도 상속, 즉시 실행은 최소 우선 대응.
def test_strategy_levels():
    rp = assess()
    assert rp["strategies"]["U1"]["level"] == "urgent"       # 수금/현금 신호 직접 매칭
    assert rp["strategies"]["U2"]["level"] == "priority"     # 영업이익 신호 직접 매칭
    assert rp["strategies"]["U3"]["level"] == "attention"    # 신호 없음 → 원본 우선순위 폴백
    assert rp["strategies"]["U3"]["basis"] == "importance_fallback"


# 목표가 없으면 해당 지표는 판정하지 않는다 — 실측이 있으면 '자료 부족(기준 없음)'으로 표시하고 위험으로 만들지 않는다.
def test_no_goal_no_verdict():
    rp = assess(goals={})
    assert rp["metrics"]["revenue"]["level"] == "insufficient"
    assert rp["kpis"]["매출"]["level"] == "insufficient"


# 발생일·대응 기한 구분: 저장된 대응 시점 문구의 명시 날짜가 실제 기한을 결정한다.
def test_deadline_vs_occurrence_and_text_deadline():
    an = _analysis()
    for i in an["key_issues"]:
        if i["issue_id"] == "T1":
            i["response_timing"] = "즉시 채권 대사와 협상 착수; 2월 10일 상환 전 한도 점검"
        if i["issue_id"] == "T4":
            i["response_timing"] = "1월 15일 예정 집행 전에 가부 결정"
    rp = assess(analysis=an)
    t1 = rp["issues"]["T1"]
    assert t1["deadline"] == "2027-02-10"      # '2월 10일 상환 전' → 기준일 다음 해로 해석
    assert t1["occurrence"] == "2027-01-10"    # 현금 부족 발생 예정일
    assert t1["respond_now"] is True            # '즉시' 문구
    t4 = rp["issues"]["T4"]
    assert t4["deadline"] == "2027-01-15"      # 집행 예정일이 의사결정 기한
    assert t4["occurrence"] == "2027-01-02"    # 투자 포함 미달 발생일
    # 대응 시점 문구가 없는 이슈는 신호 기한/발생일만 사용한다.
    assert rp["issues"]["T5"]["deadline"] == "2027-01-15"  # 외화 결제일 = 자금 확보 기한


# 기업별 경고 기준(max_material_shortage_items)이 있으면 1차 기준으로 적용한다.
def test_material_threshold_criterion():
    rp = assess(thresholds={**THRESHOLDS, "max_material_shortage_items": {"value": 0}})
    sig = next((s for s in rp["signals"] if s["signal_id"] == "threshold:material_shortage_items"), None)
    assert sig and "기업 설정 기준 0개" in sig["reason"] and "2개" in sig["reason"]
    assert rp["metrics"]["material_shortage"]["level"] == "urgent"  # 탐지 위험 등급을 따름


# procurement_timing이 없는 저장본도 리드타임+최초 부족일로 같은 규칙의 발주 기한을 계산한다.
def test_material_deadline_derived_from_lead_days():
    material = {"material_id": "감마자재", "material_name": "감마자재", "lead_days": 30,
                "scenarios": {"confirmed": {"first_shortage": {"date": "2027-01-31", "shortage_qty": 5}}}}
    tables = _tables(inventory=[material], detected_risks={"items": [
        {"subject": "감마자재 확정 수요 부족", "category": "재고·자재 부족", "severity": "위험",
         "expected_date": "2027-01-31", "scenario": "확정 수요", "scenario_key": "confirmed",
         "related_type": "material"}]})
    rp = assess_response_priority(tables, GOALS, {}, {"key_issues": []}, "2026-12-18")
    sig = next(s for s in rp["signals"] if s["signal_id"] == "risk:material")
    assert sig["deadline"] == "2027-01-01"      # 발생일 - 리드타임 30일
    assert sig["occurrence"] == "2027-01-31"    # 최초 부족일은 발생일로 유지


# 목표 방향(lte)을 반영한다 — gte와 반대로 초과가 미달이다.
def test_lte_goal_direction():
    goals = {**GOALS, "monthly_revenue": {"value": 900, "direction": "lte"}}
    rp = assess(goals=goals)
    assert rp["metrics"]["revenue"]["level"] == "attention"  # 실적 995 > 기준 900 (lte 위반 10.6%)


# 라이브 관리 분석(summary)도 동일 규칙으로 평가된다 — 어댑터 정규화 검증.
def test_summary_adapter_uses_same_rules():
    result = {"as_of": "2026-12-18",
              "financial": {"status": "available", "value": {"trend": [{"month": "2026-10", "revenue": 995}]}},
              "cash_flow": {"base": {"status": "available", "value": {"minimum_balance": -1, "first_cash_shortage": "2027-01-10"}}},
              "detected_risks": [{"subject": "미래 현금 부족", "category": "현금흐름", "severity": "위험",
                                  "expected_date": "2027-01-10", "scenario_key": "base", "related_type": "cash_flow"}]}
    tables = tables_from_management_summary(result)
    assert tables["financial"]["trend"][0]["revenue"] == 995
    assert tables["cash_flow"]["base"]["first_cash_shortage"] == "2027-01-10"
    assert tables["detected_risks"]["items"]
    rp = assess_response_priority(tables, GOALS, {}, {}, "2026-12-18")
    assert rp["schema_version"] == "response_priority/1.1"
    assert rp["metrics"]["cash"]["level"] == "urgent"
