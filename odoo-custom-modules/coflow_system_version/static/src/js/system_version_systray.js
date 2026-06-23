/** @odoo-module **/

import { registry } from "@web/core/registry";
import { session } from "@web/session";
import { Component } from "@odoo/owl";

class SystemVersionSystray extends Component {
    static template = "coflow_system_version.SystemVersionSystray";
    static props = {};

    get version() {
        return (session.coflow_system_version || "").trim();
    }
}

const systrayItem = {
    Component: SystemVersionSystray,
    isDisplayed: () => Boolean((session.coflow_system_version || "").trim()),
};

registry.category("systray").add("coflow_system_version.systray", systrayItem, {
    sequence: 10,
});
