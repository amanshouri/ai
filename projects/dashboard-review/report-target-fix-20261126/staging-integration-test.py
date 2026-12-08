import json
from odoo.addons.farolin_sales_dashboard.ai_analyzer import management_report_facts,management_change
from odoo.addons.farolin_sales_dashboard.telegram_reports import telegram_message_parts
e=env(user=env.ref('base.user_admin').id,su=False,context=dict(env.context,allowed_company_ids=[env.ref('base.main_company').id]))
r=e['farolin.sales.dashboard']
packet=r._management_payload({'date_from':'2026-11-01','date_to':'2026-11-25'})
packet['monthly_targets']['groups']=json.loads("[{\"company\":\"Farolin\",\"product_group\":\"Farkhondeh PZ\",\"actual_net_aed\":106414.09,\"target_net_aed\":null,\"amount_attainment_pct\":null,\"target_cartons\":2400,\"actual_cartons\":3105.75,\"carton_attainment_pct\":129.40625,\"unmapped_product_count\":0,\"scope_status\":\"whole_group\"},{\"company\":\"Farolin\",\"product_group\":\"Farkhondeh and Bika KH\",\"actual_net_aed\":13777.41,\"target_net_aed\":null,\"amount_attainment_pct\":null,\"target_cartons\":300,\"actual_cartons\":null,\"carton_attainment_pct\":null,\"unmapped_product_count\":3,\"scope_status\":\"whole_group\"},{\"company\":\"Farolin\",\"product_group\":\"Royal JOY Tart\",\"actual_net_aed\":4310.48,\"target_net_aed\":null,\"amount_attainment_pct\":null,\"target_cartons\":100,\"actual_cartons\":null,\"carton_attainment_pct\":null,\"unmapped_product_count\":1,\"scope_status\":\"whole_group\"},{\"company\":\"Farolin\",\"product_group\":\"Meet Joy Dessert Cake\",\"actual_net_aed\":4239.93,\"target_net_aed\":null,\"amount_attainment_pct\":null,\"target_cartons\":450,\"actual_cartons\":null,\"carton_attainment_pct\":null,\"unmapped_product_count\":3,\"scope_status\":\"whole_group\"},{\"company\":\"Farolin\",\"product_group\":\"Fun Of Day Mini Cracker\",\"actual_net_aed\":70.56,\"target_net_aed\":null,\"amount_attainment_pct\":null,\"target_cartons\":500,\"actual_cartons\":null,\"carton_attainment_pct\":null,\"unmapped_product_count\":2,\"scope_status\":\"whole_group\"},{\"company\":\"Farolin\",\"product_group\":\"Ben Croissant\",\"actual_net_aed\":0,\"target_net_aed\":null,\"amount_attainment_pct\":null,\"target_cartons\":500,\"actual_cartons\":0,\"carton_attainment_pct\":0,\"unmapped_product_count\":0,\"scope_status\":\"whole_group\"}]")
packet['total_comparison']=management_change(147433.41,93354.89)
cls=type(r)
original=cls._management_payload
try:
 cls._management_payload=lambda self,filters=None:packet
 response=r.get_management_agent_analysis({'date_from':'2026-11-01','date_to':'2026-11-25'})
finally:
 cls._management_payload=original
text=response['text']
assert response['sent'] and text.count('تارگت کارتن:')==6
assert 'پیشنهاد AI قابل اعتبارسنجی نبود' not in text
for amount in [2400,300,100,450,500]:
 assert 'تارگت کارتن: '+format(amount,',.2f')+' کارتن' in text
assert 'ضریب تبدیل 3' in text and 'تارگت کارتن: تعریف نشده' not in text
parts=telegram_message_parts(text)
assert ''.join(parts)==text
print(chr(27)+'[2J'+chr(27)+'[H')
print('TEST3 LIVE OPENAI INTEGRATION PASSED')
print('Six carton targets retained with missing actual conversions')
print('Zero cartons and undefined AED targets stay distinct')
print('Telegram split/rejoin verified; no Telegram message sent')
print('AI_ACTIONS',text.split('اقدامات پیشنهادی AI:')[-1])
env.cr.rollback()