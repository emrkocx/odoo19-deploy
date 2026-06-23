{
    "name": "CRM Nextcloud Auto Sync",
    "version": "19.0.1.0.0",
    "summary": "Automatically upload CRM, Sales and Purchase attachments to Nextcloud and replace them with public links",
    "category": "CRM",
    "author": "ISAR",
    "license": "LGPL-3",
    "depends": ["crm", "sale", "purchase", "mail", "base_setup"],
    "data": [
        "security/ir.model.access.csv",
        "views/res_config_settings_views.xml",
        "data/ir_cron_data.xml",
    ],
    "installable": True,
    "application": False,
}
