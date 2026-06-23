# -*- coding: utf-8 -*-
{
    "name": "Product Internal Reference Generator",
    "version": "19.0.1.0.0",
    "category": "Inventory",
    "summary": "Auto generate product internal reference from category code",
    "description": """
Generate product internal references in the format:
[CATEGORY_CODE]-[4 digit sequence]

Examples:
003MTB-0001
003MTB-0002
001GDA-0001
""",
    "author": "Coflow Teknoloji",
    "website": "https://coflow.com.tr",
    "depends": ["product", "sale", "purchase"],
    "data": [
        "views/product_category_views.xml",
        "views/product_views.xml",
    ],
    "license": "LGPL-3",
    "installable": True,
    "auto_install": False,
    "application": False,
}
