# -*- coding: utf-8 -*-
from odoo import _, fields, models


class PurchaseOrderTTF(models.Model):
    _inherit = "purchase.order"

    x_payment_method = fields.Char(string=_("Ödeme Şekli"))
    x_delivery_days = fields.Integer(string=_("Teslim Süresi (Gün)"))
    x_delivery_type = fields.Char(string=_("Teslim Şekli"))
    x_delivery_place = fields.Char(string=_("Teslim Yeri"))
    x_shipping_cost = fields.Monetary(string=_("Nakliye Durumu"), currency_field="currency_id")
    x_advance_percent = fields.Float(string=_("Avans Durumu (%)"))
    x_installation = fields.Selection(
        selection=[
            ("var", "Var"),
            ("yok", "Yok"),
            ("belirlenecek", "Belirlenecek"),
        ],
        string=_("Montaj"),
    )
    x_special_terms = fields.Text(string=_("Sipariş Özel Şartları"))
