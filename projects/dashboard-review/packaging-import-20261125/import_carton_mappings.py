from datetime import date
PLAN=[('999906',8,'Bx8 Box'),('999909',8,'Bx8 Box'),('999911',8,'Bx8 Box'),('999912',8,'Bx8 Box'),('999914',8,'Bx8 Box'),('999916',8,'Bx8 Box'),('999920',8,'Bx8 Box'),('999934',12,'Bx12 Box'),('999936',12,'Bx12 Box'),('999938',12,'Bx12 Box'),('999940',12,'Bx12 Box'),('9999112',12,'Ux12 Box'),('9999124',12,'Ux12 Box')]
def apply_carton_mappings(commit=False):
 assert env.cr.dbname=='farolin-odoo19-erp-28643205' if commit else env.cr.dbname.startswith('farolin-odoo19-test3-')
 env.cr.rollback()
 company=env.ref('base.main_company')
 e=env(user=env.ref('base.user_admin').id,su=False,context=dict(env.context,allowed_company_ids=[company.id]))
 M=e['farolin.sales.carton.mapping']
 P=e['product.product'].with_context(active_test=False)
 baseline=M.search_count([])
 validated=[]
 for code,factor,name in PLAN:
  p=P.search([('default_code','=',code)])
  assert len(p)==1,(code,p.ids)
  assert len(p.uom_ids)==1,(code,p.uom_ids.mapped('name'))
  u=p.uom_ids
  assert u.name==name and p.uom_id.factor==1 and u.factor==factor,(code,u.name,u.factor)
  assert abs(p.uom_id._compute_quantity(factor*2,u,round=False)-2)<1e-8
  assert abs(p.uom_id._compute_quantity(-factor*2,u,round=False)+2)<1e-8
  old=M.search([('company_id','=',company.id),('product_id','=',p.id)])
  assert len(old)<=1 and (not old or old.uom_id==u),('EXISTING_CONFLICT',code)
  validated.append((p,u,factor,old))
 with env.cr.savepoint():
  for p,u,factor,old in validated:
   if not old:
    M.create({'company_id':company.id,'product_id':p.id,'uom_id':u.id})
  assert M.search_count([('company_id','=',company.id),('product_id','in',[p.id for p,_,_,_ in validated])])==13
  if not commit:
   T=e['farolin.sales.monthly.target']
   assert T.search_count([('company_id','=',company.id),('month','=','2026-11-01')])==0
   T.create({'company_id':company.id,'month':'2026-11-01','scope':'products','group_name':'TEST packaging conversion','product_ids':[(6,0,[p.id for p,_,_,_ in validated])],'amount_defined':False,'amount_aed':0,'cartons':100})
   report=e['farolin.sales.dashboard']
   filters={'date_from':'2026-11-01','date_to':'2026-11-24','selected':{}}
   actual=report.get_dashboard(filters)
   quantities={int(r['id']):r['qty'] for r in actual['charts']['product'] if r['id']!='0'}
   expected=sum(quantities.get(p.id,0)/factor for p,_,factor,_ in validated)
   payload=report._management_targets(filters,date(2026,11,1),date(2026,11,24))
   g=payload['groups'][0]
   assert g['unmapped_product_count']==0 and abs(g['actual_cartons']-expected)<1e-6
   print('LIVE_CARTON_TOTAL_VERIFIED',round(expected,6))
  result=[{'code':p.default_code,'packaging':u.name,'base_unit':p.uom_id.name,'units_per_carton':factor} for p,u,factor,_ in validated]
 if commit:
  report=e['farolin.sales.dashboard']
  filters={'date_from':'2026-11-01','date_to':'2026-11-24','selected':{}}
  actual=report.get_dashboard(filters)
  quantities={int(r['id']):r['qty'] for r in actual['charts']['product'] if r['id']!='0'}
  pz_codes={code for code,factor,name in PLAN if factor==8}
  expected=sum(quantities.get(p.id,0)/factor for p,u,factor,old in validated if p.default_code in pz_codes)
  payload=report._management_targets(filters,date(2026,11,1),date(2026,11,24))
  pz=[g for g in payload['groups'] if g['product_group']=='Farkhondeh PZ']
  assert len(pz)==1 and pz[0]['unmapped_product_count']==0 and abs(pz[0]['actual_cartons']-expected)<1e-6
  assert pz[0]['target_cartons']==2400
  print('ERP_PZ_ACTUAL_CARTONS',expected,'ATTAINMENT',pz[0]['carton_attainment_pct'])
  env.cr.commit()
 else:
  env.cr.rollback()
  assert M.search_count([])==baseline
 print('COMMITTED' if commit else 'TEST_PASSED_ROLLED_BACK',len(result),'carton mappings')
 return result
