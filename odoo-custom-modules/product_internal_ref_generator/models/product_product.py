# -*- coding: utf-8 -*-

import re

from odoo import api, models, _
from odoo.exceptions import ValidationError


def _normalized_category_code(category):
    return (category.category_code or "").strip()


INTERNAL_REF_WRITE_CTX_KEY = "allow_internal_ref_write"


class ProductProduct(models.Model):
    _inherit = "product.product"

    @api.model_create_multi
    def create(self, vals_list):
        if not self.env.context.get(INTERNAL_REF_WRITE_CTX_KEY) and not self.env.context.get('install_mode'):
            for vals in vals_list:
                if vals.get("default_code"):
                    raise ValidationError(
                        _("Product Internal Reference cannot be set manually.")
                    )
        products = super().create(vals_list)
        manual_code_flags = [bool(vals.get("default_code")) for vals in vals_list]
        for product, manual_code in zip(products, manual_code_flags):
            if manual_code or product.default_code:
                continue
            product._assign_generated_default_code()
        return products

    def write(self, vals):
        if "default_code" in vals and not self.env.context.get(INTERNAL_REF_WRITE_CTX_KEY) and not self.env.context.get('install_mode'):
            raise ValidationError(
                _("Product Internal Reference cannot be edited manually.")
            )
        manual_code_in_write = "default_code" in vals
        result = super().write(vals)
        if manual_code_in_write:
            return result

        for product in self:
            if product.default_code:
                continue
            product._assign_generated_default_code()
        return result

    def _assign_generated_default_code(self):
        for product in self:
            if product.default_code:
                continue
            category = product.categ_id or product.product_tmpl_id.categ_id
            category_code = _normalized_category_code(category)
            if not category_code:
                raise ValidationError(_("Lütfen kategori kodu tanımlayın."))
            generated_code = product._get_next_internal_reference(category_code)
            product.with_context(**{INTERNAL_REF_WRITE_CTX_KEY: True}).write({
                "default_code": generated_code,
            })

    def _get_next_internal_reference(self, category_code):
        self.ensure_one()
        Product = self.with_context(active_test=False).sudo()
        prefix = f"{category_code}-"
        regex = re.compile(rf"^{re.escape(category_code)}-(\d{{4}})$")

        candidates = Product.search(
            [("default_code", "=like", f"{prefix}%")],
            order="default_code desc, id desc",
        )
        max_seq = 0
        for candidate in candidates:
            match = regex.match(candidate.default_code or "")
            if match:
                max_seq = int(match.group(1))
                break

        return f"{category_code}-{max_seq + 1:04d}"
