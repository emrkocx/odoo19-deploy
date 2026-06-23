{
    "name": "Purchase Compare Total Only",
    "version": "19.0.1.0.0",
    "summary": "Standardize alternative RFQ comparison by total cost",
    "category": "Purchase",
    "author": "Custom",
    "license": "LGPL-3",
    "depends": [
        "purchase_requisition",
    ],
    "data": [
        "views/res_config_settings_views.xml",
    ],
    "assets": {
        "web.assets_backend": [
            "purchase_compare_total_only/static/src/js/purchase_order_line_compare_total_patch.js",
        ],
    },
    "installable": True,
    "application": False,
    "auto_install": False,
}
