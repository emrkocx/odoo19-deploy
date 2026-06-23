# -*- coding: utf-8 -*-

import logging
import re
from pathlib import Path

from odoo import models
from odoo.modules.module import get_module_path


_logger = logging.getLogger(__name__)
_VERSION_RE = re.compile(r"^v(\d+)\.(\d+)\.(\d+)$")


class IrModuleModule(models.Model):
    _inherit = "ir.module.module"

    def button_immediate_upgrade(self):
        module_names = self.mapped("name")
        should_bump = any(self._is_custom_addons_module(name) for name in module_names)
        result = super().button_immediate_upgrade()
        if should_bump:
            self._bump_system_version_patch()
        return result

    @staticmethod
    def _is_custom_addons_module(module_name):
        module_path = get_module_path(module_name, display_warning=False)
        if not module_path:
            return False
        path_parts = Path(module_path).resolve().parts
        return "custom_addons" in path_parts

    def _bump_system_version_patch(self):
        icp = self.env["ir.config_parameter"].sudo()
        current = (icp.get_param("coflow.system_version") or "").strip()

        if not current:
            icp.set_param("coflow.system_version", "v1.0.0")
            return

        match = _VERSION_RE.match(current)
        if not match:
            _logger.warning(
                "System version auto-bump skipped due to invalid format: %s", current
            )
            return

        major, minor, patch = (int(part) for part in match.groups())
        icp.set_param("coflow.system_version", f"v{major}.{minor}.{patch + 1}")
