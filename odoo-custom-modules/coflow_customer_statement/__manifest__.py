# -*- coding: utf-8 -*-
{
    'name': 'Müşteri Ekstresi (Customer Statement)',
    'version': '19.0.1.0.0',
    'category': 'Accounting/Accounting',
    'summary': 'Türkiye için müşteri ekstresi raporu - Partner Statement',
    'description': """
Müşteri Ekstresi / Customer Statement Modülü
=============================================

Bu modül Türkiye'de yaygın kullanılan "Müşteri Ekstresi" raporunu sunar.

Özellikler:
-----------
* Partner bazında ekstre oluşturma
* Tarih aralığı seçimi
* Açılış bakiyesi hesaplama
* Running balance (kümülatif bakiye)
* Sadece açık kalemler filtreleme
* Sadece onaylı hareketler filtreleme
* Multi-company desteği
* Multi-currency desteği
* PDF rapor çıktısı
* XLSX/CSV export
* E-posta ile gönderim
* Partner formunda smart button

Türkçe kolon isimleri:
- Tarih, Belge, Açıklama, Vade, Borç, Alacak, Bakiye
    """,
    'author': 'Coflow Teknoloji, Ali Zeynel AĞCA',
    'website': 'https://coflow.com.tr',
    'live_test_url': 'https://coflow.com.tr',
    'license': 'LGPL-3',
    'price': 75,
    'currency': 'EUR',
    'depends': [
        'account',
        'mail',
    ],
    'data': [
        # Security
        'security/security.xml',
        'security/ir.model.access.csv',
        # Views
        'views/customer_statement_wizard_views.xml',
        'views/res_partner_views.xml',
        'views/menuitems.xml',
        # Reports
        'report/customer_statement_report.xml',
        'report/customer_statement_templates.xml',
    ],
    'images': [
        'static/description/cover.png',
    ],
    'installable': True,
    'application': False,
    'auto_install': False,
    'post_init_hook': '_create_mail_template',
}
