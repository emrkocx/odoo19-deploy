# -*- coding: utf-8 -*-

import itertools

from odoo import api, models, _
from odoo.exceptions import UserError


class ProductTemplate(models.Model):
    _inherit = "product.template"

    def _get_multi_variant_value_combinations(self, values):
        combinations = [self.env["product.template.attribute.value"]]
        value_list = list(values)
        for size in range(1, len(value_list) + 1):
            for subset in itertools.combinations(value_list, size):
                combinations.append(self.env["product.template.attribute.value"].concat(*subset))
        return combinations

    def _get_variant_value_options_for_line(self, line, necessary_values=None):
        necessary_values = necessary_values or self.env["product.template.attribute.value"]
        active_values = line.product_template_value_ids._only_active()
        line_necessary_values = necessary_values.filtered(lambda ptav: ptav.attribute_line_id == line)
        if line.attribute_id.display_type != "multi":
            return [line_necessary_values] if line_necessary_values else list(active_values)

        remaining_values = active_values - line_necessary_values
        return [line_necessary_values | combination for combination in self._get_multi_variant_value_combinations(remaining_values)]

    def _build_variant_combination_from_options(self, options):
        combination = self.env["product.template.attribute.value"]
        for option in options:
            combination |= option
        return combination

    def _filter_combinations_impossible_by_config(self, combination_tuples, ignore_no_variant=False):
        self.ensure_one()
        attribute_lines = self.valid_product_template_attribute_line_ids
        if ignore_no_variant:
            attribute_lines = attribute_lines._without_no_variant_attributes()
        attribute_lines_active_values = attribute_lines.product_template_value_ids._only_active()

        single_value_lines = attribute_lines.filtered(lambda line: line.attribute_id.display_type != "multi")
        exclusions = self._get_own_attribute_exclusions()
        for combination_tuple in combination_tuples:
            combination = combination_tuple
            if not isinstance(combination_tuple, models.BaseModel):
                combination = self._build_variant_combination_from_options(combination_tuple)
            if not (attribute_lines_active_values >= combination):
                continue
            if combination.attribute_line_id - attribute_lines:
                continue
            if any(
                len(combination.filtered(lambda ptav: ptav.attribute_line_id == line)) != 1
                for line in single_value_lines
            ):
                continue
            if exclusions:
                combination_ids = set(combination.ids)
                combination_excluded_ids = set(
                    itertools.chain.from_iterable(exclusions.get(ptav_id, []) for ptav_id in combination.ids)
                )
                if combination_ids & combination_excluded_ids:
                    continue
            yield combination

    def _create_variant_ids(self):
        if not self:
            return True
        self.env.flush_all()
        Product = self.env["product.product"]

        variants_to_create = []
        variants_to_activate = Product
        variants_to_unlink = Product

        for template in self:
            lines_without_no_variants = template.valid_product_template_attribute_line_ids._without_no_variant_attributes()
            all_variants = template.with_context(active_test=False).product_variant_ids.sorted(lambda product: (product.active, -product.id))
            current_variants_to_create = []
            current_variants_to_activate = Product

            single_value_lines = lines_without_no_variants.filtered(
                lambda line: line.attribute_id.display_type != "multi" and len(line.product_template_value_ids._only_active()) == 1
            )
            if single_value_lines:
                for variant in all_variants:
                    combination = variant.product_template_attribute_value_ids | single_value_lines.product_template_value_ids._only_active()
                    if (
                        len(combination.attribute_line_id) == len(lines_without_no_variants)
                        and combination.attribute_line_id == lines_without_no_variants
                        and variant.product_template_attribute_value_ids != combination
                    ):
                        variant.product_template_attribute_value_ids = combination

            existing_variants = {
                variant.product_template_attribute_value_ids: variant for variant in all_variants
            }

            if not template.has_dynamic_attributes():
                all_combinations = itertools.product(*[
                    template._get_variant_value_options_for_line(line)
                    for line in lines_without_no_variants
                ])
                for combination in template._filter_combinations_impossible_by_config(
                    all_combinations, ignore_no_variant=True,
                ):
                    if combination in existing_variants:
                        current_variants_to_activate += existing_variants[combination]
                    else:
                        current_variants_to_create.append(template._prepare_variant_values(combination))
                        variant_limit = self.env["ir.config_parameter"].sudo().get_param("product.dynamic_variant_limit", 1000)
                        if len(current_variants_to_create) > int(variant_limit):
                            raise UserError(_(
                                "The number of variants to generate is above allowed limit. "
                                "You should either not generate variants for each combination or generate them on demand from the sales order. "
                                "To do so, open the form view of attributes and change the mode of *Create Variants*."
                            )
                            )
                variants_to_create += current_variants_to_create
                variants_to_activate += current_variants_to_activate
            elif existing_variants:
                variants_combinations = [variant.product_template_attribute_value_ids for variant in existing_variants.values()]
                current_variants_to_activate += Product.concat(*[
                    existing_variants[possible_combination]
                    for possible_combination in template._filter_combinations_impossible_by_config(
                        variants_combinations, ignore_no_variant=True,
                    )
                ])
                variants_to_activate += current_variants_to_activate

            variants_to_unlink += all_variants - current_variants_to_activate

        if variants_to_activate:
            variants_to_activate.write({"active": True})
        if variants_to_create:
            Product.create(variants_to_create)
        if variants_to_unlink:
            variants_to_unlink._unlink_or_archive()
            if self.exists() != self:
                raise UserError(_(
                    "This configuration of product attributes, values, and exclusions would lead to no possible variant. "
                    "Please archive or delete your product directly if intended."
                ))
        self.env.flush_all()
        self.env.invalidate_all()
        return True

    def _get_possible_combinations(self, parent_combination=None, necessary_values=None):
        self.ensure_one()

        if not self.active:
            return _("The product template is archived so no combination is possible.")

        necessary_values = necessary_values or self.env["product.template.attribute.value"]
        attribute_lines = self.valid_product_template_attribute_line_ids
        if not attribute_lines and self._is_combination_possible(necessary_values, parent_combination):
            yield necessary_values
            return

        options_per_line = [
            self._get_variant_value_options_for_line(line, necessary_values)
            for line in attribute_lines
        ]
        for option_tuple in itertools.product(*options_per_line):
            combination = self._build_variant_combination_from_options(option_tuple)
            if self._is_combination_possible(combination, parent_combination):
                yield combination

    def _ensure_dynamic_template_variant_and_code(self):
        Product = self.env["product.product"]
        for template in self:
            if not template.has_dynamic_attributes():
                continue

            variants = template.with_context(active_test=False).product_variant_ids
            if not variants:
                created = template._create_first_product_variant(log_warning=True)
                variants = created or Product

            # Keep existing user logic if code already exists; only fill empty ones.
            for variant in variants:
                if variant.default_code:
                    continue
                # If no attribute value is selected yet, this still gives a stable code from template.
                variant._ensure_dynamic_variant_default_code()

    @api.model_create_multi
    def create(self, vals_list):
        templates = super().create(vals_list)
        templates._ensure_dynamic_template_variant_and_code()
        return templates

    def write(self, vals):
        res = super().write(vals)
        tracked_keys = {"attribute_line_ids", "default_code", "name", "active"}
        if tracked_keys.intersection(vals):
            self._ensure_dynamic_template_variant_and_code()
        return res
