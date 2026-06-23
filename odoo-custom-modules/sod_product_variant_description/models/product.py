# Copyright 2018-2025 Sodexis
# License OPL-1 (See LICENSE file for full copyright and licensing details).

from odoo import fields, models


class Product(models.Model):
    _inherit = "product.product"

    description_purchase = fields.Text(
        "Purchase Description",
        translate=True,
        help="A description of the Product that you want to communicate to your vendors. "
        "This description will be copied to every Purchase Order, \
            Receipt and Vendor Bill/Refund.",
    )
    description_sale = fields.Text(
        "Sale Description",
        translate=True,
        help="A description of the Product that you want to communicate to your customers. "
        "This description will be copied to every Sale Order, \
            Delivery Order and Customer Invoice/Refund",
    )
    description_picking = fields.Text("Description on Picking", translate=True)
    description_pickingin = fields.Text(
        "Description on Receipt Picking", translate=True
    )
    description_pickingout = fields.Text(
        "Description on Delivery Picking", translate=True
    )
