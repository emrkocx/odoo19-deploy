/** @odoo-module **/

import { patch } from "@web/core/utils/patch";
import { ListRenderer } from "@web/views/list/list_renderer";

patch(ListRenderer.prototype, {
    get isCrmAlternativeProductsList() {
        return (
            this.props.archInfo?.xmlDoc?.getAttribute("js_class") ===
            "crm_alternative_products_list"
        );
    },

    get hasSelectors() {
        return super.hasSelectors || (this.isCrmAlternativeProductsList && !this.uiService.isSmall);
    },

    get selectAll() {
        if (!this.isCrmAlternativeProductsList) {
            return super.selectAll;
        }
        const records = this.props.list.records || [];
        return records.length > 0 && records.every((record) => record.data.is_selected);
    },

    getActiveColumns() {
        const columns = super.getActiveColumns();
        if (!this.isCrmAlternativeProductsList) {
            return columns;
        }
        return columns.filter((column) => column.name !== "is_selected");
    },

    async toggleSelection() {
        if (!this.isCrmAlternativeProductsList) {
            return super.toggleSelection(...arguments);
        }
        if (!this.canSelectRecord) {
            return;
        }
        const nextValue = !this.selectAll;
        await Promise.all(
            (this.props.list.records || []).map((record) =>
                record.update({ is_selected: nextValue })
            )
        );
    },

    async toggleRecordSelection(record, _ev) {
        if (!this.isCrmAlternativeProductsList) {
            return super.toggleRecordSelection(record, _ev);
        }
        if (!this.canSelectRecord) {
            return;
        }
        await record.update({ is_selected: !record.data.is_selected });
    },
});
