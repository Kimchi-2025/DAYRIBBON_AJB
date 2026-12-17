"""지표별 ERP 분석 계약 — 데이터셋·필수 필드·집계 조건과 지원 상태 판단.

설계 원칙:
- 지원 상태값(capabilities)만 신뢰하지 않고 실제 행의 필드 존재를 검증한다.
- partial 데이터셋은 의미 근사 매핑이므로 완전 지표 계산에 사용하지 않는다.
- 필수 데이터가 부족한 지표는 미확보 상태와 사유를 안내한다.
"""

# 지표별 계약: required_datasets — 계산에 반드시 available 상태여야 하는 데이터셋과 필수 필드.
# enrichment_datasets — 있으면 명칭 등을 보강하는 선택 데이터셋.
INDICATOR_CONTRACTS = {
    "receivables": {
        "label": "미수금",
        "analysis_key": "liquidity_receivables",
        "required_datasets": {
            "receivables": ["invoice_id", "customer_id", "currency", "remaining_amount", "status"],
        },
        "enrichment_datasets": {"customers": ["customer_id", "customer_name"]},
        "aggregation": "미결제 채권 잔액의 통화별 합계·기한 경과(aging)·거래처 집중도",
        "missing_reason": "외부 ERP의 채권(미수금) 데이터셋이 지원되지 않습니다.",
    },
    "payables": {
        "label": "미지급금",
        "analysis_key": "liquidity_payables",
        "required_datasets": {
            "payables": ["bill_id", "supplier_id", "currency", "remaining_amount", "status"],
        },
        "enrichment_datasets": {"suppliers": ["supplier_id", "supplier_name"]},
        "aggregation": "미결제 채무 잔액의 통화별 합계·기한 경과·공급처 집중도",
        "missing_reason": "외부 ERP의 채무(미지급금) 데이터셋이 지원되지 않습니다.",
    },
    "sales": {
        "label": "매출",
        "analysis_key": "orders",
        "required_datasets": {
            "orders": ["order_id", "customer_id", "currency", "total_amount", "status", "confirmed"],
            "order_lines": ["order_id", "remaining_qty", "unit_price", "currency"],
            "deliveries": ["order_id"],
        },
        "enrichment_datasets": {"customers": ["customer_id", "customer_name"], "products": ["product_id", "product_name"]},
        "aggregation": "확정 주문의 월별 수주액·납품 예정액·거래처별 집계",
        "missing_reason": "외부 ERP의 주문 데이터가 부분 지원이라 정확한 매출 집계가 불가합니다.",
    },
    "order_backlog": {
        "label": "수주 잔량",
        "analysis_key": "orders",
        "required_datasets": {
            "orders": ["order_id", "status", "confirmed", "confirmation_date"],
            "order_lines": ["order_id", "remaining_qty", "unit_price", "currency"],
        },
        "enrichment_datasets": {},
        "aggregation": "확정 주문의 미납품 잔량 × 단가",
        "missing_reason": "외부 ERP의 주문 잔량 데이터가 부분 지원입니다.",
    },
    "purchasing": {
        "label": "매입",
        "analysis_key": "purchasing",
        "required_datasets": {
            "purchase_orders": ["purchase_order_id", "supplier_id", "currency", "total_amount", "status"],
            "receipts": ["purchase_order_id"],
            "suppliers": ["supplier_id", "supplier_name"],
            "inventory": ["material_id", "on_hand_qty"],
        },
        "enrichment_datasets": {},
        "aggregation": "발주 금액·입고 현황·공급처별 집계",
        "missing_reason": "외부 ERP의 구매 데이터가 부분 지원입니다.",
    },
    "inventory": {
        "label": "재고",
        "analysis_key": "inventory",
        "required_datasets": {
            "inventory": ["material_id", "on_hand_qty"],
            "materials": ["material_id", "material_name"],
            "bom": ["product_id", "material_id", "qty_per"],
            "inventory_movements": ["material_id", "movement_date", "qty"],
        },
        "enrichment_datasets": {},
        "aggregation": "재고 수준·소요량 대비 커버리지·부족 예상일",
        "missing_reason": "외부 ERP의 BOM·재고 원장이 미지원이라 재고 전망이 불가합니다.",
    },
    "inventory_status": {
        "label": "재고 현황",
        "analysis_key": "inventory_status",
        "required_datasets": {
            "inventory": ["material_id", "on_hand_qty"],
        },
        "enrichment_datasets": {"products": ["product_id", "product_name"]},
        "aggregation": "스냅샷 기준 보유·가용·안전재고 수량 조회(수요 전망·커버리지 아님 — 전망은 별도 지표)",
        "missing_reason": "외부 ERP의 재고 원장이 지원되지 않습니다.",
    },
    "customers": {
        "label": "거래처",
        "analysis_key": "customers",
        "required_datasets": {
            "customers": ["customer_id", "customer_name"],
        },
        "enrichment_datasets": {},
        "aggregation": "거래처 마스터 조회(매출·채권 지표의 명칭 보강)",
        "missing_reason": "외부 ERP의 거래처 마스터가 지원되지 않습니다.",
    },
    "products": {
        "label": "상품",
        "analysis_key": "products",
        "required_datasets": {
            "products": ["product_id", "product_name"],
        },
        "enrichment_datasets": {},
        "aggregation": "상품 마스터 조회(수주 지표의 명칭 보강)",
        "missing_reason": "외부 ERP의 상품 마스터가 지원되지 않습니다.",
    },
    "suppliers": {
        "label": "공급처",
        "analysis_key": "suppliers",
        "required_datasets": {
            "suppliers": ["supplier_id", "supplier_name"],
        },
        "enrichment_datasets": {},
        "aggregation": "공급처 마스터 조회(매입·채무 지표의 명칭 보강)",
        "missing_reason": "외부 ERP의 공급처 마스터가 지원되지 않습니다.",
    },
    "cash_flow": {
        "label": "현금 흐름",
        "analysis_key": "cash_flow",
        "required_datasets": {
            "cash_accounts": ["account_id", "currency", "available_balance"],
            "cash_flow_events": ["aggregation_key", "date", "direction", "amount_krw", "currency", "source_type"],
        },
        "enrichment_datasets": {},
        "aggregation": "원화 계좌 잔액 + 91일 일별 입출금 전망",
        "missing_reason": "외부 ERP의 계좌·예정 현금 원장이 미지원이라 현금 전망 계산이 불가합니다.",
    },
    "expenses": {
        "label": "경비",
        "analysis_key": "expenses",
        "required_datasets": {
            "cash_flow_events": ["aggregation_key", "date", "direction", "amount_krw", "currency", "source_type"],
        },
        "enrichment_datasets": {},
        "aggregation": "실제 지출 이벤트의 유형별 집계",
        "missing_reason": "외부 ERP의 비용 지출 원장이 부분 지원입니다.",
    },
}

# 계산 함수 단위의 필수 데이터셋 — supports_analysis(analysis_key)가 참조.
ANALYSIS_REQUIRED_DATASETS = {}
for _contract in INDICATOR_CONTRACTS.values():
    ANALYSIS_REQUIRED_DATASETS.setdefault(_contract["analysis_key"], set()).update(
        _contract["required_datasets"]
    )
# production·foreign_exposure는 복합 계산 — 별도 정의 유지.
ANALYSIS_REQUIRED_DATASETS.setdefault("production", {"work_orders", "production_plans", "production_history"})
ANALYSIS_REQUIRED_DATASETS.setdefault("foreign_exposure", {"receivables", "payables", "orders"})


def dataset_statuses(capabilities_datasets):
    """capabilities의 데이터셋 상태 맵을 정규화한다."""
    result = {}
    for dataset_id, info in (capabilities_datasets or {}).items():
        result[dataset_id] = info.get("status", "unavailable") if isinstance(info, dict) else "unavailable"
    return result


def evaluate_indicator(indicator_key, statuses, sample_rows=None):
    """지표 하나의 지원 상태를 평가한다.

    반환: {"status": available|unavailable, "label", "blocking": [...], "reason": str|None}
    - available: 필수 데이터셋이 모두 available이고, 표본 행이 주어지면 필수 필드 검증 통과.
    - unavailable: 부족한 데이터 영역과 사유를 blocking에 담는다.
    """
    contract = INDICATOR_CONTRACTS[indicator_key]
    blocking = []
    for dataset, fields in contract["required_datasets"].items():
        status = statuses.get(dataset, "unavailable")
        if status != "available":
            blocking.append({"dataset": dataset, "status": status,
                             "reason": f"데이터셋 {dataset}이(가) {status} 상태입니다."})
    rows_by_dataset = sample_rows or {}
    if not blocking:
        for dataset, fields in contract["required_datasets"].items():
            rows = rows_by_dataset.get(dataset)
            if rows is None:
                continue  # 표본이 없으면 상태값 기준으로만 판단 (필드 검증은 fetch 후 재확인)
            missing_keys = sorted({field for row in rows for field in fields if field not in row})
            if missing_keys:
                blocking.append({"dataset": dataset, "status": "available",
                                 "reason": f"데이터셋 {dataset}에 필수 필드 {', '.join(missing_keys)}가 없습니다."})
                continue
            for field in fields:
                if rows and not any(row.get(field) is not None for row in rows):
                    blocking.append({"dataset": dataset, "status": "available",
                                     "reason": f"데이터셋 {dataset}의 필수 필드 {field}가 모든 행에서 비어 있습니다."})
                    break
    return {
        "status": "available" if not blocking else "unavailable",
        "label": contract["label"],
        "aggregation": contract["aggregation"],
        "blocking": blocking,
        "reason": None if not blocking else contract["missing_reason"],
    }


def evaluate_all(statuses, sample_rows=None):
    """모든 지표의 지원 상태를 평가한다."""
    return {key: evaluate_indicator(key, statuses, sample_rows) for key in INDICATOR_CONTRACTS}
