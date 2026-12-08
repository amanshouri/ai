import json,inspect
from datetime import datetime,timedelta,timezone
from zoneinfo import ZoneInfo
from odoo.addons.farolin_sales_dashboard import telegram_reports as tr
from odoo.addons.farolin_sales_dashboard import telegram_images as ti
env.cr.rollback()
assert env.cr.dbname=='farolin-odoo19-erp-28643205'
e=env(user=env.ref('base.user_admin').id,su=False,context=dict(env.context,allowed_company_ids=[env.ref('base.main_company').id]))
assert e['ir.module.module'].search([('name','=','farolin_sales_dashboard')]).installed_version=='19.0.1.2.10'
assert tr.EXPECTED_CHAT=='-5513063653' and tr.EXPECTED_TITLE=='Farolin Reports (AI)'
cron=e['ir.cron'].browse(74);params=e['ir.config_parameter']
assert not cron.active
assert params.get_param('farolin.telegram.destination_switch.20261207')
params.set_param('farolin.telegram.chat_id',tr.EXPECTED_CHAT)
env.cr.commit()
assert params.get_param('farolin.telegram.chat_id')!='-4865456264'
html='<!doctype html><html lang="fa" dir="rtl"><meta charset="utf-8"><style>'+ti.report_font_css()+'body{margin:0;width:1100px;background:#edf1f5;font-family:FarolinIRANSans;direction:rtl;color:#17283b}.card{padding:65px;min-height:520px;border-top:12px solid #80334b}h1{font-size:44px}p{font-size:30px;line-height:2}.group{direction:ltr;font-size:38px;color:#80334b}</style><body><div class="card"><h1>گروه دریافت گزارش فارولین تأیید شد</h1><p class="group">Farolin Reports (AI)</p><p>گزارش روزانه ساعت ۱۸:۳۰ تهران<br>جدول‌های تصویری با فونت ایران‌سنس<br>ارسال مستقیم از سرور اودو</p></div></body></html>'
images=ti.render_report_images([html])
message='اتصال گزارش روزانه فارولین به این گروه تأیید شد. از این پس گزارش‌ها هر روز ساعت ۱۸:۳۰ تهران، با جدول‌های تصویری و فونت ایران‌سنس، مستقیم از سرور اودو به همین گروه ارسال می‌شوند. ارسال به گروه قبلی متوقف شده است.'
receipt=tr.send_farolin_telegram(e,'destination-switch-2026-12-07-farolin-reports-ai',message,images=images)
assert receipt['state']=='sent' and receipt['chat_id']==tr.EXPECTED_CHAT
now=datetime.now(ZoneInfo('Asia/Tehran'))
next_local=now.replace(hour=18,minute=30,second=0,microsecond=0)
if next_local<=now: next_local+=timedelta(days=1)
next_utc=next_local.astimezone(timezone.utc).replace(tzinfo=None)
cron.write({'active':True,'interval_number':1,'interval_type':'days','nextcall':next_utc})
env.cr.commit()
e.invalidate_all()
assert cron.active and cron.nextcall==next_utc
assert '_cron_farolin_telegram_daily' in cron.code
source=inspect.getsource(tr.FarolinTelegramScheduledReports._cron_farolin_telegram_daily)
assert 'images=images' in source and 'render_report_images' in source
assert 'font-family:FarolinIRANSans' in ti.report_font_css()
assert params.get_param('farolin.telegram.chat_id')==tr.EXPECTED_CHAT
print(chr(27)+'[2J'+chr(27)+'[H')
print('NEW TELEGRAM DESTINATION ACTIVATED AND VERIFIED')
print('Group:',tr.EXPECTED_TITLE,'ID:',tr.EXPECTED_CHAT)
print('Confirmation delivery:',receipt['state'],'messages:',receipt['message_ids'],'photos:',receipt['image_count'])
print('Cron74 active daily; next Tehran:',next_local.isoformat(),'next UTC:',cron.nextcall)
print('IRANSans image pipeline preserved; old group is excluded by code and config')
print('Bot credentials remain only on Odoo. No financial report sent during connection test.')
