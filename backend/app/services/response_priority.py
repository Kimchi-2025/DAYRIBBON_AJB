"""공통 대응 긴급도·우선순위 평가 — 저장된 분석/보고서 스냅샷의 결정론적 표시 데이터.

경영 중요도(AI 원본 판단)와 대응 긴급도(기한·리드타임·확정성)를 구분한다.
원본 분석 수치·위험 등급은 변경하지 않고, 저장된 table_registry·detected_risks·
목표/임계값에서 계산 가능한 표시 전용 우선순위만 파생한다.

- 기존 #66 같은 과거 분석: 조회 시점에 계산해 응답에만 붙인다(저장본 불변).
- 신규 보고서: 생성 시 같은 결과를 저장해 이후 조회에도 그대로 사용한다.
- 라이브 관리 분석(summary): 저장본이 없으므로 요청 시점 데이터로 같은 규칙을 계산한다.

날짜 구분: occurrence=위험 발생 예정일, deadline=실제 대응·의사결정 기한.
대응 기한은 저장된 발주 필요일·결제일 또는 저장된 대응 시점 문구의 명시 날짜만 사용하고,
근거 없는 기한은 만들지 않는다. 발생일만 있으면 발생일로 표시해 기한과 혼동하지 않는다.
"""
import re
from datetime import date, timedelta

LEVEL_ORDER = ["urgent", "priority", "attention", "observe", "ok", "insufficient"]
LEVEL_NAMES = {"urgent": "긴급 대응", "priority": "우선 대응", "attention": "집중 관리",
               "observe": "관찰", "ok": "정상", "insufficient": "자료 부족"}
_RANK = {name: i for i, name in enumerate(LEVEL_ORDER)}
SEVERITY_LEVEL = {"심각": "urgent", "위험": "urgent", "주의": "priority",
                  "관심": "attention", "정상": "ok"}
# 조건부(미집행 투자·계획 수요) 시나리오 — 확정 위험과 구분해 긴급으로 올리지 않는다.
CONDITIONAL_SCENARIOS = {"all_planned", "investment", "planned", "snapshot"}
# 이슈 제목이 미집행·조건부 대상을 다루면 확정 위험 신호가 같이 걸려도 우선 대응까지만.
CONDITIONAL_CUE = re.compile(r"투자|설비|계획 수요|조건부|예정|미집행")

# evidence 도메인별 신호 검색 대상 — 이슈의 evidence_ids와 연결될 때만 신호를 반영한다.
_CAT_DOMAINS = {
    "현금흐름": {"cash_flow", "liquidity"},
    "재고·자재 부족": {"inventory", "purchasing"},
    "외환·환율": {"foreign_exposure", "external_environment"},
    "매출채권": {"liquidity", "cash_flow"},
    "매입채무": {"liquidity"},
}
_GOAL_METRICS = [
    ("revenue", "monthly_revenue", "financial", r"매출(?!채권)"),
    ("operating_margin", "operating_margin", "financial", r"영업이익률|이익률|마진"),
    ("new_orders", "new_orders", "sales", r"수주"),
    ("production_attainment", "production_attainment", "production", r"생산.*달성|달성률"),
    ("yield", "yield", "production", r"수율|불량"),
    ("on_time_delivery", "on_time_delivery", "sales", r"납기|납품 준수"),
]
# 목표 미달 비율(목표 대비 부족분 비율) → 대응 수준.
# 기업별 경고 기준(risk_thresholds)이 없는 지표의 미달 크기를 등급으로 환산하는 보조 기준.
_MISS_LEVEL = [(0.15, "priority"), (0.02, "attention"), (0.0, "observe")]
# 저장된 대응 시점 문구에서 명시적 기한을 찾는 패턴 — '1월 15일 예정 집행 전' 같은 저장 근거만 추출.
_TEXT_DATE = re.compile(r"(\d{4}-\d{2}-\d{2})|(\d{1,2})월\s*(\d{1,2})일")
_RESPOND_NOW = re.compile(r"즉시|당장|조기")


def _num(value):
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def _won(value):
    return f"{_num(value):,.0f}원" if _num(value) is not None else "미확보"


def _ev_key(evidence_id):
    return str(evidence_id or "").split(":")[0]


def _issue_domains(issue):
    return {_ev_key(x) for x in (issue.get("evidence_ids") or []) if x}


def _issue_text(issue):
    # 제목과 저장된 핵심 사실만 매칭한다 — 영향·대응 문구의 포괄 어휘가 다른 영역 신호를 오인하게 하지 않기 위해.
    parts = [issue.get("title")]
    parts += [str(f) for f in (issue.get("facts") or [])]
    return " ".join(p for p in parts if p)


def _material_tokens(subject):
    """'동박(Cu) 확정 수요 부족' 같은 위험 제목에서 자재 고유명사 토큰을 추출한다."""
    head = re.split(r"\s+(확정|계획|안전재고|부족|미달)", str(subject))[0]
    tokens = [t for t in re.split(r"[()\s·,/]+", head) if len(t) >= 2]
    return tokens


def _find_material(inventory, subject):
    for m in inventory or []:
        name = str(m.get("material_name") or "")
        if name and name.split("(")[0].strip() and name.split("(")[0].strip() in str(subject):
            return m
    return None


def _goal_value(goal_entry):
    # 스냅샷의 목표는 {value, direction, ...} dict, 라이브 설정은 숫자 그대로일 수 있다.
    return _num(goal_entry.get("value") if isinstance(goal_entry, dict) else goal_entry)


def _goal_level(goal_entry, actual):
    """기업별 목표(값·방향)가 1차 기준, 미달 크기의 등급 환산은 보조 기준(_MISS_LEVEL)."""
    goal_v, actual_v = _goal_value(goal_entry), _num(actual)
    if goal_v is None or actual_v is None:
        return None
    gap = (actual_v - goal_v) if isinstance(goal_entry, dict) and goal_entry.get("direction") == "lte" else (goal_v - actual_v)
    miss = gap / goal_v if goal_v else 0.0
    for bound, level in _MISS_LEVEL:
        if miss > bound:
            return level, miss
    return "ok", miss


def _material_deadline(material, scenario_key, as_of):
    """정상 발주 필요일(실제 대응 기한) — 스냅샷의 procurement_timing 우선,
    없으면 저장된 리드타임(lead_days)과 최초 부족일로 같은 규칙을 재계산한다."""
    scen = (((material or {}).get("scenarios") or {}).get(scenario_key) or {})
    timing = scen.get("procurement_timing") or {}
    needed_by = timing.get("normal_order_needed_by")
    if needed_by is None:
        first = scen.get("first_shortage") or {}
        lead = _num((material or {}).get("lead_days"))
        if lead is not None and first.get("date"):
            try:
                needed_by = (date.fromisoformat(str(first["date"])[:10]) - timedelta(days=int(lead))).isoformat()
            except (TypeError, ValueError):
                needed_by = None
    if needed_by is None:
        return None, None
    passed = timing.get("deadline_passed")
    if passed is None and as_of:
        passed = needed_by < str(as_of)[:10]
    return needed_by, passed


def _text_deadlines(text, as_of):
    """저장된 대응 시점 문구의 명시 날짜 — '1월 15일 예정 집행 전', '2월 10일 상환 전' 등.
    N월 D일은 기준일 기준 다음 도래일로 해석한다. 없으면 만들지 않는다."""
    base = None
    try:
        base = date.fromisoformat(str(as_of)[:10])
    except (TypeError, ValueError):
        pass
    out = []
    for m in _TEXT_DATE.finditer(str(text or "")):
        if m.group(1):
            out.append(m.group(1))
        elif base:
            try:
                cand = date(base.year, int(m.group(2)), int(m.group(3)))
                if cand < base:
                    cand = date(base.year + 1, int(m.group(2)), int(m.group(3)))
                out.append(cand.isoformat())
            except ValueError:
                pass
    return out


def _metric_values(tables, kind, as_of=None):
    """저장된 registry에서 해당 지표의 최신 완료 월 실측값을 꺼낸다(진행 월 누적 제외)."""
    current = str(as_of or "")[:7]
    if kind == "revenue":
        trend = [r for r in ((tables.get("financial") or {}).get("trend") or [])
                 if not current or str(r.get("month") or "") < current]
        return trend[-1].get("revenue") if trend else None
    if kind == "operating_margin":
        trend = [r for r in ((tables.get("financial") or {}).get("trend") or [])
                 if not current or str(r.get("month") or "") < current]
        return trend[-1].get("operating_margin_percent") if trend else None
    if kind == "new_orders":
        rows = [r for r in ((tables.get("sales") or {}).get("monthly_confirmed") or [])
                if r.get("currency") == "KRW" and (not current or str(r.get("month") or "") < current)]
        return (rows[-1].get("current_amount") or rows[-1].get("amount")) if rows else None
    if kind in ("production_attainment", "yield"):
        monthly = [r for r in ((tables.get("production") or {}).get("monthly") or [])
                   if not current or str(r.get("month") or "") < current]
        key = "attainment_percent" if kind == "production_attainment" else "yield_percent"
        return monthly[-1].get(key) if monthly else None
    if kind == "on_time_delivery":
        rows = ((tables.get("sales") or {}).get("delivery_monthly_punctuality") or [])
        # 진행 월 누적은 완료 월 실적이 아니므로 다른 지표와 같이 월 기준으로 제외한다.
        done = [r for r in rows if not r.get("progress") and (not current or str(r.get("month") or "") < current)]
        if done:
            return done[-1].get("percent")
        total = (tables.get("sales") or {}).get("delivery_on_time") or {}
        return total.get("percent")
    return None


def _signals(tables, goals, thresholds, as_of):
    """저장 데이터에서 대응 긴급 신호를 뽑는다 — 실제 저장 값만 사용한다."""
    signals = []
    inventory = tables.get("inventory") or []
    risks = ((tables.get("detected_risks") or {}).get("items")) or []
    cash = tables.get("cash_flow") or {}

    def add(signal_id, domains, pattern, level, reason, metric=None, **extra):
        signals.append({"signal_id": signal_id, "metric": metric, "domains": set(domains),
                        "pattern": re.compile(pattern) if isinstance(pattern, str) else pattern,
                        "level": level, "reason": reason, **extra})

    # 1) 탐지된 위험 — 기존 위험 평가 등급을 우선순위 입력으로 재사용한다.
    for it in risks:
        severity = it.get("severity")
        level = SEVERITY_LEVEL.get(severity, "attention")
        scenario_key = it.get("scenario_key") or "confirmed"
        conditional = scenario_key in CONDITIONAL_SCENARIOS
        if conditional:
            level = "priority" if level == "urgent" else "attention"
        subject = str(it.get("subject") or "")
        category = it.get("category")
        domains = _CAT_DOMAINS.get(category) or {_ev_key(it.get("related_type"))}
        reason = f"탐지 위험 등급 '{severity}' · {it.get('scenario') or '현재'} · 발생 예상 {it.get('expected_date') or '미확인'}"
        deadline, deadline_passed = None, None
        if category == "재고·자재 부족":
            material = _find_material(inventory, subject)
            needed_by, deadline_passed = _material_deadline(material, scenario_key, as_of)
            if needed_by:
                deadline = needed_by  # 발생일이 아니라 실제 대응 기한(발주 마감)
                reason += f" · 정상 발주 필요일 {needed_by}" + ("(경과)" if deadline_passed else "")
            if deadline_passed:
                level = "priority" if conditional else "urgent"
            # 자재 고유명사 또는 명시적 수급 표현에만 반응한다 — '자재비/재고 회전' 같은
            # 일반 어휘가 타 영역 이슈를 자재 위험으로 끌어올리는 것을 막는다.
            tokens = _material_tokens(subject)
            tokens.append("발주|입고|수급|부족")
            pattern = "|".join(re.escape(t) for t in tokens[:-1]) + "|" + tokens[-1]
        elif "채권" in subject or "회수" in subject or "연체" in subject:
            pattern = r"채권|연체|수금|회수"
        elif "채무" in subject:
            pattern = r"채무|매입"
        elif category == "현금흐름":
            pattern = r"현금 부족|운영자금|수금|자금 ?조달|상환|현금 위험"
        else:
            pattern = re.escape(subject[:6]) if subject else r"$^"
        metric = ("cash" if category == "현금흐름" and "채권" not in subject and "채무" not in subject
                  else "receivables_overdue" if "채권" in subject
                  else "payables_overdue" if "채무" in subject
                  else "material_shortage" if category == "재고·자재 부족" else None)
        # expected_date는 위험 발생일이다 — 대응 기한으로 표시하지 않는다.
        # 연체 채권·채무의 탐지일은 기한도 발생 예정일도 아니므로 노출하지 않는다.
        # 자재의 실제 대응 기한은 정상 발주 필요일, 현금은 저장된 별도 기한이 없어 이슈의 대응 시점 문구에서 찾는다.
        occurrence = None if ("채권" in subject or "채무" in subject) else it.get("expected_date")
        # 긴급 등급(심각·위험) 확정 위험은 별도 기한이 없어도 대응 착수가 이미 필요하다
        # (예: 미래 현금 부족 — 수금·자금조달 협상은 발생일 전에 시작해야 한다).
        add(f"risk:{it.get('related_type')}", domains, pattern, level, reason,
            deadline=deadline, deadline_passed=deadline_passed, occurrence=occurrence,
            respond_now=(level == "urgent") or None,
            conditional=conditional, basis="detected_risk", metric=metric)

    # 2) 조건부 투자 시나리오 — 확정 전망과 분리해 평가한다.
    inv_scenario = cash.get("investment") or {}
    if inv_scenario.get("minimum_balance") is not None and (
            inv_scenario.get("minimum_balance", 0) < 0 or inv_scenario.get("first_below_minimum")):
        add("cash:investment", {"cash_flow"}, r"투자|설비|CAPEX", "priority",
            f"투자 포함 전망 최저 {_won(inv_scenario.get('minimum_balance'))} · "
            f"최소 운영자금 최초 미달 {inv_scenario.get('first_below_minimum') or '미확인'} — 미집행 계획(조건부)",
            occurrence=inv_scenario.get("first_below_minimum") or inv_scenario.get("first_cash_shortage"),
            conditional=True, basis="scenario", metric="investment_scenario")
        # 미달 발생일이 아니라 집행 예정일이 대응 기한 — 스냅샷에 구조화된 집행일은 없고
        # 이슈의 대응 시점 문구('예정 집행 전')에 저장돼 있어 _merge에서 추출한다.

    # 3) 외화 수취·지급 일정 불일치 — 확정 지급이 모든 확정 수취보다 빠르면 선제 준비 필요.
    settlements = ((tables.get("foreign_exposure") or {}).get("settlements")) or []
    payables = sorted(s["settlement_date"] for s in settlements
                      if s.get("side") == "payable" and s.get("settlement_date"))
    receivables = sorted(s["settlement_date"] for s in settlements
                         if s.get("side") == "receivable" and s.get("settlement_date"))
    if payables and receivables and payables[0] < receivables[0]:
        add("fx:timing", {"foreign_exposure"}, r"외화|달러|USD|환율|결제|외환", "priority",
            f"확정 외화 지급 {payables[0]}이 가장 빠른 확정 수취 {receivables[0]}보다 빠름",
            deadline=payables[0], occurrence=payables[0], basis="settlement_schedule", metric="fx_timing")

    # 4) 목표 대비 실적 — 기업별 목표와 실제 저장 실적으로 크기를 평가한다.
    #    기업이 설정한 목표·방향이 1차 기준이고 미달률 등급 환산(_MISS_LEVEL)은 보조 기준이다.
    for kind, goal_key, domain, pattern in _GOAL_METRICS:
        kw = {"revenue": r"매출(?!채권)", "operating_margin": r"이익|수익|비용|마진",
              "new_orders": r"수주|주문|고객|잔고", "production_attainment": r"생산|달성률|생산량",
              "yield": r"수율|불량", "on_time_delivery": r"납기|납품|지연"}[kind]
        domains = {"financial"} if domain == "financial" else ({"sales", "order_backlog"} if domain == "sales" else {"production"})
        actual = _metric_values(tables, kind, as_of)
        goal_entry = goals.get(goal_key)
        if _goal_value(goal_entry) is None:
            # 기업별 판정 기준이 없는 지표 — 실측은 있으므로 정상으로 오인하지 않게 자료 부족으로 표시.
            if actual is not None:
                add(f"goal:{kind}", domains, kw, "insufficient",
                    "기업 목표 미설정 — 목표 대비 판정 불가", basis="goal_missing", metric=kind)
            continue
        graded = _goal_level(goal_entry, actual)
        if graded is None:
            continue
        level, miss = graded
        fmt = lambda v: f"{v:,.2f}".rstrip("0").rstrip(".")
        if level == "ok":
            reason = f"목표 {fmt(_goal_value(goal_entry))} 대비 달성(실적 {fmt(_num(actual))})"
        else:
            reason = (f"목표 {fmt(_goal_value(goal_entry))} 대비 {miss * 100:.1f}% 미달"
                      f"(실적 {fmt(_num(actual))}) — 미달률 보조 기준 적용")
        add(f"goal:{kind}", domains, kw, level, reason, basis="goal_gap", metric=kind)

    # 4-b) 자재 부족 위험 품목 수 — 기업 설정 임계값(있을 때)을 1차 기준으로 적용한다.
    shortage_limit = _goal_value((thresholds or {}).get("max_material_shortage_items"))
    if shortage_limit is not None and inventory:
        def _has_shortage(m):
            if (_num(m.get("safety_shortage_qty")) or 0) > 0:
                return True
            return any(s.get("first_shortage") for s in (m.get("scenarios") or {}).values())
        shortage_items = [m for m in inventory if _has_shortage(m)]
        if len(shortage_items) > shortage_limit:
            material_signals = [s for s in signals if s.get("metric") == "material_shortage"]
            level = min((s["level"] for s in material_signals), key=_RANK.get, default="attention")
            tokens = [t for m in shortage_items for t in _material_tokens(m.get("material_name"))]
            deadlines = [d for m in shortage_items for sk in ("confirmed", "all_planned")
                         for d in [_material_deadline(m, sk, as_of)[0]] if d]
            add("threshold:material_shortage_items", {"inventory", "purchasing"},
                "|".join(re.escape(t) for t in tokens) + r"|자재|수급|발주", level,
                f"자재 부족 위험 품목 {len(shortage_items)}개 · 기업 설정 기준 {shortage_limit:g}개 초과",
                deadline=min(deadlines) if deadlines else None,
                deadline_passed=bool(deadlines and as_of and min(deadlines) < str(as_of)[:10]),
                basis="threshold", metric="material_shortage")

    # 5) 거래처 매출 집중도 — 설정 기준은 3개월 집계 매출 기준이며 채권 집중도에 적용하지 않는다.
    customers = ((tables.get("financial") or {}).get("customers")) or []
    top = max((_num(c.get("concentration_percent")) for c in customers), default=None)
    conc_entry = (thresholds or {}).get("max_customer_concentration")
    limit = _goal_value(conc_entry)
    if top is not None:
        period = conc_entry.get("period") if isinstance(conc_entry, dict) else None
        if limit is not None and top > limit:
            level, reason = "attention", (f"최대 거래처 매출 비중 {top:.1f}% · 설정 기준 {limit:g}%"
                                        f"({'3개월 집계' if period == 'rolling_3_months' else period or '기간 미확인'} 기준 — 단월 직접 비교 유의)")
        else:
            level, reason = "observe", f"최대 거래처 매출 비중 {top:.1f}% · 기준 {'미설정' if limit is None else f'{limit:g}% 이내'}"
        add("concentration", {"financial", "liquidity", "sales", "order_backlog"}, r"집중|편중",
            level, reason, basis="concentration", metric="concentration")

    # 6) 외부 사건 연결 여부 — 자료 없음을 위험이나 정상으로 오인하지 않는다.
    events = (tables.get("finance_event_analysis") or {})
    if isinstance(events, dict) and events.get("count", 0) == 0 and events.get("status") == "available":
        add("external:no_events", {"external_environment"}, r"외부|사건|뉴스|정책|금리|환율|경기",
            "observe", "분석에 연결된 외부 사건 자료 0건(조회됨) — 사건 부재가 아니라 연결 자료 부재",
            basis="data_state", metric="external_events")
    return signals


def _match(issue, signals):
    """매칭된 신호를 (등급 → 제목 직접 매칭) 순으로 정렬해 반환한다.

    제목에 맞은 신호가 사실 문구에만 맞은 신호보다 특정하므로 동률에서 우선한다."""
    domains = _issue_domains(issue)
    title = str(issue.get("title") or "")
    body = _issue_text(issue)
    out = []
    for s in signals:
        if not (s["domains"] & domains):
            continue
        if s["pattern"].search(title):
            out.append((_RANK[s["level"]], 0, s))
        elif s["pattern"].search(body):
            out.append((_RANK[s["level"]], 1, s))
    out.sort(key=lambda t: (t[0], t[1]))
    return [s for _, _, s in out]


def _merge(matched, title, fallback_level, fallback_reason, timing_text="", as_of=None):
    """신호 목록 → 표시용 {level, deadline, occurrence, respond_now}.

    - deadline(대응 기한): 저장된 발주 필요일·결제일·저장된 대응 시점 문구의 명시 날짜.
      여러 기한이 잡히면 가장 이른 것이 실제 대응 창구를 결정한다. 근거가 없으면 None.
    - occurrence(발생 예정일): 위험이 실제로 발생하는 날 — 기한이 아니므로 따로 보관한다.
    - respond_now: 저장된 대응 시점 문구가 '즉시'이거나 대응 기한이 이미 경과한 경우."""
    if not matched:
        return {"level": fallback_level, "basis": "importance_fallback", "reason": fallback_reason}
    level = matched[0]["level"]
    conditional_capped = CONDITIONAL_CUE.search(title or "") and any(s.get("conditional") for s in matched)
    if conditional_capped:
        level = "priority" if _RANK[level] < _RANK["priority"] else level
        pool = [s for s in matched if s.get("conditional")]
    else:
        pool = matched
    candidates = [s["deadline"] for s in pool if s.get("deadline")] + _text_deadlines(timing_text, as_of)
    deadline = min(candidates) if candidates else None
    occurrences = [s["occurrence"] for s in pool if s.get("occurrence")]
    occurrence = min(occurrences) if occurrences else None
    deadline_passed = (any(s.get("deadline_passed") for s in pool)
                       or bool(deadline and as_of and deadline < str(as_of)[:10])) or None
    respond_now = (deadline_passed or any(s.get("respond_now") for s in pool)
                   or bool(_RESPOND_NOW.search(str(timing_text or "")))) or None
    reasons = "; ".join(dict.fromkeys(s["reason"] for s in matched[:2]))
    return {"level": level, "basis": "measured", "reason": reasons,
            "deadline": deadline, "deadline_passed": deadline_passed,
            "occurrence": occurrence, "respond_now": respond_now}


_IMPORTANCE_FALLBACK = {"high": "priority", "critical": "priority",
                        "medium": "attention", "low": "observe"}


def assess_response_priority(tables, goals, thresholds, analysis, as_of):
    """table_registry {name: data}, 목표/임계값, 저장된 AI 분석, 기준일 → 표시용 우선순위."""
    if isinstance(tables, list):  # registry 항목 목록으로 들어와도 {name: data}로 정규화한다.
        tables = {t.get("name"): t.get("data") for t in tables if isinstance(t, dict)}
    elif isinstance(tables, dict) and all(v is None or (isinstance(v, dict) and "data" in v) for v in tables.values()):
        tables = {name: (v or {}).get("data") for name, v in tables.items()}
    goals = goals or {}
    thresholds = thresholds or {}
    signals = _signals(tables, goals, thresholds, as_of)

    kpis, issues, strategies = {}, {}, {}
    for kpi in ((analysis.get("executive_summary") or {}).get("key_kpis") or []):
        name = str(kpi.get("name") or "")
        # KPI 카드 문구는 AI가 매번 다르게 쓰므로 이름+상태 문구를 신호 검색에 넘긴다.
        probe = {"title": name, "facts": [kpi.get("status") or ""],
                 "expected_impact": None, "evidence_ids": kpi.get("evidence_ids") or []}
        kpis[name] = _merge(_match(probe, signals), name, "insufficient",
                            "연결된 저장 수치·일정 근거 없음 — 원본 상태 문구 참조", as_of=as_of)

    for issue in (analysis.get("key_issues") or []):
        iid = issue.get("issue_id")
        importance = str(issue.get("importance") or "").lower()
        fallback = _IMPORTANCE_FALLBACK.get(importance, "insufficient")
        issues[iid] = _merge(_match(issue, signals), issue.get("title"), fallback,
                             f"연결된 일정·수치 신호 없음 — 원본 중요도 '{issue.get('importance')}' 기준",
                             timing_text=issue.get("response_timing"), as_of=as_of)

    def strat_level(strategy):
        # 전략 자체 문구가 직접 신호와 맞으면 그것을 우선한다 — 연결 이슈의 긴급도를 무조건 상속하지 않는다.
        probe = {"title": strategy.get("name") or strategy.get("title") or "",
                 "facts": [strategy.get("problem") or ""] + [str(x) for x in (strategy.get("actions") or [])],
                 "expected_impact": None, "evidence_ids": strategy.get("evidence_ids") or []}
        own = _match(probe, signals)
        if not own and strategy.get("issue_ids"):  # 이슈 문구로도 본다 — 전략이 이슈 evidence를 공유하지 않는 경우 보완.
            probe["evidence_ids"] = [e for i in strategy["issue_ids"]
                                   for x in (analysis.get("key_issues") or []) if x.get("issue_id") == i
                                   for e in (x.get("evidence_ids") or [])]
            own = _match(probe, signals)
        if own:
            merged = _merge(own, probe["title"], "attention", "",
                            timing_text=strategy.get("timing"), as_of=as_of)
            if _RESPOND_NOW.search(str(strategy.get("timing") or "")) and _RANK[merged["level"]] > _RANK["priority"]:
                merged["level"] = "priority"
            return {**merged, "basis": "measured"}
        linked = [issues[i] for i in (strategy.get("issue_ids") or []) if i in issues]
        if linked:
            top = min(linked, key=lambda x: _RANK[x["level"]])
            ids = [i for i in (strategy.get("issue_ids") or []) if i in issues]
            level = top["level"]
            # 실행 시점이 '즉시'인 전략은 최소 우선 대응으로 본다.
            respond_now = bool(_RESPOND_NOW.search(str(strategy.get("timing") or "")))
            if respond_now and _RANK[level] > _RANK["priority"]:
                level = "priority"
            return {"level": level, "basis": "linked_issues",
                    "reason": f"연결 이슈 {', '.join(ids)}의 대응 긴급도({LEVEL_NAMES[top['level']]})를 따름",
                    "deadline": top.get("deadline"), "deadline_passed": top.get("deadline_passed"),
                    "occurrence": top.get("occurrence"), "respond_now": respond_now or None,
                    "linked_issue_ids": ids}
        priority = str(strategy.get("priority") or "").lower()
        return {"level": _IMPORTANCE_FALLBACK.get(priority, "insufficient"),
                "basis": "importance_fallback",
                "reason": f"연결 이슈 없음 — 원본 우선순위 '{strategy.get('priority')}' 기준"}

    for strategy in (analysis.get("strategies") or []):
        sid = strategy.get("strategy_id")
        strategies[sid] = strat_level(strategy)

    metrics = {}
    for s in signals:
        key = s.get("metric")
        if not key:
            continue
        if key not in metrics or _RANK[s["level"]] < _RANK[metrics[key]["level"]]:
            metrics[key] = {"level": s["level"], "reason": s["reason"], "deadline": s.get("deadline"),
                            "deadline_passed": s.get("deadline_passed"), "occurrence": s.get("occurrence"),
                            "respond_now": (s.get("deadline_passed") or s.get("respond_now")) or None,
                            "basis": s.get("basis")}

    return {"schema_version": "response_priority/1.1",
            "basis": {"as_of": as_of, "level_names": LEVEL_NAMES,
                      "note": "경영 중요도(원본 AI 판단)와 대응 긴급도(저장된 기한·목표·위험 평가)는 다른 개념이다. "
                              "deadline은 실제 대응 기한, occurrence는 위험 발생 예정일이다."},
            "signals": [{"signal_id": s["signal_id"], "level": s["level"], "reason": s["reason"],
                         "conditional": bool(s.get("conditional")), "deadline": s.get("deadline"),
                         "occurrence": s.get("occurrence")}
                        for s in signals],
            "metrics": metrics,
            "kpis": kpis, "issues": issues, "strategies": strategies}


def tables_from_management_summary(result):
    """라이브 관리 분석(/summary)의 {domain: {status, value}} 구조를 {name: data}로 정규화한다.
    저장 스냅샷 없이 요청 시점 데이터로 같은 평가 규칙을 적용하기 위한 어댑터다."""
    tables = {}
    for key, entry in (result or {}).items():
        if not isinstance(entry, dict):
            continue
        if "value" in entry:
            tables[key] = entry["value"]
        else:
            inner = {k: v.get("value") for k, v in entry.items()
                     if isinstance(v, dict) and "value" in v}
            if inner:
                tables[key] = inner
    tables["detected_risks"] = {"items": result.get("detected_risks") or []}
    return tables
