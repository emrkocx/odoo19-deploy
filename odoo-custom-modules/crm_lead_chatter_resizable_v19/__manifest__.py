{
    "name": "CRM Lead Chatter Resizable Layout (v19)",
    "version": "19.0.1.0.0",
    "summary": "Resizable split layout between CRM lead form and chatter",
    "category": "Sales/CRM",
    "license": "LGPL-3",
    "depends": ["crm", "purchase", "sale", "web"],
    "data": [
        "views/crm_lead_view.xml",
    ],
    "assets": {
        "web.assets_backend": [
            "crm_lead_chatter_resizable_v19/static/src/js/crm_resizable.js",
            "crm_lead_chatter_resizable_v19/static/src/scss/crm_resizable.scss",
        ],
    },
    "installable": True,
    "application": False,
}
