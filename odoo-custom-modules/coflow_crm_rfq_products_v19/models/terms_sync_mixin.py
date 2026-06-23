# -*- coding: utf-8 -*-

from odoo import api, fields, models


class TermsSyncMixin(models.AbstractModel):
    _name = "coflow.terms.sync.mixin"
    _description = "Sync Sale Terms Into Purchase Terms"

    purchase_terms_seeded_from_sale = fields.Boolean(
        string="Purchase Terms Seeded From Sale",
        default=False,
        copy=False,
    )

    _sale_purchase_field_pairs = (
        ("sale_terms", "purchase_terms"),
        ("sale_payment_term_id", "purchase_payment_term_id"),
        ("sale_delivery_time_days", "purchase_delivery_time_days"),
        ("sale_delivery_method", "purchase_delivery_method"),
        ("sale_delivery_location", "purchase_delivery_location"),
        ("sale_transportation_included", "purchase_transportation_included"),
        ("sale_vat_included", "purchase_vat_included"),
        ("sale_advance_rate", "purchase_advance_rate"),
        ("sale_installation_required", "purchase_installation_required"),
        ("sale_special_order_terms", "purchase_special_order_terms"),
    )

    @api.model
    def _prepare_missing_purchase_terms_from_sale(self, vals, record=None):
        prepared_vals = dict(vals)
        seeded = prepared_vals.get('purchase_terms_seeded_from_sale')
        if seeded is None and record:
            seeded = bool(record.purchase_terms_seeded_from_sale)
        copied_any = False
        if seeded:
            return prepared_vals
        for sale_field, purchase_field in self._sale_purchase_field_pairs:
            if purchase_field in prepared_vals:
                continue
            sale_value = prepared_vals.get(sale_field)
            if sale_field not in prepared_vals and record:
                sale_value = record[sale_field]
            current_purchase_value = record[purchase_field] if record else False
            if sale_value not in (False, None, "", 0, 0.0) and not current_purchase_value:
                prepared_vals[purchase_field] = sale_value
                copied_any = True
        if copied_any:
            prepared_vals['purchase_terms_seeded_from_sale'] = True
        return prepared_vals

    def _sync_purchase_terms_from_sale_onchange(self):
        for record in self:
            if record.purchase_terms_seeded_from_sale:
                continue
            copied_any = False
            for sale_field, purchase_field in self._sale_purchase_field_pairs:
                purchase_value = record[purchase_field]
                if purchase_value in (False, None, "", 0, 0.0):
                    sale_value = record[sale_field]
                    if sale_value not in (False, None, "", 0, 0.0):
                        record[purchase_field] = sale_value
                        copied_any = True
            if copied_any:
                record.purchase_terms_seeded_from_sale = True


class CrmLead(models.Model):
    _inherit = ["crm.lead", "coflow.terms.sync.mixin"]

    @api.onchange(
        "sale_terms",
        "sale_payment_term_id",
        "sale_delivery_time_days",
        "sale_delivery_method",
        "sale_delivery_location",
        "sale_transportation_included",
        "sale_vat_included",
        "sale_advance_rate",
        "sale_installation_required",
        "sale_special_order_terms",
    )
    def _onchange_sync_purchase_terms_from_sale(self):
        self._sync_purchase_terms_from_sale_onchange()

    @api.model_create_multi
    def create(self, vals_list):
        return super().create([
            self._prepare_missing_purchase_terms_from_sale(vals)
            for vals in vals_list
        ])

    def write(self, vals):
        if not any(sale_field in vals for sale_field, _purchase_field in self._sale_purchase_field_pairs):
            return super().write(vals)
        for record in self:
            super(CrmLead, record).write(self._prepare_missing_purchase_terms_from_sale(vals, record=record))
        return True


class PurchaseOrder(models.Model):
    _inherit = ["purchase.order", "coflow.terms.sync.mixin"]

    @api.onchange(
        "sale_terms",
        "sale_payment_term_id",
        "sale_delivery_time_days",
        "sale_delivery_method",
        "sale_delivery_location",
        "sale_transportation_included",
        "sale_vat_included",
        "sale_advance_rate",
        "sale_installation_required",
        "sale_special_order_terms",
    )
    def _onchange_sync_purchase_terms_from_sale(self):
        self._sync_purchase_terms_from_sale_onchange()

    @api.model_create_multi
    def create(self, vals_list):
        return super().create([
            self._prepare_missing_purchase_terms_from_sale(vals)
            for vals in vals_list
        ])

    def write(self, vals):
        if not any(sale_field in vals for sale_field, _purchase_field in self._sale_purchase_field_pairs):
            return super().write(vals)
        for record in self:
            super(PurchaseOrder, record).write(self._prepare_missing_purchase_terms_from_sale(vals, record=record))
        return True
