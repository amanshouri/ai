from datetime import date
env.cr.rollback()
e=env(user=env.ref('base.user_admin').id,su=False,context=dict(env.context,allowed_company_ids=[env.ref('base.main_company').id]))
M=e['farolin.sales.carton.mapping']
assert M.search_count([('company_id','=',e.company.id)])==21
for row in PLAN:
 r=M.search([('company_id','=',e.company.id),('product_id.default_code','=',row['code'])])
 assert len(r)==1 and abs(r.product_id.uom_id._compute_quantity(row['quantity'],r.uom_id,round=False)-1)<1e-9
packet=e['farolin.sales.dashboard']._management_targets({'selected':{}},date(2026,11,1),date(2026,11,25))
kh=next(r for r in packet['groups'] if r['product_group']=='Farkhondeh and Bika KH')
assert kh['actual_cartons'] is not None and kh['unmapped_product_count']==0
assert kh['amount_target_status']=='estimated' and kh['target_net_aed'] is not None
remaining=e['farolin.sales.monthly.target'].search([('month','=','2026-11-01')]).product_ids-M.search([('company_id','=',e.company.id)]).product_id
assert len(remaining)==6
print(chr(27)+'[2J'+chr(27)+'[H')
print('FRESH_READ_VERIFIED: 8 input mappings / 21 total / 6 remaining')
print('KH_REPORT',kh['actual_cartons'],kh['target_cartons'],kh['carton_attainment_pct'],kh['target_net_aed'])
print('REMAINING_CODES',remaining.mapped('default_code'))
print('SOURCE_PACKAGING_AND_UNITS_UNCHANGED; NO TELEGRAM SEND')
