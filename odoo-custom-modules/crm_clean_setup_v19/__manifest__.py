{
    "name": "CRM Clean Setup v19",
    "version": "19.0.1.0.0",
    "summary": "Lead/opportunity pipeline setup for clean CRM databases",
    "author": "OpenAI",
    "depends": [
        "crm",
        "sale_crm",
        "base_automation",
    ],
    "data": [
        "security/ir.model.access.csv",
        "data/crm_clean_setup_config.xml",
        "views/crm_stage_views.xml",
        "views/crm_lead_views.xml",
        "views/utm_source_views.xml",
    ],
    "post_init_hook": "post_init_hook",
    "license": "LGPL-3",
    "installable": True,
    "application": False,
}
