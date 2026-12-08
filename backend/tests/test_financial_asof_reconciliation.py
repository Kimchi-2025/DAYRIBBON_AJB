def test_financial_dates_and_erp_snapshot_policy(client, owner_headers):
    response = client.put('/api/company/analysis-settings', headers=owner_headers, json={
        'data_preferences': {'include_internal': True, 'include_erp': True, 'allow_generated_data': True}})
    assert response.status_code == 200
    results = []
    for day in ('2026-12-02', '2026-12-03'):
        response = client.get(f'/api/management-analysis/summary?include_external=false&refresh=true&as_of={day}', headers=owner_headers)
        assert response.status_code == 200
        result = response.json()
        f = result['financial']['value']
        print('ASOF', day, 'MONTH', result['financial']['period'], 'NET', f['net_income'], 'MARGIN', f['net_margin_percent'], 'CASH_STATUS', result['cash_flow']['base']['status'])
        results.append(result)
    assert results[0]['financial']['period'] == results[1]['financial']['period']
    assert results[0]['financial']['value']['net_income'] == results[1]['financial']['value']['net_income']
    assert results[0]['cash_flow']['base']['value'] is not None
    assert results[1]['cash_flow']['base']['value'] is None
    before = client.get('/api/management-analysis/summary?include_external=false&refresh=true&as_of=2026-12-01', headers=owner_headers)
    assert before.status_code == 200
    assert before.json()['financial']['value']['net_income'] is None
    for result in results:
        f = result['financial']['value']
        prev = f['previous_month_costs']
        for row in (prev, {**f['costs'], 'revenue': f['revenue'], 'operating_profit': f['operating_profit']}):
            print('RECONCILIATION', row['revenue'] - row['materials'] - row['labor'] - row['other'] - row['operating_profit'])
    client.put('/api/company/analysis-settings', headers=owner_headers, json={'data_preferences': {'include_erp': False, 'allow_generated_data': True}})
