# -*- coding: utf-8 -*-
{
    'name': 'Coflow RFQ Template Bridge',
    'version': '19.0.1.0.0',
    'summary': 'Forces RFQ send wizard to use purchase RFQ template',
    'category': 'Purchases',
    'license': 'LGPL-3',
    'depends': [
        'purchase',
        'coflow_crm_rfq_products_v19',
        'purchase_rfq_default_template',
    ],
    'data': [],
    'installable': True,
    'application': False,
    'auto_install': False,
}
