import ast
import hashlib
import json
import re
import unittest
from datetime import date, datetime, timedelta
from pathlib import Path
from types import SimpleNamespace
from zoneinfo import ZoneInfo

source = Path(__file__).with_name('telegram_management_reports.py')
if not source.exists():
    source = Path(__file__).with_name('telegram_reports.py')
tree = ast.parse(source.read_text(encoding='utf-8'))
ns = dict(hashlib=hashlib, json=json, re=re, date=date, datetime=datetime,
          timedelta=timedelta, ZoneInfo=ZoneInfo)
exec(compile(ast.Module(body=[node for node in tree.body if isinstance(node, (ast.FunctionDef, ast.Assign))],
                        type_ignores=[]), str(source), 'exec'), ns)


class FakeParams:
    def __init__(self):
        self.values = {'farolin.telegram.bot_token': 'test-placeholder',
                       'farolin.telegram.chat_id': ns['EXPECTED_CHAT']}

    def get_param(self, key):
        return self.values.get(key)

    def set_param(self, key, value):
        self.values[key] = value

    def search(self, domain, limit=1):
        value = self.values.get(domain[0][2])
        return SimpleNamespace(value=value) if value else False


class FakeEnv:
    def __init__(self, database=None):
        self.cr = SimpleNamespace(dbname=database or ns['EXPECTED_DB'],
                                  execute=lambda *a: None, commit=lambda: None)
        self.user = SimpleNamespace(has_group=lambda group: True)
        self.context = {}
        self.params = FakeParams()
        self.calls = []
        self.analysis = '۱) تارگت\n۲) فروش\n۳) شهر\n۴) کارشناس\n۵) سفارش معوق'

    def ref(self, name):
        return SimpleNamespace(id=2 if name == 'base.user_admin' else 1, name='Farolin')

    def __call__(self, **kwargs):
        self.calls.append(kwargs)
        return self

    def __getitem__(self, name):
        if name == 'ir.config_parameter':
            return self.params
        return SimpleNamespace(get_management_agent_analysis=self.analyze)

    def analyze(self, filters):
        self.filters = filters
        return {'text': self.analysis, 'sent': True}

    def invalidate_all(self):
        pass


class FakeTelegram:
    def __init__(self, fail_at=None):
        self.messages = []
        self.fail_at = fail_at

    def post(self, url, json=None, **kwargs):
        json = json if json is not None else kwargs['data']
        method = url.rsplit('/', 1)[-1]
        if method == 'getMe':
            result = {'username': ns['EXPECTED_BOT']}
        elif method == 'getChat':
            result = {'id': int(ns['EXPECTED_CHAT']), 'title': ns['EXPECTED_TITLE']}
        else:
            if len(self.messages) + 1 == self.fail_at:
                raise RuntimeError('Simulated transport failure')
            self.messages.append(json)
            result = {'message_id': 100 + len(self.messages),
                      'chat': {'id': int(ns['EXPECTED_CHAT'])},
                      'from': {'username': ns['EXPECTED_BOT']}}
        return SimpleNamespace(status_code=200, json=lambda: {'ok': True, 'result': result})


class TelegramManagementTests(unittest.TestCase):
    def setUp(self):
        self.env = FakeEnv()
        self.transport = FakeTelegram()
        ns['requests'] = self.transport

    def test_pdf_is_one_document_and_uses_existing_daily_deduplication(self):
        pdf = b'%PDF-1.4\n' + b'0' * 1500
        receipt = ns['send_farolin_telegram'](self.env, '2026-12-07', 'summary', pdf=pdf)
        self.assertEqual(receipt['format'], 'pdf')
        self.assertEqual(receipt['part_count'], 1)
        self.assertEqual(receipt['image_count'], 0)
        self.assertEqual(receipt['pdf_sha256'], hashlib.sha256(pdf).hexdigest())
        self.assertEqual(len(self.transport.messages), 1)
        self.assertIn('caption', self.transport.messages[0])
        ns['send_farolin_telegram'](self.env, '2026-12-07', 'summary', pdf=pdf)
        self.assertEqual(len(self.transport.messages), 1)

    def test_invalid_pdf_never_sends(self):
        for pdf in (b'not a PDF', b'%PDF-', 'not bytes'):
            with self.assertRaises(RuntimeError):
                ns['send_farolin_telegram'](self.env, 'invalid-pdf', 'summary', pdf=pdf)
        self.assertFalse(self.transport.messages)

    def test_image_delivery_preserves_shared_ledger_and_partial_progress(self):
        from PIL import Image
        from io import BytesIO
        output = BytesIO()
        Image.new('RGB', (1100, 1000), 'white').save(output, format='PNG')
        images = [output.getvalue()] * 3
        receipt = ns['send_farolin_telegram'](self.env, 'image-date', 'summary', images=images)
        self.assertEqual(receipt['format'], 'images')
        self.assertEqual(receipt['image_count'], 3)
        self.assertEqual(receipt['part_count'], 4)
        self.assertEqual(len(receipt['image_sha256']), 3)
        self.assertEqual(len(self.transport.messages), 4)
        ns['send_farolin_telegram'](self.env, 'image-date', 'summary', images=images)
        self.assertEqual(len(self.transport.messages), 4)
        self.transport.fail_at = 6
        with self.assertRaises(RuntimeError):
            ns['send_farolin_telegram'](self.env, 'partial-images', 'summary', images=images)
        partial = json.loads(self.env.params.values['farolin.telegram.delivery.1.partial-images'])
        self.assertEqual(partial['state'], 'unknown')
        self.assertEqual(len(partial['message_ids']), 1)
        count = len(self.transport.messages)
        ns['send_farolin_telegram'](self.env, 'partial-images', 'summary', images=images)
        self.assertEqual(len(self.transport.messages), count)

    def test_invalid_images_fail_before_any_network_request(self):
        for images in ([], [b'bad png'], 'not a list'):
            with self.assertRaises(RuntimeError):
                ns['send_farolin_telegram'](self.env, 'bad-images', 'summary', images=images)
        self.assertFalse(self.transport.messages)

    def test_split_preserves_every_character_and_unicode_limit(self):
        for text in ['a' * 9000, ('😀 فروش فارولین\n' * 600), 'one message']:
            parts = ns['telegram_message_parts'](text)
            self.assertEqual(''.join(parts), text)
            self.assertTrue(all(len(part.encode('utf-16-le')) // 2 <= 3500 for part in parts))

    def test_builder_uses_same_dashboard_analysis_and_company_scope(self):
        day = str(datetime.now(ZoneInfo('Asia/Tehran')).date() - timedelta(days=1))
        report_day, text, metadata = ns['build_farolin_daily_report'](self.env, day)
        self.assertEqual(report_day, day)
        self.assertIn(self.env.analysis, text)
        self.assertEqual(self.env.filters, {'date_from': day[:8] + '01', 'date_to': day})
        self.assertEqual(self.env.calls[-1]['context']['allowed_company_ids'], [1])
        self.assertFalse(self.env.calls[-1]['su'])
        self.assertEqual(metadata['source_method'], 'get_management_agent_analysis')
        self.assertFalse(self.transport.messages)

    def test_staging_preview_never_enables_delivery(self):
        env = FakeEnv('farolin-odoo19-test3-40987291')
        with self.assertRaises(RuntimeError):
            ns['build_farolin_daily_report'](env)
        ns['build_farolin_daily_report'](env, allow_staging_preview=True)
        with self.assertRaises(RuntimeError):
            ns['send_farolin_telegram'](env, '2026-11-24', 'test')
        self.assertFalse(self.transport.messages)

    def test_today_is_not_a_completed_report_day(self):
        with self.assertRaises(RuntimeError):
            ns['build_farolin_daily_report'](self.env, str(datetime.now(ZoneInfo('Asia/Tehran')).date()))

    def test_multipart_delivery_records_all_ids_without_duplication(self):
        text = 'گزارش\n' * 1600
        receipt = ns['send_farolin_telegram'](self.env, '2026-11-24', text)
        self.assertEqual(receipt['state'], 'sent')
        self.assertEqual(len(receipt['message_ids']), len(ns['telegram_message_parts'](text)))
        self.assertTrue(all(len(message['text'].encode('utf-16-le')) // 2 < 4096
                            for message in self.transport.messages))
        count = len(self.transport.messages)
        duplicate = ns['send_farolin_telegram'](self.env, '2026-11-24', text)
        self.assertEqual(duplicate['message_ids'], receipt['message_ids'])
        self.assertEqual(len(self.transport.messages), count)

    def test_partial_failure_is_unknown_and_not_automatically_resent(self):
        self.transport.fail_at = 2
        text = 'test\n' * 2000
        with self.assertRaises(RuntimeError):
            ns['send_farolin_telegram'](self.env, '2026-11-24', text)
        key = 'farolin.telegram.delivery.1.2026-11-24'
        receipt = json.loads(self.env.params.values[key])
        self.assertEqual(receipt['state'], 'unknown')
        self.assertEqual(receipt['message_ids'], [101])
        self.transport.fail_at = None
        ns['send_farolin_telegram'](self.env, '2026-11-24', text)
        self.assertEqual(len(self.transport.messages), 1)


if __name__ == '__main__':
    unittest.main()
