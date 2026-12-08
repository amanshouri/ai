from collections import defaultdict
from datetime import date

from odoo import api, fields, models, _
from odoo.exceptions import AccessError, ValidationError


class FarolinSalesDashboard(models.AbstractModel):
    _name = 'farolin.sales.dashboard'
    _description = 'Farolin Sales Dashboard (posted invoices less credit notes)'

    @api.model
    def get_dashboard(self, filters=None):
        if not self.env.user.has_group('account.group_account_invoice'):
            raise AccessError(_('You need invoicing access to view this dashboard.'))
        filters = filters or {}
        today = fields.Date.context_today(self)
        try:
            start = fields.Date.to_date(filters.get('date_from') or date(today.year, 1, 1))
            end = fields.Date.to_date(filters.get('date_to') or today)
        except (TypeError, ValueError):
            raise ValidationError(_('Select valid start and end dates.'))
        if not start or not end or start > end:
            raise ValidationError(_('Start date must not be after end date.'))
        aed = self.env['res.currency'].search([('name', '=', 'AED')], limit=1)
        if not aed:
            raise ValidationError(_('AED currency is not configured.'))
        # ORM searches preserve access rights, record rules and active company scope.
        domain = [
            ('company_id', 'in', self.env.companies.ids),
            ('parent_state', '=', 'posted'),
            ('move_id.move_type', 'in', ['out_invoice', 'out_refund']),
            ('move_id.invoice_date', '>=', start),
            ('move_id.invoice_date', '<=', end),
            ('display_type', '=', 'product'),
        ]
        dimensions = ['salesperson', 'team', 'city', 'country', 'customer',
                      'category', 'product', 'payment', 'order', 'month', 'segment']
        options = {key: {} for key in dimensions}
        rows = []
        for line in self.env['account.move.line'].search(domain):
            move = line.move_id
            partner = move.partner_id
            customer = move.commercial_partner_id
            product = line.product_id
            sign = -1 if move.move_type == 'out_refund' else 1
            source_currency = move.currency_id
            def convert(amount):
                return source_currency._convert(amount, aed, move.company_id, move.invoice_date, round=False)
            # compute_all removes included taxes, including the 100% discount case.
            gross_source = line.tax_ids.compute_all(
                line.price_unit, currency=source_currency, quantity=line.quantity,
                product=product, partner=partner,
                is_refund=move.move_type == 'out_refund',
            )['total_excluded']
            gross = sign * convert(gross_source)
            net = sign * convert(line.price_subtotal)
            orders = line.sale_line_ids.order_id
            # Tags are presented as customer segments, never relabelled as grades.
            segments = customer.category_id
            pairs = {
                'salesperson': [(str(move.invoice_user_id.id or 0), move.invoice_user_id.name or _('Unassigned'))],
                'team': [(str(move.team_id.id or 0), move.team_id.name or _('Unassigned'))],
                'city': [(partner.city or '', partner.city or _('Unspecified'))],
                'country': [(str(partner.country_id.id or 0), partner.country_id.name or _('Unspecified'))],
                'customer': [(str(customer.id), customer.display_name)],
                'category': [(str(product.categ_id.id or 0), product.categ_id.display_name or _('Unspecified'))],
                'product': [(str(product.id or 0), product.display_name or _('No product'))],
                'payment': [(move.payment_state or '', dict(move._fields['payment_state']._description_selection(self.env)).get(move.payment_state, move.payment_state))],
                'order': [(str(order.id), order.name) for order in orders] or [('0', _('No sales order'))],
                'month': [(move.invoice_date.strftime('%Y-%m'), move.invoice_date.strftime('%Y-%m'))],
                'segment': [(str(tag.id), tag.name) for tag in segments] or [('0', _('Unclassified'))],
            }
            for key, values in pairs.items():
                options[key].update(values)
            rows.append({
                'dims': {key: [value[0] for value in values] for key, values in pairs.items()},
                'gross': gross, 'discount': gross - net, 'net': net,
                'taxed': sign * convert(line.price_total),
                # Quantities are converted to each product's default UoM.
                'qty': sign * (line.product_uom_id._compute_quantity(line.quantity, product.uom_id, round=False)
                               if product and line.product_uom_id else line.quantity),
                'move': move.id, 'customer': customer.id, 'product': product.id,
                'refund': move.move_type == 'out_refund', 'discount_rate': line.discount,
            })
        selected = filters.get('selected') or {}
        for key, values in selected.items():
            if key not in dimensions or not isinstance(values, list):
                raise ValidationError(_('Invalid dashboard filter.'))
        filtered = [row for row in rows if all(
            not values or set(map(str, values)).intersection(row['dims'][key])
            for key, values in selected.items()
        )]
        totals = {key: sum(row[key] for row in filtered)
                  for key in ['gross', 'discount', 'net', 'taxed', 'qty']}
        totals.update({
            'discount_pct': totals['discount'] / totals['gross'] * 100 if totals['gross'] else 0,
            'customers': len({row['customer'] for row in filtered}),
            'invoices': len({row['move'] for row in filtered}),
            'credit_notes': len({row['move'] for row in filtered if row['refund']}),
            'skus': len({row['product'] for row in filtered if row['product']}),
            'cities': len({row['dims']['city'][0] for row in filtered if row['dims']['city'][0]}),
            'salespeople': len({row['dims']['salesperson'][0] for row in filtered if row['dims']['salesperson'][0] != '0'}),
            'teams': len({row['dims']['team'][0] for row in filtered if row['dims']['team'][0] != '0'}),
        })
        charts = {}
        for key in dimensions:
            groups = defaultdict(list)
            for row in filtered:
                # Multi-tag segments are non-additive; one customer can have several tags.
                for value in row['dims'][key]:
                    groups[value].append(row)
            chart = []
            for value, group in groups.items():
                gross = sum(row['gross'] for row in group)
                discount = sum(row['discount'] for row in group)
                chart.append({
                    'id': value, 'label': options[key][value],
                    'net': sum(row['net'] for row in group),
                    'qty': sum(row['qty'] for row in group),
                    'invoices': len({row['move'] for row in group}),
                    'customers': len({row['customer'] for row in group}),
                    'skus': len({row['product'] for row in group if row['product']}),
                    'discount_pct': discount / gross * 100 if gross else 0,
                })
            charts[key] = sorted(chart, key=(lambda item: item['id']) if key == 'month' else (lambda item: -item['net']))
        return {
            'totals': totals, 'charts': charts,
            'options': {key: [{'id': value, 'label': label} for value, label in sorted(values.items(), key=lambda pair: pair[1])]
                        for key, values in options.items()},
            'date_from': str(start), 'date_to': str(end), 'currency': 'AED',
            'line_count': len(filtered),
        }


from . import ai_analyzer

from . import expiry

from . import management_targets

from . import telegram_reports
