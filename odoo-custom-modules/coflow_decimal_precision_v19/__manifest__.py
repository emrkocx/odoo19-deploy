# -*- coding: utf-8 -*-
{
    "name": "Coflow Decimal Precision",
    "summary": "Enable 3 decimal places for system-wide quantities and prices",
    "version": "19.0.1.0.0",
    "category": "Tools",
    "author": "Coflow Teknoloji",
    "license": "LGPL-3",
    "depends": [
        "account",
        "product",
        "uom",
        "coflow_crm_rfq_products_v19",
    ],
    "data": [
        "data/decimal_precision_data.xml",
        "views/purchase_precision_views.xml",
    ],
    "post_init_hook": "post_init_hook",
    "installable": True,
    "application": False,
}
