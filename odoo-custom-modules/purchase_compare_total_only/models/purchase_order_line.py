from odoo import api, fields, models


class PurchaseOrderLine(models.Model):
    _inherit = "purchase.order.line"

    compare_price_total_cc = fields.Monetary(
        string="Comparison Total (Company Currency)",
        currency_field="company_currency_id",
        compute="_compute_compare_price_total_cc",
        store=True,
        help="Tax-included total converted to the company currency for vendor comparison.",
    )

    @api.depends("price_total", "order_id.currency_id", "order_id.date_order", "company_id")
    def _compute_compare_price_total_cc(self):
        for line in self:
            order = line.order_id
            source_currency = order.currency_id
            company = order.company_id or line.company_id or self.env.company
            target_currency = company.currency_id
            conversion_date = (
                fields.Date.to_date(order.date_order)
                or fields.Date.context_today(line)
            )
            if not source_currency or not target_currency:
                line.compare_price_total_cc = 0.0
                continue
            line.compare_price_total_cc = source_currency._convert(
                line.price_total or 0.0,
                target_currency,
                company,
                conversion_date,
            )
