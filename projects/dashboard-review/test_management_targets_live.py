from datetime import date
from odoo.exceptions import ValidationError
assert 'test3' in env.cr.dbname
admin=env(user=env.ref('base.user_admin').id,su=False,context=dict(env.context,allowed_company_ids=[env.ref('base.main_company').id]))
report=admin['farolin.sales.dashboard']
f={'date_from':'2026-01-01','date_to':'2026-10-24'}
data=report.get_dashboard({**f,'date_from':'2026-10-01'})
product=admin['product.product'].browse(next(int(row['id']) for row in data['charts']['product'] if row['id']!='0' and row['qty']>0 and admin['product.product'].browse(int(row['id'])).type!='service'))
target=admin['farolin.sales.monthly.target'].create({'month':'2026-10-01','category_id':product.categ_id.id,'amount_aed':10000,'cartons':100,'company_id':admin.company.id})
packet=report._management_payload(f)
g=next(g for g in packet['monthly_targets']['groups'] if g['product_group']==product.categ_id.display_name)
assert g['amount_attainment_pct'] is not None
assert g['actual_cartons'] is None and g['unmapped_product_count']>0
print('TARGET REAL ACTUAL',g['actual_net_aed'],'ATTAINMENT',g['amount_attainment_pct'])
for values in [{'month':'2026-10-15','category_id':product.categ_id.id,'amount_aed':1,'cartons':1}, {'month':'2026-09-01','category_id':product.categ_id.id,'amount_aed':-1,'cartons':1}]:
 try:
  with env.cr.savepoint():
   admin['farolin.sales.monthly.target'].create(values)
  raise AssertionError('Invalid target accepted')
 except ValidationError:
  pass
print('INVALID DATE AND NEGATIVE TARGET REJECTED')
children=admin['product.category'].search([('id','child_of',product.categ_id.id)])
rows={int(row['id']):row for row in data['charts']['product'] if row['id']!='0'}
products=admin['product.product'].browse(list(rows)).filtered(lambda p:p.categ_id in children and p.type!='service' and rows[p.id]['qty'])
expected=0
for prod in products:
 unit=admin['uom.uom'].create({'name':'TEST ONLY carton 12 - rollback','relative_uom_id':prod.uom_id.id,'relative_factor':12})
 admin['farolin.sales.carton.mapping'].create({'product_id':prod.id,'uom_id':unit.id,'company_id':admin.company.id})
 expected+=rows[prod.id]['qty']/12
packet=report._management_payload(f)
g=next(g for g in packet['monthly_targets']['groups'] if g['product_group']==product.categ_id.display_name)
assert abs(g['actual_cartons']-expected)<.0001,(g,expected)
assert abs(g['carton_attainment_pct']-expected)<.0001
print('CARTON FACTOR 12 VERIFIED',expected)
filtered=report._management_payload({**f,'selected':{'product':[str(product.id)]}})['monthly_targets']['groups'][0]
assert filtered['amount_attainment_pct'] is None
print('FILTER SCOPE WITHHOLDS FULL TARGET ATTAINMENT')
target.write({'amount_aed':0,'cartons':0})
zero=report._management_payload(f)['monthly_targets']['groups'][0]
assert zero['amount_attainment_pct'] is None and zero['carton_attainment_pct'] is None
print('ZERO TARGET NO DIVISION')
print('MENUS',admin.ref('farolin_sales_dashboard.menu_monthly_targets').complete_name,admin.ref('farolin_sales_dashboard.menu_carton_units').complete_name)
env.cr.rollback()
print('ALL TEST TARGETS, CARTON MAPPINGS AND UNITS ROLLED BACK')
