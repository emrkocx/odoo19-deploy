/** @odoo-module **/

import { patch } from "@web/core/utils/patch";
import { PurchaseOrderLineCompareListRenderer } from "@purchase_requisition/views/list/purchase_order_line_compare_list_renderer";

const UNIT_COLUMNS = new Set(["price_unit", "price_unit_try"]);
const FORBIDDEN_COLUMNS = new Set(["price_subtotal", "price_subtotal_try", "date_planned"]);

function normalizeClassNames(classNames) {
    return classNames.replace(/\btext-success\b/g, "").replace(/\s+/g, " ").trim();
}

patch(PurchaseOrderLineCompareListRenderer.prototype, {
    getCellClass(column, record) {
        let classNames = super.getCellClass(...arguments);
        const context = this.props.list.context || {};
        const totalOnlyEnabled = context.compare_total_only_enabled !== false;
        if (!totalOnlyEnabled) {
            return classNames;
        }

        const resId = record.resId;
        const isBestPriceUnit = this.bestFields.best_price_unit_ids.includes(resId);
        const highlightUnitPrice = context.compare_total_only_highlight_unit_price !== false;

        if (FORBIDDEN_COLUMNS.has(column.name) || !UNIT_COLUMNS.has(column.name) || !highlightUnitPrice) {
            return normalizeClassNames(classNames);
        }

        if (isBestPriceUnit && !/\btext-success\b/.test(classNames)) {
            classNames = `${classNames} text-success`.trim();
        }

        return classNames;
    },
});
