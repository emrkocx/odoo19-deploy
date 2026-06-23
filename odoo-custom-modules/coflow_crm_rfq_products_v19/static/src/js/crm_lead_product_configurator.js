/** @odoo-module **/

import { ProductConfiguratorDialog } from "@sale/js/product_configurator_dialog/product_configurator_dialog";
import { buildM2OFieldDescription, Many2OneField } from "@web/views/fields/many2one/many2one_field";
import { registry } from "@web/core/registry";
import { useService } from "@web/core/utils/hooks";

function getId(value) {
    if (!value) {
        return false;
    }
    if (typeof value === "number") {
        return value;
    }
    if (Array.isArray(value)) {
        return value[0] || false;
    }
    return value.id || false;
}

class CrmLeadProductConfiguratorField extends Many2OneField {
    setup() {
        super.setup();
        this.orm = useService("orm");
        this.dialog = useService("dialog");
        this._isHandlingSelection = false;
    }

    get m2oProps() {
        const p = super.m2oProps;
        const value = p.value && { ...p.value };
        const displayValue = this.props.record.data.product_code_name;
        if (this.props.readonly && value && displayValue) {
            value.display_name = displayValue;
        }
        return {
            ...p,
            value,
            update: async (value, params) => {
                const result = await p.update(value, params);
                if (this._isHandlingSelection || this.props.name !== "product_id") {
                    return result;
                }
                const productId = getId(value) || getId(this.props.record.data.product_id);
                if (!productId) {
                    return result;
                }
                await this._onProductSelected(productId);
                return result;
            },
        };
    }

    async _onProductSelected(productId) {
        this._isHandlingSelection = true;
        try {
            const [product] = await this.orm.read("product.product", [productId], ["product_tmpl_id"]);
            const templateId = getId(product?.product_tmpl_id);
            if (!templateId) {
                return;
            }

            const [template] = await this.orm.read("product.template", [templateId], ["has_configurable_attributes"]);
            const variantInfo = await this.orm.call("product.template", "get_single_product_variant", [templateId]);
            const shouldOpenConfigurator =
                !!template?.has_configurable_attributes ||
                !variantInfo?.product_id ||
                variantInfo?.mode === "configurator";

            if (!shouldOpenConfigurator) {
                return;
            }

            const lineRecord = this.props.record;
            const line = lineRecord.data;
            const leadRecord = lineRecord.model.root;

            this.dialog.add(ProductConfiguratorDialog, {
                productTemplateId: templateId,
                ptavIds: [],
                customPtavs: [],
                quantity: line.product_qty || 1,
                productUOMId: getId(line.product_uom_id),
                companyId: getId(leadRecord.data.company_id),
                pricelistId: false,
                currencyId: false,
                soDate: new Date().toISOString().slice(0, 19).replace("T", " "),
                edit: false,
                save: async (mainProduct) => {
                    await lineRecord.update({
                        product_id: { id: mainProduct.id, display_name: mainProduct.display_name },
                        product_qty: mainProduct.quantity || line.product_qty || 1,
                        ...(mainProduct.uom ? { product_uom_id: mainProduct.uom } : {}),
                    });
                },
                discard: () => {},
            });
        } finally {
            this._isHandlingSelection = false;
        }
    }
}

registry.category("fields").add("crm_lead_product_configurator", {
    ...buildM2OFieldDescription(CrmLeadProductConfiguratorField),
    fieldDependencies: [{ name: "product_code_name", type: "char" }],
});
