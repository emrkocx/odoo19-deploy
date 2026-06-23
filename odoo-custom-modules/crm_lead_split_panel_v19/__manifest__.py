{
    "name": "CRM Lead Resizable Split Panel (v19)",
    "version": "19.0.1.0.0",
    "summary": "Resizable split panel for Card Info and Notes on CRM Lead form",
    "category": "Sales/CRM",
    "license": "LGPL-3",
    "depends": ["crm", "web"],
    "data": [
        "views/crm_lead_view.xml",
    ],
    "assets": {
        "web.assets_backend": [
            "crm_lead_split_panel_v19/static/src/js/crm_split.js",
            "crm_lead_split_panel_v19/static/src/scss/crm_split.scss",
        ],
    },
    "installable": True,
    "application": False,
}

