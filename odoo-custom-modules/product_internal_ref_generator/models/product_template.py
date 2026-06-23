# -*- coding: utf-8 -*-

from odoo import api, models, _
from odoo.exceptions import ValidationError


class ProductTemplate(models.Model):
    _inherit = "product.template"

    _INTERNAL_REF_WRITE_CTX_KEY = "allow_internal_ref_write"

    @api.model_create_multi
    def create(self, vals_list):
        if not self.env.context.get(self._INTERNAL_REF_WRITE_CTX_KEY) and not self.env.context.get('install_mode'):
            for vals in vals_list:
                if vals.get("default_code"):
                    raise ValidationError(
                        _("Product Internal Reference cannot be set manually.")
                    )
        templates = super().create(vals_list)
        manual_code_flags = [bool(vals.get("default_code")) for vals in vals_list]
        for template, manual_code in zip(templates, manual_code_flags):
            if manual_code:
                continue
            template._ensure_variant_internal_refs()
        return templates

    def write(self, vals):
        if "default_code" in vals and not self.env.context.get(self._INTERNAL_REF_WRITE_CTX_KEY) and not self.env.context.get('install_mode'):
            raise ValidationError(
                _("Product Internal Reference cannot be edited manually.")
            )
        manual_code_in_write = "default_code" in vals
        result = super().write(vals)
        if manual_code_in_write:
            return result

        self._ensure_variant_internal_refs()
        return result

    def _ensure_variant_internal_refs(self):
        for template in self:
            for variant in template.product_variant_ids:
                if variant.default_code:
                    continue
                variant._assign_generated_default_code()

    def action_open_variant_cards(self):
        self.ensure_one()
        action = self.env["ir.actions.actions"]._for_xml_id("product.product_normal_action")
        action["domain"] = [("product_tmpl_id", "=", self.id)]
        action["context"] = {
            "search_default_product_tmpl_id": [self.id],
            "default_product_tmpl_id": self.id,
            "create": False,
        }
        return action
