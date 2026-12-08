from odoo.addons.farolin_sales_dashboard.telegram_reports import build_farolin_daily_report,send_farolin_telegram
from odoo.addons.farolin_sales_dashboard.telegram_images import report_image_pages,render_report_images
from PIL import Image
from io import BytesIO
assert 'test3' in env.cr.dbname
e=env(user=env.ref('base.user_admin').id,su=False,context=dict(env.context,allowed_company_ids=[env.ref('base.main_company').id]))
assert e['ir.module.module'].search([('name','=','farolin_sales_dashboard')]).installed_version=='19.0.1.2.8'
day,text,metadata=build_farolin_daily_report(e,'2026-11-26',allow_staging_preview=True)
assert metadata['report_payload']['current_period']['to']=='2026-11-26'
images=render_report_images(report_image_pages(metadata['report_payload'],metadata['actions'],metadata['company']))
assert len(images)>=3
for image in images:
 im=Image.open(BytesIO(image));assert im.width==1100 and len(image)<9500000
try:
 send_farolin_telegram(e,day,'test',images=images)
 raise AssertionError('Staging must never send')
except RuntimeError as exc:
 assert str(exc)=='Production database identity mismatch; nothing sent.'
from odoo.addons.farolin_sales_dashboard.telegram_reports import FarolinTelegramScheduledReports
assert FarolinTelegramScheduledReports._cron_farolin_telegram_daily(e['farolin.sales.dashboard']) is False
print(chr(27)+'[2J'+chr(27)+'[H')
print('TEST3 NATIVE IMAGE PIPELINE PASSED')
print('Version1.2.8; real dashboard payload and AI actions; pages:',len(images))
print('PNG widths1100, sizes below9.5MB; stage sender and cron blocked before network')
print('NO TELEGRAM SEND')
