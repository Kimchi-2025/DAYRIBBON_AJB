"""저장된 근거와 시뮬레이션 입력의 연결을 검증한다."""
from datetime import date
from decimal import Decimal
import re
from typing import Literal

from fastapi import HTTPException
from pydantic import BaseModel, ConfigDict, ValidationError

from . import simulation_scenarios as scenarios


CASH_TARGETS = {"capex_execute": "capex_plan", "capex_hold": "capex_plan",
                "capex_move": "capex_plan", "collection": "receivable", "payment": "payable"}
SHOCKS = {"fx_change_pct": "%", "rate_change_pct": "%p", "material_change_pct": "%", "revenue_change_pct": "%"}


class Recommendation(BaseModel):
    model_config = ConfigDict(extra="forbid")
    strategy_id: str
    kind: scenarios.Kind
    variable: Literal["funding", "capex_execute", "capex_hold", "capex_move", "collection", "payment",
                      "purchase", "receipt_move", "fx_change_pct", "rate_change_pct", "material_change_pct",
                      "revenue_change_pct"]
    target_id: str | None
    value: float | None
    unit: str | None
    date: date | None
    evidence_ids: list[str]
    reason: str


def target_catalog(db, user, context):
    """모델에는 확인된 대상과 단위만 전달한다."""
    evidence = context.get("evidence", {})
    result = []
    basis = context.get("as_of")
    if basis and basis == context.get("erp_snapshot_as_of"):
        cash = scenarios.calculate(db, user, scenarios.CashInputs())
        cash_id = evidence.get("cash_flow", {}).get("id")
        if cash.get("from") == basis and cash_id:
            result.append({"kind": "cash", "variables": ["funding"], "id": None, "unit": "KRW",
                           "evidence_id": cash_id})
            for variable, key in CASH_TARGETS.items():
                result.extend({"kind": "cash", "variables": [variable], "id": row["id"], "unit": "KRW",
                               "date": row["date"], "reference": row.get("reference"), "evidence_id": cash_id}
                              for row in cash["options"][key])
        inventory = evidence.get("inventory", {})
        if inventory.get("id"):
            for row in inventory.get("value") or []:
                common = {"kind": "inventory", "unit": row["unit"], "material_id": row["material_id"],
                          "name": row.get("material_name"), "evidence_id": inventory["id"]}
                result.append({**common, "variables": ["purchase"], "id": row["material_id"]})
                result.extend({**common, "variables": ["receipt_move"], "id": item["receipt_id"],
                               "date": item.get("expected_date"), "reference": item.get("purchase_order_id"),
                               "quantity": item.get("expected_qty")}
                              for item in row.get("expected_receipts", []) if item.get("unit") == row["unit"])
    external = scenarios.calculate(db, user, scenarios.ExternalInputs())
    if external.get("from") == basis and evidence.get("external_environment", {}).get("id"):
        exposures = external.get("bases", {})
        for variable, unit in SHOCKS.items():
            keys = {"fx_change_pct": ("annual_fx_inflows", "annual_import_cost"), "rate_change_pct": ("debt_amount",),
                    "material_change_pct": ("annual_material_cost",), "revenue_change_pct": ("annual_revenue",)}
            if all(exposures.get(key) is not None for key in keys[variable]):
                result.append({"kind": "external", "variables": [variable], "id": None, "unit": unit,
                               "evidence_id": evidence["external_environment"]["id"]})
    return result


def recommendation_inputs(db, user, raw, strategy, catalog, basis):
    """선택적 추천의 오류는 분석 본문과 분리해 처리한다."""
    try:
        item = Recommendation.model_validate(raw)
        if (not strategy or not strategy.get("simulation_needed") or item.strategy_id != strategy.get("strategy_id")
                or not item.evidence_ids or not set(item.evidence_ids) <= set(strategy.get("evidence_ids", []))
                or not item.reason.strip() or len(item.reason) > 500):
            return None
        target = next((row for row in catalog if row["kind"] == item.kind and row["id"] == item.target_id
                       and item.variable in row["variables"] and row["evidence_id"] in item.evidence_ids), None)
        if not target or target["unit"] != item.unit:
            return None
        variable = item.variable
        has_value = variable in {"funding", "purchase", *SHOCKS}
        has_date = variable not in {"capex_execute", "capex_hold", *SHOCKS}
        if has_value != (item.value is not None) or has_date != (item.date is not None):
            return None
        if variable == "funding":
            inputs = scenarios.CashInputs(financing=scenarios.Payment(date=item.date, amount=item.value))
        elif variable.startswith("capex_"):
            inputs = scenarios.CashInputs(capex=scenarios.Capex(id=item.target_id, mode=variable[6:], date=item.date))
        elif variable in {"collection", "payment"}:
            inputs = scenarios.CashInputs(**{variable: scenarios.DateChange(id=item.target_id, date=item.date)})
        elif variable == "purchase":
            inputs = scenarios.InventoryInputs(material_id=target["material_id"],
                                               purchase=scenarios.Receipt(date=item.date, quantity=Decimal(str(item.value))))
        elif variable == "receipt_move":
            receipt = scenarios.Receipt(date=item.date, quantity=target["quantity"])
            inputs = scenarios.InventoryInputs(material_id=target["material_id"],
                                               receipt=scenarios.ReceiptChange(id=item.target_id, parts=[receipt]))
        else:
            inputs = scenarios.ExternalInputs(**{variable: item.value})
        result = scenarios.calculate(db, user, inputs)
        if result.get("from") != basis or result["status"] != "available" or result.get("unit") != (
                item.unit if item.kind == "inventory" else "KRW"):
            return None
        return item, inputs
    except (HTTPException, ValidationError, ValueError, KeyError, ArithmeticError):
        return None


def referenced(text, value):
    """식별자는 다른 코드의 일부와 일치하지 않게 비교한다."""
    return isinstance(value, str) and bool(value) and bool(
        re.search(r"(?<![a-zA-Z0-9_-])" + re.escape(value) + r"(?![a-zA-Z0-9_-])", text, re.I))


def _material_target(strategy, issues, evidence, options):
    refs = {ref for item in [strategy, *issues] for ref in item.get("evidence_ids", [])}
    inventory = evidence.get("inventory", {})
    purchasing = evidence.get("purchasing", {})
    inventory_rows = (inventory.get("value") or []) if inventory.get("id") in refs else []
    purchases = (purchasing.get("value") or {}).get("material_purchases", []) if purchasing.get("id") in refs else []
    candidates = {}
    for row in [*purchases, *inventory_rows]:
        material_id = row["material_id"]
        candidates[material_id] = {**candidates.get(material_id, {}), **row}
    allowed = {row["id"]: row["name"] for row in options["materials"]}
    candidates = {key: row for key, row in candidates.items() if key in allowed}
    direct = " ".join([strategy.get("name", ""), strategy.get("problem", ""), *strategy.get("actions", [])])
    material_evidence = {inventory.get("id"), purchasing.get("id")} - {None}
    related = " ".join(part for issue in issues if material_evidence.intersection(issue.get("evidence_ids", []))
                       for part in [issue.get("title", ""), *issue.get("facts", []), issue.get("recommended_action", "")])
    for source in (direct, related):
        matches = [row for key, row in candidates.items() if referenced(source, key) or any(
            referenced(source, ref) for receipt in row.get("expected_receipts", [])
            for ref in (receipt["receipt_id"], receipt.get("purchase_order_id")))]
        if matches:
            return (matches[0], direct) if len(matches) == 1 else (None, direct)
    for source in (direct, related):
        matches = []
        for key, row in candidates.items():
            names = {row.get("material_name") or "", allowed[key]}
            names.update(re.split(r"\s*[(（]", name, maxsplit=1)[0].strip() for name in tuple(names))
            if any(len(name) >= 2 and re.search(r"(?<!\w)" + re.escape(name) +
                       r"(?=$|[^\w]|(?:은|는|이|가|을|를|의|과|와|에|도|만|으로|로)(?=$|[^\w]))", source, re.I)
                   for name in names):
                matches.append(row)
        if matches:
            return (matches[0], direct) if len(matches) == 1 else (None, direct)
    return None, direct


def legacy_targets(strategy, snapshot, data, issues=()):
    if not snapshot or snapshot.get("as_of") != data.get("from"):
        return {}
    evidence = snapshot.get("evidence", {})
    refs = strategy.get("evidence_ids", [])
    text = " ".join([strategy.get("name", ""), strategy.get("problem", ""), *strategy.get("actions", [])])
    options = data["options"]
    if data["kind"] == "inventory":
        material, text = _material_target(strategy, issues, evidence, options)
        if material:
            receipts = material.get("expected_receipts", [])
            matched = [row for row in receipts if referenced(text, row["receipt_id"]) or
                       referenced(text, row.get("purchase_order_id"))]
            if not matched and len(receipts) == 1 and any(word in text for word in ("입고", "발주")):
                matched = receipts
            return {"material_id": material["material_id"],
                    **({"receipt_id": matched[0]["receipt_id"]} if len(matched) == 1 else {})}
    elif data["kind"] == "cash" and any(evidence.get(key, {}).get("id") in refs for key in ("cash_flow", "liquidity")):
        selected = {}
        liquidity = evidence.get("liquidity", {}).get("value") or {}
        for key, field in (("capex_plan", "capex_id"), ("receivable", "collection_id"), ("payable", "payment_id")):
            matches = [item for item in options[key] if referenced(text, item["id"]) or referenced(text, item.get("reference"))]
            if not matches and key == "capex_plan" and len(options[key]) == 1 and "투자" in text:
                matches = options[key]
            if not matches and key == "receivable":
                for row in (liquidity.get("receivables") or {}).get("due_next_13_weeks", []):
                    try:
                        due = date.fromisoformat(row.get("due_date") or "")
                    except ValueError:
                        continue
                    name = (row.get("counterparty_name") or "").split()
                    if name and len(name[-1]) > 1 and name[-1] in text and f"{due.month}월 {due.day}일" in text:
                        matches.extend(item for item in options[key] if item.get("reference") == row["id"])
            unique = {item["id"] for item in matches}
            if len(unique) == 1:
                selected[field] = unique.pop()
        return selected
    return {}
