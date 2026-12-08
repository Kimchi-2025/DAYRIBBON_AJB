import json
from pathlib import Path

import pytest
from app.services.management_calculations import cash_forecast, order_backlog

DATA = Path(__file__).resolve().parents[2] / "demo_data" / "hanbit_semiconductor" / "v4"


def test_cash_and_backlog_against_independent_4a_results():
    finance = json.loads((DATA / "finance.json").read_text(encoding="utf8"))
    sales = json.loads((DATA / "sales.json").read_text(encoding="utf8"))
    result = cash_forecast(finance["cash_accounts"], finance["cash_flow_events"], "2026-12-02", 1_000_000_000, "base")
    assert result["minimum_balance"] == -2_482_000_000
    assert result["first_cash_shortage"] == "2027-01-28"
    assert result["required_liquidity"] == 3_482_000_000
    assert order_backlog(sales["orders"], sales["order_lines"], "2026-12-02")["KRW"] == 4_293_980_000
    assert cash_forecast([], [], "2026-12-02", 0, "base") is None
    with pytest.raises(ValueError):
        cash_forecast(finance["cash_accounts"], finance["cash_flow_events"] * 2, "2026-12-02", 0, "base")
