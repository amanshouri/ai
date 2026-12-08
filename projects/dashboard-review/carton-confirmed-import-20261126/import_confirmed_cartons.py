import json
PLAN=json.loads("[{\"code\":\"999987\",\"base_unit\":\"Box\",\"quantity\":6},{\"code\":\"999988\",\"base_unit\":\"Box\",\"quantity\":6},{\"code\":\"999989\",\"base_unit\":\"Box\",\"quantity\":6},{\"code\":\"999990\",\"base_unit\":\"Box\",\"quantity\":6},{\"code\":\"999991\",\"base_unit\":\"Box\",\"quantity\":6},{\"code\":\"999992\",\"base_unit\":\"Box\",\"quantity\":6},{\"code\":\"999993\",\"base_unit\":\"Box\",\"quantity\":6},{\"code\":\"999979\",\"base_unit\":\"Units\",\"quantity\":6}]")
def apply_confirmed_cartons(commit=False):
 assert env.cr.dbname=='farolin-odoo19-erp-28643205' if commit else env.cr.dbname.startswith('farolin-odoo19-test3-')
 env.cr.rollback()
 company=env.ref('base.main_company')
 e=env(user=env.ref('base.user_admin').id,su=False,context=dict(env.context,allowed_company_ids=[company.id]))
 M=e['farolin.sales.carton.mapping'];P=e['product.product'].with_context(active_test=False);U=e['uom.uom']
 baseline={r.id:(r.product_id.id,r.uom_id.id) for r in M.search([('company_id','=',company.id)])}
 resolved=[]
 for row in PLAN:
  p=P.search([('default_code','=',row['code'])])
  assert len(p)==1 and p.uom_id.name==row['base_unit'],row['code']
  options=p.uom_ids.filtered(lambda u:u.relative_uom_id==p.uom_id and u.relative_factor==row['quantity'])
  if not options:
   options=U.search([('relative_uom_id','=',p.uom_id.id),('relative_factor','=',row['quantity'])],order='id')
  assert options,('NO_MATCHING_UNIT',row['code'])
  unit=options.sorted('id')[0]
  for qty,expected in [(row['quantity'],1),(row['quantity']*2,2),(-row['quantity'],-1),(row['quantity']/2,0.5)]:
   assert abs(p.uom_id._compute_quantity(qty,unit,round=False)-expected)<1e-9
  old=M.search([('company_id','=',company.id),('product_id','=',p.id)])
  assert len(old)<=1 and (not old or old.uom_id==unit),('EXISTING_CONFLICT',row['code'])
  resolved.append((row,p,unit,old))
 with env.cr.savepoint():
  for row,p,unit,old in resolved:
   if not old:
    M.create({'company_id':company.id,'product_id':p.id,'uom_id':unit.id})
  for row,p,unit,old in resolved:
   actual=M.search([('company_id','=',company.id),('product_id','=',p.id)])
   assert len(actual)==1 and actual.uom_id==unit
  assert all((M.browse(rid).product_id.id,M.browse(rid).uom_id.id)==old for rid,old in baseline.items())
  result=[{'code':p.default_code,'base_unit':p.uom_id.name,'units_per_carton':row['quantity'],'carton_unit':unit.name,'unit_id':unit.id} for row,p,unit,old in resolved]
 if commit:
  env.cr.commit()
 else:
  env.cr.rollback()
  assert {r.id:(r.product_id.id,r.uom_id.id) for r in M.search([('company_id','=',company.id)])}==baseline
 print(chr(27)+'[2J'+chr(27)+'[H')
 print('COMMITTED' if commit else 'TEST_PASSED_ROLLED_BACK',len(result),'confirmed mappings')
 for row in result:
  print(json.dumps(row,ensure_ascii=False))
 print('TOTAL_COMPANY_MAPPINGS',M.search_count([('company_id','=',company.id)]))
 return result
