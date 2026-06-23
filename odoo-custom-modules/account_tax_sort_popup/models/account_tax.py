from odoo import api, fields, models


class AccountTax(models.Model):
    _inherit = "account.tax"

    sort_key = fields.Char(
        string="Sort Key",
        compute="_compute_sort_key",
        store=True,
    )

    @api.depends("name")
    def _compute_sort_key(self):
        for tax in self:
            name = (tax.name or "").strip()
            first_char = name[:1]
            prefix = "0" if first_char.isdigit() else "1"
            tax.sort_key = f"{prefix}_{name.casefold()}"
