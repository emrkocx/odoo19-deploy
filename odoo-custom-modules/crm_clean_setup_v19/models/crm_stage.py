from odoo import api, fields, models


class CrmStage(models.Model):
    _inherit = "crm.stage"

    is_lost_stage = fields.Boolean(string="Is Lost Stage?")
    is_completed_stage = fields.Boolean(string="Is Completed Stage?")
    is_invoice_stage = fields.Boolean(string="Is Invoice Stage?")

    _FOLD_TRIGGER_FIELDS = ("is_won", "is_lost_stage", "is_completed_stage", "is_invoice_stage")

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if any(vals.get(field) for field in self._FOLD_TRIGGER_FIELDS):
                vals["fold"] = True
        return super().create(vals_list)

    def write(self, vals):
        vals = dict(vals)
        if any(vals.get(field) for field in self._FOLD_TRIGGER_FIELDS):
            vals["fold"] = True
        return super().write(vals)
