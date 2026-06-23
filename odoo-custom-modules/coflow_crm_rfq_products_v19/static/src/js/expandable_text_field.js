/** @odoo-module **/

import { registry } from "@web/core/registry";
import { useInputField } from "@web/views/fields/input_field_hook";
import { parseInteger } from "@web/views/fields/parsers";
import { standardFieldProps } from "@web/views/fields/standard_field_props";
import { Component, onWillUpdateProps, useState } from "@odoo/owl";

export class ExpandableTextField extends Component {
    static template = "coflow_crm_rfq_products_v19.ExpandableTextField";
    static props = {
        ...standardFieldProps,
        lineClamp: { type: Number, optional: true },
        placeholder: { type: String, optional: true },
        rowCount: { type: Number, optional: true },
    };
    static defaultProps = {
        lineClamp: 4,
        rowCount: 4,
    };

    setup() {
        this.state = useState({ expanded: false });
        useInputField({
            getValue: () => this.value,
            refName: "textarea",
            parse: (value) => this.parse(value),
        });
        onWillUpdateProps((nextProps) => {
            const currentRecordId = this.props.record.resId || this.props.record.id;
            const nextRecordId = nextProps.record.resId || nextProps.record.id;
            if (this.props.name !== nextProps.name || currentRecordId !== nextRecordId) {
                this.state.expanded = false;
            }
        });
    }

    get value() {
        return this.props.record.data[this.props.name] || "";
    }

    get wrapperClasses() {
        return {
            "coflow-expandable-text": true,
            "coflow-expandable-text--5": this.props.lineClamp === 5,
            "is-collapsed": !this.state.expanded,
            "is-expanded": this.state.expanded,
            "o_field_empty": !this.value,
        };
    }

    parse(value) {
        if (this.props.record.fields[this.props.name].trim) {
            return value.trim();
        }
        return value;
    }

    toggleText() {
        if (!this.props.readonly || !this.value) {
            return;
        }
        this.state.expanded = !this.state.expanded;
    }
}

export const expandableTextField = {
    component: ExpandableTextField,
    displayName: "Expandable Text",
    supportedTypes: ["text", "char"],
    extractProps: ({ attrs, options, placeholder }) => ({
        lineClamp: Number(options?.line_clamp) || 4,
        placeholder,
        rowCount: parseInteger(attrs.rows) || Number(options?.rows) || 4,
    }),
};

registry.category("fields").add("expandable_text", expandableTextField);
registry.category("fields").add("list.expandable_text", expandableTextField);
registry.category("fields").add("kanban.expandable_text", expandableTextField);
