import pytest


def test_authorized_snapshot_default_and_explicit_date(client, owner_headers):
    saved = client.put('/api/company/analysis-settings', headers=owner_headers, json={
        'data_preferences': {'include_erp': True, 'allow_generated_data': True}})
    assert saved.status_code == 200
    r = client.get('/api/management-analysis/summary?include_external=false', headers=owner_headers)
    assert r.status_code == 200
    data = r.json()
    assert data['as_of'] == '2026-12-18'
    assert data['erp_snapshot_as_of'] == '2026-12-17'
    assert data['financial']['period']['from'] == '2026-11-01'
    financial = data['financial']['value']
    assert financial['revenue'] == 9991019699
    assert financial['operating_profit'] == 599458797
    assert financial['operating_margin_percent'] == pytest.approx(6, abs=0.001)
    assert financial['net_income'] == 480458797
    assert financial['net_margin_percent'] == pytest.approx(4.81, abs=0.01)
    assert 'income_statement_supplement' in data['financial']['source_ref']
    assert data['cash_flow']['base']['value']['daily'][0]['balance'] == 7490441038
    assert data['order_backlog']['value']['KRW'] == pytest.approx(10_039_708_465.896328)
    assert data['sales']['value']['due_next_30_days']['KRW'] == 4191910000
    assert sum(row['amount'] for row in data['sales']['value']['monthly_confirmed']
               if row['month'] == '2026-12' and row['currency'] == 'KRW') == 7052520000
    assert data['sales']['value']['delivery_on_time']['percent'] == 79.0
    sales = data['sales']['value']
    assert sales['delivery_monthly']
    assert sales['delivery_monthly_punctuality']
    assert sales['delivery_on_time']['late'] == 21
    assert sales['delivery_schedule_weekly']
    assert all(row['customer_name'] for row in sales['customer_backlog'])
    assert all(row['product_name'] and row['unit'] for row in sales['product_orders'])
    assert all(row['remaining_amount'] <= row['confirmed_amount'] for row in sales['product_orders'])
    production = data['production']['value']
    assert all(abs(a - b) < 0.02 for a, b in zip(
        (p['attainment_percent'] for p in production['products']),
        (93.33, 95.31, 94.97)))
    assert {p['unit'] for p in production['products']} == {'ea'}
    assert production['latest_completed_month'] == '2026-11'
    assert production['current_month']['status'] == 'unavailable'
    yields = {p['product_id']: p['yield_percent'] for p in production['products']}
    assert yields['P01'] == pytest.approx(98.63, abs=0.01)
    assert yields['P02'] == pytest.approx(98.80, abs=0.01)
    assert yields['P03'] == pytest.approx(98.59, abs=0.01)
    assert production['equipment_utilization_percent'] == pytest.approx(93.67, abs=0.01)
    assert production['oee'] is None and production['quality_reason_status'] == 'unavailable'
    assert all(p['demand_status'] in {'confirmed', 'planned'} for p in production['future_plans'])
    risks = production['material_shortage_risks']
    assert risks and all(row['affected_plans'] for row in risks)
    assert sum(row['safety_shortage_qty'] > 0 for row in data['inventory']['value']) == 0
    materials = {row['material_id']: row for row in data['inventory']['value']}
    assert all(row['material_name'] for row in materials.values())
    assert materials['M01']['safety_shortage_qty'] == 0
    assert materials['M02']['safety_shortage_qty'] == 0
    assert materials['M03']['safety_shortage_qty'] == 0
    copper = materials['M02']['scenarios']['all_planned']
    assert copper['first_shortage'] == {'date': '2027-01-01', 'shortage_qty': 67.15}
    assert copper['maximum_shortage_qty'] == 1162.15
    assert copper['purchase_required_qty'] == 1163
    assert materials['M02']['scenarios']['confirmed']['first_shortage'] == {'date': '2027-01-01', 'shortage_qty': 67.15}
    purchasing = data['purchasing']['value']
    assert purchasing['inventory_asset_krw'] == 1642650000
    assert next(x for x in purchasing['monthly_purchases'] if x['month'] == '2026-12' and x['currency'] == 'KRW')['amount'] == 45210000
    assert {x['week_start']: x['amount'] for x in purchasing['expected_receipts_weekly'] if x['currency'] == 'KRW'} == {'2026-12-28': 3600000, '2027-01-11': 10800000}
    assert all(x['supplier_name'] for x in purchasing['supplier_purchases'])
    assert data['cash_flow']['base']['value']['minimum_balance'] == -71791563
    assert data['cash_flow']['base']['value']['required_liquidity'] == 1071791563
    assert len(data['cash_flow']['base']['value']['weekly_flows']) == 13
    liquidity = data['liquidity']['value']
    assert sum(row['outstanding_principal'] for row in liquidity['loans']) == 1800000000
    assert sum(row['scheduled_interest'] for row in liquidity['loans']) == 13324932
    assert sum(row['scheduled_principal'] for row in liquidity['loans']) == 1800000000
    usd = next(row for row in data['foreign_exposure']['value']['currencies'] if row['currency'] == 'USD')
    assert usd['confirmed_receivable'] == 355570
    assert usd['confirmed_payable'] == 160000
    for day, net_income in [('2026-12-01', None), ('2026-12-03', None)]:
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
