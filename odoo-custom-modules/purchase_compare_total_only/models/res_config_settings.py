from odoo import fields, models


class ResConfigSettings(models.TransientModel):
    _inherit = "res.config.settings"

    purchase_compare_total_only_enabled = fields.Boolean(
        string="Compare alternative RFQs by total cost only",
        config_parameter="purchase_compare_total_only.enabled",
        default=True,
    )
    purchase_compare_highlight_unit_price = fields.Boolean(
        string="Also highlight unit price fields in comparison",
        config_parameter="purchase_compare_total_only.highlight_unit_price",
        default=True,
    )
