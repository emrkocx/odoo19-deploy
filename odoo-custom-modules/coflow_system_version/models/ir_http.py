# -*- coding: utf-8 -*-

from odoo import models


class IrHttp(models.AbstractModel):
    _inherit = "ir.http"

    def session_info(self):
        result = super().session_info()
        result["coflow_system_version"] = (
            self.env["ir.config_parameter"].sudo().get_param("coflow.system_version") or ""
        )
        return result
