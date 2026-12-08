import json
from datetime import date
from odoo.exceptions import ValidationError
PLAN=json.loads("[{\"name\":\"Farkhondeh PZ\",\"cartons\":2400,\"codes\":[\"999906\",\"999909\",\"999911\",\"999912\",\"999914\",\"999916\",\"999920\"],\"source\":\"Sheet1!B3:C9\"},{\"name\":\"Farkhondeh and Bika KH\",\"cartons\":300,\"codes\":[\"999988\",\"999987\",\"999989\",\"999990\",\"999991\",\"999992\",\"999993\"],\"source\":\"Sheet1!B10:C16\"},{\"name\":\"Royal JOY Tart\",\"cartons\":100,\"codes\":[\"999936\",\"999940\",\"999938\",\"999934\",\"9999112\",\"9999118\",\"9999124\"],\"source\":\"Sheet1!B17:C23\"},{\"name\":\"Meet Joy Dessert Cake\",\"cartons\":450,\"codes\":[\"9999162\",\"9999163\",\"9999164\"],\"source\":\"Sheet1!B24:C26\"},{\"name\":\"Fun Of Day Mini Cracker\",\"cartons\":500,\"codes\":[\"999983\",\"999979\"],\"source\":\"Sheet1!B27:C28\"},{\"name\":\"Ben Croissant\",\"cartons\":500,\"codes\":[\"9999165\"],\"source\":\"Sheet1!B29:C29\"}]")
MONTHS=['2026-11-01','2026-12-01','2027-01-01','2027-02-01']
SOURCE='xlsx:33b4535f0cc2e01feba7989a1ff6018c3b2604221c5730a980eab5a26cdbb871'
def import_targets(commit=False):
 assert env.cr.dbname == 'farolin-odoo19-erp-28643205' if commit else env.cr.dbname.startswith('farolin-odoo19-test3-')
 company=env.ref('base.main_company')
 e=env(user=env.ref('base.user_admin').id,su=False,context=dict(env.context,allowed_company_ids=[company.id]))
 T=e['farolin.sales.monthly.target']
 P=e['product.product'].with_context(active_test=False)
 resolved=[]
 for index,group in enumerate(PLAN):
  ids=[]
  for code in group['codes']:
   p=P.search([('default_code','=',code)])
   assert len(p)==1, ('AMBIGUOUS_PRODUCT',code,p.ids)
   ids.append(p.id)
  resolved.append((index,group,ids))
 assert len(set(i for _,_,ids in resolved for i in ids))==27
 with env.cr.savepoint():
  selected=T.browse()
  for month in MONTHS:
   for index,group,ids in resolved:
    ref=SOURCE+':group'+str(index+1)+':'+group['source']
    existing=T.search([('company_id','=',company.id),('month','=',month),('source_reference','=',ref)])
    assert len(existing)<=1
    if existing:
     assert existing.scope=='products' and set(existing.product_ids.ids)==set(ids)
     assert existing.cartons==group['cartons'] and not existing.amount_defined and not existing.amount_aed
     record=existing
    else:
     record=T.create({'company_id':company.id,'month':month,'scope':'products','group_name':group['name'],'product_ids':[(6,0,ids)],'amount_defined':False,'amount_aed':0,'cartons':group['cartons'],'source_reference':ref})
    selected |= record
  assert len(selected)==24
  for month in MONTHS:
   rows=selected.filtered(lambda r:str(r.month)==month)
   assert len(rows)==6 and sum(rows.mapped('cartons'))==4250
   assert all(not r.amount_defined and not r.amount_aed for r in rows)
   print('VERIFIED_MONTH',month,'groups',len(rows),'cartons',sum(rows.mapped('cartons')),'AED_targets','undefined')
  report=e['farolin.sales.dashboard']
  payload=report._management_targets({'selected':{}},date(2026,11,1),date(2026,11,24))
  assert len(payload['groups'])==6
  assert sum(g['target_cartons'] for g in payload['groups'])==4250
  assert all(g['target_net_aed'] is None and g['amount_attainment_pct'] is None for g in payload['groups'])
  print('ANALYSIS_TARGETS_VERIFIED',len(payload['groups']))
  if not commit:
   first=selected[0]
   bad=[dict(scope='products',group_name='Overlap test',product_ids=[(6,0,first.product_ids.ids)],category_id=False),dict(month='2026-11-02'),dict(amount_aed=1,amount_defined=False)]
   for changes in bad:
    try:
     with env.cr.savepoint():
      first.copy(changes)
    except ValidationError:
     print('CONSTRAINT_REJECTED',list(changes)[0])
    else:
     raise AssertionError('Expected ValidationError')
  result=[{'id':r.id,'month':str(r.month),'name':r.name,'cartons':r.cartons,'codes':r.product_ids.mapped('default_code')} for r in selected]
 if commit:
  env.cr.commit()
  print('IMPORT_COMMITTED',len(result))
 else:
  env.cr.rollback()
  print('TEST_ROLLED_BACK')
 return result
