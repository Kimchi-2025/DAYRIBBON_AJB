import json
from app.services import report_editor
from app.routers import reports


def test_monthly_report_api_preserves_saved_registry_and_reuses_result(client, owner_headers, monkeypatch, tmp_path):
    context = {
        'contract_version': 'test', 'period_alignment': 'verified', 'report_period': '2026-11',
        'analysis_as_of': '2026-12-02', 'financial_period': {'from': '2026-11-01', 'to': '2026-11-30'},
        'analysis_result': {'id': 123, 'analysis': {'key_issues': [], 'strategies': []}},
        'provenance': {'analysis_input_snapshot': 'available'},
        'chart_registry': [{'id': 'chart:trend', 'data': [{'month': '2026-11', 'revenue': 10}]}],
        'table_registry': [], 'evidence_registry': [], 'kpi_registry': {'items': []},
    }
    response = {
        'report_title': '검증 전용 보고서',
        'executive_summary': {'headline': '검증', 'key_messages': [], 'selected_kpi_refs': [],
            'priority_issue_ids': [], 'key_risks': [], 'growth_opportunities': [], 'ceo_decisions': [], 'evidence_ids': []},
        'sections': [], 'strategy_action_plan': [], 'alternative_comparisons': [],
        'evidence_and_limits': {'key_evidence': [], 'limitations': [], 'additional_data': [], 'inconsistencies': []},
    }
    monkeypatch.setattr(reports, 'build_report_context', lambda *a: context)
    monkeypatch.setattr(report_editor, 'build_report_context', lambda *a: context)
    monkeypatch.setattr(report_editor, 'LLM_API_KEY', 'test-only')
    monkeypatch.setattr(report_editor, 'LLM_BASE_URL', 'test-only')
    monkeypatch.setattr(reports, 'LLM_API_KEY', 'test-only')
    monkeypatch.setattr(reports, 'LLM_BASE_URL', 'test-only')
    monkeypatch.setattr(report_editor, 'ARCHIVE_DIR', tmp_path)
    monkeypatch.setattr(report_editor, 'DATA_DIR', tmp_path)
    calls = []
    def fake_call(payload, timeout):
        calls.append(payload)
        return {'choices': [{'message': {'content': json.dumps(response)}, 'finish_reason': 'stop'}], 'usage': {}}
    monkeypatch.setattr(report_editor.llm_provider, '_chat_completions', fake_call)
    monkeypatch.setattr(report_editor.llm_provider, '_log_call', lambda *a, **kw: None)
    from app.database import SessionLocal
    from app.models import Company, Report, User
    with SessionLocal() as db:
        owner = db.query(User).filter_by(email='owner@dayribbon.demo').one()
        db.get(Company, owner.company_id).allow_external_ai = True
        db.commit()
    path = '/api/reports/ai/generate?period=2026-11&analysis_result_id=123'
    assert client.get('/api/reports/ai/availability?period=2026-11', headers=owner_headers).json()['available']
    first = client.post(path, headers=owner_headers)
    assert first.status_code == 200, first.text
    saved = client.get(f"/api/reports/{first.json()['id']}", headers=owner_headers)
    assert saved.json()['content']['report_context'] == context
    assert client.post(path, headers=owner_headers).json()['reused']
    assert len(calls) == 1
    assert client.get(f"/api/reports/{first.json()['id']}").status_code == 401
    assert client.get('/api/reports', headers=owner_headers).status_code == 200
    with SessionLocal() as db:
        other = Company(name='격리 검증 기업')
        db.add(other); db.flush()
        foreign_report = Report(company_id=other.id, period='2026-11', title='격리 검증', content={})
        db.add(foreign_report); db.commit(); foreign_id = foreign_report.id
    assert client.get(f'/api/reports/{foreign_id}', headers=owner_headers).status_code == 404
    monkeypatch.setattr(reports, 'build_report_context', lambda *a: {**context, 'period_alignment': 'unverified'})
    assert not client.get('/api/reports/ai/availability?period=2026-11', headers=owner_headers).json()['available']
    assert len(calls) == 1
