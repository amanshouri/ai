import hashlib,json
from pathlib import Path
for n,d in json.loads("{\"ai_analyzer.py\":\"9132afc1c88d351f5d0fdcbb3c8b10f1b135089e176ddaae69a712698766102a\",\"__manifest__.py\":\"693d55769f09df2ba4a8e026dddeb9c6aaf0fde8b905a796dbb6f615cd2724c5\",\"test_management_comparisons.py\":\"bb39016412488085a797de034479951c326222146b5e86409f42d26ac80741ef\"}").items():
 assert hashlib.sha256((Path('/home/odoo/src/user/farolin_sales_dashboard')/n).read_bytes()).hexdigest()==d,n
m=env['ir.module.module'].search([('name','=','farolin_sales_dashboard')])
assert m.state=='installed' and m.installed_version=='19.0.1.2.5'
from odoo.addons.farolin_sales_dashboard.telegram_reports import build_farolin_daily_report,telegram_message_parts
from odoo.addons.farolin_sales_dashboard.ai_analyzer import management_report_facts
e=env(user=env.ref('base.user_admin').id,su=False,context=dict(env.context,allowed_company_ids=[env.ref('base.main_company').id]))
day,text,metadata=build_farolin_daily_report(e,'2026-11-25')
packet=e['farolin.sales.dashboard']._management_payload(metadata['filters'])
assert management_report_facts(packet) in text
assert text.count('تارگت کارتن:')==6
for target in [2400,300,100,450,500]:
 assert 'تارگت کارتن: '+format(target,',.2f')+' کارتن' in text
assert 'پیشنهاد AI قابل اعتبارسنجی نبود' not in text
assert ''.join(telegram_message_parts(text))==text
print(chr(27)+'[2J'+chr(27)+'[H')
print('ERP NATIVE REPORT + LIVE OPENAI VERIFIED',m.installed_version)
print('SIX TARGETS PRESENT; '+str(len(telegram_message_parts(text)))+' TELEGRAM PARTS; NO MESSAGE SENT')
print(text.split('۲)')[0])
cron=env['ir.cron'].browse(74)
print('CRON',cron.active,cron.nextcall,cron.failure_count)
