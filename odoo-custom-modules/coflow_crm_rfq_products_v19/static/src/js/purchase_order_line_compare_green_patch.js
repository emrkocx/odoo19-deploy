/** @odoo-module **/

import { patch } from "@web/core/utils/patch";
import { PurchaseOrderLineCompareListRenderer } from "@purchase_requisition/views/list/purchase_order_line_compare_list_renderer";

function removeSuccessClass(classNames) {
    return classNames.replace(/\btext-success\b/g, "").replace(/\s+/g, " ").trim();
}

patch(PurchaseOrderLineCompareListRenderer.prototype, {
    _m2oId(value) {
        if (Array.isArray(value)) {
            return value[0] || false;
        }
        if (value && typeof value === "object" && "id" in value) {
            return value.id;
        }
        return value || false;
    },

    _unitPriceValue(record) {
        const data = record.data || {};
        for (const fieldName of ["price_unit_try", "line_price_unit_try", "line_price_unit", "price_unit"]) {
            const value = data[fieldName];
            if (value !== undefined && value !== null && value !== false) {
                const numberValue = Number(value);
                if (Number.isFinite(numberValue)) {
                    return numberValue;
                }
            }
        }
        return null;
    },

    _groupKey(record) {
        const data = record.data || {};
        const productId = this._m2oId(data.product_id);
        const uomId = this._m2oId(data.product_uom_id);
        const qty = Number(data.product_qty || 0);
        if (!productId || !Number.isFinite(qty)) {
            return null;
        }
        return `${productId}|${uomId || 0}|${qty.toFixed(6)}`;
    },

    _isBestUnitPriceInVisibleRows(record) {
        const groupKey = this._groupKey(record);
        const current = this._unitPriceValue(record);
        if (!groupKey || current === null) {
            return false;
        }

        const records = this.props.list.records || [];
        let minValue = null;
        for (const row of records) {
            if (this._groupKey(row) !== groupKey) {
                continue;
            }
            const rowValue = this._unitPriceValue(row);
            if (rowValue === null) {
                continue;
            }
            if (minValue === null || rowValue < minValue) {
                minValue = rowValue;
            }
        }
        return minValue !== null && Math.abs(current - minValue) <= 1e-9;
    },

    async updateBestFields() {
        const context = this.props.list.context || {};
        const purchaseOrderId =
            context.purchase_order_id ||
            (context.active_model === "purchase.order" ? context.active_id : false);

        if (!purchaseOrderId) {
            this.bestFields.best_price_ids = [];
            this.bestFields.best_date_ids = [];
            this.bestFields.best_price_unit_ids = [];
            return;
        }

        [
            this.bestFields.best_price_ids,
            this.bestFields.best_date_ids,
            this.bestFields.best_price_unit_ids,
        ] = await this.props.list.model.orm.call(
            "purchase.order",
            "get_tender_best_lines",
            [purchaseOrderId],
            { context }
        );
    },

    getCellClass(column, record) {
        let classNames = super.getCellClass(...arguments);

        // Keep green highlight only on the recommended unit-price cell.
        if (column.name !== "price_unit_try") {
            return removeSuccessClass(classNames);
        }

        classNames = removeSuccessClass(classNames);
        if (this._isBestUnitPriceInVisibleRows(record)) {
            classNames += " text-success";
        }
        return classNames;
    },
});
