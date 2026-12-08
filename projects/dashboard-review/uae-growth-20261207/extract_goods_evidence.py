import json,base64
from collections import defaultdict
from datetime import date
assert env.cr.dbname=='farolin-odoo19-erp-28643205'
env.cr.rollback()
e=env(user=env.ref('base.user_admin').id,su=False,context=dict(env.context,allowed_company_ids=[env.ref('base.main_company').id]))
r=e['farolin.sales.dashboard']
all_data=r.get_dashboard({'date_from':'2026-09-01','date_to':'2026-12-06'})
uae=[x['id'] for x in all_data['options']['country'] if x['label']=='United Arab Emirates']
assert len(uae)==1
goods_ids=e['product.product'].with_context(active_test=False).browse([int(x['id']) for x in all_data['charts']['product'] if x['id']!='0']).filtered(lambda p:p.type!='service').ids
selected={'country':uae,'product':list(map(str,goods_ids))}
def snap(first,last,extra=None):
 return r.get_dashboard({'date_from':first,'date_to':last,'selected':dict(selected,**(extra or {}))})
def compact(data,detail=False):
 cities=defaultdict(float)
 for row in data['charts']['city']:cities[row['label'].strip().casefold()]+=row['net']
 out={'net_aed':round(data['totals']['net'],2),'customers':data['totals']['customers'],'invoices_including_credits':data['totals']['invoices'],'credit_notes':data['totals']['credit_notes'],'discount_pct':round(data['totals']['discount_pct'],2),'cities_net_aed':{k:round(v,2) for k,v in sorted(cities.items(),key=lambda x:-x[1])},'categories_net_aed':{x['label']:round(x['net'],2) for x in data['charts']['category']},'teams_net_aed':{x['label']:round(x['net'],2) for x in data['charts']['team']}}
 if detail:out['products']=[{'name':x['label'],'net_aed':round(x['net'],2),'customers':x['customers'],'discount_pct':round(x['discount_pct'],2)} for x in data['charts']['product'][:12]]
 return out
periods={}
raw={}
for key,first,last in [('Sep','2026-09-01','2026-09-30'),('Oct','2026-10-01','2026-10-31'),('Nov','2026-11-01','2026-11-30'),('Dec1_6','2026-12-01','2026-12-06'),('Nov1_6','2026-11-01','2026-11-06')]:
 raw[key]=snap(first,last);periods[key]=compact(raw[key],key in ('Nov','Dec1_6'))
older=snap('2026-09-01','2026-11-06');recent=snap('2026-11-07','2026-12-06')
older_customers={x['id']:x for x in older['charts']['customer'] if x['net']>0}
recent_customers={x['id'] for x in recent['charts']['customer'] if x['net']>0}
cohort=set(older_customers)-recent_customers
cracker_ids=[x['id'] for x in all_data['charts']['product'] if 'mini cracker' in x['label'].casefold()]
cracker_nov=snap('2026-11-01','2026-11-30',{'product':cracker_ids}) if cracker_ids else None
cracker_all=snap('2026-09-01','2026-12-06',{'product':cracker_ids}) if cracker_ids else None
nov_customers={x['id'] for x in raw['Nov']['charts']['customer'] if x['net']>0}
cracker_customers={x['id'] for x in cracker_nov['charts']['customer'] if x['net']>0} if cracker_nov else set()
stock=[]
product_ids=[int(x['id']) for x in all_data['charts']['product'] if 'mini cracker' in x['label'].casefold() or 'croissant' in x['label'].casefold() or 'tart' in x['label'].casefold()]
for product in e['product.product'].with_context(active_test=False).browse(product_ids):
 quants=e['stock.quant'].search([('product_id','=',product.id),('company_id','=',e.company.id),('location_id.usage','=','internal'),('location_id.complete_name','not ilike','scrap')])
 stock.append({'name':product.display_name,'unit':product.uom_id.name,'available':round(sum(q.quantity-q.reserved_quantity for q in quants),4)})
output={'as_of':'2026-12-07','performance_through':'2026-12-06','scope':'Main company, customer invoices posted less credit notes, AED net after discount before VAT; goods only (product.type != service); UAE-confirmed billing country only. City names merged only by case and whitespace. Mixed product quantities not summed.','periods':periods,'all_countries_net_aed':{x['label']:round(x['net'],2) for x in all_data['charts']['country']},'reactivation_candidate_definition':'Net-positive customers Sep1-Nov6 without net-positive sales Nov7-Dec6; candidates require checking actual last order, receivables and availability before outreach.','reactivation_candidates':len(cohort),'candidate_prior_net_aed':round(sum(older_customers[x]['net'] for x in cohort),2),'nov_net_positive_customers':len(nov_customers),'nov_cracker_net_positive_customers':len(cracker_customers),'nov_customers_without_positive_cracker_sales':len(nov_customers-cracker_customers),'cracker_nov':compact(cracker_nov) if cracker_nov else None,'cracker_sept_to_dec6':compact(cracker_all) if cracker_all else None,'stock_note':'Available=on hand minus reserved in internal locations excluding names containing scrap; expiry and commercial suitability not verified.','live_available_stock':stock,'undelivered_orders':r._management_undelivered({'selected':selected})}
content=json.dumps(output,ensure_ascii=False,indent=2)
a=e['ir.attachment'].create({'name':'Farolin-UAE-Growth-Goods-Evidence-20261207.txt','type':'binary','datas':base64.b64encode(content.encode()),'mimetype':'text/plain','public':False})
env.cr.commit()
print(chr(27)+'[2J'+chr(27)+'[H')
print('UAE SALES EVIDENCE READY attachment',a.id)
print('Periods:',{k:v['net_aed'] for k,v in periods.items()})
print('Reactivation candidates',len(cohort),'Cross-sell candidates',len(nov_customers-cracker_customers))
print('Private aggregate evidence; no customer/staff names, credentials or document text exported. No message sent.')
