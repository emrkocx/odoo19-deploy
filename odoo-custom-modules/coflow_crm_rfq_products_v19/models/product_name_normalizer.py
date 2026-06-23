# -*- coding: utf-8 -*-

import re

from odoo import api, models


_NAME_SEPARATOR_RE = re.compile(r"([\s\-/()]+)")
_MULTISPACE_RE = re.compile(r"\s+")


def _to_standard_name_case(value):
    if not isinstance(value, str):
        return value

    normalized = _MULTISPACE_RE.sub(" ", value.strip())
    if not normalized:
        return normalized

    parts = _NAME_SEPARATOR_RE.split(normalized)
    return "".join(
        part[:1].upper() + part[1:].lower() if part and not _NAME_SEPARATOR_RE.fullmatch(part) else part
        for part in parts
    )


class ProductNameNormalizerMixin(models.AbstractModel):
    _name = "coflow.product.name.normalizer.mixin"
    _description = "Normalize Product Naming"

    _normalized_name_fields = ()

    @classmethod
    def _normalize_name_vals(cls, vals):
        normalized_vals = dict(vals)
        for field_name in cls._normalized_name_fields:
            if field_name in normalized_vals:
                normalized_vals[field_name] = _to_standard_name_case(normalized_vals[field_name])
        return normalized_vals

    @api.model_create_multi
    def create(self, vals_list):
        return super().create([self._normalize_name_vals(vals) for vals in vals_list])

    def write(self, vals):
        return super().write(self._normalize_name_vals(vals))


class ProductTemplate(models.Model):
    _inherit = "product.template"


class ProductProduct(models.Model):
    _inherit = "product.product"


class ProductAttribute(models.Model):
    _inherit = ["product.attribute", "coflow.product.name.normalizer.mixin"]

    _normalized_name_fields = ("name",)


class ProductAttributeValue(models.Model):
    _inherit = ["product.attribute.value", "coflow.product.name.normalizer.mixin"]

    _normalized_name_fields = ("name",)
