# -*- coding: utf-8 -*-

import re

from odoo import api, models, tools
from odoo.tools.misc import unique


class ProductProduct(models.Model):
    _inherit = "product.product"

    @api.depends_context(
        "display_default_code",
        "seller_id",
        "company_id",
        "partner_id",
        "formatted_display_name",
        "coflow_short_display_name",
    )
    def _compute_display_name(self):
        if not self.env.context.get("coflow_short_display_name"):
            return super()._compute_display_name()

        def get_display_name(name, code):
            if self.env.context.get("display_default_code", True) and code:
                if self.env.context.get("formatted_display_name"):
                    return f"{name}\t--{code}--"
                return f"[{code}] {name}"
            return name

        partner_id = self.env.context.get("partner_id")
        if partner_id:
            commercial_partner = self.env["res.partner"].browse(partner_id).commercial_partner_id
            partner_ids = [partner_id, commercial_partner.id]
        else:
            partner_ids = []
        company_id = self.env.context.get("company_id")

        self.check_access("read")
        product_template_ids = self.sudo().product_tmpl_id.ids

        supplier_info_by_template = {}
        if partner_ids:
            supplier_info = self.env["product.supplierinfo"].sudo().search_fetch(
                [("product_tmpl_id", "in", product_template_ids), ("partner_id", "in", partner_ids)],
                ["product_tmpl_id", "product_id", "company_id", "product_name", "product_code"],
            )
            for record in supplier_info:
                supplier_info_by_template.setdefault(record.product_tmpl_id, []).append(record)

        for product in self.sudo():
            name = product.name or ""
            sellers = self.env["product.supplierinfo"].sudo().browse(self.env.context.get("seller_id")) or []
            if not sellers and partner_ids:
                product_supplier_info = supplier_info_by_template.get(product.product_tmpl_id, [])
                sellers = [x for x in product_supplier_info if x.product_id and x.product_id == product]
                if not sellers:
                    sellers = [x for x in product_supplier_info if not x.product_id]
                if company_id:
                    sellers = [x for x in sellers if x.company_id.id in [company_id, False]]
            if sellers:
                display_names = [
                    get_display_name(s.product_name or name, s.product_code or product.default_code)
                    for s in sellers
                ]
                product.display_name = ", ".join(unique(display_names))
            else:
                product.display_name = get_display_name(name, product.default_code)

    def _get_description_attribute_pairs(self):
        self.ensure_one()
        selected_ptavs = (
            self.product_template_variant_value_ids
            | self.product_template_attribute_value_ids
        )
        pairs = []
        for line in self.product_tmpl_id.attribute_line_ids.sorted(
            key=lambda l: (l.attribute_id.sequence, l.attribute_id.id, l.id)
        ):
            attribute_name = line.attribute_id.name or ""
            value_name = ""
            if len(line.value_ids) == 1:
                value_name = line.value_ids[:1].name or ""
            else:
                line_ptavs = selected_ptavs.filtered(lambda ptav: ptav.attribute_line_id == line).sorted(
                    key=lambda ptav: (
                        ptav.product_attribute_value_id.sequence,
                        ptav.product_attribute_value_id.id,
                        ptav.id,
                    )
                )
                if line_ptavs:
                    value_name = ", ".join(
                        ptav.product_attribute_value_id.name or ptav.name or ""
                        for ptav in line_ptavs
                    )
            if attribute_name and value_name:
                pairs.append((attribute_name, value_name))
        return pairs

    def _get_variant_description_text(self):
        self.ensure_one()
        return " / ".join(
            "%s:%s" % (attribute_name, value_name)
            for attribute_name, value_name in self._get_description_attribute_pairs()
        )

    def _build_dynamic_variant_default_code(self):
        self.ensure_one()
        template = self.product_tmpl_id
        base_code = (template.default_code or "").strip() or f"PT{template.id}"
        ptavs = self.product_template_attribute_value_ids.sorted(
            key=lambda v: (
                v.attribute_id.sequence,
                v.attribute_id.id,
                v.product_attribute_value_id.sequence,
                v.id,
            )
        )
        parts = []
        for ptav in ptavs:
            raw = (
                ptav.product_attribute_value_id.name
                or ptav.name
                or str(ptav.id)
            )
            normalized = re.sub(r"[^A-Za-z0-9]+", "", tools.unaccent(raw or "")).upper()
            parts.append(normalized or str(ptav.id))

        candidate = f"{base_code}-{'-'.join(parts)}" if parts else base_code
        code = candidate
        i = 2
        while self.search_count([("default_code", "=", code), ("id", "!=", self.id)]):
            code = f"{candidate}-{i}"
            i += 1
        return code

    def _ensure_dynamic_variant_default_code(self):
        for product in self:
            if product.default_code:
                continue
            if not product.product_tmpl_id.has_dynamic_attributes():
                continue
            code = product._build_dynamic_variant_default_code()
            if code:
                super(ProductProduct, product).write({"default_code": code})

    @api.model_create_multi
    def create(self, vals_list):
        products = super().create(vals_list)
        products._ensure_dynamic_variant_default_code()
        return products

    def write(self, vals):
        res = super().write(vals)
        if "default_code" not in vals:
            self._ensure_dynamic_variant_default_code()
        return res
