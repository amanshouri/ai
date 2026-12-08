import ast
import calendar
import copy
import json
import unittest
from datetime import date, datetime
from math import isclose
from pathlib import Path
from types import SimpleNamespace as NS
from zoneinfo import ZoneInfo


class UserError(Exception):
    pass


class ValidationError(Exception):
    pass


class Dates:
    to_date = staticmethod(date.fromisoformat)


tree = ast.parse((Path(__file__).resolve().parents[1] / 'farolin_sales_dashboard' / 'ai_analyzer.py').read_text(encoding='utf-8'))
tree.body = [node for node in tree.body if not isinstance(node, (ast.Import, ast.ImportFrom))]
namespace = dict(calendar=calendar, json=json, datetime=datetime, isclose=isclose, ZoneInfo=ZoneInfo,
                 api=NS(model=lambda method: method), models=NS(AbstractModel=object, TransientModel=object),
                 fields=NS(Date=Dates, Text=lambda **kw: None), UserError=UserError,
                 ValidationError=ValidationError, _=lambda text: text)
exec(compile(tree, '<ai-analyzer>', 'exec'), namespace)
Model = namespace['FarolinAIAnalyzer']


def fixture():
    metrics = dict(net=90., invoices=2, customers=1, skus=1, discount_pct=10.)
    return {'date_from': '2026-01-01', 'date_to': '2026-10-27', 'line_count': 2,
            'totals': dict(gross=100., discount=10., net=90., taxed=94.5, qty=SECRET_NUMBER,
                           customers=1, cities=1, invoices=2, credit_notes=1, skus=1, salespeople=1,
                           teams=1, discount_pct=10.),
            'charts': {'month': [dict(id='2026-07', label='2026-07', **metrics)],
                       'country': [dict(id='AE_INTERNAL_ID', label='United Arab Emirates', **metrics)],
                       'city': [dict(id='CITY_INTERNAL_ID', label='Dubai', **metrics)],
                       'category': [dict(id='PRODUCT_CATEGORY_ID', label='Biscuits', **metrics)],
                       'salesperson': [dict(id='PRIVATE_PERSON_ID', label='STAFF_SECRET', **metrics)],
                       'customer': [dict(id='PRIVATE_CUSTOMER_ID', label='CUSTOMER_SECRET', **metrics)],
                       'product': [dict(id='PRIVATE_PRODUCT_ID', label='PRODUCT_SECRET', **metrics)],
                       'order': [dict(id='PRIVATE_ORDER_ID', label='ORDER_SECRET', **metrics)]}}


SECRET_NUMBER = 987654321


class PayloadTests(unittest.TestCase):
    def model(self, data):
        obj = Model()
        obj.get_dashboard = lambda filters: copy.deepcopy(data)
        return obj

    def test_server_aggregate_redaction_and_reconciliation(self):
        payload = self.model(fixture())._farolin_ai_payload({'selected': {'customer': ['PRIVATE_CUSTOMER_ID']}})
        encoded = json.dumps(payload)
        for marker in ['STAFF_SECRET', 'CUSTOMER_SECRET', 'PRODUCT_SECRET', 'ORDER_SECRET',
                       'PRIVATE_PERSON_ID', 'PRIVATE_CUSTOMER_ID', 'PRIVATE_PRODUCT_ID',
                       'PRIVATE_ORDER_ID', 'PRODUCT_CATEGORY_ID', 'CITY_INTERNAL_ID',
                       'AE_INTERNAL_ID', str(SECRET_NUMBER)]:
            self.assertNotIn(marker, encoded)
        self.assertEqual(payload['summary']['net'], 90.)
        self.assertEqual(payload['scope']['applied_dimensions'], ['customer'])
        self.assertTrue(all(payload['reconciliation'].values()))

    def test_long_breakdown_preserves_full_sum(self):
        data = fixture()
        data['charts']['category'] = [dict(id=str(i), label='Group '+str(i), net=90/45) for i in range(45)]
        payload = self.model(data)._farolin_ai_payload()
        self.assertEqual(len(payload['product_categories']), 31)
        self.assertEqual(payload['product_categories'][-1]['group_count'], 15)
        self.assertAlmostEqual(sum(r['net'] for r in payload['product_categories']), 90)
        self.assertTrue(payload['reconciliation']['categories'])

    def test_empty_scope_does_not_import_or_call_provider(self):
        data = fixture()
        data['line_count'] = 0
        obj = self.model(data)
        result = obj.get_ai_analysis()
        self.assertFalse(result['sent'])

    def test_period_bound_and_zero_denominator(self):
        data = fixture()
        data['totals']['gross'] = 0
        self.assertIsNone(self.model(data)._farolin_ai_payload()['summary']['discount_pct'])
        data['date_from'] = '2000-01-01'
        with self.assertRaises(ValidationError):
            self.model(data)._farolin_ai_payload()


if __name__ == '__main__':
    unittest.main()
