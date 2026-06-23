# -*- coding: utf-8 -*-
from odoo import fields, models


class PurchaseOrderDeliveryMethodSelection(models.Model):
    _inherit = "purchase.order"

    sale_delivery_method = fields.Selection(
        selection_add=[("exwork", "Fabrika Teslim (Exwork)")],
    )
    purchase_delivery_method = fields.Selection(
        selection_add=[("exwork", "Fabrika Teslim (Exwork)")],
    )


class CrmLeadDeliveryMethodSelection(models.Model):
    _inherit = "crm.lead"

    sale_delivery_method = fields.Selection(
        selection_add=[("exwork", "Fabrika Teslim (Exwork)")],
    )
    purchase_delivery_method = fields.Selection(
        selection_add=[("exwork", "Fabrika Teslim (Exwork)")],
    )
