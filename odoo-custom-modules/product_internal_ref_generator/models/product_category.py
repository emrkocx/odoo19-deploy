# -*- coding: utf-8 -*-

from odoo import fields, models


class ProductCategory(models.Model):
    _inherit = "product.category"

    category_code = fields.Char(
        string="Kategori Kodu",
        help="Ornek: 003MTB, 001GDA",
    )
