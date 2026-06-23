# -*- coding: utf-8 -*-
{
    'name': 'CRM Satinalma Siparisleri',
    'version': '19.0.1.1.0',
    'category': 'Sales/CRM',
    'summary': 'CRM firsatindan iliskili satin alma siparislerini goruntule',
    'license': 'LGPL-3',
    'depends': [
        'crm',
        'sale_crm',
        'purchase',
        'coflow_crm_rfq_products_v19',
    ],
    'data': [
        'security/ir.model.access.csv',
        'views/purchase_order_views.xml',
        'views/crm_lead_views.xml',
    ],
    'installable': True,
    'application': False,
}
