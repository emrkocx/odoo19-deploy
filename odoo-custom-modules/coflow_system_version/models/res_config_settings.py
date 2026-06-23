# -*- coding: utf-8 -*-

import re

from odoo import api, fields, models, _
from odoo.exceptions import ValidationError


VERSION_PATTERN = re.compile(r"^v\d+\.\d+\.\d+$")


class ResConfigSettings(models.TransientModel):
    _inherit = "res.config.settings"

    system_version = fields.Char(
        string="Sistem Versiyonu",
        config_parameter="coflow.system_version",
        help="Format: v1.0.0",
    )

    @api.constrains("system_version")
    def _check_system_version_format(self):
        for record in self:
            if not record.system_version:
                continue
            if not VERSION_PATTERN.match(record.system_version.strip()):
                raise ValidationError(
                    _(
                        "Sistem Versiyonu formatı geçersiz. Örnek geçerli formatlar: "
                        "v1.0.0, v1.0.1, v1.1.0"
                    )
                )
