from odoo import api, fields, models


class CrmLeadProductLine(models.Model):
    _name = "crm.lead.product.line"
    _description = "CRM Lead Product Line"
    _order = "sequence, id"

    sequence = fields.Integer(default=10)
    lead_id = fields.Many2one("crm.lead", required=True, ondelete="cascade", index=True)
    company_id = fields.Many2one(related="lead_id.company_id", store=True, readonly=True)
    currency_id = fields.Many2one(related="lead_id.company_currency", readonly=True)
    product_id = fields.Many2one(
        "product.product",
        string="Product",
        required=True,
        domain="[('sale_ok', '=', True)]",
    )
    name = fields.Char(string="Description")
    product_uom_qty = fields.Float(string="Quantity", default=1.0)
    price_unit = fields.Float(string="Unit Price", digits="Product Price")

    def _prepare_default_name(self):
        self.ensure_one()
        return self.product_id.display_name

    def _prepare_default_price(self):
        self.ensure_one()
        return self.product_id.lst_price

    def _onchange_fill_from_product(self):
        for line in self.filtered("product_id"):
            if not line.name:
                line.name = line._prepare_default_name()
            if not line.price_unit:
                line.price_unit = line._prepare_default_price()

    def default_get(self, fields_list):
        values = super().default_get(fields_list)
        if values.get("product_id") and "name" in fields_list and not values.get("name"):
            product = self.env["product.product"].browse(values["product_id"])
            values["name"] = product.display_name
        return values

    @api.onchange("product_id")
    def _onchange_product_id(self):
        self._onchange_fill_from_product()
