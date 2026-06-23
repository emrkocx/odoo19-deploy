# -*- coding: utf-8 -*-
"""
Migration 19.0.1.4.0 — E-posta şablonlarında vendor_contact_id önceliği

Satın alma e-posta şablonlarında "Sayın ..." satırını günceller:
  - purchase.email_template_edi_purchase        (Teklif Talebi Gönder)
  - email_template_edi_purchase_done_selected   (Sipariş Gönder - CRM Selected Lines)

Değişiklik: vendor_contact_id seçilmişse o kişinin adı, yoksa mevcut fallback mantığı.
"""

OLD_EXPR = "(contact_partner and contact_partner.name) or object.partner_id.name or ''"
NEW_EXPR = "object.vendor_contact_id.name or (contact_partner and contact_partner.name) or object.partner_id.name or ''"

TEMPLATE_XMLIDS = [
    'purchase.email_template_edi_purchase',
    'coflow_crm_rfq_products_v19.email_template_edi_purchase_done_selected',
]


def migrate(cr, version):
    """Şablon body_html'ini güncelle — her dil için."""
    updated = 0
    for xmlid in TEMPLATE_XMLIDS:
        module, name = xmlid.split('.')
        cr.execute(
            """
            SELECT mt.id
            FROM mail_template mt
            JOIN ir_model_data imd ON imd.res_id = mt.id
                AND imd.model = 'mail.template'
            WHERE imd.module = %s AND imd.name = %s
            LIMIT 1
            """,
            [module, name],
        )
        row = cr.fetchone()
        if not row:
            continue

        template_id = row[0]
        cr.execute(
            "SELECT body_html::text FROM mail_template WHERE id = %s",
            [template_id],
        )
        body_row = cr.fetchone()
        if not body_row or OLD_EXPR not in body_row[0]:
            continue  # zaten güncel

        new_body = body_row[0].replace(OLD_EXPR, NEW_EXPR)
        cr.execute(
            "UPDATE mail_template SET body_html = %s::jsonb WHERE id = %s",
            [new_body, template_id],
        )
        updated += 1

    print(f"[migration 19.0.1.4.0] {updated} e-posta şablonu güncellendi.")
