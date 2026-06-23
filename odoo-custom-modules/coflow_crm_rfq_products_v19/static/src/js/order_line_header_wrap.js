/** @odoo-module **/

import { patch } from "@web/core/utils/patch";
import { ListRenderer } from "@web/views/list/list_renderer";
import { onMounted, onPatched } from "@odoo/owl";

function replaceHeaderWithWordBreak(span, text, wordsPerLine = 2) {
    const parts = String(text || "").trim().split(/\s+/);
    if (!parts.length) {
        return;
    }
    span.classList.remove("text-truncate");
    span.style.whiteSpace = "normal";
    span.style.overflow = "visible";
    span.style.textOverflow = "clip";
    span.style.lineHeight = "1.2";
    if (parts.length <= wordsPerLine) {
        span.textContent = parts.join(" ");
        return;
    }
    span.replaceChildren(
        document.createTextNode(parts.slice(0, wordsPerLine).join(" ")),
        document.createElement("br"),
        document.createTextNode(parts.slice(wordsPerLine).join(" "))
    );
}

function applyTwoWordHeaderWrap(rootEl) {
    if (!rootEl) {
        return;
    }
    const inPurchaseOrder = !!rootEl.closest(".o_purchase_order");
    const inSaleOrder = !!rootEl.closest(".o_sale_order");
    const hasCustomOrderLineColumns = !!rootEl.querySelector('thead th[data-name="line_currency_id"]');
    const hasSaleDiscountedUnitColumn = !!rootEl.querySelector('thead th[data-name="discounted_line_price_unit"]');
    const hasCrmAlternativeColumns = !!rootEl.querySelector(
        'thead th[data-name="purchase_price_subtotal_display"], thead th[data-name="purchase_price_total_display"]'
    );
    const hasPurchaseCompareTotals = !!rootEl.querySelector(
        'thead th[data-name="price_subtotal_try"], thead th[data-name="price_total_try"]'
    );
    if (
        ((!inPurchaseOrder || !hasCustomOrderLineColumns) && (!inSaleOrder || !hasSaleDiscountedUnitColumn))
        && !hasCrmAlternativeColumns
        && !hasPurchaseCompareTotals
    ) {
        return;
    }

    const headerContainers = rootEl.querySelectorAll("thead th > .d-flex");
    for (const headerContainer of headerContainers) {
        const span = headerContainer.querySelector("span.text-truncate");
        if (!span) {
            continue;
        }
        const text = (span.dataset.originalHeaderText || span.textContent || "").trim().replace(/\s+/g, " ");
        if (!text) {
            continue;
        }
        if (!span.dataset.originalHeaderText) {
            span.dataset.originalHeaderText = text;
        }
        const th = span.closest("th");
        const fieldName = th?.dataset?.name;
        if (fieldName === "purchase_price_subtotal_display") {
            replaceHeaderWithWordBreak(span, "KDV Hariç Toplam (TL)");
            continue;
        }
        if (fieldName === "purchase_price_total_display") {
            replaceHeaderWithWordBreak(span, "KDV Dahil Toplam (TL)");
            continue;
        }
        if (fieldName === "line_price_subtotal") {
            replaceHeaderWithWordBreak(span, "KDV Hariç Net Toplam (TL)");
            continue;
        }
        if (fieldName === "price_subtotal_try") {
            replaceHeaderWithWordBreak(span, "KDV Hariç Net Toplam (TL)");
            headerContainer.dataset.tooltipInfo = headerContainer.dataset.tooltipInfo?.replace(
                '"label":"Ara Toplam (TL)"',
                '"label":"KDV Hariç Net Toplam (TL)"'
            ) || headerContainer.dataset.tooltipInfo;
            continue;
        }
        if (fieldName === "price_total_try") {
            replaceHeaderWithWordBreak(span, "KDV Dahil Toplam (TL)");
            headerContainer.dataset.tooltipInfo = headerContainer.dataset.tooltipInfo?.replace(
                '"label":"Toplam (TL)"',
                '"label":"KDV Dahil Toplam (TL)"'
            ) || headerContainer.dataset.tooltipInfo;
            continue;
        }
        if (fieldName === "delivery_time_days") {
            replaceHeaderWithWordBreak(span, "Teslim Süresi (Gün)");
            continue;
        }
        if (fieldName === "discounted_line_price_unit") {
            replaceHeaderWithWordBreak(span, "Birim Fiyat İndirimli");
            continue;
        }
        const parts = text.split(" ");
        if (parts.length === 2) {
            span.replaceChildren(
                document.createTextNode(parts[0]),
                document.createElement("br"),
                document.createTextNode(parts[1])
            );
        } else {
            span.textContent = text;
        }
    }

    // Force 2-line header for delivery time even when list header structure differs.
    const deliveryHeaderNodes = rootEl.querySelectorAll('thead th[data-name="delivery_time_days"] span');
    for (const node of deliveryHeaderNodes) {
        const text = (node.textContent || "").trim();
        if (!text) {
            continue;
        }
        node.classList.remove("text-truncate");
        node.style.whiteSpace = "normal";
        node.style.overflow = "visible";
        node.style.textOverflow = "clip";
        node.style.lineHeight = "1.2";
        node.replaceChildren(
            document.createTextNode("Teslim Süresi"),
            document.createElement("br"),
            document.createTextNode("(Gün)")
        );
    }
}

patch(ListRenderer.prototype, {
    setup() {
        super.setup(...arguments);
        onMounted(() => applyTwoWordHeaderWrap(this.el));
        onPatched(() => applyTwoWordHeaderWrap(this.el));
    },
});
