import pytest


def test_authorized_snapshot_default_and_explicit_date(client, owner_headers):
    saved = client.put('/api/company/analysis-settings', headers=owner_headers, json={
        'data_preferences': {'include_erp': True, 'allow_generated_data': True}})
    assert saved.status_code == 200
    r = client.get('/api/management-analysis/summary?include_external=false', headers=owner_headers)
    assert r.status_code == 200
    data = r.json()
    assert data['as_of'] == data['erp_snapshot_as_of'] == '2026-12-02'
    assert data['financial']['period']['from'] == '2026-11-01'
    financial = data['financial']['value']
    assert financial['revenue'] == 9991019699
    assert financial['operating_profit'] == 599458797
    assert financial['operating_margin_percent'] == pytest.approx(6, abs=0.001)
    assert financial['net_income'] == 455458797
    assert financial['net_margin_percent'] == pytest.approx(4.56, abs=0.01)
    assert 'income_statement_supplement' in data['financial']['source_ref']
    assert data['cash_flow']['base']['value']['daily'][0]['balance'] == 3200000000
    assert data['order_backlog']['value']['KRW'] == 4293980000
    assert data['sales']['value']['due_next_30_days']['KRW'] == 1847000000
    assert sum(row['amount'] for row in data['sales']['value']['monthly_confirmed']
               if row['month'] == '2026-12' and row['currency'] == 'KRW') == 1847000000
    assert data['sales']['value']['delivery_on_time']['percent'] == 100
    sales = data['sales']['value']
    assert sales['delivery_monthly']
    assert sales['delivery_monthly_punctuality']
    assert sales['delivery_on_time']['late'] == 0
    assert sales['delivery_schedule_weekly']
    assert all(row['customer_name'] for row in sales['customer_backlog'])
    assert all(row['product_name'] and row['unit'] for row in sales['product_orders'])
    assert all(row['remaining_amount'] <= row['confirmed_amount'] for row in sales['product_orders'])
    production = data['production']['value']
    assert all(abs(p['attainment_percent'] - 91.75) < 0.02 for p in production['products'])
    assert {p['unit'] for p in production['products']} == {'ea'}
    assert production['latest_completed_month'] == '2026-11'
    assert production['current_month']['status'] == 'unavailable'
    yields = {p['product_id']: p['yield_percent'] for p in production['products']}
    assert yields['P01'] == pytest.approx(99.11, abs=0.01)
    assert yields['P02'] == pytest.approx(98.92, abs=0.01)
    assert yields['P03'] == pytest.approx(98.72, abs=0.01)
    assert production['equipment_utilization_percent'] == pytest.approx(84.94, abs=0.01)
    assert production['oee'] is None and production['quality_reason_status'] == 'unavailable'
    assert all(p['demand_status'] in {'confirmed', 'planned'} for p in production['future_plans'])
    risks = production['material_shortage_risks']
    assert risks and all(row['affected_plans'] for row in risks)
    assert sum(row['safety_shortage_qty'] > 0 for row in data['inventory']['value']) == 2
    materials = {row['material_id']: row for row in data['inventory']['value']}
    assert all(row['material_name'] for row in materials.values())
    assert materials['M01']['safety_shortage_qty'] == 2
    assert materials['M02']['safety_shortage_qty'] == 20
    assert materials['M03']['safety_shortage_qty'] == 0
    copper = materials['M02']['scenarios']['all_planned']
    assert copper['first_shortage'] == {'date': '2026-12-28', 'shortage_qty': 33.0}
    assert copper['maximum_shortage_qty'] == 679.5
    assert copper['purchase_required_qty'] == 680
    assert materials['M02']['scenarios']['confirmed']['first_shortage'] is None
    purchasing = data['purchasing']['value']
    assert purchasing['inventory_asset_krw'] == 578600000
    assert next(x for x in purchasing['monthly_purchases'] if x['month'] == '2026-12' and x['currency'] == 'KRW')['amount'] == 34000000
    assert {x['week_start']: x['amount'] for x in purchasing['expected_receipts_weekly'] if x['currency'] == 'KRW'} == {'2026-12-14': 7000000, '2027-01-04': 27000000}
    assert all(x['supplier_name'] for x in purchasing['supplier_purchases'])
    assert data['cash_flow']['base']['value']['minimum_balance'] == -2482000000
    assert data['cash_flow']['base']['value']['required_liquidity'] == 3482000000
    assert len(data['cash_flow']['base']['value']['weekly_flows']) == 13
    liquidity = data['liquidity']['value']
    assert liquidity['balance_sheet']['cash_krw'] == 3200000000
    assert sum(row['outstanding_principal'] for row in liquidity['loans']) == 1800000000
    assert sum(row['scheduled_interest'] for row in liquidity['loans']) == 18000000
    assert sum(row['scheduled_principal'] for row in liquidity['loans']) == 1800000000
    usd = next(row for row in data['foreign_exposure']['value']['currencies'] if row['currency'] == 'USD')
    assert usd['planned_receivable'] == 1425500
    assert usd['confirmed_payable'] == 280000
    for day, net_income in [('2026-12-01', None), ('2026-12-03', 455458797)]:
        r = client.get(f'/api/management-analysis/summary?include_external=false&as_of={day}', headers=owner_headers)
        assert r.status_code == 200
        off_date = r.json()
        assert off_date['as_of'] == day
        assert off_date['erp_snapshot_as_of'] == data['erp_snapshot_as_of']
        assert off_date['financial']['value']['net_income'] == net_income
        for entry in [off_date['cash_flow']['base'], off_date['order_backlog'], off_date['production'], off_date['liquidity']]:
            assert (entry['status'], entry['value']) == ('unavailable', None)
    client.put('/api/company/analysis-settings', headers=owner_headers, json={
        'data_preferences': {'include_erp': False, 'allow_generated_data': True}})
