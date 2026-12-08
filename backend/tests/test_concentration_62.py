from types import SimpleNamespace as N
from app.models import FinancialMonthly, ProductMonthly, CustomerMonthly
from app.services.management_financial import financial_report

class Query:
    def __init__(self, rows): self.rows = rows
    def filter_by(self, **kw): self.rows = [r for r in self.rows if all(getattr(r,k) == v for k,v in kw.items())]; return self
    def filter(self, *args): return self
    def order_by(self, *args): return self
    def all(self): return self.rows
class DB:
    def __init__(self, data): self.data=data
    def query(self, model): return Query(list(self.data.get(model, [])))

def test_concentration_weighted_and_incomplete():
    months = ['2026-09','2026-10','2026-11']
    fin = [N(company_id=1, month=m, revenue=v, operating_profit=0, assets=None, liabilities=None, current_assets=None, current_liabilities=None, net_income=None, raw_material_cost=0, labor_cost=0, other_cost=0, registration_method='manual') for m,v in zip(months,[100,200,300])]
    rows = [N(company_id=1, month=m, customer_name=n, revenue=v, registration_method='manual') for m,a,b in zip(months,[90,20,30],[10,180,270]) for n,v in [('A',a),('B',b)]]
    db = DB({FinancialMonthly:fin, CustomerMonthly:rows, ProductMonthly:[]})
    company=N(id=1,name='test')
    setting={'period':'rolling_3_months','value':30}
    result=financial_report(db,company,'2026-12-02',False,setting)['value']['customer_concentration']
    assert result['period'] == {'from':'2026-09-01','to':'2026-11-30'}
    assert result['status']=='available'
    assert abs(next(r for r in result['customers'] if r['name']=='A')['concentration_percent'] - 140/600*100) < 0.001
    rows.pop()
    result=financial_report(db,company,'2026-12-02',False,setting)['value']['customer_concentration']
    assert result['status']=='insufficient_data' and all(r['concentration_percent'] is None for r in result['customers'])
