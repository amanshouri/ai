from pathlib import Path
import ast
import shutil
import re

root = Path(__file__).resolve().parent
target = root / 'odoo-sh' / 'artarad_kardex'
shutil.copytree(root / 'source' / 'artarad_kardex', target, dirs_exist_ok=True)
p = target / 'wizard/kardex_xlsx_report.py'
s = p.read_text(encoding='utf-8')
s = s.replace('from odoo import models, fields, api', 'from odoo import models, fields, api, _\nfrom odoo.exceptions import UserError, AccessError\nfrom ast import literal_eval\nimport re\nimport pytz')
s = s.replace('from odoo.tools.safe_eval import safe_eval', '')
s = s.replace("    _name = 'artarad.kardex.report.wizard'", "    _name = 'artarad.kardex.report.wizard'\n    _description = 'Inventory Kardex Export'\n    _check_company_auto = True")
s = s.replace('requried=True', 'required=True')
s = s.replace('fields.Date(string="Date Start", required=True)', 'fields.Date(string="Date Start", required=True, default=lambda self: fields.Date.context_today(self).replace(day=1))')
s = s.replace('fields.Date(string="Date End", required=True)', 'fields.Date(string="Date End", required=True, default=fields.Date.context_today)')
s = s.replace("default='single')", "default='single', required=True)")
s = s.replace("    warehouse_id = fields.Many2one('stock.warehouse')", "    company_id = fields.Many2one('res.company', required=True, default=lambda self: self.env.company)\n    warehouse_id = fields.Many2one('stock.warehouse', check_company=True)")
s = s.replace("location_id = fields.Many2one('stock.location')", "location_id = fields.Many2one('stock.location', check_company=True)")
start = s.index('    def _kardex_date_bounds(self):')
end = s.index('    def _kardex_base_domain', start)
s = s[:start] + '''    def _validate_report(self, value=False, expected='single'):
        self.ensure_one()
        self.check_access('read')
        if not self.env.user.has_group('stock.group_stock_manager'):
            raise AccessError(_('Only inventory administrators can export this report.'))
        if self.company_id not in self.env.companies:
            raise AccessError(_('The selected company is not enabled.'))
        if not self.date_start or not self.date_end or self.date_start > self.date_end:
            raise UserError(_('Select a valid start and end date.'))
        if self.type != expected:
            raise UserError(_('Choose the matching report type first.'))
        if self.type == 'single' and not self.single_product_id:
            raise UserError(_('Select a product.'))
        for record in (self.warehouse_id, self.location_id, self.single_product_id):
            if record:
                record.check_access('read')
                if record.company_id and record.company_id != self.company_id:
                    raise UserError(_('The selection belongs to another company.'))
        if self.location_id and self.warehouse_id:
            if not self.env['stock.location'].search_count([
                    ('id', '=', self.location_id.id),
                    ('id', 'child_of', self.warehouse_id.view_location_id.id)]):
                raise UserError(_('The location must belong to the selected warehouse.'))
        if value and (self.warehouse_id or self.location_id):
            raise UserError(_('Value reports cover the whole company. Clear warehouse and location, or use Quantity Kardex.'))

    @staticmethod
    def _literal_domain(value):
        try:
            domain = literal_eval(value or '[]')
        except (ValueError, SyntaxError, TypeError):
            raise UserError(_('Invalid filter domain.'))
        if not isinstance(domain, list):
            raise UserError(_('The filter domain must be a list.'))
        return domain

    def _kardex_date_bounds(self):
        tz = pytz.timezone(self.env.context.get('tz') or self.env.user.tz or 'UTC')
        start = tz.localize(datetime.datetime.combine(self.date_start, datetime.time.min))
        end = tz.localize(datetime.datetime.combine(self.date_end + datetime.timedelta(days=1), datetime.time.min))
        return (start.astimezone(pytz.UTC).replace(tzinfo=None),
                end.astimezone(pytz.UTC).replace(tzinfo=None))

    def _local_date(self, value):
        return jdatetime.datetime.fromgregorian(
            datetime=fields.Datetime.context_timestamp(self, value)).strftime('%Y/%m/%d')

    def _new_workbook(self):
        book = Workbook()
        book.remove(book.active)
        return book

    @staticmethod
    def _sheet_name(value):
        return re.sub(r'[\\\\/*?:\\[\\]]', '_', value or 'Kardex')[:31] or 'Kardex'

    def _finalize_workbook(self, book):
        # Treat database strings as text, including values starting with '='.
        for sheet in book:
            sheet.freeze_panes = 'D7' if self.type != 'single' else 'D6'
            sheet.sheet_properties.pageSetUpPr.fitToPage = True
            sheet.page_setup.orientation = 'landscape'
            for row in sheet:
                for cell in row:
                    if cell.data_type == 'f':
                        cell.data_type = 's'
            sheet.column_dimensions['B'].width = 36
            for col in ('C', 'D', 'E', 'F', 'G', 'H'):
                sheet.column_dimensions[col].width = 20
        return book

''' + s[end:]
# Standard warehouse scope only applies to quantity report. Financial report is company-wide.
s = s.replace('store_warehouse_id', 'warehouse_id')
s = s.replace("('state', '=', 'done'),", "('state', '=', 'done'),\n            ('company_id', '=', self.company_id.id),")
s = s.replace("(False, self.env.company.id)", "(False, self.company_id.id)")
s = s.replace("self.env.company", "self.company_id")
# Undo default accidentally changed by broad company replacement.
s = s.replace('default=lambda self: self.company_id', 'default=lambda self: self.env.company')
s = s.replace("('date', '<=', end)", "('date', '<', end)")
s = s.replace('excel_file = Workbook()', 'excel_file = self._new_workbook()')
s = s.replace('        excel_file.get_sheet_by_name\n', '')
s = s.replace('excel_file.create_sheet(self.single_product_id.default_code, 0)', 'excel_file.create_sheet(self._sheet_name(self.single_product_id.default_code), 0)')
s = s.replace('datetime=datetime.datetime.now()', 'datetime=fields.Datetime.context_timestamp(self, fields.Datetime.now())')
s = re.sub(r'jdatetime.datetime.fromgregorian\(\s*date=(move|line).date\).strftime\(\'%Y/%m/%d\'\)', r'self._local_date(\1.date)', s)
s = s.replace('"ریال"', 'self.company_id.currency_id.name')
s = s.replace('return excel_file', 'return self._finalize_workbook(excel_file)')
s = s.replace('safe_eval(self.multi_products_domain) if self.multi_products_domain else []', 'self._literal_domain(self.multi_products_domain)')
s = s.replace('safe_eval(self.category_domain) if self.category_domain else []', 'self._literal_domain(self.category_domain)')
s = s.replace('get_single_product_value_kardex(self):\n', 'get_single_product_value_kardex(self):\n        self._validate_report(value=True)\n', 1)
s = s.replace('get_single_product_qty_kardex(self):\n', 'get_single_product_qty_kardex(self):\n        self._validate_report()\n', 1)
s = s.replace('get_multi_products_kardex(self):\n', "get_multi_products_kardex(self):\n        self._validate_report(value=True, expected='multi')\n", 1)
s = s.replace('get_product_category_kardex(self):\n', "get_product_category_kardex(self):\n        self._validate_report(value=True, expected='category')\n", 1)
# Move quantities are stored in move UoM: group by that UoM before converting.
s = s.replace("['is_in'], ['quantity:sum', 'value:sum']", "['is_in', 'product_uom'], ['quantity:sum', 'value:sum']")
s = s.replace('for is_in, qty_sum, value_sum in', 'for is_in, uom, qty_sum, value_sum in')
s = s.replace('qty += sign * abs(qty_sum or 0.0)', 'qty += sign * uom._compute_quantity(abs(qty_sum or 0.0), self.single_product_id.uom_id, round=False)')
s = s.replace('    @staticmethod\n    def _kardex_move_amounts(move):', '    @staticmethod\n    def _kardex_move_amounts(move):')
s = s.replace('qty = abs(move.quantity or 0.0)', 'qty = move.product_uom._compute_quantity(abs(move.quantity or 0.0), move.product_id.uom_id, round=False)')
s = s.replace('unit = abs(move.price_unit or 0.0) or (value / qty if qty else 0.0)', 'unit = value / qty if qty else 0.0')
s = s.replace("['product_id', 'is_in']", "['product_id', 'is_in', 'product_uom']")
s = s.replace('for product, is_in, qty, value in', 'for product, is_in, uom, qty, value in')
s = s.replace('            sign = 1 if is_in else -1\n            b = buckets', '            qty = uom._compute_quantity(qty or 0.0, product.uom_id, round=False)\n            sign = 1 if is_in else -1\n            b = buckets')
s = s.replace("            b, k = buckets[product.id]", "            qty = uom._compute_quantity(qty or 0.0, product.uom_id, round=False)\n            b, k = buckets[product.id]")
s = s.replace('            categ_id = categ_of_product.get(product.id)', '            qty = uom._compute_quantity(qty or 0.0, product.uom_id, round=False)\n            categ_id = categ_of_product.get(product.id)')
s = s.replace('        categ_of_product =', "        for category in categories:\n            units = products.filtered(lambda p: p.categ_id == category).mapped('uom_id')\n            if len(units) > 1:\n                raise UserError(_('Category %s contains different product units. Use the product report instead.') % category.display_name)\n        categ_of_product =")
s = s.replace('list(safe_eval(self.multi_products_domain)) if self.multi_products_domain else []', 'self._literal_domain(self.multi_products_domain)')
s = s.replace('abs(move.value or 0.0)', '(move.value or 0.0)')
s = s.replace('abs(value_sum or 0.0)', '(value_sum or 0.0)')
s = s.replace('abs(value or 0.0)', '(value or 0.0)')
s = s.replace('categ.property_stock_valuation_account_id.display_name', 'categ.with_company(self.company_id).property_stock_valuation_account_id.display_name')
s = s.replace('sheet.cell(row=j, column=18).value = ""', 'sheet.cell(row=j, column=18).value = value_balance / qty_balance if qty_balance else 0')
s = s.replace('sheet.cell(row=5, column=9).value = init_qty', 'sheet.cell(row=5, column=9).value = init_qty\n        sheet.cell(row=5, column=12).value = init_qty')
s = s.replace("domain += [('is_storable', '=', True), ('active', 'in', (True, False))]", "domain += [('is_storable', '=', True), ('company_id', 'in', [False, self.company_id.id])]" )
s = s.replace("self.env['product.product'].search(domain)", "self.env['product.product'].with_context(active_test=False).search(domain)")
s = s.replace("('categ_id', 'in', categories.ids),", "('categ_id', 'in', categories.ids),\n            ('company_id', 'in', [False, self.company_id.id]),")
s = s.replace("            qty = uom._compute_quantity(qty or 0.0, product.uom_id, round=False)\n            sign = 1 if is_in else -1\n            b = buckets[categ_id]", "            sign = 1 if is_in else -1\n            b = buckets[categ_id]")
s = s.replace('        return Location.search([\n', '        return Location.with_context(active_test=False).search([\n')
s = s.replace("return Location.search([('id', 'child_of'", "return Location.with_context(active_test=False).search([('id', 'child_of'")
english = {
    'ابتدای دوره': 'Opening Balance', 'از': 'From', 'از تاریخ': 'Start Date',
    'انبارگردانی': 'Inventory Adjustment', 'انتقالی از سایر انبارها': 'Transfers In',
    'انتقالی به سایر انبارها': 'Transfers Out', 'به': 'To', 'تا تاریخ': 'End Date',
    'تاریخ': 'Date', 'تاریخ امروز': 'Generated On', 'تجمعی': 'Summary',
    'حساب ارزیابی انبار': 'Stock Valuation Account', 'حواله': 'Delivery',
    'دسته کالا': 'Product Category', 'ردیف': 'No.', 'رسید': 'Receipt',
    'شرح کالا': 'Product Name', 'شرکت': 'Company', 'شماره حواله': 'Delivery Reference',
    'شماره رسید': 'Receipt Reference', 'صادره': 'Outgoing', 'صادره طی دوره': 'Period Outgoing',
    'طرف حساب': 'Partner', 'عملیات': 'Operation', 'مانده': 'Balance',
    'مانده اول دوره': 'Opening Balance', 'مانده پایان دوره': 'Closing Balance',
    'مبلغ': 'Amount', 'مرجوعی از انبار': 'Returns to Vendor',
    'مرجوعی به انبار': 'Returns from Customer', 'مشخصات دسته کالا': 'Category Details',
    'مشخصات کالا': 'Product Details', 'مقدار': 'Quantity', 'موجودی اول دوره': 'Opening Stock',
    'واحد': 'Unit Cost', 'واحد کالا': 'Product UoM', 'وارده': 'Incoming',
    'وارده طی دوره': 'Period Incoming', 'کاردکس ': 'Kardex - ', 'کد کالا': 'Product Code',
    'گزارش انبار': 'Inventory Report', 'گزارش گردش موجودی دسته کالا': 'Inventory Movement by Product Category',
    'گزارش گردش موجودی کالاها': 'Inventory Movement by Product',
}
lines = s.splitlines(keepends=True)
starts = [0]
for line in lines: starts.append(starts[-1] + len(line))
changes = []
for node in ast.walk(ast.parse(s)):
    if isinstance(node, ast.Constant) and isinstance(node.value, str) and node.value in english:
        # AST columns count UTF-8 bytes, while Python slicing counts characters.
        begin = starts[node.lineno - 1] + len(lines[node.lineno - 1].encode()[:node.col_offset].decode())
        end = starts[node.end_lineno - 1] + len(lines[node.end_lineno - 1].encode()[:node.end_col_offset].decode())
        changes.append((begin, end, repr(english[node.value])))
for begin, end, replacement in sorted(changes, reverse=True):
    s = s[:begin] + replacement + s[end:]
s = s.replace('sheet.sheet_view.rightToLeft = True', 'sheet.sheet_view.rightToLeft = False')
s = s.replace('Alignment(horizontal="center", vertical="center")', 'Alignment(horizontal="center", vertical="center", wrap_text=True)')
s = s.replace("sheet.column_dimensions['B'].width = 36", "sheet.column_dimensions['A'].width = 24 if self.type == 'category' else 14\n            sheet.column_dimensions['B'].width = 40\n            for row_number in (3, 4, 5, 6):\n                sheet.row_dimensions[row_number].height = 32")
p.write_text(s, encoding='utf-8')
p = target / '__manifest__.py'
s = p.read_text(encoding='utf-8').replace("'version': '1.0'", "'version': '19.0.1.0.0',\n    'external_dependencies': {'python': ['openpyxl', 'jdatetime']}")
s = s.replace("'stock_landed_costs'", "'stock_landed_costs'")
p.write_text(s, encoding='utf-8')
p = target / 'security/ir.model.access.csv'
p.write_text(p.read_text().replace('base.group_user', 'stock.group_stock_manager'), encoding='utf-8')
p = target / 'wizard/kardex_xlsx_report.xml'
s = p.read_text(encoding='utf-8').replace('<group>\n                    <group>', '<group>\n                    <group>\n                        <field name="company_id" groups="base.group_multi_company"/>')
s = s.replace('required="type == \'multi\'"', '').replace('required="type  == \'category\'"', '')
s = s.replace('name="warehouse_id" invisible=" type != \'single\'"', 'name="warehouse_id" domain="[(\'company_id\', \'=\', company_id)]" invisible=" type != \'single\'"')
s = s.replace("[('warehouse_id', '=', warehouse_id)]", "[('usage', '=', 'internal'), ('company_id', 'in', [False, company_id])]")
s = s.replace('sequence="1000"', 'sequence="1000" groups="stock.group_stock_manager"')
s = s.replace('<footer>', '<div class="alert alert-info" role="status">Quantity Kardex follows the selected location/warehouse. Value and aggregated reports cover the whole selected company, in its currency. Amounts are current recorded stock-move values, not a historical general-ledger valuation. Category reports require one product unit per category.</div>\n                <footer>')
p.write_text(s, encoding='utf-8')
(target.parent / 'requirements.txt').write_text('openpyxl==3.1.5\njdatetime==5.2.0\n', encoding='utf-8')
print(target)

