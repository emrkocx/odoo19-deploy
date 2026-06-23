from collections import defaultdict

from odoo import fields, models
from odoo.tools import float_is_zero
from odoo.tools.float_utils import float_round


class PurchaseOrder(models.Model):
    _inherit = "purchase.order"

    def _is_total_only_compare_enabled(self):
        return self.env["ir.config_parameter"].sudo().get_param(
            "purchase_compare_total_only.enabled", "1"
        ) == "1"

    def _is_subtotal_highlight_enabled(self):
        return self.env["ir.config_parameter"].sudo().get_param(
            "purchase_compare_total_only.highlight_unit_price", "1"
        ) == "1"

    def _get_total_only_compare_context(self):
        return {
            "compare_total_only_enabled": self._is_total_only_compare_enabled(),
            "compare_total_only_highlight_unit_price": self._is_subtotal_highlight_enabled(),
        }

    def action_compare_alternative_lines(self):
        result = super().action_compare_alternative_lines()
        if isinstance(result, dict):
            context = dict(result.get("context", {}) or {})
            context.update(self._get_total_only_compare_context())
            result["context"] = context
        return result

    def get_tender_best_lines(self):
        if not self._is_total_only_compare_enabled():
            return super().get_tender_best_lines()

        product_to_best_total_line = defaultdict(lambda: self.env["purchase.order.line"])
        product_to_best_date_line = defaultdict(lambda: self.env["purchase.order.line"])
        product_qty_to_best_unit_line = defaultdict(lambda: self.env["purchase.order.line"])
        po_alternatives = self | self.alternative_po_ids

        for line in po_alternatives.order_line:
            if (
                not line.product_id
                or line.product_qty <= 0
                or line.state in ["cancel", "purchase"]
            ):
                continue

            current_best_total = product_to_best_total_line[line.product_id]
            if not current_best_total:
                product_to_best_total_line[line.product_id] = line
            else:
                current_total = current_best_total[0].compare_price_total_cc
                line_total = line.compare_price_total_cc
                if current_total > line_total:
                    product_to_best_total_line[line.product_id] = line
                elif float_is_zero(
                    current_total - line_total,
                    precision_rounding=line.company_currency_id.rounding,
                ):
                    product_to_best_total_line[line.product_id] |= line

            product_uom = line.product_uom_id or getattr(line, "product_uom", False)
            qty_rounding = (product_uom.rounding if product_uom else 0.0001) or 0.0001
            qty_key = float_round(line.product_qty or 0.0, precision_rounding=qty_rounding)
            unit_group_key = (line.product_id.id, product_uom.id if product_uom else False, qty_key)

            line_unit = None
            for fname in ("price_unit_try", "line_price_unit_try", "line_price_unit", "price_unit"):
                if fname in line._fields:
                    val = line[fname]
                    if val not in (False, None):
                        line_unit = val
                        break
            if line_unit is None and line.compare_price_total_cc:
                line_unit = line.compare_price_total_cc / line.product_qty

            if line_unit is not None:
                current_best_unit = product_qty_to_best_unit_line[unit_group_key]
                if not current_best_unit:
                    product_qty_to_best_unit_line[unit_group_key] = line
                else:
                    best_line = current_best_unit[0]
                    current_unit = None
                    for fname in ("price_unit_try", "line_price_unit_try", "line_price_unit", "price_unit"):
                        if fname in best_line._fields:
                            best_val = best_line[fname]
                            if best_val not in (False, None):
                                current_unit = best_val
                                break
                    if current_unit is None and best_line.compare_price_total_cc:
                        current_unit = best_line.compare_price_total_cc / best_line.product_qty

                    if current_unit is None or current_unit > line_unit:
                        product_qty_to_best_unit_line[unit_group_key] = line
                    elif float_is_zero(
                        current_unit - line_unit,
                        precision_rounding=line.company_currency_id.rounding,
                    ):
                        product_qty_to_best_unit_line[unit_group_key] |= line

            current_best_date = product_to_best_date_line[line.product_id]
            line_date = line.date_planned or fields.Datetime.now()
            if not current_best_date:
                product_to_best_date_line[line.product_id] = line
            else:
                current_date = current_best_date[0].date_planned or fields.Datetime.now()
                if current_date > line_date:
                    product_to_best_date_line[line.product_id] = line
                elif current_date == line_date:
                    product_to_best_date_line[line.product_id] |= line

        best_total_ids = set()
        best_date_ids = set()
        best_price_unit_ids = set()
        for lines in product_to_best_total_line.values():
            best_total_ids.update(lines.ids)
        for lines in product_to_best_date_line.values():
            best_date_ids.update(lines.ids)
        for lines in product_qty_to_best_unit_line.values():
            best_price_unit_ids.update(lines.ids)

        return list(best_total_ids), list(best_date_ids), list(best_price_unit_ids)
