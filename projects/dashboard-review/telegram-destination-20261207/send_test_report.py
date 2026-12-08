import json,hashlib
from odoo.addons.farolin_sales_dashboard import telegram_reports as tr
from odoo.addons.farolin_sales_dashboard import telegram_images as ti
env.cr.rollback()
assert env.cr.dbname=='farolin-odoo19-erp-28643205'
e=env(user=env.ref('base.user_admin').id,su=False,context=dict(env.context,allowed_company_ids=[env.ref('base.main_company').id]))
assert tr.EXPECTED_CHAT=='-5513063653' and tr.EXPECTED_TITLE=='Farolin Reports (AI)'
assert e['ir.config_parameter'].get_param('farolin.telegram.chat_id')==tr.EXPECTED_CHAT
cron=e['ir.cron'].browse(74);schedule_before=(cron.active,cron.nextcall)
assert cron.active
assert 'font-family:FarolinIRANSans' in ti.report_font_css()
day,text,metadata=tr.build_farolin_daily_report(e)
images=ti.render_report_images(ti.report_image_pages(metadata['report_payload'],metadata['actions'],metadata['company']))
total=metadata['report_payload']['total_comparison']
change=f"{total['change_pct']:+.2f}%" if total['change_pct'] is not None else 'مبنای صفر یا منفی؛ درصد نامعتبر'
summary=chr(10).join(['📊 گزارش مدیریتی فروش فارولین — ارسال آزمایشی','📅 عملکرد ماه تا پایان '+day,'فروش خالص: '+f"{total['current_net_aed']:,.2f}"+' AED','تغییر نسبت به دوره مشابه: '+change,'','🎯 اقدامات پیشنهادی',metadata['actions'],'','جدول‌ها در تصاویر بالا با فونت ایران‌سنس؛ هدف مبلغ برآوردی جدا از هدف مصوب است. پیشنهادها خودکار اجرا نمی‌شوند.','https://farolin-odoo19.odoo.com/odoo/action-1448'])
receipt=tr.send_farolin_telegram(e,day+'-new-group-report-test-2026-12-07',summary,images=images)
assert receipt['state']=='sent' and receipt['chat_id']==tr.EXPECTED_CHAT and receipt['format']=='images'
assert receipt['image_count']==len(images) and len(receipt['message_ids'])==receipt['part_count']
assert receipt['sha256']==hashlib.sha256(summary.encode('utf-8')).hexdigest()
e.invalidate_all()
assert (cron.active,cron.nextcall)==schedule_before
print(chr(27)+'[2J'+chr(27)+'[H')
print('TEST REPORT DELIVERED TO FAROLIN REPORTS AI')
print('Performance month to',day)
print(json.dumps({k:receipt[k] for k in ['state','chat_id','image_count','part_count','message_ids','sent_at']},ensure_ascii=False))
print('Daily schedule preserved; no old-group messages sent.')
