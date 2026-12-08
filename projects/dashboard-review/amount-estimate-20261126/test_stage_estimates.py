from datetime import date
from odoo.addons.farolin_sales_dashboard.ai_analyzer import management_report_facts
env.cr.rollback()
e=env(user=env.ref('base.user_admin').id,su=False,context=dict(env.context,allowed_company_ids=[env.ref('base.main_company').id]))
T=e['farolin.sales.monthly.target'];M=e['farolin.sales.carton.mapping'];P=e['product.product'].with_context(active_test=False)
base_t=T.search_count([]);base_m=M.search_count([])
assert T.search_count([('month','=','2026-11-01')])==0
pz=P.search([('default_code','in',['999906','999909','999911','999912','999914','999916','999920'])])
royal=P.search([('default_code','in',['999934','999936','999938','999940','9999112','9999118','9999124'])])
kh=P.search([('default_code','in',['999987','999988','999989','999990','999991','999992','999993'])])
assert len(pz)==len(royal)==len(kh)==7
for p in pz:
 assert len(p.uom_ids)==1 and p.uom_ids.factor==8
 M.create({'company_id':e.company.id,'product_id':p.id,'uom_id':p.uom_ids.id})
for name,products,cartons,defined,amount in [('TEST PZ',pz,2400,False,0),('TEST Royal',royal,100,False,0),('TEST Manual',kh,300,True,50000)]:
 T.create({'company_id':e.company.id,'month':'2026-11-01','scope':'products','group_name':name,'product_ids':[(6,0,products.ids)],'cartons':cartons,'amount_defined':defined,'amount_aed':amount})
r=e['farolin.sales.dashboard'];cls=type(r);original=cls.get_dashboard;queries=[]
def fixture_dashboard(self,filters=None):
 filters=filters or {};queries.append(filters)
 if filters.get('date_from')=='2026-08-01':
  assert filters['date_to']=='2026-10-31' and filters.get('selected')=={}
  rows=[{'id':str(pz[0].id),'net':160832.54,'qty':38564}]
 else:
  rows=[{'id':str(pz[0].id),'net':106414.09,'qty':24846},{'id':str(royal[0].id),'net':4310.48,'qty':100}]
 return {'charts':{'product':rows}}
try:
 cls.get_dashboard=fixture_dashboard
 targets=r._management_targets({'selected':{}},date(2026,11,1),date(2026,11,25))
 rows={x['product_group']:x for x in targets['groups']}
 assert rows['TEST PZ']['target_net_aed']==80074.29 and rows['TEST PZ']['amount_target_status']=='estimated'
 assert round(rows['TEST PZ']['amount_attainment_pct'],2)==132.89
 assert rows['TEST Royal']['target_net_aed'] is None and rows['TEST Royal']['amount_estimation']['reason']=='missing_conversion'
 assert rows['TEST Manual']['target_net_aed']==50000 and rows['TEST Manual']['amount_target_status']=='defined'
 filtered=r._management_targets({'selected':{'product':[str(pz[0].id)]}},date(2026,11,1),date(2026,11,25))
 assert all(x['amount_attainment_pct'] is None for x in filtered['groups'])
 assert T.search([('group_name','=','TEST PZ')]).amount_defined is False
finally:
 cls.get_dashboard=original
 env.cr.rollback()
assert T.search_count([])==base_t and M.search_count([])==base_m
print(chr(27)+'[2J'+chr(27)+'[H')
print('TEST3 ESTIMATED AMOUNT INTEGRATION PASSED')
print('PZ estimate80074.29 / attainment132.89% / Aug-Oct weighted basis')
print('Approved amount preserved; missing conversions refused; filters do not change goal')
print('All temporary target and carton records rolled back')
