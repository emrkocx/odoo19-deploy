# -*- coding: utf-8 -*-

from odoo import models


class ProductAttribute(models.Model):
    _inherit = "product.attribute"

    _check_multi_checkbox_no_variant = models.Constraint(
        "CHECK(1 = 1)",
        "Multi-checkbox display type is compatible with variant creation.",
    )

    def _onchange_display_type(self):
        # Allow multi-checkbox attributes to keep their chosen variant mode.
        return
