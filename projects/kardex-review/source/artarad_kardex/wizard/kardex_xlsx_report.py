from odoo import models, fields, api
from collections import defaultdict

import base64
import datetime
import jdatetime
from io import BytesIO

from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.styles.borders import Border, Side, BORDER_THIN
from odoo.tools.safe_eval import safe_eval

class KardexReportWizard(models.TransientModel):
    _name = 'artarad.kardex.report.wizard'

    date_start = fields.Date(string="Date Start", requried=True)
    date_end = fields.Date(string="Date End", requried=True)
    type = fields.Selection([('single', 'Single Product'), ('multi', 'Multi Products'),('category', 'Category')], default='single')
    single_product_id = fields.Many2one('product.product')
    multi_products_domain = fields.Char()
    category_domain = fields.Char()
    warehouse_id = fields.Many2one('stock.warehouse')
    location_id = fields.Many2one('stock.location')
    generated_file_content = fields.Binary()


    def _kardex_date_bounds(self):
        start = datetime.datetime.combine(self.date_start, datetime.time.min)
        end = datetime.datetime.combine(self.date_end, datetime.time.max)
        return start, end

    def _kardex_base_domain(self):
        """حرکات انباری ارزش‌گذاری‌شده: فقط ورود یا خروج واقعی."""
        domain = [
            ('state', '=', 'done'),
            ('is_dropship', '=', False),
            '|', ('is_in', '=', True), ('is_out', '=', True),
        ]
        if self.warehouse_id:
            domain += [
                '|',
                ('location_id.store_warehouse_id', '=', self.warehouse_id.id),
                ('location_dest_id.store_warehouse_id', '=', self.warehouse_id.id),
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
        for is_in, qty_sum, value_sum in self.env['stock.move']._read_group(
                domain, ['is_in'], ['quantity:sum', 'value:sum']):
            sign = 1 if is_in else -1
            qty += sign * abs(qty_sum or 0.0)
            value += sign * abs(value_sum or 0.0)
        return qty, value

    @staticmethod
    def _kardex_move_amounts(move):
        """مقدار، بهای واحد و مبلغ، همیشه مثبت و مستقل از قرارداد علامت."""
        qty = abs(move.quantity or 0.0)
        value = abs(move.value or 0.0)
        unit = abs(move.price_unit or 0.0) or (value / qty if qty else 0.0)
        return qty, unit, value

    def get_single_product_value_kardex(self):
        excel_file = Workbook()

        # indicate cells attribute
        align = Alignment(horizontal="center", vertical="center")
        heading_font = Font(name='tahoma', size=10, bold=True, color="00000000")
        content_font = Font(name='tahoma', size=9, color="00000080", )
        valuefont = Font(name='tahoma', size=9, color="00800000")
        fill = PatternFill(bgColor="00C0C0C0")

        sheet = excel_file.create_sheet(self.single_product_id.default_code, 0)
        sheet.sheet_view.rightToLeft = True
        sheet.merge_cells('A1:S1')

        sheet.cell(row=1, column=1).value = "کاردکس " + self.single_product_id.name
        sheet.cell(row=1, column=1).alignment = align
        sheet.cell(row=1, column=1).font = heading_font

        sheet.cell(row=2, column=1).value = "شرکت"
        sheet.merge_cells('B2:K2')
        sheet.cell(row=2, column=2).value = self.env.company.name
        sheet.cell(row=2, column=1).font = heading_font
        sheet.cell(row=2, column=2).font = valuefont
        sheet.cell(row=2, column=2).alignment = align
        # sheet.cell(row=2, column=2).border = border
        sheet.merge_cells('L2:O2')
        sheet.cell(row=2, column=12).value = "تاریخ امروز"
        sheet.cell(row=2, column=12).font = heading_font
        sheet.cell(row=2, column=12).alignment = align
        sheet.merge_cells('P2:S2')
        sheet.cell(row=2, column=16).value = jdatetime.datetime.fromgregorian(
            datetime=datetime.datetime.now()).strftime('%Y/%m/%d %H:%M:%S')
        sheet.cell(row=2, column=16).font = valuefont
        sheet.cell(row=2, column=16).alignment = align

        sheet.cell(row=3, column=1).value = "از تاریخ"
        sheet.cell(row=3, column=2).value = jdatetime.datetime.fromgregorian(date=self.date_start).strftime('%Y/%m/%d')
        sheet.cell(row=3, column=3).value = "تا تاریخ"
        sheet.cell(row=3, column=4).value = jdatetime.datetime.fromgregorian(date=self.date_end).strftime('%Y/%m/%d')
        sheet.merge_cells('I3:J3')
        sheet.cell(row=3, column=9).value = "موجودی اول دوره"
        sheet.merge_cells('K3:M3')
        sheet.cell(row=3, column=11).value = "وارده"
        sheet.merge_cells('N3:P3')
        sheet.cell(row=3, column=14).value = "صادره"
        sheet.merge_cells('Q3:S3')
        sheet.cell(row=3, column=17).value = "مانده"
        for c in range(1, 19):
            sheet.cell(row=3, column=c).font = heading_font
            sheet.cell(row=3, column=c).alignment = align

        sheet.cell(row=4, column=1).value = "ردیف"
        sheet.cell(row=4, column=2).value = "عملیات"
        sheet.cell(row=4, column=3).value = "تاریخ"
        sheet.cell(row=4, column=4).value = "شماره رسید"
        sheet.cell(row=4, column=5).value = "شماره حواله"
        sheet.cell(row=4, column=6).value = "از"
        sheet.cell(row=4, column=7).value = "به"
        sheet.cell(row=4, column=8).value = "طرف حساب"
        sheet.cell(row=4, column=9).value = "مقدار"
        sheet.cell(row=4, column=10).value = "ریال"
        sheet.cell(row=4, column=11).value = "مقدار"
        sheet.cell(row=4, column=12).value = "واحد"
        sheet.cell(row=4, column=13).value = "ریال"
        sheet.cell(row=4, column=14).value = "مقدار"
        sheet.cell(row=4, column=15).value = "واحد"
        sheet.cell(row=4, column=16).value = "ریال"
        sheet.cell(row=4, column=17).value = "مقدار"
        sheet.cell(row=4, column=18).value = "واحد"
        sheet.cell(row=4, column=19).value = "ریال"
        for c in range(1, 19):
            sheet.cell(row=4, column=c).font = heading_font
            sheet.cell(row=4, column=c).alignment = align

        i = 1
        product = self.single_product_id
        qty_balance, value_balance = self._kardex_opening_balance(
            [('product_id', '=', product.id)]
        )

        sheet.cell(row=5, column=1).value = i
        sheet.cell(row=5, column=2).value = "ابتدای دوره"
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
            ('date', '<=', end),
        ]
        moves = self.env['stock.move'].search(period_domain, order='date, id')
        moves.mapped('picking_id.partner_id')  # پیش‌واکشی گروهی

        for move in moves:
            qty, unit, value = self._kardex_move_amounts(move)

            sheet.cell(row=j, column=1).value = i
            sheet.cell(row=j, column=2).value = move.picking_type_id.code or "انبارگردانی"
            sheet.cell(row=j, column=3).value = jdatetime.datetime.fromgregorian(
                date=move.date).strftime('%Y/%m/%d')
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
            sheet.cell(row=j, column=18).value = ""
            sheet.cell(row=j, column=19).value = value_balance
            for c in range(1, 20):
                sheet.cell(row=j, column=c).font = content_font
                sheet.cell(row=j, column=c).alignment = align
                sheet.cell(row=j, column=c).fill = fill
            j = j + 1
            i = i + 1
        return excel_file

    def _kardex_scope_locations(self):
        """مکان‌هایی که «داخل» گزارش حساب می‌شوند."""
        Location = self.env['stock.location']
        if self.location_id:
            return Location.search([('id', 'child_of', self.location_id.id)])
        if self.warehouse_id:
            return Location.search([('id', 'child_of', self.warehouse_id.view_location_id.id)])
        return Location.search([
            ('usage', '=', 'internal'),
            ('company_id', 'in', (False, self.env.company.id)),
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
            ('date', '<', start),
            '|', ('location_id', 'in', ids), ('location_dest_id', 'in', ids),
        ]
        qty = 0.0
        for src, dst, qty_sum in self.env['stock.move.line']._read_group(
                domain, ['location_id', 'location_dest_id'], ['quantity_product_uom:sum']):
            qty += self._kardex_direction(src, dst, scope_ids) * abs(qty_sum or 0.0)
        return qty

    def get_single_product_qty_kardex(self):
        excel_file = Workbook()

        # indicate cells attribute
        align = Alignment(horizontal="center", vertical="center")
        heading_font = Font(name='tahoma', size=10, bold=True, color="00000000")
        content_font = Font(name='tahoma', size=9, color="00000080", )
        valuefont = Font(name='tahoma', size=9, color="00800000")
        fill = PatternFill(bgColor="00C0C0C0")

        sheet = excel_file.create_sheet(self.single_product_id.default_code, 0)
        sheet.sheet_view.rightToLeft = True
        sheet.merge_cells('A1:L1')

        # for c in [1, 4, 7, 10, 13]:
        #     sheet.cell(row=2, column=c).alignment = align
        #     sheet.cell(row=2, column=c).font = heading_font

        # border = Border(top=Side(border_style="double", color="ff0000"), left=Side(border_style="double", color="ff0000"),
        #                 right=Side(border_style="double", color="ff0000"), bottom=Side(border_style="double", color="ff0000"))
        sheet.cell(row=1, column=1).value = "کاردکس " + self.single_product_id.name
        sheet.cell(row=1, column=1).alignment = align
        sheet.cell(row=1, column=1).font = heading_font

        sheet.cell(row=2, column=1).value = "شرکت"
        sheet.merge_cells('B2:C2')
        sheet.cell(row=2, column=2).value = self.env.company.name
        sheet.cell(row=2, column=1).font = heading_font
        sheet.cell(row=2, column=2).font = valuefont
        # sheet.cell(row=2, column=2).border = border

        sheet.cell(row=2, column=10).value = "تاریخ امروز"
        sheet.cell(row=2, column=10).font = heading_font
        sheet.merge_cells('k2:l2')
        sheet.cell(row=2, column=11).value = jdatetime.datetime.fromgregorian(
            datetime=datetime.datetime.now()).strftime('%Y/%m/%d %H:%M:%S')
        sheet.cell(row=2, column=11).font = valuefont

        sheet.cell(row=3, column=1).value = "از تاریخ"
        sheet.cell(row=3, column=2).value = jdatetime.datetime.fromgregorian(date=self.date_start).strftime('%Y/%m/%d')
        sheet.cell(row=3, column=3).value = "تا تاریخ"
        sheet.cell(row=3, column=4).value = jdatetime.datetime.fromgregorian(date=self.date_end).strftime('%Y/%m/%d')

        sheet.cell(row=3, column=9).value = "موجودی اول دوره"
        sheet.cell(row=3, column=10).value = "وارده"
        sheet.cell(row=3, column=11).value = "صادره"
        sheet.cell(row=3, column=12).value = "مانده"
        for c in range(1, 13):
            sheet.cell(row=3, column=c).font = heading_font
            sheet.cell(row=3, column=c).alignment = align

        sheet.cell(row=4, column=1).value = "ردیف"
        sheet.cell(row=4, column=2).value = "عملیات"
        sheet.cell(row=4, column=3).value = "تاریخ"
        sheet.cell(row=4, column=4).value = "شماره رسید"
        sheet.cell(row=4, column=5).value = "شماره حواله"
        sheet.cell(row=4, column=6).value = "از"
        sheet.cell(row=4, column=7).value = "به"
        sheet.cell(row=4, column=8).value = "طرف حساب"
        sheet.cell(row=4, column=9).value = "مقدار"
        sheet.cell(row=4, column=10).value = "مقدار"
        sheet.cell(row=4, column=11).value = "مقدار"
        sheet.cell(row=4, column=12).value = "مقدار"
        for c in range(1, 13):
            sheet.cell(row=4, column=c).font = heading_font
            sheet.cell(row=4, column=c).alignment = align

        i = 1
        product = self.single_product_id
        scope = self._kardex_scope_locations()
        scope_ids = set(scope.ids)
        init_qty = self._kardex_qty_opening(product, scope_ids)

        sheet.cell(row=5, column=1).value = i
        sheet.cell(row=5, column=2).value = "ابتدای دوره"
        for c in (3, 4, 5, 6, 7, 8, 10, 11, 12):
            sheet.cell(row=5, column=c).value = "-"
        sheet.cell(row=5, column=9).value = init_qty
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
            ('date', '>=', start),
            ('date', '<=', end),
            '|', ('location_id', 'in', scope.ids), ('location_dest_id', 'in', scope.ids),
        ], order='date, id')
        lines.mapped('picking_id.partner_id')          # پیش‌واکشی گروهی

        for line in lines:
            direction = self._kardex_direction(line.location_id, line.location_dest_id, scope_ids)
            if not direction:
                continue                               # انتقال درون محدوده، مانده را تغییر نمی‌دهد
            qty = abs(line.quantity_product_uom or 0.0)

            sheet.cell(row=j, column=1).value = i
            sheet.cell(row=j, column=2).value = line.picking_type_id.code or "انبارگردانی"
            sheet.cell(row=j, column=3).value = jdatetime.datetime.fromgregorian(
                date=line.date).strftime('%Y/%m/%d')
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

        return excel_file

    def _kardex_multi_buckets(self, products):
        start, end = self._kardex_date_bounds()
        Move = self.env['stock.move']

        base = [
            ('product_id', 'in', products.ids),
            ('state', '=', 'done'),
            ('is_dropship', '=', False),
            '|', ('is_in', '=', True), ('is_out', '=', True),
        ]
        period = base + [('date', '>=', start), ('date', '<=', end)]
        aggregates = ['quantity:sum', 'value:sum']

        keys = ('open_q', 'open_v', 'in_q', 'in_v', 'rin_q', 'rin_v',
                'out_q', 'out_v', 'rout_q', 'rout_v')
        buckets = defaultdict(lambda: dict.fromkeys(keys, 0.0))

        # ۱) مانده اول دوره = ورودها منهای خروج‌های قبل از تاریخ شروع
        for product, is_in, qty, value in Move._read_group(
                base + [('date', '<', start)], ['product_id', 'is_in'], aggregates):
            sign = 1 if is_in else -1
            b = buckets[product.id]
            b['open_q'] += sign * abs(qty or 0.0)
            b['open_v'] += sign * abs(value or 0.0)

        # ۲) گردش عادی دوره
        for product, is_in, qty, value in Move._read_group(
                period + [('origin_returned_move_id', '=', False)],
                ['product_id', 'is_in'], aggregates):
            b, k = buckets[product.id], 'in' if is_in else 'out'
            b[f'{k}_q'] += abs(qty or 0.0)
            b[f'{k}_v'] += abs(value or 0.0)

        # ۳) مرجوعی‌های دوره
        for product, is_in, qty, value in Move._read_group(
                period + [('origin_returned_move_id', '!=', False)],
                ['product_id', 'is_in'], aggregates):
            b, k = buckets[product.id], 'rin' if is_in else 'rout'
            b[f'{k}_q'] += abs(qty or 0.0)
            b[f'{k}_v'] += abs(value or 0.0)

        return buckets

    def get_multi_products_kardex(self):
        excel_file = Workbook()
        excel_file.get_sheet_by_name

        # indicate cells attribute
        align = Alignment(horizontal="center", vertical="center")
        heading_font = Font(name='tahoma', size=10, bold=True, color="00000000")
        content_font = Font(name='tahoma', size=9, color="00000000")

        sheet = excel_file.create_sheet('تجمعی', 0)
        sheet.sheet_view.rightToLeft = True

        sheet.merge_cells('A1:S1')
        sheet.cell(row=1, column=1).value = self.env.company.display_name
        sheet.cell(row=1, column=1).alignment = align
        sheet.cell(row=1, column=1).font = heading_font

        sheet.merge_cells('A2:S2')
        sheet.cell(row=2, column=1).value = 'گزارش انبار'
        sheet.cell(row=2, column=1).font = heading_font
        sheet.cell(row=2, column=1).alignment = align

        sheet.merge_cells('A3:S3')
        sheet.cell(row=3, column=1).value = 'گزارش گردش موجودی کالاها'
        sheet.cell(row=3, column=1).font = heading_font
        sheet.cell(row=3, column=1).alignment = align

        sheet.merge_cells('A4:C4')
        sheet.cell(row=4, column=1).value = 'مشخصات کالا'
        sheet.cell(row=4, column=1).font = content_font
        sheet.cell(row=4, column=1).alignment = align

        sheet.merge_cells('D4:E4')
        sheet.cell(row=4, column=4).value = 'مانده اول دوره'
        sheet.cell(row=4, column=4).font = content_font
        sheet.cell(row=4, column=4).alignment = align

        sheet.merge_cells('F4:K4')
        sheet.cell(row=4, column=6).value = 'وارده طی دوره'
        sheet.cell(row=4, column=6).font = content_font
        sheet.cell(row=4, column=6).alignment = align

        sheet.merge_cells('L4:Q4')
        sheet.cell(row=4, column=12).value = 'صادره طی دوره'
        sheet.cell(row=4, column=12).font = content_font
        sheet.cell(row=4, column=12).alignment = align

        sheet.merge_cells('R4:S4')
        sheet.cell(row=4, column=18).value = 'مانده پایان دوره'
        sheet.cell(row=4, column=18).font = content_font
        sheet.cell(row=4, column=18).alignment = align

        # sheet.merge_cells('A5:A6')
        # sheet.cell(row=5, column=1).value = 'نام انبار'
        # sheet.cell(row=5, column=1).font = content_font
        # sheet.cell(row=5, column=1).alignment = align

        sheet.merge_cells('A5:A6')
        sheet.cell(row=5, column=1).value = 'کد کالا'
        sheet.cell(row=5, column=1).font = content_font
        sheet.cell(row=5, column=1).alignment = align

        sheet.merge_cells('B5:B6')
        sheet.cell(row=5, column=2).value = 'شرح کالا'
        sheet.cell(row=5, column=2).font = content_font
        sheet.cell(row=5, column=2).alignment = align

        sheet.merge_cells('C5:C6')
        sheet.cell(row=5, column=3).value = 'واحد کالا'
        sheet.cell(row=5, column=3).font = content_font
        sheet.cell(row=5, column=3).alignment = align

        sheet.merge_cells('D5:D6')
        sheet.cell(row=5, column=4).value = 'مقدار'
        sheet.cell(row=5, column=4).font = content_font
        sheet.cell(row=5, column=4).alignment = align

        sheet.merge_cells('E5:E6')
        sheet.cell(row=5, column=5).value = 'مبلغ'
        sheet.cell(row=5, column=5).font = content_font
        sheet.cell(row=5, column=5).alignment = align

        sheet.merge_cells('F5:G5')
        sheet.cell(row=5, column=6).value = 'رسید'
        sheet.cell(row=5, column=6).font = content_font
        sheet.cell(row=5, column=6).alignment = align

        sheet.merge_cells('H5:I5')
        sheet.cell(row=5, column=8).value = 'مرجوعی به انبار'
        sheet.cell(row=5, column=8).font = content_font
        sheet.cell(row=5, column=8).alignment = align

        sheet.merge_cells('J5:K5')
        sheet.cell(row=5, column=10).value = 'انتقالی از سایر انبارها'
        sheet.cell(row=5, column=10).font = content_font
        sheet.cell(row=5, column=10).alignment = align

        sheet.merge_cells('L5:M5')
        sheet.cell(row=5, column=12).value = 'حواله'
        sheet.cell(row=5, column=12).font = content_font
        sheet.cell(row=5, column=12).alignment = align

        sheet.merge_cells('N5:O5')
        sheet.cell(row=5, column=14).value = 'مرجوعی از انبار'
        sheet.cell(row=5, column=14).font = content_font
        sheet.cell(row=5, column=14).alignment = align

        sheet.merge_cells('P5:Q5')
        sheet.cell(row=5, column=16).value = 'انتقالی به سایر انبارها'
        sheet.cell(row=5, column=16).font = content_font
        sheet.cell(row=5, column=16).alignment = align

        sheet.merge_cells('R5:R6')
        sheet.cell(row=5, column=18).value = 'مقدار'
        sheet.cell(row=5, column=18).font = content_font
        sheet.cell(row=5, column=18).alignment = align

        sheet.merge_cells('S5:S6')
        sheet.cell(row=5, column=19).value = 'مبلغ'
        sheet.cell(row=5, column=19).font = content_font
        sheet.cell(row=5, column=19).alignment = align

        sheet.cell(row=6, column=6).value = 'مقدار'
        sheet.cell(row=6, column=6).font = content_font
        sheet.cell(row=6, column=6).alignment = align

        sheet.cell(row=6, column=7).value = 'مبلغ'
        sheet.cell(row=6, column=7).font = content_font
        sheet.cell(row=6, column=7).alignment = align

        sheet.cell(row=6, column=8).value = 'مقدار'
        sheet.cell(row=6, column=8).font = content_font
        sheet.cell(row=6, column=8).alignment = align

        sheet.cell(row=6, column=9).value = 'مبلغ'
        sheet.cell(row=6, column=9).font = content_font
        sheet.cell(row=6, column=9).alignment = align

        sheet.cell(row=6, column=10).value = 'مقدار'
        sheet.cell(row=6, column=10).font = content_font
        sheet.cell(row=6, column=10).alignment = align

        sheet.cell(row=6, column=11).value = 'مبلغ'
        sheet.cell(row=6, column=11).font = content_font
        sheet.cell(row=6, column=11).alignment = align

        sheet.cell(row=6, column=12).value = 'مقدار'
        sheet.cell(row=6, column=12).font = content_font
        sheet.cell(row=6, column=12).alignment = align

        sheet.cell(row=6, column=13).value = 'مبلغ'
        sheet.cell(row=6, column=13).font = content_font
        sheet.cell(row=6, column=13).alignment = align

        sheet.cell(row=6, column=14).value = 'مقدار'
        sheet.cell(row=6, column=14).font = content_font
        sheet.cell(row=6, column=14).alignment = align

        sheet.cell(row=6, column=15).value = 'مبلغ'
        sheet.cell(row=6, column=15).font = content_font
        sheet.cell(row=6, column=15).alignment = align

        sheet.cell(row=6, column=16).value = 'مقدار'
        sheet.cell(row=6, column=16).font = content_font
        sheet.cell(row=6, column=16).alignment = align

        sheet.cell(row=6, column=17).value = 'مبلغ'
        sheet.cell(row=6, column=17).font = content_font
        sheet.cell(row=6, column=17).alignment = align

        i = 7
        domain = list(safe_eval(self.multi_products_domain)) if self.multi_products_domain else []
        domain += [('is_storable', '=', True), ('active', 'in', (True, False))]

        products = self.env['product.product'].search(domain)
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

        return excel_file

    def _kardex_categ_buckets(self, categories):
        start, end = self._kardex_date_bounds()
        Move = self.env['stock.move']

        products = self.env['product.product'].with_context(active_test=False).search([
            ('categ_id', 'in', categories.ids),
            ('is_storable', '=', True),
        ])
        categ_of_product = {p.id: p.categ_id.id for p in products}

        base = [
            ('product_id', 'in', products.ids),
            ('state', '=', 'done'),
            ('is_dropship', '=', False),
            '|', ('is_in', '=', True), ('is_out', '=', True),
        ]
        period = base + [('date', '>=', start), ('date', '<=', end)]
        aggregates = ['quantity:sum', 'value:sum']

        keys = ('open_q', 'open_v', 'in_q', 'in_v', 'rin_q', 'rin_v',
                'out_q', 'out_v', 'rout_q', 'rout_v')
        buckets = defaultdict(lambda: dict.fromkeys(keys, 0.0))

        # ۱) مانده اول دوره
        for product, is_in, qty, value in Move._read_group(
                base + [('date', '<', start)], ['product_id', 'is_in'], aggregates):
            categ_id = categ_of_product.get(product.id)
            if not categ_id:
                continue
            sign = 1 if is_in else -1
            b = buckets[categ_id]
            b['open_q'] += sign * abs(qty or 0.0)
            b['open_v'] += sign * abs(value or 0.0)

        # ۲) گردش عادی دوره
        for product, is_in, qty, value in Move._read_group(
                period + [('origin_returned_move_id', '=', False)],
                ['product_id', 'is_in'], aggregates):
            categ_id = categ_of_product.get(product.id)
            if not categ_id:
                continue
            b, k = buckets[categ_id], 'in' if is_in else 'out'
            b[f'{k}_q'] += abs(qty or 0.0)
            b[f'{k}_v'] += abs(value or 0.0)

        # ۳) مرجوعی‌های دوره
        for product, is_in, qty, value in Move._read_group(
                period + [('origin_returned_move_id', '!=', False)],
                ['product_id', 'is_in'], aggregates):
            categ_id = categ_of_product.get(product.id)
            if not categ_id:
                continue
            b, k = buckets[categ_id], 'rin' if is_in else 'rout'
            b[f'{k}_q'] += abs(qty or 0.0)
            b[f'{k}_v'] += abs(value or 0.0)

        return buckets


    def get_product_category_kardex(self):
        excel_file = Workbook()
        excel_file.get_sheet_by_name

        # indicate cells attribute
        align = Alignment(horizontal="center", vertical="center")
        heading_font = Font(name='tahoma', size=10, bold=True, color="00000000")
        content_font = Font(name='tahoma', size=9, color="00000000")

        sheet = excel_file.create_sheet('تجمعی', 0)
        sheet.sheet_view.rightToLeft = True

        sheet.merge_cells('A1:S1')
        sheet.cell(row=1, column=1).value = self.env.company.display_name
        sheet.cell(row=1, column=1).alignment = align
        sheet.cell(row=1, column=1).font = heading_font

        sheet.merge_cells('A2:S2')
        sheet.cell(row=2, column=1).value = 'گزارش انبار'
        sheet.cell(row=2, column=1).font = heading_font
        sheet.cell(row=2, column=1).alignment = align

        sheet.merge_cells('A3:S3')
        sheet.cell(row=3, column=1).value = 'گزارش گردش موجودی دسته کالا'
        sheet.cell(row=3, column=1).font = heading_font
        sheet.cell(row=3, column=1).alignment = align

        sheet.merge_cells('A4:C4')
        sheet.cell(row=4, column=1).value = 'مشخصات دسته کالا'
        sheet.cell(row=4, column=1).font = content_font
        sheet.cell(row=4, column=1).alignment = align

        sheet.merge_cells('D4:E4')
        sheet.cell(row=4, column=4).value = 'مانده اول دوره'
        sheet.cell(row=4, column=4).font = content_font
        sheet.cell(row=4, column=4).alignment = align

        sheet.merge_cells('F4:K4')
        sheet.cell(row=4, column=6).value = 'وارده طی دوره'
        sheet.cell(row=4, column=6).font = content_font
        sheet.cell(row=4, column=6).alignment = align

        sheet.merge_cells('L4:Q4')
        sheet.cell(row=4, column=12).value = 'صادره طی دوره'
        sheet.cell(row=4, column=12).font = content_font
        sheet.cell(row=4, column=12).alignment = align

        sheet.merge_cells('R4:S4')
        sheet.cell(row=4, column=18).value = 'مانده پایان دوره'
        sheet.cell(row=4, column=18).font = content_font
        sheet.cell(row=4, column=18).alignment = align

        # sheet.merge_cells('A5:A6')
        # sheet.cell(row=5, column=1).value = 'نام انبار'
        # sheet.cell(row=5, column=1).font = content_font
        # sheet.cell(row=5, column=1).alignment = align

        sheet.merge_cells('A5:A6')
        sheet.cell(row=5, column=1).value = 'حساب ارزیابی انبار'
        sheet.cell(row=5, column=1).font = content_font
        sheet.cell(row=5, column=1).alignment = align

        sheet.merge_cells('B5:B6')
        sheet.cell(row=5, column=2).value = 'دسته کالا'
        sheet.cell(row=5, column=2).font = content_font
        sheet.cell(row=5, column=2).alignment = align

        sheet.merge_cells('C5:C6')
        sheet.cell(row=5, column=3).value = '-'
        sheet.cell(row=5, column=3).font = content_font
        sheet.cell(row=5, column=3).alignment = align

        sheet.merge_cells('D5:D6')
        sheet.cell(row=5, column=4).value = 'مقدار'
        sheet.cell(row=5, column=4).font = content_font
        sheet.cell(row=5, column=4).alignment = align

        sheet.merge_cells('E5:E6')
        sheet.cell(row=5, column=5).value = 'مبلغ'
        sheet.cell(row=5, column=5).font = content_font
        sheet.cell(row=5, column=5).alignment = align

        sheet.merge_cells('F5:G5')
        sheet.cell(row=5, column=6).value = 'رسید'
        sheet.cell(row=5, column=6).font = content_font
        sheet.cell(row=5, column=6).alignment = align

        sheet.merge_cells('H5:I5')
        sheet.cell(row=5, column=8).value = 'مرجوعی به انبار'
        sheet.cell(row=5, column=8).font = content_font
        sheet.cell(row=5, column=8).alignment = align

        sheet.merge_cells('J5:K5')
        sheet.cell(row=5, column=10).value = 'انتقالی از سایر انبارها'
        sheet.cell(row=5, column=10).font = content_font
        sheet.cell(row=5, column=10).alignment = align

        sheet.merge_cells('L5:M5')
        sheet.cell(row=5, column=12).value = 'حواله'
        sheet.cell(row=5, column=12).font = content_font
        sheet.cell(row=5, column=12).alignment = align

        sheet.merge_cells('N5:O5')
        sheet.cell(row=5, column=14).value = 'مرجوعی از انبار'
        sheet.cell(row=5, column=14).font = content_font
        sheet.cell(row=5, column=14).alignment = align

        sheet.merge_cells('P5:Q5')
        sheet.cell(row=5, column=16).value = 'انتقالی به سایر انبارها'
        sheet.cell(row=5, column=16).font = content_font
        sheet.cell(row=5, column=16).alignment = align

        sheet.merge_cells('R5:R6')
        sheet.cell(row=5, column=18).value = 'مقدار'
        sheet.cell(row=5, column=18).font = content_font
        sheet.cell(row=5, column=18).alignment = align

        sheet.merge_cells('S5:S6')
        sheet.cell(row=5, column=19).value = 'مبلغ'
        sheet.cell(row=5, column=19).font = content_font
        sheet.cell(row=5, column=19).alignment = align

        sheet.cell(row=6, column=6).value = 'مقدار'
        sheet.cell(row=6, column=6).font = content_font
        sheet.cell(row=6, column=6).alignment = align

        sheet.cell(row=6, column=7).value = 'مبلغ'
        sheet.cell(row=6, column=7).font = content_font
        sheet.cell(row=6, column=7).alignment = align

        sheet.cell(row=6, column=8).value = 'مقدار'
        sheet.cell(row=6, column=8).font = content_font
        sheet.cell(row=6, column=8).alignment = align

        sheet.cell(row=6, column=9).value = 'مبلغ'
        sheet.cell(row=6, column=9).font = content_font
        sheet.cell(row=6, column=9).alignment = align

        sheet.cell(row=6, column=10).value = 'مقدار'
        sheet.cell(row=6, column=10).font = content_font
        sheet.cell(row=6, column=10).alignment = align

        sheet.cell(row=6, column=11).value = 'مبلغ'
        sheet.cell(row=6, column=11).font = content_font
        sheet.cell(row=6, column=11).alignment = align

        sheet.cell(row=6, column=12).value = 'مقدار'
        sheet.cell(row=6, column=12).font = content_font
        sheet.cell(row=6, column=12).alignment = align

        sheet.cell(row=6, column=13).value = 'مبلغ'
        sheet.cell(row=6, column=13).font = content_font
        sheet.cell(row=6, column=13).alignment = align

        sheet.cell(row=6, column=14).value = 'مقدار'
        sheet.cell(row=6, column=14).font = content_font
        sheet.cell(row=6, column=14).alignment = align

        sheet.cell(row=6, column=15).value = 'مبلغ'
        sheet.cell(row=6, column=15).font = content_font
        sheet.cell(row=6, column=15).alignment = align

        sheet.cell(row=6, column=16).value = 'مقدار'
        sheet.cell(row=6, column=16).font = content_font
        sheet.cell(row=6, column=16).alignment = align

        sheet.cell(row=6, column=17).value = 'مبلغ'
        sheet.cell(row=6, column=17).font = content_font
        sheet.cell(row=6, column=17).alignment = align

        i = 7
        domain = safe_eval(self.category_domain) if self.category_domain else []
        categories = self.env['product.category'].search(domain)
        buckets = self._kardex_categ_buckets(categories)

        for categ in categories:
            b = buckets[categ.id]

            sheet.cell(row=i, column=1).value = categ.property_stock_valuation_account_id.display_name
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

        return excel_file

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
