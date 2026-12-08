from odoo import models, fields, api, _
from odoo.exceptions import UserError, AccessError
from ast import literal_eval
import re
import pytz
from collections import defaultdict

import base64
import datetime
import jdatetime
from io import BytesIO

from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.styles.borders import Border, Side, BORDER_THIN


class KardexReportWizard(models.TransientModel):
    _name = 'artarad.kardex.report.wizard'
    _description = 'Inventory Kardex Export'
    _check_company_auto = True

    date_start = fields.Date(string="Date Start", required=True, default=lambda self: fields.Date.context_today(self).replace(day=1))
    date_end = fields.Date(string="Date End", required=True, default=fields.Date.context_today)
    type = fields.Selection([('single', 'Single Product'), ('multi', 'Multi Products'),('category', 'Category')], default='single', required=True)
    single_product_id = fields.Many2one('product.product')
    multi_products_domain = fields.Char()
    category_domain = fields.Char()
    company_id = fields.Many2one('res.company', required=True, default=lambda self: self.env.company)
    warehouse_id = fields.Many2one('stock.warehouse', check_company=True)
    location_id = fields.Many2one('stock.location', check_company=True)
    generated_file_content = fields.Binary()


    def _validate_report(self, value=False, expected='single'):
        self.ensure_one()
        self.check_access('read')
        if not (
            self.env.user.has_group('stock.group_stock_manager')
            or self.env.user.has_group('artarad_kardex.group_kardex_export')
        ):
            raise AccessError(_('You need Kardex Export access to export this report.'))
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
        return re.sub(r'[\\/*?:\[\]]', '_', value or 'Kardex')[:31] or 'Kardex'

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
            sheet.column_dimensions['A'].width = 24 if self.type == 'category' else 14
            sheet.column_dimensions['B'].width = 40
            for row_number in (3, 4, 5, 6):
                sheet.row_dimensions[row_number].height = 32
            for col in ('C', 'D', 'E', 'F', 'G', 'H'):
                sheet.column_dimensions[col].width = 20
        return book

    def _kardex_base_domain(self):
        """حرکات انباری ارزش‌گذاری‌شده: فقط ورود یا خروج واقعی."""
        domain = [
            ('state', '=', 'done'),
            ('company_id', '=', self.company_id.id),
            ('is_dropship', '=', False),
            '|', ('is_in', '=', True), ('is_out', '=', True),
        ]
        if self.warehouse_id:
            domain += [
                '|',
                ('location_id.warehouse_id', '=', self.warehouse_id.id),
                ('location_dest_id.warehouse_id', '=', self.warehouse_id.id),
            ]
        if self.location_id:
            domain += [
                '|',
                ('location_id', 'child_of', self.location_id.id),
                ('location_dest_id', 'child_of', self.location_id.id),
            ]
        return domain

    def _kardex_opening_balance(self, extra_domain):
        """ابتدای دوره = جمع ورودها منهای جمع خروج‌ها، پیش از تاریخ شروع."""
        start, _end = self._kardex_date_bounds()
        domain = self._kardex_base_domain() + extra_domain + [('date', '<', start)]
        qty = value = 0.0
        for is_in, uom, qty_sum, value_sum in self.env['stock.move']._read_group(
                domain, ['is_in', 'product_uom'], ['quantity:sum', 'value:sum']):
            sign = 1 if is_in else -1
            qty += sign * uom._compute_quantity(abs(qty_sum or 0.0), self.single_product_id.uom_id, round=False)
            value += sign * (value_sum or 0.0)
        return qty, value

    @staticmethod
    def _kardex_move_amounts(move):
        """مقدار، بهای واحد و مبلغ، همیشه مثبت و مستقل از قرارداد علامت."""
        qty = move.product_uom._compute_quantity(abs(move.quantity or 0.0), move.product_id.uom_id, round=False)
        value = (move.value or 0.0)
        unit = value / qty if qty else 0.0
        return qty, unit, value

    def get_single_product_value_kardex(self):
        self._validate_report(value=True)
        excel_file = self._new_workbook()

        # indicate cells attribute
        align = Alignment(horizontal="center", vertical="center", wrap_text=True)
        heading_font = Font(name='tahoma', size=10, bold=True, color="00000000")
        content_font = Font(name='tahoma', size=9, color="00000080", )
        valuefont = Font(name='tahoma', size=9, color="00800000")
        fill = PatternFill(bgColor="00C0C0C0")

        sheet = excel_file.create_sheet(self._sheet_name(self.single_product_id.default_code), 0)
        sheet.sheet_view.rightToLeft = False
        sheet.merge_cells('A1:S1')

        sheet.cell(row=1, column=1).value = 'Kardex - ' + self.single_product_id.name
        sheet.cell(row=1, column=1).alignment = align
        sheet.cell(row=1, column=1).font = heading_font

        sheet.cell(row=2, column=1).value = 'Company'
        sheet.merge_cells('B2:K2')
        sheet.cell(row=2, column=2).value = self.company_id.name
        sheet.cell(row=2, column=1).font = heading_font
        sheet.cell(row=2, column=2).font = valuefont
        sheet.cell(row=2, column=2).alignment = align
        # sheet.cell(row=2, column=2).border = border
        sheet.merge_cells('L2:O2')
        sheet.cell(row=2, column=12).value = 'Generated On'
        sheet.cell(row=2, column=12).font = heading_font
        sheet.cell(row=2, column=12).alignment = align
        sheet.merge_cells('P2:S2')
        sheet.cell(row=2, column=16).value = jdatetime.datetime.fromgregorian(
            datetime=fields.Datetime.context_timestamp(self, fields.Datetime.now())).strftime('%Y/%m/%d %H:%M:%S')
        sheet.cell(row=2, column=16).font = valuefont
        sheet.cell(row=2, column=16).alignment = align

        sheet.cell(row=3, column=1).value = 'Start Date'
        sheet.cell(row=3, column=2).value = jdatetime.datetime.fromgregorian(date=self.date_start).strftime('%Y/%m/%d')
        sheet.cell(row=3, column=3).value = 'End Date'
        sheet.cell(row=3, column=4).value = jdatetime.datetime.fromgregorian(date=self.date_end).strftime('%Y/%m/%d')
        sheet.merge_cells('I3:J3')
        sheet.cell(row=3, column=9).value = 'Opening Stock'
        sheet.merge_cells('K3:M3')
        sheet.cell(row=3, column=11).value = 'Incoming'
        sheet.merge_cells('N3:P3')
        sheet.cell(row=3, column=14).value = 'Outgoing'
        sheet.merge_cells('Q3:S3')
        sheet.cell(row=3, column=17).value = 'Balance'
        for c in range(1, 19):
            sheet.cell(row=3, column=c).font = heading_font
            sheet.cell(row=3, column=c).alignment = align

        sheet.cell(row=4, column=1).value = 'No.'
        sheet.cell(row=4, column=2).value = 'Operation'
        sheet.cell(row=4, column=3).value = 'Date'
        sheet.cell(row=4, column=4).value = 'Receipt Reference'
        sheet.cell(row=4, column=5).value = 'Delivery Reference'
        sheet.cell(row=4, column=6).value = 'From'
        sheet.cell(row=4, column=7).value = 'To'
        sheet.cell(row=4, column=8).value = 'Partner'
        sheet.cell(row=4, column=9).value = 'Quantity'
        sheet.cell(row=4, column=10).value = self.company_id.currency_id.name
        sheet.cell(row=4, column=11).value = 'Quantity'
        sheet.cell(row=4, column=12).value = 'Unit Cost'
        sheet.cell(row=4, column=13).value = self.company_id.currency_id.name
        sheet.cell(row=4, column=14).value = 'Quantity'
        sheet.cell(row=4, column=15).value = 'Unit Cost'
        sheet.cell(row=4, column=16).value = self.company_id.currency_id.name
        sheet.cell(row=4, column=17).value = 'Quantity'
        sheet.cell(row=4, column=18).value = 'Unit Cost'
        sheet.cell(row=4, column=19).value = self.company_id.currency_id.name
        for c in range(1, 19):
            sheet.cell(row=4, column=c).font = heading_font
            sheet.cell(row=4, column=c).alignment = align

        i = 1
        product = self.single_product_id
        qty_balance, value_balance = self._kardex_opening_balance(
            [('product_id', '=', product.id)]
        )

        sheet.cell(row=5, column=1).value = i
        sheet.cell(row=5, column=2).value = 'Opening Balance'
        sheet.cell(row=5, column=9).value = qty_balance
        sheet.cell(row=5, column=10).value = value_balance
        sheet.cell(row=5, column=17).value = qty_balance
        sheet.cell(row=5, column=19).value = value_balance
        for c in range(1, 19):
            sheet.cell(row=5, column=c).font = content_font
            sheet.cell(row=5, column=c).alignment = align
            sheet.cell(row=5, column=c).fill = fill
        i = i + 1
        j = 6

        start, end = self._kardex_date_bounds()
        period_domain = self._kardex_base_domain() + [
            ('product_id', '=', product.id),
            ('date', '>=', start),
            ('date', '<', end),
        ]
        moves = self.env['stock.move'].search(period_domain, order='date, id')
        moves.mapped('picking_id.partner_id')  # پیش‌واکشی گروهی

        for move in moves:
            qty, unit, value = self._kardex_move_amounts(move)

            sheet.cell(row=j, column=1).value = i
            sheet.cell(row=j, column=2).value = move.picking_type_id.code or 'Inventory Adjustment'
            sheet.cell(row=j, column=3).value = self._local_date(move.date)
            sheet.cell(row=j, column=4).value = move.reference if move.is_in else "-"
            sheet.cell(row=j, column=5).value = move.reference if move.is_out else "-"
            sheet.cell(row=j, column=6).value = move.location_id.display_name
            sheet.cell(row=j, column=7).value = move.location_dest_id.display_name
            sheet.cell(row=j, column=8).value = move.picking_id.partner_id.name or '-'

            if move.is_in:
                sheet.cell(row=j, column=11).value = qty
                sheet.cell(row=j, column=12).value = unit
                sheet.cell(row=j, column=13).value = value
                qty_balance += qty
                value_balance += value
            else:
                sheet.cell(row=j, column=14).value = qty
                sheet.cell(row=j, column=15).value = unit
                sheet.cell(row=j, column=16).value = value
                qty_balance -= qty
                value_balance -= value

            sheet.cell(row=j, column=17).value = qty_balance
            sheet.cell(row=j, column=18).value = value_balance / qty_balance if qty_balance else 0
            sheet.cell(row=j, column=19).value = value_balance
            for c in range(1, 20):
                sheet.cell(row=j, column=c).font = content_font
                sheet.cell(row=j, column=c).alignment = align
                sheet.cell(row=j, column=c).fill = fill
            j = j + 1
            i = i + 1
        return self._finalize_workbook(excel_file)

    def _kardex_scope_locations(self):
        """مکان‌هایی که «داخل» گزارش حساب می‌شوند."""
        Location = self.env['stock.location']
        if self.location_id:
            return Location.with_context(active_test=False).search([('id', 'child_of', self.location_id.id)])
        if self.warehouse_id:
            return Location.with_context(active_test=False).search([('id', 'child_of', self.warehouse_id.view_location_id.id)])
        return Location.with_context(active_test=False).search([
            ('usage', '=', 'internal'),
            ('company_id', 'in', (False, self.company_id.id)),
        ])

    @staticmethod
    def _kardex_direction(src, dst, scope_ids):
        """1 = وارده، -1 = صادره، 0 = انتقال درون محدوده یا بی‌ارتباط."""
        src_in = src.id in scope_ids
        dst_in = dst.id in scope_ids
        if dst_in and not src_in:
            return 1
        if src_in and not dst_in:
            return -1
        return 0

    def _kardex_qty_opening(self, product, scope_ids):
        start, _end = self._kardex_date_bounds()
        ids = list(scope_ids)
        domain = [
            ('product_id', '=', product.id),
            ('state', '=', 'done'),
            ('company_id', '=', self.company_id.id),
            ('date', '<', start),
            '|', ('location_id', 'in', ids), ('location_dest_id', 'in', ids),
        ]
        qty = 0.0
        for src, dst, qty_sum in self.env['stock.move.line']._read_group(
                domain, ['location_id', 'location_dest_id'], ['quantity_product_uom:sum']):
            qty += self._kardex_direction(src, dst, scope_ids) * abs(qty_sum or 0.0)
        return qty

    def get_single_product_qty_kardex(self):
        self._validate_report()
        excel_file = self._new_workbook()

        # indicate cells attribute
        align = Alignment(horizontal="center", vertical="center", wrap_text=True)
        heading_font = Font(name='tahoma', size=10, bold=True, color="00000000")
        content_font = Font(name='tahoma', size=9, color="00000080", )
        valuefont = Font(name='tahoma', size=9, color="00800000")
        fill = PatternFill(bgColor="00C0C0C0")

        sheet = excel_file.create_sheet(self._sheet_name(self.single_product_id.default_code), 0)
        sheet.sheet_view.rightToLeft = False
        sheet.merge_cells('A1:L1')

        # for c in [1, 4, 7, 10, 13]:
        #     sheet.cell(row=2, column=c).alignment = align
        #     sheet.cell(row=2, column=c).font = heading_font

        # border = Border(top=Side(border_style="double", color="ff0000"), left=Side(border_style="double", color="ff0000"),
        #                 right=Side(border_style="double", color="ff0000"), bottom=Side(border_style="double", color="ff0000"))
        sheet.cell(row=1, column=1).value = 'Kardex - ' + self.single_product_id.name
        sheet.cell(row=1, column=1).alignment = align
        sheet.cell(row=1, column=1).font = heading_font

        sheet.cell(row=2, column=1).value = 'Company'
        sheet.merge_cells('B2:C2')
        sheet.cell(row=2, column=2).value = self.company_id.name
        sheet.cell(row=2, column=1).font = heading_font
        sheet.cell(row=2, column=2).font = valuefont
        # sheet.cell(row=2, column=2).border = border

        sheet.cell(row=2, column=10).value = 'Generated On'
        sheet.cell(row=2, column=10).font = heading_font
        sheet.merge_cells('k2:l2')
        sheet.cell(row=2, column=11).value = jdatetime.datetime.fromgregorian(
            datetime=fields.Datetime.context_timestamp(self, fields.Datetime.now())).strftime('%Y/%m/%d %H:%M:%S')
        sheet.cell(row=2, column=11).font = valuefont

        sheet.cell(row=3, column=1).value = 'Start Date'
        sheet.cell(row=3, column=2).value = jdatetime.datetime.fromgregorian(date=self.date_start).strftime('%Y/%m/%d')
        sheet.cell(row=3, column=3).value = 'End Date'
        sheet.cell(row=3, column=4).value = jdatetime.datetime.fromgregorian(date=self.date_end).strftime('%Y/%m/%d')

        sheet.cell(row=3, column=9).value = 'Opening Stock'
        sheet.cell(row=3, column=10).value = 'Incoming'
        sheet.cell(row=3, column=11).value = 'Outgoing'
        sheet.cell(row=3, column=12).value = 'Balance'
        for c in range(1, 13):
            sheet.cell(row=3, column=c).font = heading_font
            sheet.cell(row=3, column=c).alignment = align

        sheet.cell(row=4, column=1).value = 'No.'
        sheet.cell(row=4, column=2).value = 'Operation'
        sheet.cell(row=4, column=3).value = 'Date'
        sheet.cell(row=4, column=4).value = 'Receipt Reference'
        sheet.cell(row=4, column=5).value = 'Delivery Reference'
        sheet.cell(row=4, column=6).value = 'From'
        sheet.cell(row=4, column=7).value = 'To'
        sheet.cell(row=4, column=8).value = 'Partner'
        sheet.cell(row=4, column=9).value = 'Quantity'
        sheet.cell(row=4, column=10).value = 'Quantity'
        sheet.cell(row=4, column=11).value = 'Quantity'
        sheet.cell(row=4, column=12).value = 'Quantity'
        for c in range(1, 13):
            sheet.cell(row=4, column=c).font = heading_font
            sheet.cell(row=4, column=c).alignment = align

        i = 1
        product = self.single_product_id
        scope = self._kardex_scope_locations()
        scope_ids = set(scope.ids)
        init_qty = self._kardex_qty_opening(product, scope_ids)

        sheet.cell(row=5, column=1).value = i
        sheet.cell(row=5, column=2).value = 'Opening Balance'
        for c in (3, 4, 5, 6, 7, 8, 10, 11, 12):
            sheet.cell(row=5, column=c).value = "-"
        sheet.cell(row=5, column=9).value = init_qty
        sheet.cell(row=5, column=12).value = init_qty
        for c in range(1, 13):
            sheet.cell(row=5, column=c).font = content_font
            sheet.cell(row=5, column=c).alignment = align
            sheet.cell(row=5, column=c).fill = fill
        i = i + 1
        j = 6

        start, end = self._kardex_date_bounds()
        lines = self.env['stock.move.line'].search([
            ('product_id', '=', product.id),
            ('state', '=', 'done'),
            ('company_id', '=', self.company_id.id),
            ('date', '>=', start),
            ('date', '<', end),
            '|', ('location_id', 'in', scope.ids), ('location_dest_id', 'in', scope.ids),
        ], order='date, id')
        lines.mapped('picking_id.partner_id')          # پیش‌واکشی گروهی

        for line in lines:
            direction = self._kardex_direction(line.location_id, line.location_dest_id, scope_ids)
            if not direction:
                continue                               # انتقال درون محدوده، مانده را تغییر نمی‌دهد
            qty = abs(line.quantity_product_uom or 0.0)

            sheet.cell(row=j, column=1).value = i
            sheet.cell(row=j, column=2).value = line.picking_type_id.code or 'Inventory Adjustment'
            sheet.cell(row=j, column=3).value = self._local_date(line.date)
            sheet.cell(row=j, column=4).value = line.reference if direction > 0 else "-"
            sheet.cell(row=j, column=5).value = line.reference if direction < 0 else "-"
            sheet.cell(row=j, column=6).value = line.location_id.display_name
            sheet.cell(row=j, column=7).value = line.location_dest_id.display_name
            sheet.cell(row=j, column=8).value = line.picking_id.partner_id.name or '-'
            sheet.cell(row=j, column=9).value = 0
            sheet.cell(row=j, column=10).value = qty if direction > 0 else 0
            sheet.cell(row=j, column=11).value = -qty if direction < 0 else 0

            init_qty += direction * qty
            sheet.cell(row=j, column=12).value = init_qty

            for c in range(1, 13):
                sheet.cell(row=j, column=c).font = content_font
                sheet.cell(row=j, column=c).alignment = align
                sheet.cell(row=j, column=c).fill = fill
            j = j + 1
            i = i + 1

        return self._finalize_workbook(excel_file)

    def _kardex_multi_buckets(self, products):
        start, end = self._kardex_date_bounds()
        Move = self.env['stock.move']

        base = [
            ('product_id', 'in', products.ids),
            ('state', '=', 'done'),
            ('company_id', '=', self.company_id.id),
            ('is_dropship', '=', False),
            '|', ('is_in', '=', True), ('is_out', '=', True),
        ]
        period = base + [('date', '>=', start), ('date', '<', end)]
        aggregates = ['quantity:sum', 'value:sum']

        keys = ('open_q', 'open_v', 'in_q', 'in_v', 'rin_q', 'rin_v',
                'out_q', 'out_v', 'rout_q', 'rout_v')
        buckets = defaultdict(lambda: dict.fromkeys(keys, 0.0))

        # ۱) مانده اول دوره = ورودها منهای خروج‌های قبل از تاریخ شروع
        for product, is_in, uom, qty, value in Move._read_group(
                base + [('date', '<', start)], ['product_id', 'is_in', 'product_uom'], aggregates):
            qty = uom._compute_quantity(qty or 0.0, product.uom_id, round=False)
            sign = 1 if is_in else -1
            b = buckets[product.id]
            b['open_q'] += sign * abs(qty or 0.0)
            b['open_v'] += sign * (value or 0.0)

        # ۲) گردش عادی دوره
        for product, is_in, uom, qty, value in Move._read_group(
                period + [('origin_returned_move_id', '=', False)],
                ['product_id', 'is_in', 'product_uom'], aggregates):
            qty = uom._compute_quantity(qty or 0.0, product.uom_id, round=False)
            b, k = buckets[product.id], 'in' if is_in else 'out'
            b[f'{k}_q'] += abs(qty or 0.0)
            b[f'{k}_v'] += (value or 0.0)

        # ۳) مرجوعی‌های دوره
        for product, is_in, uom, qty, value in Move._read_group(
                period + [('origin_returned_move_id', '!=', False)],
                ['product_id', 'is_in', 'product_uom'], aggregates):
            qty = uom._compute_quantity(qty or 0.0, product.uom_id, round=False)
            b, k = buckets[product.id], 'rin' if is_in else 'rout'
            b[f'{k}_q'] += abs(qty or 0.0)
            b[f'{k}_v'] += (value or 0.0)

        return buckets

    def get_multi_products_kardex(self):
        self._validate_report(value=True, expected='multi')
        excel_file = self._new_workbook()

        # indicate cells attribute
        align = Alignment(horizontal="center", vertical="center", wrap_text=True)
        heading_font = Font(name='tahoma', size=10, bold=True, color="00000000")
        content_font = Font(name='tahoma', size=9, color="00000000")

        sheet = excel_file.create_sheet('Summary', 0)
        sheet.sheet_view.rightToLeft = False

        sheet.merge_cells('A1:S1')
        sheet.cell(row=1, column=1).value = self.company_id.display_name
        sheet.cell(row=1, column=1).alignment = align
        sheet.cell(row=1, column=1).font = heading_font

        sheet.merge_cells('A2:S2')
        sheet.cell(row=2, column=1).value = 'Inventory Report'
        sheet.cell(row=2, column=1).font = heading_font
        sheet.cell(row=2, column=1).alignment = align

        sheet.merge_cells('A3:S3')
        sheet.cell(row=3, column=1).value = 'Inventory Movement by Product'
        sheet.cell(row=3, column=1).font = heading_font
        sheet.cell(row=3, column=1).alignment = align

        sheet.merge_cells('A4:C4')
        sheet.cell(row=4, column=1).value = 'Product Details'
        sheet.cell(row=4, column=1).font = content_font
        sheet.cell(row=4, column=1).alignment = align

        sheet.merge_cells('D4:E4')
        sheet.cell(row=4, column=4).value = 'Opening Balance'
        sheet.cell(row=4, column=4).font = content_font
        sheet.cell(row=4, column=4).alignment = align

        sheet.merge_cells('F4:K4')
        sheet.cell(row=4, column=6).value = 'Period Incoming'
        sheet.cell(row=4, column=6).font = content_font
        sheet.cell(row=4, column=6).alignment = align

        sheet.merge_cells('L4:Q4')
        sheet.cell(row=4, column=12).value = 'Period Outgoing'
        sheet.cell(row=4, column=12).font = content_font
        sheet.cell(row=4, column=12).alignment = align

        sheet.merge_cells('R4:S4')
        sheet.cell(row=4, column=18).value = 'Closing Balance'
        sheet.cell(row=4, column=18).font = content_font
        sheet.cell(row=4, column=18).alignment = align

        # sheet.merge_cells('A5:A6')
        # sheet.cell(row=5, column=1).value = 'نام انبار'
        # sheet.cell(row=5, column=1).font = content_font
        # sheet.cell(row=5, column=1).alignment = align

        sheet.merge_cells('A5:A6')
        sheet.cell(row=5, column=1).value = 'Product Code'
        sheet.cell(row=5, column=1).font = content_font
        sheet.cell(row=5, column=1).alignment = align

        sheet.merge_cells('B5:B6')
        sheet.cell(row=5, column=2).value = 'Product Name'
        sheet.cell(row=5, column=2).font = content_font
        sheet.cell(row=5, column=2).alignment = align

        sheet.merge_cells('C5:C6')
        sheet.cell(row=5, column=3).value = 'Product UoM'
        sheet.cell(row=5, column=3).font = content_font
        sheet.cell(row=5, column=3).alignment = align

        sheet.merge_cells('D5:D6')
        sheet.cell(row=5, column=4).value = 'Quantity'
        sheet.cell(row=5, column=4).font = content_font
        sheet.cell(row=5, column=4).alignment = align

        sheet.merge_cells('E5:E6')
        sheet.cell(row=5, column=5).value = 'Amount'
        sheet.cell(row=5, column=5).font = content_font
        sheet.cell(row=5, column=5).alignment = align

        sheet.merge_cells('F5:G5')
        sheet.cell(row=5, column=6).value = 'Receipt'
        sheet.cell(row=5, column=6).font = content_font
        sheet.cell(row=5, column=6).alignment = align

        sheet.merge_cells('H5:I5')
        sheet.cell(row=5, column=8).value = 'Returns from Customer'
        sheet.cell(row=5, column=8).font = content_font
        sheet.cell(row=5, column=8).alignment = align

        sheet.merge_cells('J5:K5')
        sheet.cell(row=5, column=10).value = 'Transfers In'
        sheet.cell(row=5, column=10).font = content_font
        sheet.cell(row=5, column=10).alignment = align

        sheet.merge_cells('L5:M5')
        sheet.cell(row=5, column=12).value = 'Delivery'
        sheet.cell(row=5, column=12).font = content_font
        sheet.cell(row=5, column=12).alignment = align

        sheet.merge_cells('N5:O5')
        sheet.cell(row=5, column=14).value = 'Returns to Vendor'
        sheet.cell(row=5, column=14).font = content_font
        sheet.cell(row=5, column=14).alignment = align

        sheet.merge_cells('P5:Q5')
        sheet.cell(row=5, column=16).value = 'Transfers Out'
        sheet.cell(row=5, column=16).font = content_font
        sheet.cell(row=5, column=16).alignment = align

        sheet.merge_cells('R5:R6')
        sheet.cell(row=5, column=18).value = 'Quantity'
        sheet.cell(row=5, column=18).font = content_font
        sheet.cell(row=5, column=18).alignment = align

        sheet.merge_cells('S5:S6')
        sheet.cell(row=5, column=19).value = 'Amount'
        sheet.cell(row=5, column=19).font = content_font
        sheet.cell(row=5, column=19).alignment = align

        sheet.cell(row=6, column=6).value = 'Quantity'
        sheet.cell(row=6, column=6).font = content_font
        sheet.cell(row=6, column=6).alignment = align

        sheet.cell(row=6, column=7).value = 'Amount'
        sheet.cell(row=6, column=7).font = content_font
        sheet.cell(row=6, column=7).alignment = align

        sheet.cell(row=6, column=8).value = 'Quantity'
        sheet.cell(row=6, column=8).font = content_font
        sheet.cell(row=6, column=8).alignment = align

        sheet.cell(row=6, column=9).value = 'Amount'
        sheet.cell(row=6, column=9).font = content_font
        sheet.cell(row=6, column=9).alignment = align

        sheet.cell(row=6, column=10).value = 'Quantity'
        sheet.cell(row=6, column=10).font = content_font
        sheet.cell(row=6, column=10).alignment = align

        sheet.cell(row=6, column=11).value = 'Amount'
        sheet.cell(row=6, column=11).font = content_font
        sheet.cell(row=6, column=11).alignment = align

        sheet.cell(row=6, column=12).value = 'Quantity'
        sheet.cell(row=6, column=12).font = content_font
        sheet.cell(row=6, column=12).alignment = align

        sheet.cell(row=6, column=13).value = 'Amount'
        sheet.cell(row=6, column=13).font = content_font
        sheet.cell(row=6, column=13).alignment = align

        sheet.cell(row=6, column=14).value = 'Quantity'
        sheet.cell(row=6, column=14).font = content_font
        sheet.cell(row=6, column=14).alignment = align

        sheet.cell(row=6, column=15).value = 'Amount'
        sheet.cell(row=6, column=15).font = content_font
        sheet.cell(row=6, column=15).alignment = align

        sheet.cell(row=6, column=16).value = 'Quantity'
        sheet.cell(row=6, column=16).font = content_font
        sheet.cell(row=6, column=16).alignment = align

        sheet.cell(row=6, column=17).value = 'Amount'
        sheet.cell(row=6, column=17).font = content_font
        sheet.cell(row=6, column=17).alignment = align

        i = 7
        domain = self._literal_domain(self.multi_products_domain)
        domain += [('is_storable', '=', True), ('company_id', 'in', [False, self.company_id.id])]

        products = self.env['product.product'].with_context(active_test=False).search(domain)
        buckets = self._kardex_multi_buckets(products)

        for product in products:
            b = buckets[product.id]

            sheet.cell(row=i, column=1).value = product.default_code
            sheet.cell(row=i, column=2).value = product.display_name
            sheet.cell(row=i, column=3).value = product.uom_id.name

            sheet.cell(row=i, column=4).value = b['open_q']
            sheet.cell(row=i, column=5).value = b['open_v']

            sheet.cell(row=i, column=6).value = b['in_q']
            sheet.cell(row=i, column=7).value = b['in_v']

            sheet.cell(row=i, column=8).value = b['rin_q']
            sheet.cell(row=i, column=9).value = b['rin_v']

            sheet.cell(row=i, column=12).value = -b['out_q']
            sheet.cell(row=i, column=13).value = -b['out_v']

            sheet.cell(row=i, column=14).value = -b['rout_q']
            sheet.cell(row=i, column=15).value = -b['rout_v']

            sheet.cell(row=i, column=18).value = (
                b['open_q'] + b['in_q'] + b['rin_q'] - b['out_q'] - b['rout_q'])
            sheet.cell(row=i, column=19).value = (
                b['open_v'] + b['in_v'] + b['rin_v'] - b['out_v'] - b['rout_v'])

            i = i + 1

        return self._finalize_workbook(excel_file)

    def _kardex_categ_buckets(self, categories):
        start, end = self._kardex_date_bounds()
        Move = self.env['stock.move']

        products = self.env['product.product'].with_context(active_test=False).search([
            ('categ_id', 'in', categories.ids),
            ('company_id', 'in', [False, self.company_id.id]),
            ('is_storable', '=', True),
        ])
        for category in categories:
            units = products.filtered(lambda p: p.categ_id == category).mapped('uom_id')
            if len(units) > 1:
                raise UserError(_('Category %s contains different product units. Use the product report instead.') % category.display_name)
        categ_of_product = {p.id: p.categ_id.id for p in products}

        base = [
            ('product_id', 'in', products.ids),
            ('state', '=', 'done'),
            ('company_id', '=', self.company_id.id),
            ('is_dropship', '=', False),
            '|', ('is_in', '=', True), ('is_out', '=', True),
        ]
        period = base + [('date', '>=', start), ('date', '<', end)]
        aggregates = ['quantity:sum', 'value:sum']

        keys = ('open_q', 'open_v', 'in_q', 'in_v', 'rin_q', 'rin_v',
                'out_q', 'out_v', 'rout_q', 'rout_v')
        buckets = defaultdict(lambda: dict.fromkeys(keys, 0.0))

        # ۱) مانده اول دوره
        for product, is_in, uom, qty, value in Move._read_group(
                base + [('date', '<', start)], ['product_id', 'is_in', 'product_uom'], aggregates):
            qty = uom._compute_quantity(qty or 0.0, product.uom_id, round=False)
            categ_id = categ_of_product.get(product.id)
            if not categ_id:
                continue
            sign = 1 if is_in else -1
            b = buckets[categ_id]
            b['open_q'] += sign * abs(qty or 0.0)
            b['open_v'] += sign * (value or 0.0)

        # ۲) گردش عادی دوره
        for product, is_in, uom, qty, value in Move._read_group(
                period + [('origin_returned_move_id', '=', False)],
                ['product_id', 'is_in', 'product_uom'], aggregates):
            qty = uom._compute_quantity(qty or 0.0, product.uom_id, round=False)
            categ_id = categ_of_product.get(product.id)
            if not categ_id:
                continue
            b, k = buckets[categ_id], 'in' if is_in else 'out'
            b[f'{k}_q'] += abs(qty or 0.0)
            b[f'{k}_v'] += (value or 0.0)

        # ۳) مرجوعی‌های دوره
        for product, is_in, uom, qty, value in Move._read_group(
                period + [('origin_returned_move_id', '!=', False)],
                ['product_id', 'is_in', 'product_uom'], aggregates):
            qty = uom._compute_quantity(qty or 0.0, product.uom_id, round=False)
            categ_id = categ_of_product.get(product.id)
            if not categ_id:
                continue
            b, k = buckets[categ_id], 'rin' if is_in else 'rout'
            b[f'{k}_q'] += abs(qty or 0.0)
            b[f'{k}_v'] += (value or 0.0)

        return buckets


    def get_product_category_kardex(self):
        self._validate_report(value=True, expected='category')
        excel_file = self._new_workbook()

        # indicate cells attribute
        align = Alignment(horizontal="center", vertical="center", wrap_text=True)
        heading_font = Font(name='tahoma', size=10, bold=True, color="00000000")
        content_font = Font(name='tahoma', size=9, color="00000000")

        sheet = excel_file.create_sheet('Summary', 0)
        sheet.sheet_view.rightToLeft = False

        sheet.merge_cells('A1:S1')
        sheet.cell(row=1, column=1).value = self.company_id.display_name
        sheet.cell(row=1, column=1).alignment = align
        sheet.cell(row=1, column=1).font = heading_font

        sheet.merge_cells('A2:S2')
        sheet.cell(row=2, column=1).value = 'Inventory Report'
        sheet.cell(row=2, column=1).font = heading_font
        sheet.cell(row=2, column=1).alignment = align

        sheet.merge_cells('A3:S3')
        sheet.cell(row=3, column=1).value = 'Inventory Movement by Product Category'
        sheet.cell(row=3, column=1).font = heading_font
        sheet.cell(row=3, column=1).alignment = align

        sheet.merge_cells('A4:C4')
        sheet.cell(row=4, column=1).value = 'Category Details'
        sheet.cell(row=4, column=1).font = content_font
        sheet.cell(row=4, column=1).alignment = align

        sheet.merge_cells('D4:E4')
        sheet.cell(row=4, column=4).value = 'Opening Balance'
        sheet.cell(row=4, column=4).font = content_font
        sheet.cell(row=4, column=4).alignment = align

        sheet.merge_cells('F4:K4')
        sheet.cell(row=4, column=6).value = 'Period Incoming'
        sheet.cell(row=4, column=6).font = content_font
        sheet.cell(row=4, column=6).alignment = align

        sheet.merge_cells('L4:Q4')
        sheet.cell(row=4, column=12).value = 'Period Outgoing'
        sheet.cell(row=4, column=12).font = content_font
        sheet.cell(row=4, column=12).alignment = align

        sheet.merge_cells('R4:S4')
        sheet.cell(row=4, column=18).value = 'Closing Balance'
        sheet.cell(row=4, column=18).font = content_font
        sheet.cell(row=4, column=18).alignment = align

        # sheet.merge_cells('A5:A6')
        # sheet.cell(row=5, column=1).value = 'نام انبار'
        # sheet.cell(row=5, column=1).font = content_font
        # sheet.cell(row=5, column=1).alignment = align

        sheet.merge_cells('A5:A6')
        sheet.cell(row=5, column=1).value = 'Stock Valuation Account'
        sheet.cell(row=5, column=1).font = content_font
        sheet.cell(row=5, column=1).alignment = align

        sheet.merge_cells('B5:B6')
        sheet.cell(row=5, column=2).value = 'Product Category'
        sheet.cell(row=5, column=2).font = content_font
        sheet.cell(row=5, column=2).alignment = align

        sheet.merge_cells('C5:C6')
        sheet.cell(row=5, column=3).value = '-'
        sheet.cell(row=5, column=3).font = content_font
        sheet.cell(row=5, column=3).alignment = align

        sheet.merge_cells('D5:D6')
        sheet.cell(row=5, column=4).value = 'Quantity'
        sheet.cell(row=5, column=4).font = content_font
        sheet.cell(row=5, column=4).alignment = align

        sheet.merge_cells('E5:E6')
        sheet.cell(row=5, column=5).value = 'Amount'
        sheet.cell(row=5, column=5).font = content_font
        sheet.cell(row=5, column=5).alignment = align

        sheet.merge_cells('F5:G5')
        sheet.cell(row=5, column=6).value = 'Receipt'
        sheet.cell(row=5, column=6).font = content_font
        sheet.cell(row=5, column=6).alignment = align

        sheet.merge_cells('H5:I5')
        sheet.cell(row=5, column=8).value = 'Returns from Customer'
        sheet.cell(row=5, column=8).font = content_font
        sheet.cell(row=5, column=8).alignment = align

        sheet.merge_cells('J5:K5')
        sheet.cell(row=5, column=10).value = 'Transfers In'
        sheet.cell(row=5, column=10).font = content_font
        sheet.cell(row=5, column=10).alignment = align

        sheet.merge_cells('L5:M5')
        sheet.cell(row=5, column=12).value = 'Delivery'
        sheet.cell(row=5, column=12).font = content_font
        sheet.cell(row=5, column=12).alignment = align

        sheet.merge_cells('N5:O5')
        sheet.cell(row=5, column=14).value = 'Returns to Vendor'
        sheet.cell(row=5, column=14).font = content_font
        sheet.cell(row=5, column=14).alignment = align

        sheet.merge_cells('P5:Q5')
        sheet.cell(row=5, column=16).value = 'Transfers Out'
        sheet.cell(row=5, column=16).font = content_font
        sheet.cell(row=5, column=16).alignment = align

        sheet.merge_cells('R5:R6')
        sheet.cell(row=5, column=18).value = 'Quantity'
        sheet.cell(row=5, column=18).font = content_font
        sheet.cell(row=5, column=18).alignment = align

        sheet.merge_cells('S5:S6')
        sheet.cell(row=5, column=19).value = 'Amount'
        sheet.cell(row=5, column=19).font = content_font
        sheet.cell(row=5, column=19).alignment = align

        sheet.cell(row=6, column=6).value = 'Quantity'
        sheet.cell(row=6, column=6).font = content_font
        sheet.cell(row=6, column=6).alignment = align

        sheet.cell(row=6, column=7).value = 'Amount'
        sheet.cell(row=6, column=7).font = content_font
        sheet.cell(row=6, column=7).alignment = align

        sheet.cell(row=6, column=8).value = 'Quantity'
        sheet.cell(row=6, column=8).font = content_font
        sheet.cell(row=6, column=8).alignment = align

        sheet.cell(row=6, column=9).value = 'Amount'
        sheet.cell(row=6, column=9).font = content_font
        sheet.cell(row=6, column=9).alignment = align

        sheet.cell(row=6, column=10).value = 'Quantity'
        sheet.cell(row=6, column=10).font = content_font
        sheet.cell(row=6, column=10).alignment = align

        sheet.cell(row=6, column=11).value = 'Amount'
        sheet.cell(row=6, column=11).font = content_font
        sheet.cell(row=6, column=11).alignment = align

        sheet.cell(row=6, column=12).value = 'Quantity'
        sheet.cell(row=6, column=12).font = content_font
        sheet.cell(row=6, column=12).alignment = align

        sheet.cell(row=6, column=13).value = 'Amount'
        sheet.cell(row=6, column=13).font = content_font
        sheet.cell(row=6, column=13).alignment = align

        sheet.cell(row=6, column=14).value = 'Quantity'
        sheet.cell(row=6, column=14).font = content_font
        sheet.cell(row=6, column=14).alignment = align

        sheet.cell(row=6, column=15).value = 'Amount'
        sheet.cell(row=6, column=15).font = content_font
        sheet.cell(row=6, column=15).alignment = align

        sheet.cell(row=6, column=16).value = 'Quantity'
        sheet.cell(row=6, column=16).font = content_font
        sheet.cell(row=6, column=16).alignment = align

        sheet.cell(row=6, column=17).value = 'Amount'
        sheet.cell(row=6, column=17).font = content_font
        sheet.cell(row=6, column=17).alignment = align

        i = 7
        domain = self._literal_domain(self.category_domain)
        categories = self.env['product.category'].search(domain)
        buckets = self._kardex_categ_buckets(categories)

        for categ in categories:
            b = buckets[categ.id]

            sheet.cell(row=i, column=1).value = categ.with_company(self.company_id).property_stock_valuation_account_id.display_name
            sheet.cell(row=i, column=2).value = categ.display_name
            sheet.cell(row=i, column=3).value = ''

            sheet.cell(row=i, column=4).value = b['open_q']
            sheet.cell(row=i, column=5).value = b['open_v']

            sheet.cell(row=i, column=6).value = b['in_q']
            sheet.cell(row=i, column=7).value = b['in_v']

            sheet.cell(row=i, column=8).value = b['rin_q']
            sheet.cell(row=i, column=9).value = b['rin_v']

            sheet.cell(row=i, column=12).value = -b['out_q']
            sheet.cell(row=i, column=13).value = -b['out_v']

            sheet.cell(row=i, column=14).value = -b['rout_q']
            sheet.cell(row=i, column=15).value = -b['rout_v']

            sheet.cell(row=i, column=18).value = (
                    b['open_q'] + b['in_q'] + b['rin_q'] - b['out_q'] - b['rout_q'])
            sheet.cell(row=i, column=19).value = (
                    b['open_v'] + b['in_v'] + b['rin_v'] - b['out_v'] - b['rout_v'])

            i = i + 1

        return self._finalize_workbook(excel_file)

    def action_generate_single_product_qty_kardex(self):
        excel_file = self.get_single_product_qty_kardex()

        # create virtual file
        output_list = BytesIO()

        # store content in virtual file
        excel_file.save(output_list)

        # store virtual file in binary field
        self.generated_file_content = base64.b64encode(output_list.getvalue())

        return {
            'type': 'ir.actions.act_url',
            'url': '/web/content/artarad.kardex.report.wizard/' + str(
                self.id) + '/generated_file_content/Kardex.xlsx?download=true',
            "target": "new",
        }

    def action_generate_single_product_value_kardex(self):
        excel_file = self.get_single_product_value_kardex()

        # create virtual file
        output_list = BytesIO()

        # store content in virtual file
        excel_file.save(output_list)

        # store virtual file in binary field
        self.generated_file_content = base64.b64encode(output_list.getvalue())

        return {
            'type': 'ir.actions.act_url',
            'url': '/web/content/artarad.kardex.report.wizard/' + str(
                self.id) + '/generated_file_content/Kardex.xlsx?download=true',
            "target": "new",
        }

    def action_generate_multi_products_kardex(self):
        excel_file = self.get_multi_products_kardex()

        # create virtual file
        output_list = BytesIO()

        # store content in virtual file
        excel_file.save(output_list)

        # store virtual file in binary field
        self.generated_file_content = base64.b64encode(output_list.getvalue())

        return {
            'type': 'ir.actions.act_url',
            'url': '/web/content/artarad.kardex.report.wizard/' + str(
                self.id) + '/generated_file_content/Kardex.xlsx?download=true',
            "target": "new",
        }

    def action_generate_product_category_kardex(self):
        excel_file = self.get_product_category_kardex()

        # create virtual file
        output_list = BytesIO()

        # store content in virtual file
        excel_file.save(output_list)

        # store virtual file in binary field
        self.generated_file_content = base64.b64encode(output_list.getvalue())

        return {
            'type': 'ir.actions.act_url',
            'url': '/web/content/artarad.kardex.report.wizard/' + str(
                self.id) + '/generated_file_content/Kardex.xlsx?download=true',
            "target": "new",
        }
