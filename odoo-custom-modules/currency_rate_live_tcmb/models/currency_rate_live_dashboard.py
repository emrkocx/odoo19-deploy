# -*- coding: utf-8 -*-

from odoo import api, fields, models


class CurrencyRateLiveDashboard(models.TransientModel):
    _name = "currency.rate.live.dashboard"
    _description = "Currency Rate Live Dashboard"

    company_id = fields.Many2one(
        comodel_name="res.company",
        string="Company",
        required=True,
        default=lambda self: self.env.company,
    )
    currency_provider = fields.Selection(
        related="company_id.currency_provider",
        readonly=False,
        string="Service",
    )
    currency_interval_unit = fields.Selection(
        related="company_id.currency_interval_unit",
        readonly=False,
        string="Interval",
    )
    currency_next_execution_date = fields.Date(
        related="company_id.currency_next_execution_date",
        readonly=False,
        string="Next Run",
    )
    today_rate_ids = fields.Many2many(
        comodel_name="res.currency.rate",
        string="Today's Rates",
        compute="_compute_today_rate_ids",
        readonly=True,
    )

    @api.depends("company_id")
    def _compute_today_rate_ids(self):
        today = fields.Date.today()
        Rate = self.env["res.currency.rate"]
        for record in self:
            if not record.company_id:
                record.today_rate_ids = False
                continue
            rates = Rate.search([
                ("name", "<=", today),
                "|",
                ("company_id", "=", record.company_id.id),
                ("company_id", "=", False),
            ], order="name desc, company_id desc")
            selected = Rate.browse()
            seen_currency_ids = set()
            for rate in rates:
                currency_id = rate.currency_id.id
                if currency_id in seen_currency_ids:
                    continue
                # Keep latest non-zero effective value to avoid showing empty 0 rows.
                if rate.tcmb_effective_buying or rate.tcmb_effective_selling:
                    selected |= rate
                    seen_currency_ids.add(currency_id)
            record.today_rate_ids = selected.sorted(lambda r: r.currency_id.name)

    def action_update_now(self):
        self.ensure_one()
        self.company_id.with_context(raise_user_error=True).update_currency_rates()
        self.company_id.currency_next_execution_date = self.company_id._get_next_currency_update_date()
        return {"type": "ir.actions.client", "tag": "reload"}

    def action_open_all_rates(self):
        self.ensure_one()
        return {
            "type": "ir.actions.act_window",
            "name": "Currency Rates",
            "res_model": "res.currency.rate",
            "view_mode": "list,form",
            "domain": [
                "|",
                ("company_id", "=", self.company_id.id),
                ("company_id", "=", False),
            ],
            "context": {"search_default_group_by_currency": 1},
        }

    def action_backfill_tcmb_effective(self):
        self.ensure_one()
        result = self.company_id.with_context(raise_user_error=True).backfill_tcmb_effective_columns()
        return {
            "type": "ir.actions.client",
            "tag": "display_notification",
            "params": {
                "title": "TCMB Backfill Completed",
                "message": "Updated: %(updated)s, Scanned: %(scanned)s, Skipped: %(skipped)s" % result,
                "type": "success",
                "sticky": False,
            }
        }
