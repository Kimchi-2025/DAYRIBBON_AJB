from __future__ import annotations
import argparse, hashlib, importlib.util, json, math, sys
from collections import defaultdict
from datetime import date, timedelta
from decimal import Decimal
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
V5=ROOT/'demo_data/hanbit_semiconductor/v5'
DOCS=ROOT/'docs'
FILES=('sales.json','procurement.json','production.json','finance.json','foreign_exposure.json','people_capex.json')
KEYS={'products':'product_id','customers':'customer_id','orders':'order_id','order_lines':'order_line_id','deliveries':'delivery_id','suppliers':'supplier_id','materials':'material_id','inventory':'material_id','purchase_orders':'purchase_order_id','receipts':'receipt_id','inventory_opening':'material_id','inventory_movements':'movement_id','production_material_requirements':'requirement_id','production_history':'production_record_id','production_plans':'plan_id','work_orders':'work_order_id','quality_records':'quality_record_id','equipment_utilization':'equipment_record_id','cash_accounts':'account_id','cash_flow_events':'cash_event_id','scheduled_obligations':'obligation_id','balance_sheet_supplement':'as_of','income_statement_supplement':'period','loan_contracts':'loan_id','debt_schedules':'schedule_id','receivables':'invoice_id','payables':'bill_id','foreign_exposures':'exposure_id','departments':'department_id','labor_summaries':('period','department_id'),'capex_plans':'capex_id'}
AREAS={'orders','purchasing_inventory_bom','production_quality_delivery','cash_flow','lending_receivables_payables','workforce_equipment'}
def D(v): return Decimal(str(v))
def near(a,b,tol=Decimal('0.01')): return abs(D(a)-D(b))<=tol
def sha(p): return hashlib.sha256(p.read_bytes()).hexdigest()
def manual_cash(accounts,events,asof,minimum,scenario):
    kinds={'receivable','payable','debt_schedule','debt_schedule_interest'}
    if scenario in {'base','investment'}: kinds.add('obligation')
    if scenario=='investment': kinds.add('capex_plan')
    start=date.fromisoformat(asof); changes=defaultdict(int)
    for e in events:
        day=date.fromisoformat(e['date'])
        if e['source_type'] in kinds and start<day<=start+timedelta(days=91): changes[day]+=e['amount_krw']*(1 if e['direction']=='inflow' else -1)
    bal=sum(x['available_balance'] for x in accounts); daily=[]
    for n in range(92):
        day=start+timedelta(days=n); bal+=changes[day]; daily.append((day.isoformat(),bal))
    low=min(v for _,v in daily)
    return {'minimum_balance':low,'first_cash_shortage':next((d for d,v in daily if v<0),None),'first_below_minimum':next((d for d,v in daily if minimum is not None and v<minimum),None),'required_liquidity':max(0,minimum-low) if minimum is not None else None}
def main():
    ap=argparse.ArgumentParser(); ap.add_argument('--data-dir',type=Path,default=V5); ap.add_argument('--internal-reference',type=Path,default=DOCS/'ERP_V5_INTERNAL_REFERENCE.json'); ap.add_argument('--cash-ledger',type=Path,default=DOCS/'ERP_V5_AUXILIARY_CASH_LEDGER.json'); ap.add_argument('--finished-goods-ledger',type=Path,default=DOCS/'ERP_V5_FINISHED_GOODS_LEDGER.json'); ap.add_argument('--write-result',action='store_true'); a=ap.parse_args()
    ddir=a.data_dir.resolve(); root=ddir.parents[2]; docs=root/'docs'; errors=[]; checks=0
    def ok(cond,label):
        nonlocal checks
        checks+=1
        if not cond: errors.append(label)
    m=json.loads((ddir/'manifest.json').read_text(encoding='utf-8')); data={f:json.loads((ddir/f).read_text(encoding='utf-8')) for f in FILES}; ref=json.loads(a.internal_reference.read_text(encoding='utf-8')); cashledger=json.loads(a.cash_ledger.read_text(encoding='utf-8')); fg=json.loads(a.finished_goods_ledger.read_text(encoding='utf-8'))
    items=m['datasets']; ids=[x['dataset_id'] for x in items]; ok(m.get('version')=='5.0.0' and m.get('as_of_date')=='2026-12-17','version/snapshot'); ok(m.get('analysis_as_of_date')=='2026-12-18' and m['data_period']['forecast_to']=='2027-03-18','analysis/forecast dates'); ok(m.get('demo_mode_only') is True and m.get('generated_data') is True,'generated-data provenance'); ok(len(ids)==32 and len(set(ids))==32,'32 unique datasets')
    v4=root/'demo_data/hanbit_semiconductor/v4'; v4manifest=v4/'manifest.json'; vm=json.loads(v4manifest.read_text(encoding='utf-8')) if v4manifest.is_file() else None
    if vm:
        ok(set(ids)=={x['dataset_id'] for x in vm['datasets']},'v4 dataset compatibility'); ok({x['area_key'] for x in items}=={x['area_key'] for x in vm['datasets']}==AREAS,'six provider areas')
    else: ok({x['area_key'] for x in items}==AREAS,'six provider areas')
    hashes=m.get('files',{}); ok(set(hashes)==set(FILES),'six package files');
    for f in FILES:
        meta=hashes.get(f,{}); p=ddir/f; ok(p.is_file() and sha(p)==meta.get('sha256') and p.stat().st_size==meta.get('bytes'),'v5 sha256 '+f)
    package=hashlib.sha256(''.join(f"{n}:{hashes[n]['sha256']}\n" for n in sorted(hashes)).encode()).hexdigest(); ok(package==m.get('package_sha256'),'v5 package digest')
    if vm:
        for f,meta in vm.get('files',{}).items():
            if (v4/f).is_file(): ok(sha(v4/f)==meta.get('sha256'),'v4 unchanged '+f)
    rows={};
    for x in items:
        rec=data[x['file']][x['records_key']]; rows[x['dataset_id']]=rec; ok(len(rec)==x['record_count'],'record count '+x['dataset_id']); common=sorted(set.intersection(*(set(r) for r in rec))) if rec else []; ok(common==x['fields'],'common fields '+x['dataset_id'])
    for ds,key in KEYS.items():
        values=[tuple(r.get(k) for k in key) if isinstance(key,tuple) else r.get(key) for r in rows[ds]]; ok(None not in values and len(values)==len(set(values)),'unique IDs '+ds)
    date_fields={'date','as_of','invoice_date','due_date','expected_collection_date','expected_payment_date','confirmation_date','order_date','promised_delivery_date','delivery_date','received_date','expected_date','expected_receipt_date','payment_due_date','planned_date','planned_completion_date','week_start','effective_from','maturity_date','expected_invoice_date','expected_settlement_date','period_start','period_end'}
    for records in rows.values():
        for row in records:
            for key,value in row.items():
                if value is None: continue
                if key in date_fields or key.endswith('_date'):
                    try: date.fromisoformat(str(value))
                    except ValueError: errors.append('ISO date '+key)
                elif key=='period' and isinstance(value,str) and len(value)==7:
                    try: date.fromisoformat(value+'-01')
                    except ValueError: errors.append('YYYY-MM period')
                if key.endswith(('_qty','_amount','_krw','_hours','_rate','_percent','_cost','_principal','_balance','_price')):
                    ok(isinstance(value,(int,float)) and math.isfinite(float(value)),'numeric type '+key)
    R={}
    for f in FILES:
        for k,v in data[f].items():
            if isinstance(v,list): R[k]=v
    products={x['product_id'] for x in R['products']}; customers={x['customer_id'] for x in R['customers']}; suppliers={x['supplier_id'] for x in R['suppliers']}; materials={x['material_id'] for x in R['materials']}
    orders={x['order_id']:x for x in R['orders']}; lines={x['order_line_id']:x for x in R['order_lines']}; pos={x['purchase_order_id']:x for x in R['purchase_orders']}; plans={x['plan_id']:x for x in R['production_plans']}; work={x['work_order_id']:x for x in R['work_orders']}
    byorder=defaultdict(Decimal); delivered=defaultdict(int)
    for x in R['order_lines']:
        ok(x['order_id'] in orders and x['product_id'] in products and x['ordered_qty']==x['delivered_qty']+x['remaining_qty'],'order line IDs/quantities'); ok(round(x['ordered_qty']*x['unit_price'])==x['line_amount'],'line amount'); ok(x['amount_krw']==x['line_amount'] if x['currency']=='KRW' else x['amount_krw'] is None,'currency value'); byorder[x['order_id']]+=D(x['line_amount'])
    for oid,o in orders.items(): ok(o['customer_id'] in customers and near(byorder[oid],o['total_amount'],D(1)),'order header total'); ok(bool(o.get('confirmation_date'))==(o.get('confirmed') is True),'order status')
    for x in R['deliveries']:
        line=lines.get(x['order_line_id']); ok(line is not None and x['order_id']==line['order_id'] and x['delivery_date']<='2026-12-17','delivery link/date')
        if line: delivered[x['order_line_id']]+=x['delivered_qty']
    for lid,line in lines.items(): ok(delivered[lid]==line['delivered_qty'],'delivery total')
    receipt_by_po=defaultdict(Decimal)
    for x in R['purchase_orders']: ok(x['supplier_id'] in suppliers and x['material_id'] in materials,'purchase order IDs')
    for x in R['receipts']:
        ok(x['purchase_order_id'] in pos and x['material_id'] in materials,'receipt IDs')
        if x['status']=='received': receipt_by_po[x['purchase_order_id']]+=D(x['received_qty']); ok(x['received_date']<='2026-12-17','receipt date')
        else: ok(x['status']=='expected' and x['expected_date']>'2026-12-17' and x.get('received_qty') is None,'future receipt status')
    for pid,po in pos.items(): ok(receipt_by_po[pid]<=D(po['ordered_qty']) and (po['status']!='received' or receipt_by_po[pid]==D(po['ordered_qty'])),'PO/receipt quantity')
    bom={(x['product_id'],x['material_id']):x for x in R['bom']}; ok(all(p in products and mat in materials for p,mat in bom),'BOM IDs')
    opening={x['material_id']:x for x in R['inventory_opening']}; stock={x['material_id']:x for x in R['inventory']}; mov=defaultdict(Decimal); openmov={}
    for x in R['inventory_movements']:
        ok(x['material_id'] in materials and x['date']<='2026-12-17','inventory movement'); mov[x['material_id']]+=D(x['quantity'])
        if x['movement_type']=='opening_balance': openmov[x['material_id']]=x
    for mat,x in stock.items():
        ok(D(opening[mat]['opening_qty'])>=0 and near(opening[mat]['opening_qty'],openmov[mat]['quantity']),'opening inventory'); ok(near(mov[mat],x['on_hand_qty']),'inventory ledger closing'); ok(near(x['on_hand_qty']-x['reserved_qty'],x['available_qty']) and x['reserved_qty']<=x['on_hand_qty'],'available inventory'); ok(near(max(0,x['safety_stock_qty']-x['available_qty']),x['current_shortage_qty']),'safety-stock status')
    period_end={x["period"]:x["period_end"] for x in R["production_history"]}
    for x in R["inventory_movements"]:
        if x["movement_type"]=="production_consumption":
            period=x["source_id"].replace("PROD-","").rsplit("-",1)[0]
            ok(x["date"]==period_end.get(period),"production consumption period-end "+period)
    daily_m02=defaultdict(Decimal)
    for x in R["inventory_movements"]:
        if x["material_id"]=="M02": daily_m02[x["date"]]+=D(x["quantity"])
    balance_m02=Decimal(0); minimum_m02=None
    for day,change in sorted(daily_m02.items()):
        balance_m02+=change
        minimum_m02=balance_m02 if minimum_m02 is None else min(minimum_m02,balance_m02)
    ok(minimum_m02 is not None and minimum_m02>=0 and near(balance_m02,stock["M02"]["on_hand_qty"]),"M02 historical inventory nonnegative/closing")
    for x in R['production_plans']:
        ok(x['product_id'] in products and x['linked_order_line_id'] in lines and x['work_order_id'] in work and x['week_start']>'2026-12-17','future plan IDs/date'); line=lines.get(x['linked_order_line_id']); order=orders.get(line['order_id']) if line else None
        if order: ok((x['scenario_status']=='confirmed_future_demo')==bool(order.get('confirmed') and order.get('confirmation_date') and order['confirmation_date']<='2026-12-17'),'confirmed/planned split')
    req_reserved=defaultdict(Decimal); usage={(p,mat):D(x['usage_per_1000_products']) for (p,mat),x in bom.items()}
    for x in R['production_material_requirements']:
        plan=plans.get(x['plan_id']); checkbom=bom.get((x['product_id'],x['material_id'])); ok(plan is not None and checkbom is not None and x['work_order_id']==plan.get('work_order_id'),'material requirement IDs')
        if plan and checkbom: ok(near(D(plan['planned_qty'])*D(checkbom['usage_per_1000_products'])/1000,x['required_qty'],D('0.000001')),'BOM required quantity')
        ok(D(x['reserved_qty'])<=D(x['required_qty']),'reservation quantity'); req_reserved[x['material_id']]+=D(x['reserved_qty'])
    for mat,x in stock.items(): ok(near(req_reserved[mat],x['reserved_qty'],D('0.000001')),'reservation sum')
    hist={(x['period'],x['product_id']):x for x in R['production_history']}; quality={(x['period'],x['product_id']):x for x in R['quality_records']}; consumption=defaultdict(Decimal)
    for x in R['production_history']:
        ok(x['period']<='2026-12' and x.get('period_start','2026-01-01')<='2026-12-17' and x['produced_qty']==x['good_qty']+x['defect_qty'] and x['planned_qty']>=x['produced_qty'],'production quantities/date')
        q=quality.get((x['period'],x['product_id'])); ok(q is not None and q['produced_qty']==x['produced_qty'] and q['good_qty']==x['good_qty'] and q['defect_qty']==x['defect_qty'],'quality/production link')
        if q: ok(q['rework_qty']+q['scrap_qty']==q['defect_qty'],'defect dispositions')
        for (p,mat),use in usage.items():
            if p==x['product_id']: consumption[(x['period'],mat)]+=D(x['produced_qty'])*use/1000
    consumed={(x['movement_id'].replace('IM-CONS-','').rsplit('-',1)[0],x['material_id']):-D(x['quantity']) for x in R['inventory_movements'] if x['movement_type']=='production_consumption'}
    for key,value in consumption.items(): ok(near(value,consumed.get(key,0),D('0.001')),'BOM consumption movement')
    rates={'P01':25,'P02':31,'P03':27}; equip={(x['period'],x['product_id']):x for x in R['equipment_utilization']}
    for key,x in equip.items():
        p=hist[key]; ok(x['planned_hours']+0.011>=x['run_hours']+x['downtime_hours'] and x['run_hours']<=x['planned_hours'],'equipment time'); ok(x['run_hours']*rates[x['product_id']]+0.01>=p['produced_qty'],'equipment capacity')
    shipments=defaultdict(int)
    for x in R['deliveries']: shipments[(x['delivery_date'][:7],lines[x['order_line_id']]['product_id'])]+=x['delivered_qty']
    fgmap={(x['period'],x['product_id']):x for x in fg};
    for key,x in fgmap.items():
        period='2026-12' if x['period']=='2026-12-01/17' else x['period']; ok(x['opening_qty']+x['good_production_qty']-x['shipments_qty']==x['ending_qty']>=0 and x['shipments_qty']==shipments[(period,x['product_id'])],'finished-goods ledger')
    ok(len(fgmap)==21,'finished-goods period coverage')
    invoices={x['invoice_id']:x for x in R['receivables']}; bills={x['bill_id']:x for x in R['payables']}; schedules={x['schedule_id']:x for x in R['debt_schedules']}; obligations={x['obligation_id']:x for x in R['scheduled_obligations']}; caps={x['capex_id']:x for x in R['capex_plans']}
    for x in R['receivables']:
        line=lines.get(x['source_order_line_id']); ok(line is not None and x['source_order_id']==line['order_id'] and x['invoice_amount']==x['paid_amount']+x['remaining_amount'],'receivable source/balance')
        delivery=next((d for d in R['deliveries'] if d['delivery_id']==x['delivery_id']),None)
        if line and delivery: ok(x['invoice_amount']==round(delivery['delivered_qty']*line['unit_price']),'receivable invoice amount')
    for x in R['payables']:
        po=pos.get(x['purchase_order_id']); ok(po is not None and x['bill_amount']==po.get('amount_krw') and x['bill_amount']==x['paid_amount']+x['remaining_amount'],'payable source/balance')
    aggregation=[x.get('aggregation_key') for x in R['cash_flow_events']]; ok(None not in aggregation and len(aggregation)==len(set(aggregation)),'cash aggregation IDs unique')
    usd_invoice_ids={x["invoice_id"] for x in R["receivables"] if x["currency"]=="USD" and x["remaining_amount"]>0}
    ok(not any(x["source_type"]=="receivable" and x["source_id"] in usd_invoice_ids for x in R["cash_flow_events"]),"USD receivables excluded from KRW cash events")
    for x in R['cash_flow_events']:
        s,source_id=x['source_type'],x['source_id']; ok(x['date']>'2026-12-17' and x['amount']==x['amount_krw'],'future cash date/currency')
        ok((s=='receivable' and source_id in invoices) or (s=='payable' and source_id in bills) or (s in {'debt_schedule','debt_schedule_interest'} and source_id in schedules) or (s=='obligation' and source_id in obligations) or (s=='capex_plan' and source_id in caps),'cash event source')
        if s=='receivable': ok(x['amount_krw']==invoices[source_id]['remaining_amount'],'cash from AR once')
        if s=='payable': ok(x['amount_krw']==bills[source_id]['remaining_amount'],'cash from AP once')
        if s=='debt_schedule': ok(x['amount_krw']==schedules[source_id]['principal_due'],'principal cash amount')
        if s=='debt_schedule_interest': ok(x['amount_krw']==schedules[source_id]['interest_due'],'interest cash amount')
    loan={x['loan_id']:x for x in R['loan_contracts']}; prev=date.fromisoformat('2026-12-17'); after={k:v['outstanding_principal'] for k,v in loan.items()}
    for x in R['debt_schedules']:
        due=date.fromisoformat(x['due_date']); rate=loan[x['loan_id']]['annual_rate_pct']; interest=round(x['principal_before']*rate/100*(due-prev).days/365); ok(x['principal_after']==x['principal_before']-x['principal_due'] and x['interest_due']==interest,'loan principal/interest'); prev=due; after[x['loan_id']]=x['principal_after']
    for lid in loan: ok(after[lid]==0 and sum(x['principal_due'] for x in R['debt_schedules'] if x['loan_id']==lid)==loan[lid]['outstanding_principal'],'loan maturity')
    bal=R['balance_sheet_supplement'][0]; ok(bal['total_assets_krw']==bal['total_liabilities_and_equity_krw'],'balance sheet identity'); ok(bal['accounts_receivable_krw']==sum(x['remaining_amount'] for x in R['receivables'] if x['currency']=='KRW') and bal['accounts_payable_krw']==sum(x['remaining_amount'] for x in R['payables']),'balance sheet AR/AP'); ok(bal['cash_krw']==R['cash_accounts'][0]['available_balance'],'balance sheet cash')
    sup=R['income_statement_supplement'][0]; nov=next(x for x in ref['monthly_financial_actuals'] if x['month']=='2026-11'); ok(sup['internal_financial_record_id']==ref['financial_record_id'] and sup['internal_revenue_reference_krw']==nov['revenue_krw'] and sup['internal_operating_profit_reference_krw']==nov['operating_profit_krw'] and sup['exclude_internal_revenue_and_operating_profit_from_reaggregation'],'internal finance reconciliation')
    hist_tot=defaultdict(int); customer_tot=defaultdict(int)
    for x in R['orders']:
        if x.get('scenario_status')=='historical_actual_revenue_reference': hist_tot[x['order_date'][:7]]+=x['total_amount']
    for x in ref['customer_monthly_actuals']: customer_tot[x['month']]+=x['revenue_krw']
    for month,value in customer_tot.items(): ok(hist_tot[month]==value,'monthly ERP/internal customer sales '+month)
    signed=sum(x['amount_krw']*(1 if x['direction']=='inflow' else -1) for x in cashledger['entries']); ok(cashledger['opening_balance_krw']+signed==cashledger['closing_balance_krw']==R['cash_accounts'][0]['available_balance'],'historical cash ledger')
    paid=sum(x['amount_krw'] for x in cashledger['entries'] if x.get('kind')=='historical_supplier_payment'); raw=sum(x['raw_material_cost_krw'] for x in ref['monthly_financial_actuals']); adjustment=next((x['amount_krw'] for x in cashledger['entries'] if x.get('source_id')=='HIST-RAW-MATERIAL-RECONCILIATION'),0); ok(raw==paid+adjustment,'raw-material cost cash reconciliation')
    for x in R['foreign_exposures']:
        ok(x['contract_currency']!='KRW' and x['applied_fx_rate'] is None and x['valuation_krw'] is None,'foreign FX not fabricated')
        if x.get('source_order_id'):
            order=orders.get(x['source_order_id'])
            if x.get('exposure_type')=='accounts_receivable':
                invoice=next((r for r in R['receivables'] if r['invoice_id']==x.get('source_receivable_id')),None)
                ok(invoice is not None and order is not None and invoice['source_order_id']==order['order_id'] and invoice['currency']==x['contract_currency'] and invoice['remaining_amount']==x['amount_contract_currency'],'foreign AR source/type')
            elif x.get('exposure_type')=='unshipped_confirmed_order':
                expected=sum(round(line['remaining_qty']*line['unit_price']) for line in R['order_lines'] if line['order_id']==x['source_order_id'])
                ok(order is not None and order['confirmed'] and order['confirmation_date']<='2026-12-17' and expected==x['amount_contract_currency'],'foreign unshipped confirmed order source/type')
            else:
                ok(order is not None and order['total_amount']==x['amount_contract_currency'],'foreign order link')
        if x.get('purchase_order_id'):
            ok(pos[x['purchase_order_id']]['amount_contract_currency']==x['amount_contract_currency'],'foreign PO link')
    ar_fx=sum(x['remaining_amount'] for x in R['receivables'] if x['currency']=='USD' and x['remaining_amount']>0)
    ar_exposure=sum(x['amount_contract_currency'] for x in R['foreign_exposures'] if x['exposure_type']=='accounts_receivable')
    order_fx=sum(x['amount_contract_currency'] for x in R['foreign_exposures'] if x['exposure_type']=='unshipped_confirmed_order')
    expected_order_fx=sum(round(line['remaining_qty']*line['unit_price']) for line in R['order_lines']
                          if orders[line['order_id']]['currency']=='USD' and orders[line['order_id']]['confirmed']
                          and orders[line['order_id']].get('confirmation_date','9999')<='2026-12-17'
                          and orders[line['order_id']].get('status')!='cancelled')
    ok(ar_fx==ar_exposure==355570,'USD AR exposure classification')
    ok(order_fx==expected_order_fx==3248910,'unshipped confirmed USD order exposure classification')
    metrics={}
    try:
        sys.path.insert(0,str(root/'backend'))
        from app.services.management_calculations import cash_forecast,order_backlog,sales_report
        from app.services.management_operations import inventory_analysis,production_analysis,foreign_exposure_analysis,liquidity_analysis,purchasing_analysis
        asof='2026-12-17'; sr=sales_report(R['orders'],R['order_lines'],R['deliveries'],asof); backlog=order_backlog(R['orders'],R['order_lines'],asof); prod=production_analysis(R,asof); inv=inventory_analysis(R,asof); inv18=inventory_analysis(R,'2026-12-18',snapshot_as_of='2026-12-17'); liq=liquidity_analysis(R,asof); purch=purchasing_analysis(R,asof); fx=foreign_exposure_analysis(R,asof); minimum=ref['minimum_operating_cash_krw']
        cf={n:cash_forecast(R['cash_accounts'],R['cash_flow_events'],asof,minimum,n) for n in ('confirmed','base','investment')}; manual={n:manual_cash(R['cash_accounts'],R['cash_flow_events'],asof,minimum,n) for n in cf}
        for n in cf: ok(all(cf[n][k]==manual[n][k] for k in ('minimum_balance','first_cash_shortage','first_below_minimum')),'cash independent recomputation '+n)
        for x in inv:
            for scope in ('confirmed','all_planned'):
                first=next((r for r in x['scenarios'][scope]['trajectory'] if r['balance']<0),None); expected=x['scenarios'][scope]['first_shortage']; ok((first is None and expected is None) or (first is not None and expected['date']==first['date'] and near(expected['shortage_qty'],-first['balance'])),'inventory trajectory '+x['material_id']+' '+scope)
        provider_ok=None; provider_range={}; provider_meta={}
        try:
            from app.services.erp_demo_provider import VersionedDemoERPProvider
            provider=VersionedDemoERPProvider(ddir); provider_ok=provider.supports_analysis_date('2026-12-18'); provider_range={'2026-12-16':provider.supports_analysis_date('2026-12-16'),'2026-12-17':provider.supports_analysis_date('2026-12-17'),'2026-12-18':provider_ok,'2026-12-19':provider.supports_analysis_date('2026-12-19')}; provider_meta=provider.metadata
        except Exception as exc: provider_meta={'check':'unavailable','error_type':type(exc).__name__}
        try: inventory_analysis(R,'2026-12-18',snapshot_as_of='2026-12-17'); date_compat='supports'
        except ValueError: date_compat='snapshot_date_required'
        metrics={'analysis_basis':{'snapshot':'2026-12-17','functions_as_of':asof,'presentation_date':'2026-12-18'},'provider':{'metadata':provider_meta,'accepts_2026_12_18':provider_ok,'analysis_date_support':provider_range,'inventory_at_presentation_date':date_compat},'sales':{'monthly_confirmed_contract_values':sr['monthly_confirmed'],'monthly_delivery_punctuality':sr['delivery_monthly_punctuality'],'delivery_on_time':sr['delivery_on_time']},'confirmed_backlog_by_currency':backlog,'production':{'monthly':prod['monthly'],'latest_completed_month':prod['latest_completed_month'],'products':prod['products'],'equipment_utilization_percent':prod['equipment_utilization_percent']},'inventory':[{'material_id':x['material_id'],'on_hand_qty':x['on_hand_qty'],'reserved_qty':x['reserved_qty'],'available_qty':x['available_qty'],'safety_stock_qty':x['safety_stock_qty'],'confirmed':{k:x['scenarios']['confirmed'][k] for k in ('first_shortage','maximum_shortage_qty','purchase_required_qty')},'all_planned':{k:x['scenarios']['all_planned'][k] for k in ('first_shortage','maximum_shortage_qty','purchase_required_qty')}} for x in inv],'cash_13_week':{n:{k:cf[n][k] for k in ('minimum_balance','first_cash_shortage','first_below_minimum','required_liquidity')} for n in cf},'liquidity':{'balance_sheet':liq.get('balance_sheet'),'loans':liq.get('loans'),'debt_schedule':R['debt_schedules'],'inventory_asset_krw':purch.get('inventory_asset_krw')},'foreign_exposure':fx['currencies'],'investment_incremental_cash_need_krw':cf['base']['minimum_balance']-cf['investment']['minimum_balance'],'validation':{'checks':checks,'failed':len(errors),'passed':not errors,'v4_comparison':'performed' if vm else 'not bundled; checked in local project'},'failures':errors}
    except Exception as exc:
        errors.append('management analysis failed: '+type(exc).__name__+': '+str(exc)); metrics={'validation':{'checks':checks,'failed':len(errors),'passed':False},'failures':errors}
    out=docs/'ERP_V5_VALIDATION_RESULT.json'
    if a.write_result: out.write_text(json.dumps(metrics,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    print(json.dumps(metrics['validation'],ensure_ascii=False))
    if errors: print(json.dumps(errors,ensure_ascii=False,indent=2)); raise SystemExit(1)
if __name__=='__main__': main()