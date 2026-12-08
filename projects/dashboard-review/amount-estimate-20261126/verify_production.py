import hashlib,json
from pathlib import Path
for n,d in json.loads("{\"ai_analyzer.py\":\"03f9c405091f4616e7db3f9c55453e89a4fa00951a9a15e8f22891ac7d724275\",\"__manifest__.py\":\"3def61934b7a401a45e37b57be97de1374c781207a9df8bd0ec7e972a9c33e33\",\"test_management_comparisons.py\":\"bf082c480238d06c252eddae82b6735bd019af883e7ee38b6f1068626f2ffe96\",\"telegram_reports.py\":\"83e0d2ec5a3e44f1b1b750448cf355a317b20a10f90d654ebcbd495a783ce35e\"}").items():
 assert hashlib.sha256((Path('/home/odoo/src/user/farolin_sales_dashboard')/n).read_bytes()).hexdigest()==d,n
m=env['ir.module.module'].search([('name','=','farolin_sales_dashboard')])
assert m.state=='installed' and m.installed_version=='19.0.1.2.6'
from odoo.addons.farolin_sales_dashboard.telegram_reports import build_farolin_daily_report,telegram_message_parts
e=env(user=env.ref('base.user_admin').id,su=False,context=dict(env.context,allowed_company_ids=[env.ref('base.main_company').id]))
report=e['farolin.sales.dashboard']
packet=report._management_payload({'date_from':'2026-11-01','date_to':'2026-11-25'})
groups=packet['monthly_targets']['groups']
pz=next(r for r in groups if r['product_group']=='Farkhondeh PZ')
assert pz['target_net_aed']==80074.29 and pz['amount_target_status']=='estimated'
assert round(pz['amount_attainment_pct'],2)==132.89
assert pz['amount_estimation']['from']=='2026-08-01' and pz['amount_estimation']['to']=='2026-10-31'
assert all(r['target_net_aed'] is None for r in groups if r['product_group']!='Farkhondeh PZ')
T=e['farolin.sales.monthly.target'].search([('month','=','2026-11-01')])
assert len(T)==6 and all(not r.amount_defined and not r.amount_aed for r in T)
day,text,metadata=build_farolin_daily_report(e,'2026-11-25')
assert 'هدف مبلغ برآوردی: 80,074.29 AED' in text
assert 'هدف مبلغ برآوردی با مبنای تاریخی' in text
assert 'تحقق نسبت به برآورد: 132.89٪' in text and 'هدف مبلغ مصوب نیست' in text
assert 'پیشنهاد AI قابل اعتبارسنجی نبود' not in text
assert text.count('تارگت کارتن:')==6 and ''.join(telegram_message_parts(text))==text
print(chr(27)+'[2J'+chr(27)+'[H')
print('ERP HISTORICAL ESTIMATE + NATIVE REPORT VERIFIED',m.installed_version)
print('PZ_ESTIMATED_AED_TARGET',pz['target_net_aed'],'ATTAINMENT_PCT',pz['amount_attainment_pct'])
print('BASIS',pz['amount_estimation'])
print('APPROVED_TARGET_RECORDS_UNCHANGED; NO TELEGRAM MESSAGE SENT')
print('TELEGRAM_PARTS',len(telegram_message_parts(text)))
print(text.split('۲)')[0])
print('CRON',env['ir.cron'].browse(74).active,env['ir.cron'].browse(74).nextcall)
