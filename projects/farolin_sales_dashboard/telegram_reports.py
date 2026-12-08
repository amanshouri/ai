"""Native daily Telegram delivery of the dashboard management analysis.

Credentials remain in Odoo. Staging can build previews explicitly, never send.
"""
import hashlib
import json
import re
from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

import requests
from odoo import api, models
from odoo.exceptions import UserError

EXPECTED_DB = 'farolin-odoo19-erp-28643205'
EXPECTED_CHAT = '-1006068261503'
EXPECTED_TITLE = 'Farolin Reports (AI)'
EXPECTED_BOT = 'farolin_sales_ai_bot'


def telegram_message_parts(text, limit=3500):
    """Keep every character; reserve space for numbering and count UTF-16 units."""
    if not isinstance(text, str) or not text.strip() or len(text) > 32000:
        raise RuntimeError('Invalid report text; nothing sent.')
    if not 100 <= limit <= 3500:
        raise ValueError('Invalid Telegram part size.')
    parts = []
    while text:
        units, end = 0, 0
        for character in text:
            size = 2 if ord(character) > 0xFFFF else 1
            if units + size > limit:
                break
            units += size
            end += 1
        if end < len(text):
            boundary = max(text.rfind('\n', 0, end), text.rfind(' ', 0, end))
            if boundary >= end // 2:
                end = boundary + 1
        parts.append(text[:end])
        text = text[end:]
    return parts


def build_farolin_daily_report(env, report_date=None, allow_staging_preview=False):
    staging_preview = allow_staging_preview and env.cr.dbname.startswith('farolin-odoo19-test3-')
    if (env.cr.dbname != EXPECTED_DB and not staging_preview) or not env.user.has_group('base.group_system'):
        raise RuntimeError('Authorized reporting context required.')
    today = datetime.now(ZoneInfo('Asia/Tehran')).date()
    day = date.fromisoformat(report_date) if report_date else today - timedelta(days=1)
    if day >= today:
        raise RuntimeError('Only completed past calendar days may be reported.')
    company = env.ref('base.main_company')
    report_env = env(user=env.ref('base.user_admin').id, su=False,
                     context=dict(env.context, allowed_company_ids=[company.id]))
    # Use exactly the same five-part analysis and date header as the dashboard.
    filters = {'date_from': str(day.replace(day=1)), 'date_to': str(day)}
    analysis = report_env['farolin.sales.dashboard'].get_management_agent_analysis(filters)
    body = analysis.get('text')
    if not isinstance(body, str) or not body.strip():
        raise RuntimeError('Empty management analysis; nothing sent.')
    text = '\n'.join([
        '📊 گزارش مدیریتی فروش فارولین',
        '📅 عملکرد ماه تا پایان ' + str(day) + ' | تهیه ' + str(today) + ' به وقت تهران',
        '🏢 ' + company.name + ' | همه شهرها، کارشناسان و گروه‌های محصول',
        '', body.strip(), '',
        '🔎 منبع: همان تحلیل مدیریتی داشبورد فروش. مانده سفارش‌ها وضعیت زمان تهیه گزارش است. '
        'مبنای مقدار: ضریب کارتن ثبت‌شده؛ در نبود ضریب، واحد پایه کالا. هدف مبلغ برآوردی با مبنای تاریخی، جدا از هدف مصوب نمایش داده می‌شود. '
        'پیشنهادها خودکار اجرا نمی‌شوند.',
        'https://farolin-odoo19.odoo.com/odoo/action-1448',
    ])
    telegram_message_parts(text)  # Validate before any external delivery.
    return str(day), text, {'report_date': str(day), 'filters': filters, 'company': company.name,
                            'source_method': 'get_management_agent_analysis',
                            'report_payload': analysis.get('report_payload'),
                            'actions': body.partition('اقدامات پیشنهادی AI:')[2].strip()}


def send_farolin_telegram(env, report_date, text, images=None, pdf=None):
    if env.cr.dbname != EXPECTED_DB:
        raise RuntimeError('Production database identity mismatch; nothing sent.')
    if not env.user.has_group('base.group_system'):
        raise RuntimeError('Administrator access required.')
    parts = telegram_message_parts(text)
    if pdf is not None:
        if images is not None or not isinstance(pdf, bytes) or not pdf.startswith(b'%PDF-') or not 1000 < len(pdf) < 9_500_000:
            raise RuntimeError('Invalid report PDF; nothing sent.')
        parts = []  # The full report and actions are contained in the PDF.
    if re.search(r'\d{8,12}:[A-Za-z0-9_-]{30,}', text):
        raise RuntimeError('Invalid report text; nothing sent.')
    image_parts = []
    if images is not None:
        from io import BytesIO
        from PIL import Image
        if not isinstance(images, list) or not 1 <= len(images) <= 30:
            raise RuntimeError('Invalid report images; nothing sent.')
        for data in images:
            if not isinstance(data, bytes) or not data.startswith(b'\x89PNG\r\n\x1a\n') or len(data) > 9_500_000:
                raise RuntimeError('Invalid report image; nothing sent.')
            with Image.open(BytesIO(data)) as image:
                if image.width + image.height > 10000 or max(image.size) / min(image.size) > 20:
                    raise RuntimeError('Invalid report image dimensions; nothing sent.')
                image.verify()
            image_parts.append(data)
    params = env['ir.config_parameter']
    token = params.get_param('farolin.telegram.bot_token')
    if not token or params.get_param('farolin.telegram.chat_id') != EXPECTED_CHAT:
        raise RuntimeError('Telegram server configuration is incomplete.')

    def api_call(method, body, photo=None, document=None):
        try:
            options = {'data': body, 'files': {'photo': ('farolin-sales.png', photo, 'image/png')}} if photo is not None else {'json': body}
            if document is not None:
                safe_day = re.sub(r'[^0-9-]', '', report_date)[:10]
                options = {'data': body, 'files': {'document': (
                    'Farolin-Sales-Management-' + safe_day + '.pdf', document, 'application/pdf')}}
            response = requests.post('https://api.telegram.org/bot' + token + '/' + method,
                                     **options, timeout=(10, 45), allow_redirects=False)
            result = response.json()
            if response.status_code != 200 or result.get('ok') is not True:
                raise ValueError('Telegram API rejected request')
            return result['result']
        except Exception:
            raise RuntimeError('Telegram request failed; inspect delivery state before retrying.') from None

    company_id = env.ref('base.main_company').id
    key = 'farolin.telegram.delivery.%s.%s' % (company_id, report_date)
    # Reuse the existing ledger namespace: never resend a report already delivered.
    env.cr.execute('SELECT pg_advisory_xact_lock(hashtext(%s))', [key])
    env.invalidate_all()
    prior = params.search([('key', '=', key)], limit=1)
    if prior:
        receipt = json.loads(prior.value)
        env.cr.commit()
        return receipt
    identity = api_call('getMe', {})
    chat = api_call('getChat', {'chat_id': EXPECTED_CHAT})
    if identity.get('username') != EXPECTED_BOT or str(chat.get('id')) != EXPECTED_CHAT or chat.get('title') != EXPECTED_TITLE:
        raise RuntimeError('Telegram destination identity mismatch; nothing sent.')
    receipt = {'state': 'sending', 'report_date': report_date, 'chat_id': EXPECTED_CHAT,
               'bot': EXPECTED_BOT, 'sha256': hashlib.sha256(text.encode('utf-8')).hexdigest(),
               'started_at': datetime.now(ZoneInfo('Asia/Tehran')).isoformat(),
               'part_count': len(parts) + len(image_parts) + (1 if pdf is not None else 0), 'image_count': len(image_parts),
               'format': 'pdf' if pdf is not None else ('images' if image_parts else 'text'),
               'pdf_sha256': hashlib.sha256(pdf).hexdigest() if pdf is not None else None,
               'image_sha256': [hashlib.sha256(data).hexdigest() for data in image_parts], 'message_ids': []}
    params.set_param(key, json.dumps(receipt))
    env.cr.commit()  # Durable claim before the first external message.
    try:
        deliveries = [('photo', data) for data in image_parts] + [('text', part) for part in parts]
        if pdf is not None:
            deliveries = [('document', pdf)]
        for index, (kind, part) in enumerate(deliveries, 1):
            prefix = ('📊 فارولین | بخش %s/%s\n' % (index, len(parts))) if len(parts) > 1 else ''
            if kind == 'document':
                message = api_call('sendDocument', {'chat_id': EXPECTED_CHAT,
                    'caption': 'گزارش مدیریتی فروش فارولین | عملکرد ماه تا پایان ' + report_date +
                    ' | PDF با فونت ایران‌سنس؛ شامل جدول‌ها و اقدامات پیشنهادی.'}, document=part)
            elif kind == 'photo':
                message = api_call('sendPhoto', {'chat_id': EXPECTED_CHAT,
                    'caption': 'فارولین | گزارش فروش | تصویر %s/%s' % (index, len(image_parts))}, photo=part)
            else:
                message = api_call('sendMessage', {'chat_id': EXPECTED_CHAT, 'text': prefix + part,
                                                  'link_preview_options': {'is_disabled': True}})
            if str(message.get('chat', {}).get('id')) != EXPECTED_CHAT or message.get('from', {}).get('username') != EXPECTED_BOT:
                raise RuntimeError('Unexpected Telegram receipt.')
            receipt['message_ids'].append(message['message_id'])
            receipt['message_id'] = receipt['message_ids'][0]  # Existing receipt consumers.
            params.set_param(key, json.dumps(receipt))
            env.cr.commit()  # Record partial progress; uncertain delivery is never retried automatically.
        receipt.update(state='sent', sent_at=datetime.now(ZoneInfo('Asia/Tehran')).isoformat())
    except Exception:
        receipt['state'] = 'unknown'
        params.set_param(key, json.dumps(receipt))
        env.cr.commit()
        raise RuntimeError('Delivery was not confirmed. Check the group before retrying.') from None
    params.set_param(key, json.dumps(receipt))
    env.cr.commit()
    return receipt


class FarolinTelegramScheduledReports(models.AbstractModel):
    _inherit = 'farolin.sales.dashboard'

    @api.model
    def _cron_farolin_telegram_daily(self):
        if self.env.cr.dbname != EXPECTED_DB:
            return False
        if not self.env.user.has_group('base.group_system'):
            raise UserError('Telegram reporting requires an administrator service user.')
        report_date = str(datetime.now(ZoneInfo('Asia/Tehran')).date() - timedelta(days=1))
        key = 'farolin.telegram.delivery.%s.%s' % (self.env.ref('base.main_company').id, report_date)
        if self.env['ir.config_parameter'].search_count([('key', '=', key)]):
            return False
        day, text, metadata = build_farolin_daily_report(self.env, report_date)
        from .telegram_images import report_image_pages
        from .telegram_pdf import render_report_pdf
        payload = metadata.get('report_payload')
        if not payload:
            raise UserError('Management report data is unavailable; nothing sent.')
        pdf = render_report_pdf(report_image_pages(payload, metadata['actions'], metadata['company']))
        total = payload['total_comparison']
        summary = ('📊 گزارش مدیریتی فروش فارولین\n📅 عملکرد ماه تا پایان ' + day +
                   '\nفروش خالص: ' + f"{total['current_net_aed']:,.2f}" + ' AED' +
                   '\nتغییر نسبت به دوره مشابه: ' + (f"{total['change_pct']:+.2f}%" if total['change_pct'] is not None else 'مبنای صفر یا منفی؛ درصد نامعتبر') +
                   '\n\n🎯 اقدامات پیشنهادی\n' + metadata['actions'] +
                   '\n\nجدول‌ها در فایل PDF؛ هدف مبلغ برآوردی جدا از هدف مصوب است. پیشنهادها خودکار اجرا نمی‌شوند.\nhttps://farolin-odoo19.odoo.com/odoo/action-1448')
        return send_farolin_telegram(self.env, day, summary, pdf=pdf)
