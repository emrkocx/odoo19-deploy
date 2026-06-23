/** @odoo-module **/

import { registry } from "@web/core/registry";
import { buildM2OFieldDescription, Many2OneField } from "@web/views/fields/many2one/many2one_field";
import {
    ProductLabelSectionAndNoteField,
    productLabelSectionAndNoteField,
} from "@account/components/product_label_section_and_note_field/product_label_section_and_note_field";
import { SaleOrderLineProductField, saleOrderLineProductField } from "@sale/js/sale_product_field";

class CodeNameMany2OneField extends Many2OneField {
    get m2oProps() {
        const p = super.m2oProps;
        const value = p.value && { ...p.value };
        const displayValue = this.props.record.data.product_code_name;
        if (value && displayValue) {
            value.display_name = displayValue;
        }
        return {
            ...p,
            value,
        };
    }
}

class PurchaseProductCodeNameField extends ProductLabelSectionAndNoteField {
    get label() {
        return "";
    }

    get showLabelVisibilityToggler() {
        return false;
    }

    get m2oProps() {
        const p = super.m2oProps;
        const value = p.value && { ...p.value };
        const displayValue = this.props.record.data.product_code_name;
        if (value && displayValue) {
            value.display_name = displayValue;
        }
        return {
            ...p,
            value,
        };
    }
}

class SaleProductCodeNameField extends SaleOrderLineProductField {
    get m2oProps() {
        const p = super.m2oProps;
        const value = p.value && { ...p.value };
        const displayValue = this.props.record.data.product_code_name;
        if (value && displayValue) {
            value.display_name = displayValue;
        }
        return {
            ...p,
            value,
        };
    }
}

registry.category("fields").add("many2one_code_name", {
    ...buildM2OFieldDescription(CodeNameMany2OneField),
    fieldDependencies: [{ name: "product_code_name", type: "char" }],
});

registry.category("fields").add("purchase_product_code_name", {
    ...productLabelSectionAndNoteField,
    component: PurchaseProductCodeNameField,
    fieldDependencies: [{ name: "product_code_name", type: "char" }],
});

registry.category("fields").add("sol_product_code_name_many2one", {
    ...saleOrderLineProductField,
    component: SaleProductCodeNameField,
    fieldDependencies: [
        ...(saleOrderLineProductField.fieldDependencies || []),
        { name: "product_code_name", type: "char" },
    ],
});
