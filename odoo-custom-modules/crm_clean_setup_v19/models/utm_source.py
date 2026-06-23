from odoo import fields, models


class UtmSource(models.Model):
    _inherit = "utm.source"

    crm_default_user_id = fields.Many2one(
        "res.users",
        string="Default Salesperson",
        domain="[('share', '=', False)]",
    )
