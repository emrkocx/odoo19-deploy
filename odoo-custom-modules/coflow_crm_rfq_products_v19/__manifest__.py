# -*- coding: utf-8 -*-
{
    'name': 'CRM Lead to RFQ with Alternative Support',
    'version': '19.0.1.5.0',
    'category': 'Sales/CRM',
    'summary': 'Create RFQ from CRM Lead with Standard Alternative RFQ Support',
    'description': """
CRM Lead to RFQ with Alternative RFQ Support
=============================================

This module extends the CRM Lead functionality to:

* Create RFQ (Request for Quotation) directly from CRM Lead
* View all related RFQs in Lead form
* Create Alternative RFQs using Odoo's standard wizard
* Automatically propagate crm_lead_id to alternative RFQs

Features:
---------
* RFQ list in CRM Lead form with "Create Alternative" button
* Uses Odoo's standard Purchase Alternative wizard
* Checks if Purchase Agreements setting is enabled
* Propagates Lead reference to all alternative RFQs

Configuration:
--------------
To use Alternative RFQ feature, enable:
Purchase > Configuration > Settings > Orders > Purchase Agreements

Turkish:
--------
CRM Lead'den RFQ oluşturma ve Odoo standart Alternative RFQ wizard'ı ile
alternatif teklif talep etme özelliği.

Odoo 19 Compatibility Notes:
----------------------------
* Compatible with Odoo 19.0 ORM changes
* Uses updated API conventions
* No deprecated methods used
* Alternative RFQ feature disabled (model not available in standard Odoo 19)
    """,
    'author': 'Coflow Teknoloji',
    'website': 'https://coflow.com.tr',
    'live_test_url': 'https://coflow.com.tr',
    'license': 'LGPL-3',
    'depends': [
        'crm',
        'crm_iap_enrich',
        'crm_clean_setup_v19',
        'sale',
        'sale_stock',
        'sale_crm',
        'purchase',
        'stock',
        'product',
        'account',
        'purchase_requisition',
        # NOTE: purchase_requisition removed - alternative RFQ wizard disabled for Odoo 19
        # The purchase.order.make.alternative model doesn't exist in standard Odoo 19
    ],
    'data': [
        'data/crm_lead_sequence.xml',
        'data/crm_lead_sequence_cron.xml',
        'data/sale_order_sequence.xml',
        'data/tcmb_currency_rate_cron.xml',
        'security/security.xml',
        'security/ir.model.access.csv',
        'security/crm_all_leads_access.xml',
        'views/crm_lead_views.xml',
        'views/product_attribute_views.xml',
        'views/crm_currency_rate_popup_views.xml',
        'views/crm_lead_stage_request_wizard.xml',
        'views/crm_mukayese_sync_reason_wizard_views.xml',
        'views/crm_lead_alternative_product_note_wizard_views.xml',
        'views/crm_stage_views.xml',
        'views/purchase_order_views.xml',
        'report/report_ttf.xml',
        'report/ttf_template.xml',
        'report/report_mkf.xml',
        'report/mkf_template.xml',
        'report/report_mkf_custom.xml',
        'report/mkf_custom_template.xml',
        'report/report.xml',
        'report/report_crm_lead.xml',
        'report/crm_lead_general_template.xml',
        'views/purchase_order_form_inherit.xml',
        'views/purchase_mail_template_inherit.xml',
        'views/sale_mail_template_inherit.xml',
        'views/sale_order_views.xml',
        'views/report_ttf.xml',
        'views/report_stf_sale_order_terms_inherit.xml',
        'views/report_external_layout_footer.xml',
    ],
    'assets': {
        'web.assets_backend': [
            'coflow_crm_rfq_products_v19/static/src/js/alternative_description_toggle.js',
            'coflow_crm_rfq_products_v19/static/src/js/crm_alternative_products_list_view.js',
            'coflow_crm_rfq_products_v19/static/src/js/crm_lead_product_configurator.js',
            'coflow_crm_rfq_products_v19/static/src/js/expandable_text_field.js',
            'coflow_crm_rfq_products_v19/static/src/js/monetary_after.js',
            'coflow_crm_rfq_products_v19/static/src/js/order_line_header_wrap.js',
            'coflow_crm_rfq_products_v19/static/src/js/product_code_name_fields.js',
            'coflow_crm_rfq_products_v19/static/src/js/purchase_tax_totals_dynamic_label.js',
            'coflow_crm_rfq_products_v19/static/src/js/purchase_order_line_compare_green_patch.js',
            'coflow_crm_rfq_products_v19/static/src/xml/alternative_description_cell.xml',
            'coflow_crm_rfq_products_v19/static/src/xml/crm_alternative_products_list_renderer.xml',
            'coflow_crm_rfq_products_v19/static/src/xml/expandable_text_field.xml',
            'coflow_crm_rfq_products_v19/static/src/xml/sale_tax_totals_discount_row.xml',
            'coflow_crm_rfq_products_v19/static/src/scss/expandable_text_field.scss',
            'coflow_crm_rfq_products_v19/static/src/scss/monetary_after_fix.scss',
        ],
        'web.report_assets_common': [
            'coflow_crm_rfq_products_v19/static/src/scss/report_currency_symbols.scss',
        ],
    },
    'installable': True,
    'application': False,
    'auto_install': False,
}
