from odoo import api, fields, models, _
from odoo.exceptions import ValidationError


class FarolinMonthlyTarget(models.Model):
    _name = 'farolin.sales.monthly.target'
    _description = 'Monthly Product Group Sales Target'
    _rec_name = 'name'
    _order = 'month desc, category_id'
    _check_company_auto = True

    company_id = fields.Many2one('res.company', required=True, default=lambda self: self.env.company)
    month = fields.Date(required=True, default=lambda self: fields.Date.context_today(self).replace(day=1))
    name = fields.Char(string='Target Group', compute='_compute_name', store=True)
    scope = fields.Selection([('category', 'Category and descendants'), ('products', 'Selected products')],
                             required=True, default='category')
    group_name = fields.Char(string='Group Name')
    category_id = fields.Many2one('product.category', string='Product Category')
    product_ids = fields.Many2many('product.product', string='Products', check_company=True)
    amount_defined = fields.Boolean(string='AED Target Defined', default=True)
    source_reference = fields.Char(string='Source Reference', copy=False)
    currency_id = fields.Many2one('res.currency', required=True, readonly=True,
                                 default=lambda self: self.env.ref('base.AED'))
    amount_aed = fields.Monetary(string='Monthly Target (AED)', required=True, currency_field='currency_id')
    cartons = fields.Float(string='Monthly Target (Cartons)', required=True, digits=(16, 2))

    _unique_month_group = models.Constraint('UNIQUE(company_id, month, category_id)',
                                           'A product group can have only one target per company and month.')

    @api.depends('scope', 'group_name', 'category_id')
    def _compute_name(self):
        for record in self:
            record.name = record.group_name if record.scope == 'products' else record.category_id.display_name

    @api.onchange('scope')
    def _onchange_scope(self):
        if self.scope == 'products':
            self.category_id = False
        else:
            self.product_ids = False

    def _target_product_ids(self):
        self.ensure_one()
        if self.scope == 'products':
            return set(self.product_ids.ids)
        return set(self.env['product.product'].with_context(active_test=False).search([
            ('categ_id', 'child_of', self.category_id.id),
            ('company_id', 'in', [False, self.company_id.id])]).ids)

    @api.constrains('month', 'amount_aed', 'cartons', 'category_id', 'company_id', 'currency_id',
                    'scope', 'product_ids', 'group_name', 'amount_defined')
    def _check_target(self):
        for record in self:
            if record.month.day != 1:
                raise ValidationError(_('Select the first day of the target month.'))
            if record.amount_aed < 0 or record.cartons < 0 or record.currency_id.name != 'AED':
                raise ValidationError(_('Targets must be non-negative and expressed in AED/cartons.'))
            if not record.amount_defined and record.amount_aed:
                raise ValidationError(_('An undefined AED target must have no amount.'))
            if record.scope == 'products':
                if not record.group_name or not record.product_ids or record.category_id:
                    raise ValidationError(_('Selected-product targets require a group name and products, without a category.'))
            elif not record.category_id or record.product_ids:
                raise ValidationError(_('Category targets require a category, without a selected product list.'))
            # Parent and descendant targets cannot overlap and double-count sales.
            others = self.search([('id', '!=', record.id), ('company_id', '=', record.company_id.id),
                                  ('month', '=', record.month)])
            member_ids = record._target_product_ids()
            for other in others:
                category_overlap = record.scope == other.scope == 'category' and (
                    other.category_id.id in self.env['product.category'].search([
                        ('id', 'child_of', record.category_id.id)]).ids or
                    record.category_id.id in self.env['product.category'].search([
                        ('id', 'child_of', other.category_id.id)]).ids)
                if category_overlap or member_ids.intersection(other._target_product_ids()):
                    raise ValidationError(_('Targets in the same month cannot use overlapping product groups.'))


class FarolinCartonMapping(models.Model):
    _name = 'farolin.sales.carton.mapping'
    _description = 'Sales Product Carton Unit'
    _rec_name = 'product_id'
    _check_company_auto = True

    company_id = fields.Many2one('res.company', required=True, default=lambda self: self.env.company)
    product_id = fields.Many2one('product.product', required=True, check_company=True)
    uom_id = fields.Many2one('uom.uom', string='One Carton Unit', required=False,
                             help='Optional: unit representing one carton. Leave empty to use the product base unit for targets.')
    _unique_product_company = models.Constraint('UNIQUE(company_id, product_id)',
                                                'Define one carton unit per product and company.')

    @api.constrains('product_id', 'uom_id')
    def _check_unit(self):
        for record in self:
            if not record.uom_id:
                continue
            try:
                record.product_id.uom_id._compute_quantity(1, record.uom_id, round=False)
            except Exception:
                raise ValidationError(_('The carton unit must be convertible from the product unit.')) from None
