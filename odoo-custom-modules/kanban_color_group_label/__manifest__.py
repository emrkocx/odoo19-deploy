{
    "name": "Kanban Color Group Label",
    "version": "19.0.1.0.0",
    "summary": "Shows color names (Red, Green…) instead of numbers when grouping by color",
    "author": "Coflow",
    "depends": ["web"],
    "assets": {
        "web.assets_backend": [
            "kanban_color_group_label/static/src/color_group_label_patch.js",
        ],
    },
    "license": "LGPL-3",
    "installable": True,
    "application": False,
}
