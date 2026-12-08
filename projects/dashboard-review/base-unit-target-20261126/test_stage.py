from datetime import date
from odoo.addons.farolin_sales_dashboard.ai_analyzer import management_report_facts
env.cr.rollback()
assert 'test3' in env.cr.dbname
e=env(user=env.ref('base.user_admin').id,su=False,context=dict(env.context,allowed_company_ids=[env.ref('base.main_company').id]))
T=e['farolin.sales.monthly.target'];M=e['farolin.sales.carton.mapping'];P=e['product.product'].with_context(active_test=False)
before=(T.search_count([]),M.search_count([]))
assert T.search_count([('month','=','2026-11-01')])==0
p=P.search([('default_code','=','999906')]);q=P.search([('default_code','=','999909')]);assert len(p)==len(q)==1
blank=M.create({'product_id':p.id,'company_id':e.company.id})
t=T.create({'month':'2026-11-01','scope':'products','group_name':'TEST BASE FALLBACK','product_ids':[(6,0,(p|q).ids)],'cartons':100,'amount_defined':False,'amount_aed':0})
r=e['farolin.sales.dashboard'];cls=type(r);original=cls.get_dashboard
def fixture(self,filters=None):
 history=(filters or {}).get('date_from')=='2026-08-01'
 return {'charts':{'product':[{'id':str(p.id),'net':800 if history else 400,'qty':80 if history else 40},{'id':str(q.id),'net':200 if history else 100,'qty':20 if history else 10}]}}
try:
 cls.get_dashboard=fixture
 a=r._management_targets({},date(2026,11,1),date(2026,11,25))['groups'][0]
 assert a['quantity_basis']=='product_unit' and a['actual_cartons']==50 and a['carton_attainment_pct']==50
 assert a['target_net_aed']==1000 and a['amount_attainment_pct']==50
 assert a['unmapped_product_count']==0
 u=p.uom_ids.filtered(lambda x:abs(p.uom_id._compute_quantity(8,x,round=False)-1)<1e-8);assert len(u)==1
 blank.write({'uom_id':u.id})
 b=r._management_targets({},date(2026,11,1),date(2026,11,25))['groups'][0]
 assert b['quantity_basis']=='mixed' and b['actual_cartons']==15 and b['carton_attainment_pct']==15
 assert round(b['target_net_aed'],2)==3333.33
 M.create({'product_id':q.id,'company_id':e.company.id,'uom_id':u.id})
 c=r._management_targets({},date(2026,11,1),date(2026,11,25))['groups'][0]
 assert c['quantity_basis']=='cartons' and c['actual_cartons']==6.25 and c['target_net_aed']==8000
 blank.write({'uom_id':False})
 d=r._management_targets({'selected':{'product':[str(p.id)]}},date(2026,11,1),date(2026,11,25))['groups'][0]
 assert d['amount_attainment_pct'] is None and d['carton_attainment_pct'] is None
 t.write({'amount_defined':True,'amount_aed':777})
 assert r._management_targets({},date(2026,11,1),date(2026,11,25))['groups'][0]['target_net_aed']==777
 print('PASS: blank and missing mapping use base unit; filled mapping converts; mixed labels; amount weighted basis; approved target precedence; filtered attainment withheld')
finally:
 cls.get_dashboard=original
 env.cr.rollback()
assert (T.search_count([]),M.search_count([]))==before
print('TEST3 ALL SIX SCENARIOS PASSED; FIXTURES ROLLED BACK')
