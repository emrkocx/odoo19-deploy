# -*- coding: utf-8 -*-
from odoo import api, fields, models, _


class CrmLeadProduct(models.Model):
    _name = 'crm.lead.product'
    _description = _('CRM Fırsat Ürünü')
    _order = 'sequence, id'

    sequence = fields.Integer(
        string=_('Sıra'),
        default=10,
        index=True,
    )

    lead_id = fields.Many2one(
        comodel_name='crm.lead',
        string=_('Fırsat'),
        required=True,
        ondelete='cascade',
        index=True,
    )
    product_id = fields.Many2one(
        comodel_name='product.product',
        string=_('Ürün'),
        required=True,
        domain=[('purchase_ok', '=', True)],
    )
    product_template_id = fields.Many2one(
        comodel_name='product.template',
        string=_('Ürün Şablonu'),
        related='product_id.product_tmpl_id',
        store=True,
    )
    product_code_name = fields.Char(
        string=_('Ürün'),
        compute='_compute_product_code_name',
        store=True,
    )
    name = fields.Text(
        string=_('Açıklama'),
        compute='_compute_name',
        store=True,
        readonly=False,
    )
    product_qty = fields.Float(
        string=_('Miktar'),
        default=1.0,
        required=True,
    )
    product_uom_id = fields.Many2one(
        comodel_name='uom.uom',
        string=_('Birim'),
        compute='_compute_product_uom_id',
        store=True,
        readonly=False,
    )
    notes = fields.Text(
        string=_('Notlar'),
    )

    def _build_sales_description(self):
        self.ensure_one()
        if not self.product_id:
            return ''
        variant_details = self.product_id._get_variant_description_text()
        sale_description = (
            self.product_id.description_sale
            or self.product_id.product_tmpl_id.description_sale
            or ''
        )
        return '\n'.join(part for part in [variant_details, sale_description] if part)

    @api.depends('product_id', 'product_id.name', 'product_id.default_code')
    def _compute_product_code_name(self):
        for line in self:
            product = line.product_id
            if not product:
                line.product_code_name = ''
                continue
            code = (product.default_code or '').strip()
            line.product_code_name = f'[{code}] {product.name}' if code else (product.name or '')

    @api.depends(
        'product_id',
        'product_id.product_template_variant_value_ids',
        'product_id.product_template_attribute_value_ids',
        'product_id.product_tmpl_id.attribute_line_ids.attribute_id',
        'product_id.product_tmpl_id.attribute_line_ids.value_ids',
        'product_id.description_sale',
        'product_id.product_tmpl_id.description_sale',
    )
    def _compute_name(self):
        for line in self:
            if line.product_id:
                line.name = line._build_sales_description()
            else:
                line.name = ''

    @api.depends('product_id')
    def _compute_product_uom_id(self):
        """Compute UoM from product"""
        for line in self:
            if line.product_id:
                line.product_uom_id = line.product_id.uom_id
            else:
                line.product_uom_id = False

    def write(self, vals):
        res = super().write(vals)
        if 'name' not in vals:
            return res
        PurchaseOrderLine = self.env['purchase.order.line']
        for line in self:
            po_lines = PurchaseOrderLine.search([
                ('order_id.crm_lead_id', '=', line.lead_id.id),
                ('product_id', '=', line.product_id.id),
                ('order_id.state', 'not in', ['cancel', 'done']),
            ])
            if po_lines:
                po_lines.write({'ttf_description': line.name})
        return res
