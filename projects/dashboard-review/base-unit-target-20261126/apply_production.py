from datetime import date
import json
from odoo.addons.farolin_sales_dashboard.ai_analyzer import management_report_facts
env.cr.rollback()
assert env.cr.dbname=='farolin-odoo19-erp-28643205'
e=env(user=env.ref('base.user_admin').id,su=False,context=dict(env.context,allowed_company_ids=[env.ref('base.main_company').id]))
assert e['ir.module.module'].search([('name','=','farolin_sales_dashboard')]).installed_version=='19.0.1.2.7'
M=e['farolin.sales.carton.mapping'];T=e['farolin.sales.monthly.target'];r=e['farolin.sales.dashboard']
assert not M._fields['uom_id'].required
old=M.search([])
previous=[{'id':x.id,'product_id':x.product_id.id,'code':x.product_id.default_code,'uom_id':x.uom_id.id} for x in old]
assert len(old)==21 and all(x.uom_id for x in old)
param='farolin.sales.carton_units.before_base_fallback.20261126'
assert not e['ir.config_parameter'].get_param(param)
e['ir.config_parameter'].set_param(param,json.dumps(previous))
target_snapshot=[(x.id,x.cartons,x.amount_aed,x.amount_defined,sorted(x.product_ids.ids),str(x.month)) for x in T.search([])]
old.write({'uom_id':False})
assert M.search_count([('uom_id','!=',False)])==0
packet=r._management_targets({},date(2026,11,1),date(2026,11,25))
assert len(packet['groups'])==6 and all(x['quantity_basis']=='product_unit' and x['unmapped_product_count']==0 for x in packet['groups'])
assert [(x.id,x.cartons,x.amount_aed,x.amount_defined,sorted(x.product_ids.ids),str(x.month)) for x in T.search([])]==target_snapshot
pz=next(x for x in packet['groups'] if x['product_group']=='Farkhondeh PZ')
assert abs(pz['actual_cartons']-24846)<0.001 and abs(pz['carton_attainment_pct']-1035.25)<0.001
assert pz['target_net_aed']==10009.29
assert T.search_count([])==24
menus=e['ir.ui.menu'].search([('id','in',[e.ref('farolin_sales_dashboard.menu_monthly_targets').id,e.ref('farolin_sales_dashboard.menu_carton_units').id])])
assert set(menus.mapped('name'))=={'Monthly Product Group Targets','Product Carton Units'}
env.cr.commit()
print(chr(27)+'[2J'+chr(27)+'[H')
print('ERP APPLIED AND COMMITTED: 21 report carton units cleared; 24 monthly targets unchanged')
print('No stock, product packaging or product units modified. Old report settings retained in server rollback parameter.')
for x in packet['groups']: print(x['product_group'],x['quantity_label'],'ACTUAL',round(x['actual_cartons'],2),'GOAL',x['target_cartons'],'QTY%',round(x['carton_attainment_pct'],2) if x['carton_attainment_pct'] is not None else None,'AED GOAL',x['target_net_aed'],x['amount_estimation'].get('reason',''))
print('TARGET MENUS UNCHANGED; NO TELEGRAM SEND')
