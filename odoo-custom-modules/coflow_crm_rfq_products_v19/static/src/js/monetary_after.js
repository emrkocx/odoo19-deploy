/** @odoo-module **/

import { registry } from "@web/core/registry";
import { MonetaryField, monetaryField } from "@web/views/fields/monetary/monetary_field";
import { FloatField, floatField } from "@web/views/fields/float/float_field";
import { getCurrency } from "@web/core/currency";
import { nbsp } from "@web/core/utils/strings";

function formatTrNumber(value, digits, trailingZeros = true) {
    const maxFractionDigits = Array.isArray(digits) ? digits[1] : 2;
    const minimumFractionDigits = trailingZeros ? maxFractionDigits : 0;
    const factor = 10 ** maxFractionDigits;
    const numericValue = Number(value || 0);
    const truncatedValue = Math.trunc(numericValue * factor) / factor;
    return truncatedValue.toLocaleString("tr-TR", {
        useGrouping: true,
        minimumFractionDigits,
        maximumFractionDigits: maxFractionDigits,
    });
}

function formatMonetaryAfter(value, options = {}) {
    if (value === false) {
        return "";
    }
    const currency = getCurrency(options.currencyId);
    const digits = options.digits || (currency && currency.digits);
    const formattedAmount = formatTrNumber(value, digits, options.trailingZeros);
    if (!currency || options.noSymbol) {
        return formattedAmount;
    }
    return `${formattedAmount}${nbsp}${currency.symbol}`;
}

class MonetaryAfterField extends MonetaryField {
    static props = {
        ...MonetaryField.props,
        forcedDigits: { type: Array, optional: true },
    };

    get forcedDigits() {
        return this.props.forcedDigits || null;
    }

    get currency() {
        const currency = super.currency;
        return currency ? { ...currency, position: "after" } : currency;
    }

    get formattedValue() {
        return formatMonetaryAfter(this.value, {
            digits: this.forcedDigits || this.currencyDigits,
            currencyId: this.currencyId,
            noSymbol: !this.props.readonly || this.props.hideSymbol,
            trailingZeros: this.props.trailingZeros ?? Boolean(this.forcedDigits),
        });
    }
}

export const monetaryAfterField = {
    ...monetaryField,
    component: MonetaryAfterField,
    extractProps: ({ attrs, options }) => {
        let forcedDigits;
        if (attrs.digits) {
            forcedDigits = JSON.parse(attrs.digits);
        } else if (options.digits) {
            forcedDigits = options.digits;
        }
        return {
            ...monetaryField.extractProps({ attrs, options }),
            forcedDigits,
        };
    },
};

registry.category("fields").add("monetary_after", monetaryAfterField);

class MonetaryGroupedInputField extends MonetaryField {
    get inputOptions() {
        return {
            getValue: () => this.formattedValue,
            refName: "numpadDecimal",
            parse: (v) => this._parseGroupedInput(v),
        };
    }

    _parseGroupedInput(rawValue) {
        const raw = String(rawValue || "").trim();
        if (!raw) {
            return false;
        }

        const cleaned = raw
            .replace(/\s+/g, "")
            .replace(/[^\d,.\-]/g, "")
            .replace(/\.(?=\d{3}(?:\D|$))/g, "")
            .replace(/\./g, "")
            .replace(",", ".");

        const parsed = Number(cleaned);
        if (Number.isNaN(parsed)) {
            throw new Error("Invalid grouped monetary value");
        }
        return parsed;
    }

    _trFormatNumber(value) {
        const maxFractionDigits = Array.isArray(this.currencyDigits) ? this.currencyDigits[1] : 2;
        const minimumFractionDigits = this.props.trailingZeros ? maxFractionDigits : 0;
        return Number(value || 0).toLocaleString("tr-TR", {
            useGrouping: true,
            minimumFractionDigits,
            maximumFractionDigits: maxFractionDigits,
        });
    }

    _formatAsYouType(rawValue) {
        const decimalPoint = ",";
        const thousandsSep = ".";
        const normalized = (rawValue || "").replace(/\s+/g, "").replace(/[^\d,.\-]/g, "");
        if (!normalized) {
            return "";
        }

        const isNegative = normalized.startsWith("-");
        const unsigned = normalized.replace(/-/g, "");
        const parts = unsigned.split(decimalPoint);
        const integerPartRaw = parts[0] || "";
        const fractionalPartRaw = parts.slice(1).join("");
        const hasDecimal = unsigned.includes(decimalPoint);

        let integerDigits = integerPartRaw.replace(/\D/g, "");
        const fractionalDigits = fractionalPartRaw.replace(/\D/g, "");
        if (!integerDigits) {
            integerDigits = "0";
        }
        const groupedInteger = integerDigits.replace(/\B(?=(\d{3})+(?!\d))/g, thousandsSep);
        const signedInteger = isNegative ? `-${groupedInteger}` : groupedInteger;

        if (!hasDecimal) {
            return signedInteger;
        }

        return `${signedInteger}${decimalPoint}${fractionalDigits}`;
    }

    onInput(ev) {
        if (!this.props.readonly && this.props.inputType !== "number") {
            const el = ev.target;
            const formatted = this._formatAsYouType(el.value);
            if (formatted !== el.value) {
                el.value = formatted;
                // Keep typing flow predictable for right-appending edits.
                el.setSelectionRange(formatted.length, formatted.length);
            }
        }
        this.state.value = ev.target.value;
    }

    get formattedValue() {
        if (this.value === false || this.value === null || this.value === undefined) {
            return "";
        }
        return this._trFormatNumber(this.value);
    }
}

export const monetaryGroupedInputField = {
    ...monetaryField,
    component: MonetaryGroupedInputField,
};

registry.category("fields").add("monetary_grouped_input", monetaryGroupedInputField);

class GroupedFloatInputField extends FloatField {
    parse(value) {
        const raw = String(value || "").trim();
        if (!raw) {
            return false;
        }

        const cleaned = raw
            .replace(/\s+/g, "")
            .replace(/[^\d,.\-]/g, "")
            .replace(/\.(?=\d{3}(?:\D|$))/g, "")
            .replace(/\./g, "")
            .replace(",", ".");

        const parsed = Number(cleaned);
        if (Number.isNaN(parsed)) {
            throw new Error("Invalid grouped float value");
        }
        return parsed;
    }

    get formattedValue() {
        if (this.value === false || this.value === null || this.value === undefined) {
            return "";
        }
        const digits = this.props.digits || this.props.record.fields[this.props.name]?.digits;
        return formatTrNumber(this.value, digits, this.props.trailingZeros);
    }
}

export const groupedFloatInputField = {
    ...floatField,
    component: GroupedFloatInputField,
};

registry.category("fields").add("grouped_float_input", groupedFloatInputField);
