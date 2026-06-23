from odoo import api, models


class ResCurrency(models.Model):
    _inherit = "res.currency"

    @api.model
    def _coflow_apply_decimal_precision(self):
        currencies_to_update = self.search([
            ("rounding", ">", 0),
            ("decimal_places", "=", 2),
        ])
        if currencies_to_update:
            currencies_to_update.write({
                "rounding": 0.001,
                "decimal_places": 3,
            })
        return True
