# -*- coding: utf-8 -*-
from odoo import models


class PurchaseRequisitionCreateAlternative(models.TransientModel):
    _inherit = 'purchase.requisition.create.alternative'

    def _get_lead_uom_id(self, order_line):
        origin_po = self.origin_po_id
        if not origin_po or not origin_po.crm_lead_id or not order_line.product_id:
            return False
        lead_product = self.env['crm.lead.product'].search([
            ('lead_id', '=', origin_po.crm_lead_id.id),
            ('product_id', '=', order_line.product_id.id),
        ], limit=1)
        return lead_product.product_uom_id.id if lead_product and lead_product.product_uom_id else False

    def _get_alternative_line_value(self, order_line, product_tmpl_ids_with_description):
        vals = super()._get_alternative_line_value(order_line, product_tmpl_ids_with_description)
        lead_uom_id = self._get_lead_uom_id(order_line)
        if lead_uom_id:
            vals['product_uom_id'] = lead_uom_id
        return vals

    def _get_alternative_values(self):
        vals = super()._get_alternative_values()

        origin_po = self.origin_po_id
        if not origin_po:
            return vals

        lead = origin_po.crm_lead_id
        sales_vals = {
            'sale_terms': origin_po.sale_terms or (lead.sale_terms if lead else False),
            'sale_payment_term_id': (
                origin_po.sale_payment_term_id.id
                or (lead.sale_payment_term_id.id if lead and lead.sale_payment_term_id else False)
            ),
            'sale_delivery_time_days': origin_po.sale_delivery_time_days or (lead.sale_delivery_time_days if lead else 0),
            'sale_delivery_method': origin_po.sale_delivery_method or (lead.sale_delivery_method if lead else False),
            'sale_delivery_location': origin_po.sale_delivery_location or (lead.sale_delivery_location if lead else False),
            'sale_transportation_included': (
                origin_po.sale_transportation_included
                if origin_po.sale_transportation_included
                else (lead.sale_transportation_included if lead else False)
            ),
            'sale_vat_included': (
                origin_po.sale_vat_included
                if origin_po.sale_vat_included
                else (lead.sale_vat_included if lead else False)
            ),
            'sale_advance_rate': origin_po.sale_advance_rate or (lead.sale_advance_rate if lead else 0),
            'sale_installation_required': (
                origin_po.sale_installation_required
                if origin_po.sale_installation_required
                else (lead.sale_installation_required if lead else False)
            ),
            'sale_special_order_terms': origin_po.sale_special_order_terms or (lead.sale_special_order_terms if lead else False),
            'crm_lead_id': origin_po.crm_lead_id.id if origin_po.crm_lead_id else False,
        }
        purchase_vals = {
            'purchase_terms': origin_po.purchase_terms or (lead.purchase_terms if lead else False),
            'purchase_payment_term_id': (
                origin_po.purchase_payment_term_id.id
                or (lead.purchase_payment_term_id.id if lead and lead.purchase_payment_term_id else False)
            ),
            'purchase_delivery_time_days': (
                origin_po.purchase_delivery_time_days
                or (lead.purchase_delivery_time_days if lead else 0)
            ),
            'purchase_delivery_method': origin_po.purchase_delivery_method or (lead.purchase_delivery_method if lead else False),
            'purchase_delivery_location': origin_po.purchase_delivery_location or (lead.purchase_delivery_location if lead else False),
            'purchase_transportation_included': (
                origin_po.purchase_transportation_included
                if origin_po.purchase_transportation_included
                else (lead.purchase_transportation_included if lead else False)
            ),
            'purchase_vat_included': (
                origin_po.purchase_vat_included
                if origin_po.purchase_vat_included
                else (lead.purchase_vat_included if lead else False)
            ),
            'purchase_advance_rate': origin_po.purchase_advance_rate or (lead.purchase_advance_rate if lead else 0),
            'purchase_installation_required': (
                origin_po.purchase_installation_required
                if origin_po.purchase_installation_required
                else (lead.purchase_installation_required if lead else False)
            ),
            'purchase_special_order_terms': (
                origin_po.purchase_special_order_terms
                or (lead.purchase_special_order_terms if lead else False)
            ),
        }

        for val in vals:
            val.update(sales_vals)
            val.update(purchase_vals)
        return vals
