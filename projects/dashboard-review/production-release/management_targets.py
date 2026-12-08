from odoo import api, fields, models, _
from odoo.exceptions import ValidationError


class FarolinMonthlyTarget(models.Model):
    _name = 'farolin.sales.monthly.target'
    _description = 'Monthly Product Group Sales Target'
    _rec_name = 'category_id'
    _order = 'month desc, category_id'
    _check_company_auto = True

    company_id = fields.Many2one('res.company', required=True, default=lambda self: self.env.company)
    month = fields.Date(required=True, default=lambda self: fields.Date.context_today(self).replace(day=1))
    category_id = fields.Many2one('product.category', string='Product Group', required=True)
    currency_id = fields.Many2one('res.currency', required=True, readonly=True,
                                 default=lambda self: self.env.ref('base.AED'))
    amount_aed = fields.Monetary(string='Monthly Target (AED)', required=True, currency_field='currency_id')
    cartons = fields.Float(string='Monthly Target (Cartons)', required=True, digits=(16, 2))

    _unique_month_group = models.Constraint('UNIQUE(company_id, month, category_id)',
                                           'A product group can have only one target per company and month.')

    @api.constrains('month', 'amount_aed', 'cartons', 'category_id', 'company_id', 'currency_id')
    def _check_target(self):
        for record in self:
            if record.month.day != 1:
                raise ValidationError(_('Select the first day of the target month.'))
            if record.amount_aed < 0 or record.cartons < 0 or record.currency_id.name != 'AED':
                raise ValidationError(_('Targets must be non-negative and expressed in AED/cartons.'))
            # Parent and descendant targets cannot overlap and double-count sales.
            others = self.search([('id', '!=', record.id), ('company_id', '=', record.company_id.id),
                                  ('month', '=', record.month)])
            descendant_ids = set(self.env['product.category'].search(
                [('id', 'child_of', record.category_id.id)]).ids)
            for other in others:
                if other.category_id.id in descendant_ids or record.category_id.id in self.env[
                    'product.category'].search([('id', 'child_of', other.category_id.id)]).ids:
                    raise ValidationError(_('Targets in the same month cannot use overlapping product groups.'))


class FarolinCartonMapping(models.Model):
    _name = 'farolin.sales.carton.mapping'
    _description = 'Sales Product Carton Unit'
    _rec_name = 'product_id'
    _check_company_auto = True

    company_id = fields.Many2one('res.company', required=True, default=lambda self: self.env.company)
    product_id = fields.Many2one('product.product', required=True, check_company=True)
    uom_id = fields.Many2one('uom.uom', string='One Carton Unit', required=True,
                             help='Select the existing unit that represents exactly one carton of this product.')
    _unique_product_company = models.Constraint('UNIQUE(company_id, product_id)',
                                                'Define one carton unit per product and company.')

    @api.constrains('product_id', 'uom_id')
    def _check_unit(self):
        for record in self:
            try:
                record.product_id.uom_id._compute_quantity(1, record.uom_id, round=False)
            except Exception:
                raise ValidationError(_('The carton unit must be convertible from the product unit.')) from None
