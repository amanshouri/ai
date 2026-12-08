import inspect,json
from datetime import datetime,timezone
from zoneinfo import ZoneInfo
from odoo.addons.farolin_sales_dashboard import telegram_reports as tr
from odoo.addons.farolin_sales_dashboard import telegram_images as ti
env.cr.rollback()
assert env.cr.dbname=='farolin-odoo19-erp-28643205'
e=env(user=env.ref('base.user_admin').id,su=False,context=dict(env.context,allowed_company_ids=[env.ref('base.main_company').id]))
e.invalidate_all()
cron=e['ir.cron'].browse(74).exists()
assert cron and cron.active and cron.interval_number==1 and cron.interval_type=='days'
assert cron.user_id.id==e.ref('base.user_admin').id
assert '_cron_farolin_telegram_daily' in cron.code
local_next=cron.nextcall.replace(tzinfo=timezone.utc).astimezone(ZoneInfo('Asia/Tehran'))
assert (local_next.hour,local_next.minute)==(18,30)
source=inspect.getsource(tr.FarolinTelegramScheduledReports._cron_farolin_telegram_daily)
assert 'render_report_images' in source and 'images=images' in source
assert 'font-family:FarolinIRANSans' in ti.report_font_css()
assert e['ir.module.module'].search([('name','=','farolin_sales_dashboard')]).installed_version=='19.0.1.2.9'
params=e['ir.config_parameter']
assert params.get_param('farolin.telegram.chat_id')==tr.EXPECTED_CHAT
receipt=json.loads(params.get_param('farolin.telegram.delivery.%s.2026-11-26-iransans-photo-test-2026-11-27'%e.company.id))
assert receipt['state']=='sent' and receipt['format']=='images' and receipt['image_count']==3
normal_key='farolin.telegram.delivery.%s.2026-11-26'%e.company.id
assert not params.search_count([('key','=',normal_key)])
failures=cron.failure_count if 'failure_count' in cron._fields else None
assert failures in (0,None)
print(chr(27)+'[2J'+chr(27)+'[H')
print('NATIVE ODOO DAILY SCHEDULE VERIFIED')
print('Cron74 active / daily / admin service user / failures:',failures)
print('Next Tehran:',local_next.isoformat(),'UTC:',cron.nextcall)
print('Installed1.2.9 / PNG table report + IRANSans embedded / correct Farolin group')
print('Confirmed manual images delivery does not consume normal daily ledger')
print('Runs inside Odoo cron workers; no Codex or browser session dependency')
print('READ ONLY CHECK; NO REPORT SENT')
