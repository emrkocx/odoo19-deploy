# -*- coding: utf-8 -*-
from odoo import api, fields, models, _

# Check if the base model exists before attempting to inherit
# This prevents errors in Odoo 19 where the model might not be available
_inherit_model = 'purchase.order.make.alternative'

class PurchaseOrderMakeAlternative(models.TransientModel):
    """
    Odoo'nun standart 'Create Alternative' wizard'ını inherit ediyoruz.
    Bu sayede yeni oluşturulan alternatif RFQ'ya crm_lead_id otomatik olarak aktarılır.

    Odoo 18'de bu wizard 'purchase.order.make.alternative' adıyla tanımlıdır
    ve purchase_requisition modülünde bulunur.

    Not: Bu model sadece Purchase Agreements özelliği aktifse ve purchase_requisition
    modülü yüklüyse çalışır. Odoo 19'da model mevcut değilse, bu class kayıt edilmez.
    """
    _inherit = _inherit_model

    @classmethod
    def _build_model(cls, pool, cr):
        """
        Override _build_model to skip registration if parent model doesn't exist.
        """
        # Check if parent model exists in registry
        if _inherit_model not in pool:
            # Parent model doesn't exist, skip this model registration
            return None

        # Parent exists, proceed with normal registration
        return super()._build_model(pool, cr)

    def action_create_alternative(self):
        """
        Standart action'ı override et ve crm_lead_id'yi alternatif RFQ'ya aktar.
        
        Odoo'nun standart wizard'ı yeni bir purchase.order oluşturur ve
        origin_po_id ile alternatif ilişkisini kurar. Biz sadece crm_lead_id'yi
        bu yeni oluşturulan RFQ'ya ekliyoruz.
        """
        self.ensure_one()
        
        # Önce origin PO'dan crm_lead_id'yi al
        origin_po = self.origin_po_id
        crm_lead_id = False
        
        if origin_po and origin_po.crm_lead_id:
            crm_lead_id = origin_po.crm_lead_id.id
        
        # Ayrıca context'ten de kontrol et (CRM'den açıldıysa context'te olabilir)
        if not crm_lead_id:
            crm_lead_id = self.env.context.get('default_crm_lead_id', False)

        # Mevcut alternatifleri hatırla (yeni oluşturulacak olanı bulmak için)
        existing_alternative_ids = set(origin_po.alternative_po_ids.ids) if origin_po else set()

        # Standart wizard action'ını çağır
        # Bu action yeni PO'yu oluşturur ve form view'ı döner
        result = super().action_create_alternative()
        
        if not crm_lead_id:
            return result
        
        # Yeni oluşturulan PO'yu bul ve crm_lead_id ekle
        new_po = False
        
        # 1. Önce result'tan res_id ile dene
        if result and isinstance(result, dict) and result.get('res_id'):
            new_po = self.env['purchase.order'].browse(result['res_id'])
        
        # 2. res_id yoksa alternatifler arasından yeni eklenen PO'yu bul
        if not new_po and origin_po:
            origin_po.invalidate_recordset(['alternative_po_ids'])
            current_alternative_ids = set(origin_po.alternative_po_ids.ids)
            new_alternative_ids = current_alternative_ids - existing_alternative_ids
            
            if new_alternative_ids:
                # En son oluşturulana crm_lead_id ekle
                new_po = self.env['purchase.order'].browse(max(new_alternative_ids))
        
        # crm_lead_id'yi ekle
        if new_po and new_po.exists() and not new_po.crm_lead_id:
            new_po.write({'crm_lead_id': crm_lead_id})

        return result


class PurchaseOrder(models.Model):
    """
    Purchase Order copy metodunu override ederek alternative oluşturulduğunda
    crm_lead_id'nin otomatik olarak kopyalanmasını sağlıyoruz.
    """
    _inherit = 'purchase.order'

    def copy(self, default=None):
        """
        Copy metodunu override et. Eğer bir alternative olarak kopyalanıyorsa
        ve orijinal PO'da crm_lead_id varsa, bunu yeni PO'ya da kopyala.
        """
        default = dict(default or {})

        # Eğer crm_lead_id default'ta yoksa ve orijinalde varsa, kopyala
        if 'crm_lead_id' not in default and self.crm_lead_id:
            default['crm_lead_id'] = self.crm_lead_id.id

        # Satış şartlarını alternatif RFQ'ya kopyala
        sales_fields = [
            'sale_terms',
            'sale_payment_term_id',
            'sale_delivery_time_days',
            'sale_delivery_method',
            'sale_delivery_location',
            'sale_transportation_included',
            'sale_vat_included',
            'sale_advance_rate',
            'sale_installation_required',
            'sale_special_order_terms',
        ]
        for field_name in sales_fields:
            if field_name not in default:
                default[field_name] = self[field_name] if field_name in self._fields else False
        
        return super().copy(default=default)
