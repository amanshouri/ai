"""Run in the authorized production Odoo shell; credentials stay in Odoo."""
import hashlib
import json
import re
from datetime import datetime
from zoneinfo import ZoneInfo

import requests

EXPECTED_DB = 'farolin-odoo19-erp-28643205'
EXPECTED_CHAT = '-4865456264'
EXPECTED_TITLE = 'منشوری - فارولین'
EXPECTED_BOT = 'farolin_sales_ai_bot'


def send_farolin_telegram(env, report_date, text):
    if env.cr.dbname != EXPECTED_DB:
        raise RuntimeError('Production database identity mismatch; nothing sent.')
    if not env.user.has_group('base.group_system'):
        raise RuntimeError('Administrator access required.')
    if not text.strip() or len(text) > 4096 or re.search(r'\d{8,12}:[A-Za-z0-9_-]{30,}', text):
        raise RuntimeError('Invalid report text; nothing sent.')
    params = env['ir.config_parameter']
    token = params.get_param('farolin.telegram.bot_token')
    if not token or params.get_param('farolin.telegram.chat_id') != EXPECTED_CHAT:
        raise RuntimeError('Telegram server configuration is incomplete.')

    def api(method, body):
        try:
            response = requests.post(
                'https://api.telegram.org/bot' + token + '/' + method,
                json=body, timeout=(10, 30), allow_redirects=False,
            )
            result = response.json()
            if response.status_code != 200 or result.get('ok') is not True:
                raise ValueError('Telegram API rejected request')
            return result['result']
        except Exception:
            # Never expose a requests exception containing the credential URL.
            raise RuntimeError('Telegram request failed; inspect delivery state before retrying.') from None

    identity = api('getMe', {})
    chat = api('getChat', {'chat_id': EXPECTED_CHAT})
    if identity.get('username') != EXPECTED_BOT or str(chat.get('id')) != EXPECTED_CHAT or chat.get('title') != EXPECTED_TITLE:
        raise RuntimeError('Telegram destination identity mismatch; nothing sent.')

    company_id = env.ref('base.main_company').id
    key = 'farolin.telegram.delivery.%s.%s' % (company_id, report_date)
    env.cr.execute('SELECT pg_advisory_xact_lock(hashtext(%s))', [key])
    env.invalidate_all()
    prior = params.search([('key', '=', key)], limit=1)
    if prior:
        receipt = json.loads(prior.value)
        env.cr.commit()
        print({'delivery': 'skipped_existing', 'report_date': report_date, 'state': receipt.get('state'), 'message_id': receipt.get('message_id')})
        return receipt
    receipt = {
        'state': 'sending', 'report_date': report_date,
        'chat_id': EXPECTED_CHAT, 'bot': EXPECTED_BOT,
        'sha256': hashlib.sha256(text.encode('utf-8')).hexdigest(),
        'started_at': datetime.now(ZoneInfo('Asia/Tehran')).isoformat(),
    }
    params.set_param(key, json.dumps(receipt))
    env.cr.commit()  # Claim is durable before external delivery; never auto-resend an uncertain attempt.
    try:
        message = api('sendMessage', {
            'chat_id': EXPECTED_CHAT, 'text': text,
            'link_preview_options': {'is_disabled': True},
        })
        if str(message.get('chat', {}).get('id')) != EXPECTED_CHAT or message.get('from', {}).get('username') != EXPECTED_BOT:
            raise RuntimeError('Unexpected Telegram receipt.')
        receipt.update({'state': 'sent', 'message_id': message['message_id'], 'sent_at': datetime.now(ZoneInfo('Asia/Tehran')).isoformat()})
    except Exception:
        receipt['state'] = 'unknown'
        params.set_param(key, json.dumps(receipt))
        env.cr.commit()
        raise RuntimeError('Delivery was not confirmed. Do not retry until the group is checked.') from None
    params.set_param(key, json.dumps(receipt))
    env.cr.commit()
    print({'delivery': 'sent', 'report_date': report_date, 'chat_id': EXPECTED_CHAT, 'message_id': receipt['message_id']})
    return receipt
