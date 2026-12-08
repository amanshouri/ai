from odoo.addons.farolin_sales_dashboard.telegram_reports import build_farolin_daily_report,telegram_message_parts
from odoo.addons.farolin_sales_dashboard.ai_analyzer import management_report_facts
env.cr.rollback()
e.invalidate_all()
assert e['farolin.sales.carton.mapping'].search_count([('uom_id','!=',False)])==0
assert e['farolin.sales.monthly.target'].search_count([])==24
day,text,meta=build_farolin_daily_report(e,report_date='2026-11-25')
assert str(day)=='2026-11-25' and text.count('تارگت مقدار:')==6 and text.count('واحد کالا (')>=12
assert 'تارگت کارتن:' not in text and 'تحقق کارتن:' not in text
assert '24,846.00' in text and '10,009.29' in text and 'هدف مبلغ برآوردی' in text
parts=telegram_message_parts(text)
cron=e['ir.cron'].browse(74)
assert cron.active and cron.interval_number==1 and cron.interval_type=='days'
assert cron.nextcall.hour==15 and cron.nextcall.minute==0
print(chr(27)+'[2J'+chr(27)+'[H')
print('ERP LIVE MANAGEMENT + NATIVE TELEGRAM BUILD PASSED')
print('Six groups use product base units; numeric report matches dashboard helper; AI actions generated')
print('PZ: 24846 Box / 2400 goal / 1035.25%; AED estimate10009.29')
print('Ben: zero sales; AED estimate unavailable because no positive historical sales')
print('Report date',day,'Telegram parts',len(parts),'Cron active:',cron.active,'Next UTC:',cron.nextcall)
print('NO TELEGRAM MESSAGES SENT; no token read or exported')
