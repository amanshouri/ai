import hashlib,base64
from pathlib import Path
from io import BytesIO
from PIL import Image
from odoo.addons.farolin_sales_dashboard import telegram_reports as tr
from odoo.addons.farolin_sales_dashboard import telegram_images as ti
env.cr.rollback()
assert env.cr.dbname=='farolin-odoo19-erp-28643205'
e=env(user=env.ref('base.user_admin').id,su=False,context=dict(env.context,allowed_company_ids=[env.ref('base.main_company').id]))
assert e['ir.module.module'].search([('name','=','farolin_sales_dashboard')]).installed_version=='19.0.1.2.9'
assert hashlib.sha256(Path(ti.__file__).with_name('IRANSans.ttf').read_bytes()).hexdigest()=="1e4241f92cceb66e5ebbc45a77233923f512d4aaa89c9458b4703cf277dfb307"
assert 'data:font/ttf;base64,' in ti.report_font_css()
day,text,metadata=tr.build_farolin_daily_report(e,'2026-11-26')
captured={}
def capture_sender(context,report_day,summary,images=None):
 assert context.cr.dbname=='farolin-odoo19-erp-28643205'
 assert report_day==day and images and 'فروش خالص' in summary
 captured.update(day=report_day,summary=summary,images=images)
 return {'state':'dry_run','image_count':len(images)}
original_build,original_send=tr.build_farolin_daily_report,tr.send_farolin_telegram
try:
 tr.build_farolin_daily_report=lambda *args,**kwargs:(day,text,metadata)
 tr.send_farolin_telegram=capture_sender
 result=e['farolin.sales.dashboard']._cron_farolin_telegram_daily()
finally:
 tr.build_farolin_daily_report, tr.send_farolin_telegram=original_build,original_send
assert result['state']=='dry_run' and len(captured['images'])>=3
for data in captured['images']:
 image=Image.open(BytesIO(data));assert image.width==1100 and len(data)<9500000
cron=e['ir.cron'].browse(74)
assert cron.active and cron.interval_number==1 and cron.interval_type=='days'
assert cron.nextcall.hour==15 and cron.nextcall.minute==0
assert '_cron_farolin_telegram_daily' in cron.code
attachment=e['ir.attachment'].create({'name':'Farolin-IRANSans-Preview-20261126.png','type':'binary','datas':base64.b64encode(captured['images'][0]),'mimetype':'image/png','public':False})
env.cr.commit()
print(chr(27)+'[2J'+chr(27)+'[H')
print('ERP IRANSANS IMAGE CRON EXECUTION VERIFIED')
print('Installed1.2.9; bundled font SHA verified; native image generation passed')
print('Report',day,'PNG pages',len(captured['images']),'private preview attachment',attachment.id)
print('Cron74 active daily; next UTC',cron.nextcall,'=18:30 Tehran')
print('NO TELEGRAM MESSAGES SENT; sender was intercepted for this verification')
