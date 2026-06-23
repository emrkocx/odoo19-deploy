/** @odoo-module **/

import { patch } from "@web/core/utils/patch";
import { _t } from "@web/core/l10n/translation";
import { TaxTotalsComponent } from "@account/components/tax_totals/tax_totals";
import { getCurrency } from "@web/core/currency";
import { nbsp } from "@web/core/utils/strings";

function roundTo(value, digits = 2) {
    const factor = 10 ** digits;
    return Math.round((value + Number.EPSILON) * factor) / factor;
}

function formatRateLabel(rate) {
    const rounded = roundTo(rate, 2);
    const isInteger = Math.abs(rounded - Math.round(rounded)) < 1e-9;
    const printable = isInteger
        ? String(Math.round(rounded))
        : String(rounded).replace(".", ",");
    return `KDV %${printable}`;
}

function formatPurchaseMonetary(amount, currencyId) {
    const currency = getCurrency(currencyId);
    const decimals = Array.isArray(currency?.digits) ? currency.digits[1] : 2;
    const formattedAmount = Number(amount || 0).toLocaleString("tr-TR", {
        useGrouping: true,
        minimumFractionDigits: decimals,
        maximumFractionDigits: decimals,
    });
    if (!currency?.symbol) {
        return formattedAmount;
    }
    return `${formattedAmount}${nbsp}${currency.symbol}`;
}

patch(TaxTotalsComponent.prototype, {
    formatMonetary(value) {
        if (this.props.record?.resModel === "purchase.order") {
            return formatPurchaseMonetary(value, this.totals.currency_id);
        }
        return super.formatMonetary(...arguments);
    },

    formatData(props) {
        super.formatData(...arguments);
        if (!this.totals) {
            return;
        }

        if (props.record?.resModel === "purchase.order") {
            for (const subtotal of this.totals.subtotals || []) {
                for (const taxGroup of subtotal.tax_groups || []) {
                    const match = String(taxGroup.group_name || "").match(/(-?\d+(?:[.,]\d+)?)/);
                    if (!match) {
                        continue;
                    }
                    taxGroup.group_name = formatRateLabel(Number(match[1].replace(",", ".")));
                }
            }
        }

        if (props.record?.resModel === "sale.order" || props.record?.resModel === "purchase.order") {
            const discountAmount = props.record.data.amount_discount_total || 0;
            this.totals.discount_amount_currency = discountAmount;
            this.totals.show_discount_amount = discountAmount > 0;
            this.totals.discount_label = props.record?.resModel === "purchase.order"
                ? _t("İndirim Tutarı")
                : _t("İndirim");
        }

        if (props.record?.resModel === "purchase.order") {
            const discountAmount = this.totals.discount_amount_currency || 0;
            const firstSubtotal = this.totals.subtotals?.[0];
            const netUntaxedAmount = firstSubtotal?.base_amount_currency || 0;
            const grossUntaxedAmount = netUntaxedAmount + discountAmount;

            this.totals.is_purchase_order = true;
            this.totals.net_untaxed_amount_currency = netUntaxedAmount;
            this.totals.show_net_untaxed_amount = discountAmount > 0;
            this.totals.net_untaxed_label = _t("Vergi Hariç Net Toplam");

            if (firstSubtotal && discountAmount > 0) {
                firstSubtotal.base_amount_currency = grossUntaxedAmount;
                firstSubtotal.name = _t("Vergi Hariç Tutar");
            }
        } else {
            this.totals.is_purchase_order = false;
        }
    },
});
