import { ColorList } from "@web/core/colorlist/colorlist";
import { Group } from "@web/model/relational_model/group";
import { patch } from "@web/core/utils/patch";

patch(Group.prototype, {
    setup(config, data) {
        super.setup(...arguments);
        if (
            this.groupByField?.type === "integer" &&
            this.groupByField?.name === "color" &&
            this._rawValue !== false &&
            this._rawValue !== undefined &&
            this._rawValue !== null
        ) {
            const label = ColorList.COLORS[this._rawValue];
            if (label !== undefined) {
                this.displayName = String(label);
            }
        }
    },
});
