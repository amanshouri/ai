"""Local executable regression tests; ORM is a fixture, not an Odoo server."""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent / 'test-dependencies'))
import ast
import datetime as dt
import importlib.util
import types
import unittest
import xml.etree.ElementTree as ET
from io import BytesIO
from openpyxl import load_workbook
import pytz

ROOT = Path(__file__).parent / 'odoo-sh/artarad_kardex'
class Error(Exception): pass
class Record(types.SimpleNamespace):
    def check_access(self, operation): pass
    def with_company(self, company): return self
    def __hash__(self): return hash(self.id)
class Records(list):
    @property
    def ids(self): return [x.id for x in self]
    def mapped(self, name):
        values = []
        for r in self:
            v = r
            for part in name.split('.'): v = getattr(v, part)
            if v not in values: values.append(v)
        return Records(values)
    def filtered(self, predicate): return Records(x for x in self if predicate(x))
class Base:
    def ensure_one(self): pass
    def check_access(self, operation): pass
class DateTime:
    @staticmethod
    def now(): return dt.datetime(2026, 11, 1, 8)
    @staticmethod
    def context_timestamp(record, value):
        return pytz.UTC.localize(value).astimezone(pytz.timezone(record.env.context['tz']))
odoo = types.ModuleType('odoo')
odoo.models = types.SimpleNamespace(TransientModel=Base)
class DateField:
    def __new__(cls, **kw): return None
    @staticmethod
    def context_today(record): return dt.date(2026, 11, 1)
odoo.fields = types.SimpleNamespace(Date=DateField, Selection=lambda *a, **kw: None,
    Many2one=lambda *a, **kw: None, Char=lambda **kw: None, Binary=lambda **kw: None,
    Datetime=DateTime)
odoo.api = types.SimpleNamespace()
odoo._ = lambda s: s
sys.modules['odoo'] = odoo
errors = types.ModuleType('odoo.exceptions')
errors.UserError = errors.AccessError = Error
sys.modules['odoo.exceptions'] = errors
spec = importlib.util.spec_from_file_location('kardex', ROOT / 'wizard/kardex_xlsx_report.py')
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)
Wizard = module.KardexReportWizard

class Model:
    def __init__(self, records=(), groups=None): self.records = Records(records); self.groups = groups; self.domains = []
    def with_context(self, **kw): return self
    def search(self, domain, **kw): self.domains.append(domain); return self.records
    def search_count(self, domain): return len(self.search(domain))
    def _read_group(self, domain, groupby, aggregates):
        self.domains.append(domain)
        if groupby == ['location_id', 'location_dest_id']:
            return [(Record(id=9), Record(id=1), 10), (Record(id=1), Record(id=9), 3)]
        opening = any(t[0] == 'date' and t[1] == '<' for t in domain) and not any(t[0] == 'date' and t[1] == '>=' for t in domain)
        returned = ('origin_returned_move_id', '!=', False) in domain
        qty = 2 if opening else (1 if returned else 3)
        if groupby == ['is_in', 'product_uom']:
            return [(True, dozen, qty, qty * 120)]
        return [(product, True, dozen, qty, qty * 120)]

unit = Record(id=1, name='Units')
dozen = Record(id=2, name='Dozen', _compute_quantity=lambda qty, target, round=False: qty * 12)
company = Record(id=1, name='Test Company', display_name='Test Company', currency_id=Record(name='AED'))
category = Record(id=1, display_name='Food', property_stock_valuation_account_id=Record(display_name='Stock'))
product = Record(id=1, default_code='=CODE/with:invalid*chars?and[brackets]' * 2,
    name='=HYPERLINK("https://example.invalid","name")', display_name='Product',
    company_id=False, uom_id=unit, categ_id=category)
src = Record(id=9, display_name='Vendor')
dst = Record(id=1, display_name='Stock')
move = Record(id=1, quantity=2, value=240, price_unit=120, product_uom=dozen,
    product_id=product, date=dt.datetime(2026, 11, 1, 9), is_in=True, is_out=False,
    picking_type_id=Record(code='incoming'), reference='=2+2', location_id=src,
    location_dest_id=dst, picking_id=Record(partner_id=Record(name='Vendor')))
line = Record(**vars(move), quantity_product_uom=24)

def wizard():
    w = Wizard()
    models = {'stock.move': Model([move]), 'stock.move.line': Model([line]),
              'stock.location': Model([dst]), 'product.product': Model([product]),
              'product.category': Model([category])}
    class Env:
        context = {'tz': 'Asia/Tehran'}
        company = company
        companies = [company]
        user = Record(tz='Asia/Tehran', has_group=lambda group: True)
        def __getitem__(self, name): return models[name]
    w.env = Env()
    w.company_id = company
    w.date_start = w.date_end = dt.date(2026, 11, 1)
    w.type = 'single'; w.single_product_id = product
    w.warehouse_id = w.location_id = False
    w.multi_products_domain = w.category_domain = '[]'
    return w

class Tests(unittest.TestCase):
    def test_syntax_and_manifest(self):
        for p in ROOT.rglob('*.py'): ast.parse(p.read_text(encoding='utf-8'))
        for p in ROOT.rglob('*.xml'): ET.parse(p)
        manifest = ast.literal_eval((ROOT / '__manifest__.py').read_text())
        self.assertEqual(manifest['version'], '19.0.1.0.0')
        for p in manifest['data']: self.assertTrue((ROOT / p).is_file())
        form = ET.parse(ROOT / 'wizard/kardex_xlsx_report.xml')
        for name in ('multi_products_domain', 'category_domain'):
            field = form.find(".//field[@name='%s']" % name)
            self.assertNotIn('required', field.attrib)
    def test_timezone_half_open_day(self):
        start, end = wizard()._kardex_date_bounds()
        self.assertEqual(start, dt.datetime(2026, 10, 31, 20, 30))
        self.assertEqual(end, dt.datetime(2026, 11, 1, 20, 30))
    def test_domain_is_literal_only(self):
        self.assertEqual(Wizard._literal_domain("[('id', '=', 1)]"), [('id', '=', 1)])
        for value in ['{}', '__import__("os").getcwd()', 'broken']:
            with self.assertRaises(Error): Wizard._literal_domain(value)
    def test_scope_directions(self):
        self.assertEqual(Wizard._kardex_direction(src, dst, {1}), 1)
        self.assertEqual(Wizard._kardex_direction(dst, src, {1}), -1)
        self.assertEqual(Wizard._kardex_direction(dst, dst, {1}), 0)
    def test_qty_and_value_in_product_unit(self):
        self.assertEqual(Wizard._kardex_move_amounts(move), (24, 10, 240))
        self.assertEqual(wizard()._kardex_opening_balance([]), (24, 240))
        negative_cost = Record(**(vars(move) | {'value': -240}))
        self.assertEqual(Wizard._kardex_move_amounts(negative_cost), (24, -10, -240))
    def test_all_four_workbooks_and_download_actions(self):
        cases = [('single', 'single_product_qty', 12), ('single', 'single_product_value', 19),
                 ('multi', 'multi_products', 19), ('category', 'product_category', 19)]
        for kind, name, columns in cases:
            w = wizard(); w.type = kind
            book = getattr(w, 'get_' + name + '_kardex')()
            self.assertEqual(len(book.worksheets), 1)
            self.assertEqual(book.active.max_column, columns)
            self.assertFalse(book.active.sheet_view.rightToLeft)
            for row in book.active:
                for cell in row:
                    if isinstance(cell.value, str):
                        self.assertFalse(any('\u0600' <= char <= '\u06ff' for char in cell.value), cell.value)
            output = BytesIO(); book.save(output)
            saved = load_workbook(BytesIO(output.getvalue()), data_only=False)
            self.assertFalse(any(c.data_type == 'f' for row in saved.active for c in row))
            action = getattr(w, 'action_generate_' + name + '_kardex') if name != 'product_category' else w.action_generate_product_category_kardex
            w.id = 12
            result = action()
            self.assertIn('/12/generated_file_content/', result['url'])
            self.assertTrue(w.generated_file_content)
    def test_aggregate_uom_not_double_converted(self):
        w = wizard()
        b = w._kardex_multi_buckets(Records([product]))[1]
        self.assertEqual((b['open_q'], b['in_q'], b['rin_q']), (24, 36, 12))
        c = w._kardex_categ_buckets(Records([category]))[1]
        self.assertEqual((c['open_q'], c['in_q'], c['rin_q']), (24, 36, 12))
    def test_invalid_dates_company_access_and_value_scope(self):
        w = wizard(); w.date_start = dt.date(2026, 11, 2)
        with self.assertRaises(Error): w._validate_report()
        w = wizard(); w.env.user = Record(has_group=lambda group: False)
        with self.assertRaises(Error): w._validate_report()
        w = wizard(); w.company_id = Record(id=2)
        with self.assertRaises(Error): w._validate_report()
        w = wizard(); w.location_id = Record(id=1, company_id=company)
        with self.assertRaises(Error): w._validate_report(value=True)
    def test_no_cross_company_move_domain(self):
        w = wizard(); w.get_single_product_qty_kardex()
        for domain in w.env['stock.move.line'].domains:
            self.assertIn(('company_id', '=', 1), domain)
    def test_jalali_date_uses_user_day(self):
        w = wizard()
        self.assertEqual(w._local_date(dt.datetime(2026, 10, 31, 23)), '1405/08/10')

if __name__ == '__main__': unittest.main(verbosity=2)
