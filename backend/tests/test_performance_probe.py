import time

def test_baseline(client, db, owner_headers, monkeypatch):
    from app.services.management_analysis import build_management_analysis
    from app.models import User
    from app.services.finance_market_provider import FinanceMarketProvider
    calls=[]
    original=FinanceMarketProvider._get
    def measured(self,path,params=None):
        t=time.perf_counter(); result=original(self,path,params); calls.append((path,round(time.perf_counter()-t,3))); return result
    monkeypatch.setattr(FinanceMarketProvider,'_get',measured)
    client.put('/api/company/analysis-settings',headers=owner_headers,json={'data_preferences':{'include_erp':True,'allow_generated_data':True}})
    user=db.query(User).filter_by(email='owner@dayribbon.demo').one()
    for external in (False,True,False,True):
        t=time.perf_counter(); result=build_management_analysis(db,user,include_external=external); print('BASELINE',external,round(time.perf_counter()-t,4),calls,flush=True)
