# Copyright 2018-2025 Sodexis
# License OPL-1 (See LICENSE file for full copyright and licensing details).

{
    "name": "Product Variant Description",
    "summary": """
        Adds support to add descriptions to each variant""",
    "version": "19.0.1.0.0",
    "category": "Product",
    "website": "https://sodexis.com/",
    "author": "Sodexis",
    "license": "OPL-1",
    "installable": True,
    "application": False,
    "depends": [
        "base",
        "product",
        "stock",
        "purchase",
    ],
    "images": ["images/main_screenshot.jpg"],
    "data": [
        "views/product_view.xml",
    ],
    "post_init_hook": "post_init_hook",
    "live_test_url": "https://youtu.be/T7ZKRSQhJ68",
}
