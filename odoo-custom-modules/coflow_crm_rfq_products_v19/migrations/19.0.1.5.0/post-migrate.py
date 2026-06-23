# -*- coding: utf-8 -*-
"""
Migration 19.0.1.5.0 — E-posta şablonlarında vendor_contact_id önceliği (robust)

Sunucuda şablon içeriği farklı olabileceğinden (base Odoo, önceki özel versiyon vb.)
birden fazla olası pattern'ı tanır ve günceller.

Hedef şablonlar:
  - purchase.email_template_edi_purchase        (Teklif Talebi Gönder)
  - email_template_edi_purchase_done_selected   (Sipariş Gönder - CRM Selected Lines)
"""
import re

# Zaten güncel mi kontrolü
DONE_MARKER = 'vendor_contact_id.name'

# Sunucuda olabilecek tüm olası ifadeler → yeni ifadeyle değiştir
# Her tuple: (regex_pattern, replacement)
REPLACEMENTS = [
    # 1. contact_partner mantığıyla birlikte (lokalimizin hali)
    (
        r'\(contact_partner and contact_partner\.name\) or object\.partner_id\.name or \'\'',
        "object.vendor_contact_id.name or (contact_partner and contact_partner.name) or object.partner_id.name or ''",
    ),
    # 2. Sadece partner_id.name — base Odoo veya basitleştirilmiş versiyon
    (
        r"object\.partner_id\.name or ''",
        "object.vendor_contact_id.name or object.partner_id.name or ''",
    ),
]

TEMPLATE_XMLIDS = [
    'purchase.email_template_edi_purchase',
    'coflow_crm_rfq_products_v19.email_template_edi_purchase_done_selected',
]


def migrate(cr, version):
    updated = 0
    skipped = 0

    for xmlid in TEMPLATE_XMLIDS:
        module, name = xmlid.split('.', 1)
        cr.execute(
            """
            SELECT mt.id
            FROM mail_template mt
            JOIN ir_model_data imd
              ON imd.res_id = mt.id AND imd.model = 'mail.template'
            WHERE imd.module = %s AND imd.name = %s
            LIMIT 1
            """,
            [module, name],
        )
        row = cr.fetchone()
        if not row:
            print(f"[migration 19.0.1.5.0] UYARI: şablon bulunamadı → {xmlid}")
            continue

        template_id = row[0]
        cr.execute(
            "SELECT body_html::text FROM mail_template WHERE id = %s",
            [template_id],
        )
        body_row = cr.fetchone()
        if not body_row:
            continue

        body = body_row[0]

        # Zaten güncel
        if DONE_MARKER in body:
            skipped += 1
            print(f"[migration 19.0.1.5.0] zaten güncel → {xmlid}")
            continue

        new_body = body
        matched = False
        for pattern, replacement in REPLACEMENTS:
            if re.search(pattern, new_body):
                new_body = re.sub(pattern, replacement, new_body)
                matched = True
                break  # ilk eşleşen pattern yeterli

        if not matched:
            print(f"[migration 19.0.1.5.0] UYARI: eşleşen pattern yok → {xmlid}")
            print(f"  body snippet: {body[200:400]}")
            continue

        cr.execute(
            "UPDATE mail_template SET body_html = %s::jsonb WHERE id = %s",
            [new_body, template_id],
        )
        updated += 1
        print(f"[migration 19.0.1.5.0] güncellendi → {xmlid}")

    print(f"[migration 19.0.1.5.0] toplam: {updated} güncellendi, {skipped} zaten günceldi.")
