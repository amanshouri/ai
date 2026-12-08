"""Exercise the actual model method with a minimal isolated Odoo test double.

This does not replace installation/integration tests on Odoo 19.
"""
import ast
from datetime import date
from pathlib import Path
from types import SimpleNamespace as NS
import unittest


class ValidationError(Exception):
    pass


class AccessError(Exception):
    pass


class Dates:
    @staticmethod
    def context_today(_):
        return date(2026, 10, 27)

    @staticmethod
    def to_date(value):
        return date.fromisoformat(value) if isinstance(value, str) else value


class Currency:
    def _convert(self, amount, target, company, when, round=False):
        return amount


class Taxes:
    def compute_all(self, price, **kw):
        return {'total_excluded': price * kw['quantity']}


def line(identifier, refund=False, city='Dubai', discount=10):
    partner = NS(id=10, display_name='Customer A', city=city,
                 country_id=NS(id=1, name='UAE'), category_id=[])
    move = NS(id=identifier, move_type='out_refund' if refund else 'out_invoice',
              partner_id=partner, commercial_partner_id=partner,
              invoice_user_id=NS(id=2, name='Salesperson A'),
              team_id=NS(id=3, name='Local'), currency_id=Currency(), company_id=NS(id=1),
              invoice_date=date(2026, 7, 13), payment_state='paid',
              _fields={'payment_state': NS(_description_selection=lambda env: [('paid', 'Paid')])})
    qty = 1 if refund else 5
    return NS(move_id=move, product_id=NS(id=20, display_name='Biscuits',
              categ_id=NS(id=30, display_name='Food'), uom_id=1),
              price_unit=20, quantity=qty, tax_ids=Taxes(),
              price_subtotal=20 * qty * (1-discount/100),
              price_total=20 * qty * (1-discount/100) * 1.05,
              product_uom_id=NS(_compute_quantity=lambda amount, unit, round=False: amount),
              sale_line_ids=NS(order_id=[]), discount=discount)


class Env:
    companies = NS(ids=[1])

    def __init__(self, lines, allowed=True):
        self.lines = lines
        self.user = NS(has_group=lambda group: allowed)
        self.domain = None

    def __getitem__(self, model):
        if model == 'res.currency':
            return NS(search=lambda domain, limit=1: Currency())
        if model == 'account.move.line':
            def search(domain):
                self.domain = domain
                return self.lines
            return NS(search=search)
        raise AssertionError(model)


source = Path(__file__).resolve().parents[1] / 'farolin_sales_dashboard' / '__init__.py'
tree = ast.parse(source.read_text(encoding='utf-8'))
tree.body = [node for node in tree.body if not isinstance(node, (ast.Import, ast.ImportFrom))]
from collections import defaultdict
namespace = dict(defaultdict=defaultdict, date=date, models=NS(AbstractModel=object),
                 api=NS(model=lambda fn: fn), fields=NS(Date=Dates),
                 AccessError=AccessError, ValidationError=ValidationError, _=lambda value: value)
exec(compile(tree, str(source), 'exec'), namespace)
Model = namespace['FarolinSalesDashboard']


class AccountingTests(unittest.TestCase):
    def model(self, lines, allowed=True):
        obj = Model()
        obj.env = Env(lines, allowed)
        return obj

    def test_credit_note_subtracts_and_counts_are_distinct(self):
        obj = self.model([line(1), line(2, refund=True)])
        result = obj.get_dashboard()
        total = result['totals']
        self.assertAlmostEqual(total['gross'], 80)
        self.assertAlmostEqual(total['discount'], 8)
        self.assertAlmostEqual(total['net'], 72)
        self.assertAlmostEqual(total['taxed'], 75.6)
        self.assertAlmostEqual(total['discount_pct'], 10)
        self.assertEqual(total['qty'], 4)
        self.assertEqual((total['invoices'], total['credit_notes'], total['customers'], total['skus']), (2, 1, 1, 1))
        self.assertIn(('company_id', 'in', [1]), obj.env.domain)
        self.assertIn(('parent_state', '=', 'posted'), obj.env.domain)

    def test_cross_filter_and_empty_selection(self):
        obj = self.model([line(1), line(2, city='Sharjah')])
        selected = obj.get_dashboard({'selected': {'city': ['Dubai'], 'salesperson': ['2']}})
        self.assertEqual(selected['totals']['invoices'], 1)
        self.assertEqual(len(selected['options']['city']), 2)
        empty = obj.get_dashboard({'selected': {'city': ['Missing']}})
        self.assertEqual(empty['totals']['net'], 0)
        self.assertEqual(empty['totals']['discount_pct'], 0)
        self.assertEqual(empty['charts']['month'], [])
        combined = obj.get_dashboard({'selected': {'city': ['Dubai', 'Sharjah']}})
        self.assertEqual(combined['totals']['invoices'], 2)

    def test_full_discount_and_validation(self):
        result = self.model([line(1, discount=100)]).get_dashboard()
        self.assertEqual(result['totals']['discount_pct'], 100)
        self.assertEqual(result['totals']['net'], 0)
        with self.assertRaises(ValidationError):
            self.model([]).get_dashboard({'date_from': '2026-12-01', 'date_to': '2026-01-01'})
        with self.assertRaises(AccessError):
            self.model([], allowed=False).get_dashboard()
        with self.assertRaises(ValidationError):
            self.model([]).get_dashboard({'selected': {'unknown_field': ['1']}})


if __name__ == '__main__':
    unittest.main()
