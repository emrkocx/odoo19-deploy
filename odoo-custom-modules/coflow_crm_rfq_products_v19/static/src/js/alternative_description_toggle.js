/** @odoo-module **/

import { patch } from "@web/core/utils/patch";
import { ListRenderer } from "@web/views/list/list_renderer";

const DESCRIPTION_FIELD_CLASS = "coflow-alt-description-field";

function isAlternativeDescriptionColumn(column) {
    return Boolean(column?.attrs?.class?.includes(DESCRIPTION_FIELD_CLASS));
}

patch(ListRenderer.prototype, {
    async onCellClicked(record, column, ev, newWindow) {
        if (isAlternativeDescriptionColumn(column) && !record.isInEdition) {
            const cellEl = ev.target.closest(`td.${DESCRIPTION_FIELD_CLASS}`);
            if (cellEl) {
                cellEl.classList.toggle("is-expanded");
                ev.preventDefault();
                ev.stopPropagation();
                return;
            }
        }
        return super.onCellClicked(record, column, ev, newWindow);
    },
});
