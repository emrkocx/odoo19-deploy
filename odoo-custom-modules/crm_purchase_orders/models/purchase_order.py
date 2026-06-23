# -*- coding: utf-8 -*-
from odoo import api, fields, models


class PurchaseOrder(models.Model):
    _inherit = 'purchase.order'

    x_compare_cost_total = fields.Monetary(
        string='Tutar',
        compute='_compute_compare_cost_total',
        currency_field='currency_id',
    )
    x_order_line_summary = fields.Text(
        string='Kalemler',
        compute='_compute_order_line_summary',
    )

    @api.depends(
        'crm_lead_id',
        'crm_lead_id.alternative_product_ids',
        'crm_lead_id.alternative_product_ids.rfq_id',
        'crm_lead_id.alternative_product_ids.has_purchase_snapshot',
        'crm_lead_id.alternative_product_ids.purchase_price_subtotal_snapshot',
        'crm_lead_id.alternative_product_ids.price_subtotal',
    )
    def _compute_compare_cost_total(self):
        alt_model = self.env['crm.lead.alternative.product']
        for order in self:
            if not order.crm_lead_id:
                order.x_compare_cost_total = 0.0
                continue
            alt_lines = alt_model.search([
                ('rfq_id', '=', order.id),
                ('lead_id', '=', order.crm_lead_id.id),
            ])
            order.x_compare_cost_total = sum(
                line.purchase_price_subtotal_snapshot if line.has_purchase_snapshot else line.price_subtotal
                for line in alt_lines
            )

    @api.depends('order_line', 'order_line.product_id', 'order_line.product_qty', 'order_line.product_uom_id')
    def _compute_order_line_summary(self):
        for order in self:
            parts = []
            for line in order.order_line.filtered(lambda l: not l.display_type):
                name = line.product_id.display_name or line.name or ''
                qty = line.product_qty
                uom = line.product_uom_id.name if line.product_uom_id else ''
                if uom:
                    parts.append(f"{name} ({qty} {uom})")
                else:
                    parts.append(f"{name} ({qty})")
            order.x_order_line_summary = ', '.join(parts)
