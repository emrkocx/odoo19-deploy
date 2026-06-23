# -*- coding: utf-8 -*-
import math

from odoo import _, api, fields, models


class CrmLeadAlternativeProduct(models.Model):
    _name = 'crm.lead.alternative.product'
    _description = _('CRM Fırsat Alternatif Ürünü')
    _order = 'sequence, id'

    sequence = fields.Integer(
        string=_('Sıra'),
        default=10,
        index=True,
    )

    lead_id = fields.Many2one(
        comodel_name='crm.lead',
        string=_('Fırsat'),
        required=True,
        ondelete='cascade',
        index=True,
    )
    product_id = fields.Many2one(
        comodel_name='product.product',
        string=_('Ürün'),
        required=True,
        domain=[('purchase_ok', '=', True)],
    )
    product_code_name = fields.Char(
        string=_('Ürün'),
        compute='_compute_product_code_name',
        store=True,
    )
    name = fields.Text(
        string=_('Açıklama'),
        compute='_compute_name',
        readonly=True,
    )
    product_qty = fields.Float(
        string=_('Miktar'),
        default=1.0,
        required=True,
    )
    product_uom_id = fields.Many2one(
        comodel_name='uom.uom',
        string=_('Birim'),
        compute='_compute_product_uom_id',
        store=True,
        readonly=False,
    )
    price_unit = fields.Monetary(
        string=_('Fiyat'),
        currency_field='currency_id',
    )
    margin_rate = fields.Float(
        string='Kar Marjı (%)',
        default=0.0,
        digits=(16, 4),
    )
    partner_id = fields.Many2one(
        comodel_name='res.partner',
        string=_('Tedarikçi'),
        domain=[('supplier_rank', '>', 0)],
    )
    rfq_id = fields.Many2one(
        comodel_name='purchase.order',
        string=_('RFQ'),
        ondelete='set null',
    )
    purchase_order_line_id = fields.Many2one(
        comodel_name='purchase.order.line',
        string=_('Satınalma Sipariş Satırı'),
        ondelete='set null',
        index=True,
        copy=False,
    )
    sale_order_line_id = fields.Many2one(
        comodel_name='sale.order.line',
        string=_('Satış Teklif Satırı'),
        ondelete='set null',
        index=True,
        copy=False,
    )
    rfq_display_name = fields.Char(
        string=_('RFQ'),
        compute='_compute_rfq_display_name',
        compute_sudo=True,
    )
    rfq_user_id = fields.Many2one(
        comodel_name='res.users',
        string='Satınalmacı',
        related='rfq_id.user_id',
        store=True,
        readonly=True,
    )
    rfq_action_user_id = fields.Many2one(
        comodel_name='res.users',
        string='Satınalmacı',
        compute='_compute_rfq_action_user_id',
        compute_sudo=True,
        store=True,
        readonly=True,
    )
    sales_user_id = fields.Many2one(
        comodel_name='res.users',
        string='Satışçı',
        related='lead_id.user_id',
        store=True,
        readonly=True,
    )
    sale_action_user_id = fields.Many2one(
        comodel_name='res.users',
        string='Satışçı',
        readonly=True,
    )
    selection_reason = fields.Text(
        string=_('Seçim Nedeni'),
        copy=False,
    )
    user_note = fields.Text(
        string='Kullanıcı Açıklaması',
        copy=False,
    )

    @api.depends(
        'rfq_id',
        'rfq_id.action_user_id',
        'rfq_id.create_uid',
        'lead_id',
        'lead_id.rfq_ids',
        'lead_id.rfq_ids.action_user_id',
        'lead_id.rfq_ids.create_uid',
    )
    def _compute_rfq_action_user_id(self):
        for line in self:
            rfq = line.rfq_id.exists()
            if rfq:
                line.rfq_action_user_id = rfq.action_user_id or rfq.create_uid
            else:
                lead = line.lead_id
                if lead and lead.rfq_ids:
                    latest_rfq = lead.rfq_ids.sorted(
                        key=lambda r: (r.create_date or fields.Datetime.now(), r.id),
                        reverse=True,
                    )[:1]
                    line.rfq_action_user_id = (
                        latest_rfq.action_user_id or latest_rfq.create_uid
                    )
                else:
                    line.rfq_action_user_id = False
    is_from_sales_transfer = fields.Boolean(
        string=_('CRM Mukayeseye Aktarıldı'),
        default=False,
    )
    is_selected = fields.Boolean(
        string='Seç',
        default=False,
    )
    has_purchase_snapshot = fields.Boolean(
        string=_('Satınalma Anlık Görüntüsü Alındı'),
        default=False,
    )
    purchase_qty_snapshot = fields.Float(
        string=_('Satınalma Miktar Anlık Görüntüsü'),
    )
    purchase_price_unit_snapshot = fields.Monetary(
        string=_('Satınalma Birim Fiyat Anlık Görüntüsü'),
        currency_field='currency_id',
    )
    purchase_price_subtotal_snapshot = fields.Monetary(
        string=_('Satınalma Ara Toplam Anlık Görüntüsü'),
        currency_field='currency_id',
    )
    purchase_price_total_snapshot = fields.Monetary(
        string=_('Satınalma Toplam Anlık Görüntüsü'),
        currency_field='currency_id',
    )
    purchase_qty_display = fields.Float(
        string=_('Miktar'),
        compute='_compute_purchase_snapshot_display',
    )
    purchase_price_unit_display = fields.Monetary(
        string=_('Fiyat'),
        compute='_compute_purchase_snapshot_display',
        currency_field='currency_id',
    )
    purchase_price_subtotal_display = fields.Monetary(
        string=_('Ara Toplam'),
        compute='_compute_purchase_snapshot_display',
        currency_field='currency_id',
    )
    purchase_price_total_display = fields.Monetary(
        string=_('Toplam'),
        compute='_compute_purchase_snapshot_display',
        currency_field='currency_id',
    )
    expected_delivery_date = fields.Datetime(
        string=_('Beklenen Geliş Tarihi'),
        compute='_compute_expected_delivery_date',
    )
    delivery_time_days = fields.Integer(
        string=_('Teslim Süresi (Gün)'),
        compute='_compute_delivery_time_days',
    )
    transfer_badge = fields.Char(
        string=_('Aktarım Durumu'),
        compute='_compute_transfer_badge',
    )
    company_id = fields.Many2one(
        comodel_name='res.company',
        string=_('Şirket'),
        compute='_compute_company_id',
        store=True,
        readonly=False,
    )
    currency_id = fields.Many2one(
        comodel_name='res.currency',
        string=_('Para Birimi'),
        default=lambda self: self.env.company.currency_id.id,
        required=True,
    )
    price_subtotal = fields.Monetary(
        string=_('Ara Toplam'),
        compute='_compute_price_subtotal',
        currency_field='currency_id',
        store=True,
        readonly=False,
    )
    sale_price_unit = fields.Monetary(
        string='Birim Satış',
        compute='_compute_sale_price_unit',
        inverse='_inverse_sale_price_unit',
        currency_field='currency_id',
        store=True,
        readonly=False,
    )
    manual_sale_price_override = fields.Boolean(
        string=_('Manuel Satış Fiyatı Geçersiz Kılma'),
        default=False,
        copy=False,
    )
    manual_subtotal_override = fields.Boolean(
        string=_('Manuel Ara Toplam Geçersiz Kılma'),
        default=False,
        copy=False,
    )
    manual_subtotal_value = fields.Monetary(
        string=_('Manuel Ara Toplam Değeri'),
        currency_field='currency_id',
        copy=False,
    )

    @api.model
    def _truncate_decimal(self, value, decimals=3):
        factor = 10 ** max(int(decimals or 0), 0)
        return math.trunc((value or 0.0) * factor) / factor

    @api.depends('product_id', 'product_id.name', 'product_id.default_code')
    def _compute_product_code_name(self):
        for line in self:
            product = line.product_id
            if not product:
                line.product_code_name = ''
                continue
            code = (product.default_code or '').strip()
            line.product_code_name = f'[{code}] {product.name}' if code else (product.name or '')

    @api.depends('lead_id', 'lead_id.company_id')
    def _compute_company_id(self):
        for line in self:
            line.company_id = line.lead_id.company_id or self.env.company

    @api.onchange('rfq_id')
    def _onchange_rfq_id_set_currency(self):
        for line in self:
            rfq = line.rfq_id.exists()
            if rfq and rfq.currency_id:
                line.currency_id = rfq.currency_id

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if vals.get('rfq_id') and not vals.get('currency_id'):
                rfq = self.env['purchase.order'].browse(vals['rfq_id']).exists()
                if rfq and rfq.currency_id:
                    vals['currency_id'] = rfq.currency_id.id
            if not vals.get('currency_id'):
                vals['currency_id'] = self.env.company.currency_id.id
        records = super().create(vals_list)
        records._auto_assign_rfq()
        return records

    def write(self, vals):
        res = super().write(vals)
        if any(key in vals for key in ('lead_id', 'product_id', 'partner_id', 'rfq_id')):
            self._auto_assign_rfq()
        return res

    @api.depends(
        'product_id',
        'product_id.product_template_variant_value_ids',
        'product_id.product_template_attribute_value_ids',
        'product_id.product_tmpl_id.attribute_line_ids.attribute_id',
        'product_id.product_tmpl_id.attribute_line_ids.value_ids',
        'product_id.description_sale',
        'product_id.product_tmpl_id.description_sale',
    )
    def _compute_name(self):
        for line in self:
            if line.product_id:
                variant_details = line.product_id._get_variant_description_text()
                sale_description = (
                    line.product_id.description_sale
                    or line.product_id.product_tmpl_id.description_sale
                    or ''
                )
                line.name = '\n'.join(part for part in [variant_details, sale_description] if part)
            else:
                line.name = ''

    @api.depends('product_id')
    def _compute_product_uom_id(self):
        for line in self:
            line.product_uom_id = line.product_id.uom_id if line.product_id else False

    @api.depends(
        'product_qty',
        'price_unit',
        'margin_rate',
        'manual_sale_price_override',
        'sale_price_unit',
        'manual_subtotal_override',
        'manual_subtotal_value',
    )
    def _compute_price_subtotal(self):
        for line in self:
            if line.manual_subtotal_override:
                subtotal = line.manual_subtotal_value or 0.0
            elif line.manual_sale_price_override:
                subtotal = (line.sale_price_unit or 0.0) * (line.product_qty or 0.0)
            else:
                base_total = (line.price_unit or 0.0) * (line.product_qty or 0.0)
                subtotal = base_total * (1.0 + (line.margin_rate or 0.0))
            line.price_subtotal = line.currency_id.round(subtotal) if line.currency_id else round(subtotal, 2)

    @api.depends(
        'price_unit',
        'margin_rate',
        'manual_sale_price_override',
        'manual_subtotal_override',
        'manual_subtotal_value',
        'product_qty',
    )
    def _compute_sale_price_unit(self):
        for line in self:
            if line.manual_sale_price_override and line.sale_price_unit is not False:
                # Keep manually entered value untouched.
                line.sale_price_unit = line.sale_price_unit
                continue
            if line.manual_subtotal_override:
                qty = line.product_qty or 0.0
                sale_price = (line.manual_subtotal_value or 0.0) / qty if qty else 0.0
                line.sale_price_unit = line._truncate_decimal(sale_price, 3)
                continue
            sale_price = (line.price_unit or 0.0) * (1.0 + (line.margin_rate or 0.0))
            line.sale_price_unit = line._truncate_decimal(sale_price, 3)

    @api.depends(
        'has_purchase_snapshot',
        'purchase_qty_snapshot',
        'purchase_price_unit_snapshot',
        'purchase_price_subtotal_snapshot',
        'purchase_price_total_snapshot',
        'rfq_id',
        'rfq_id.order_line',
        'rfq_id.order_line.price_total',
        'rfq_id.order_line.product_id',
        'rfq_id.order_line.product_qty',
        'rfq_id.order_line.display_type',
        'product_qty',
        'price_unit',
        'price_subtotal',
    )
    def _compute_purchase_snapshot_display(self):
        for line in self:
            if line.has_purchase_snapshot:
                line.purchase_qty_display = line.purchase_qty_snapshot
                line.purchase_price_unit_display = line.purchase_price_unit_snapshot
                line.purchase_price_subtotal_display = line.purchase_price_subtotal_snapshot
                line.purchase_price_total_display = (
                    line.purchase_price_total_snapshot or line.purchase_price_subtotal_snapshot
                )
            else:
                line.purchase_qty_display = line.product_qty
                line.purchase_price_unit_display = line.price_unit
                line.purchase_price_subtotal_display = line.price_subtotal
                po_line = False
                rfq = line.rfq_id.exists()
                if rfq and line.product_id:
                    po_lines = rfq.order_line.filtered(lambda l: not l.display_type and l.product_id == line.product_id)
                    po_line = po_lines.filtered(lambda l: (l.product_qty or 0.0) == (line.product_qty or 0.0))[:1] or po_lines[:1]
                line.purchase_price_total_display = (
                    (po_line and po_line.price_total)
                    or line.price_subtotal
                )

    @api.depends(
        'purchase_order_line_id.date_planned',
        'rfq_id',
        'rfq_id.order_line',
        'rfq_id.order_line.date_planned',
        'rfq_id.order_line.product_id',
        'rfq_id.order_line.product_qty',
        'rfq_id.order_line.display_type',
        'product_id',
        'product_qty',
    )
    def _compute_expected_delivery_date(self):
        for line in self:
            expected_date = False
            po_line = line.purchase_order_line_id.exists()
            if po_line:
                expected_date = po_line.date_planned
            elif line.rfq_id and line.product_id:
                po_lines = line.rfq_id.order_line.filtered(
                    lambda purchase_line: (
                        not purchase_line.display_type
                        and purchase_line.product_id == line.product_id
                    )
                )
                matched_line = (
                    po_lines.filtered(
                        lambda purchase_line: (purchase_line.product_qty or 0.0) == (line.product_qty or 0.0)
                    )[:1]
                    or po_lines[:1]
                )
                expected_date = matched_line.date_planned if matched_line else False
            line.expected_delivery_date = expected_date

    @api.depends(
        'purchase_order_line_id.order_id.purchase_delivery_time_days',
        'rfq_id.purchase_delivery_time_days',
    )
    def _compute_delivery_time_days(self):
        for line in self:
            po_line = line.purchase_order_line_id.exists()
            if po_line and po_line.order_id:
                line.delivery_time_days = po_line.order_id.purchase_delivery_time_days or 0
            elif line.rfq_id:
                line.delivery_time_days = line.rfq_id.purchase_delivery_time_days or 0
            else:
                line.delivery_time_days = 0

    @api.depends('is_from_sales_transfer')
    def _compute_transfer_badge(self):
        for line in self:
            line.transfer_badge = 'Gönderildi' if line.is_from_sales_transfer else False

    def _inverse_sale_price_unit(self):
        for line in self:
            line.manual_sale_price_override = True
            line.manual_subtotal_override = False
            line.manual_subtotal_value = 0.0
            if line.price_unit:
                line.margin_rate = round((line.sale_price_unit / line.price_unit) - 1.0, 4)
            else:
                # Keep entered sale unit price persisted even when cost is not set yet.
                line.price_unit = line.sale_price_unit
                line.margin_rate = 0.0

    @api.onchange('price_unit', 'product_qty')
    def _onchange_price_or_qty(self):
        for line in self:
            if line.manual_sale_price_override:
                quantity = line.product_qty or 0.0
                subtotal = (line.sale_price_unit or 0.0) * quantity
                line.price_subtotal = line.currency_id.round(subtotal) if line.currency_id else round(subtotal, 2)
                if line.price_unit:
                    line.margin_rate = round(((line.sale_price_unit or 0.0) / line.price_unit) - 1.0, 4)
                else:
                    line.margin_rate = 0.0
                continue
            if line.manual_subtotal_override:
                subtotal = line.manual_subtotal_value or line.price_subtotal or 0.0
                if line.currency_id:
                    subtotal = line.currency_id.round(subtotal)
                line.manual_subtotal_value = subtotal
                line.price_subtotal = subtotal
                quantity = line.product_qty or 0.0
                unit_sale_price = (subtotal / quantity) if quantity else 0.0
                if line.currency_id:
                    unit_sale_price = line.currency_id.round(unit_sale_price)
                line.sale_price_unit = unit_sale_price
                if line.price_unit:
                    line.margin_rate = round(((unit_sale_price - line.price_unit) / line.price_unit), 4)
                else:
                    line.margin_rate = 0.0
                continue
            if line.margin_rate is None:
                line.margin_rate = 0.0
            sale_price = (line.price_unit or 0.0) * (1.0 + (line.margin_rate or 0.0))
            line.sale_price_unit = line._truncate_decimal(sale_price, 3)
            base_total = (line.price_unit or 0.0) * (line.product_qty or 0.0)
            subtotal = base_total * (1.0 + (line.margin_rate or 0.0))
            line.price_subtotal = line.currency_id.round(subtotal) if line.currency_id else round(subtotal, 2)

    @api.onchange('margin_rate')
    def _onchange_margin_rate(self):
        for line in self:
            line.manual_subtotal_override = False
            line.manual_subtotal_value = 0.0
            if line.margin_rate is None:
                line.margin_rate = 0.0
            if line.manual_sale_price_override:
                line.manual_sale_price_override = False
            sale_price = (line.price_unit or 0.0) * (1.0 + (line.margin_rate or 0.0))
            line.sale_price_unit = line._truncate_decimal(sale_price, 3)
            base_total = (line.price_unit or 0.0) * (line.product_qty or 0.0)
            subtotal = base_total * (1.0 + (line.margin_rate or 0.0))
            line.price_subtotal = line.currency_id.round(subtotal) if line.currency_id else round(subtotal, 2)

    @api.onchange('sale_price_unit')
    def _onchange_sale_price_unit(self):
        for line in self:
            line.manual_sale_price_override = True
            line.manual_subtotal_override = False
            line.manual_subtotal_value = 0.0
            if not line.price_unit:
                line.price_unit = line.sale_price_unit
            # Do NOT set margin_rate here — it would trigger _onchange_margin_rate which resets
            # manual_sale_price_override and recalculates sale_price_unit back from price_unit.
            # margin_rate is correctly updated via _inverse_sale_price_unit on save.
            subtotal = (line.sale_price_unit or 0.0) * (line.product_qty or 0.0)
            line.price_subtotal = line.currency_id.round(subtotal) if line.currency_id else round(subtotal, 2)

    @api.onchange('price_subtotal')
    def _onchange_price_subtotal(self):
        is_sales_user = (
            self.env.user.has_group('sales_team.group_sale_salesman')
            or self.env.user.has_group('sales_team.group_sale_manager')
        )
        if not is_sales_user:
            return

        for line in self:
            quantity = line.product_qty or 0.0
            subtotal = line.price_subtotal or 0.0
            if line.currency_id:
                subtotal = line.currency_id.round(subtotal)
            # Ignore onchange cascades caused by system recalculation (margin/unit-sale changes).
            calc_from_sale = (line.sale_price_unit or 0.0) * quantity
            if line.currency_id:
                calc_from_sale = line.currency_id.round(calc_from_sale)
            else:
                calc_from_sale = round(calc_from_sale, 2)
            if subtotal == calc_from_sale and not line.manual_subtotal_override:
                continue
            line.manual_sale_price_override = False
            line.manual_subtotal_override = True
            unit_cost = line.price_unit or 0.0
            line.manual_subtotal_value = subtotal

            if quantity:
                unit_sale_price = subtotal / quantity
                unit_sale_price = line._truncate_decimal(unit_sale_price, 3)
            else:
                unit_sale_price = 0.0

            line.sale_price_unit = unit_sale_price

            if unit_cost:
                line.margin_rate = round(((unit_sale_price - unit_cost) / unit_cost), 4)
            else:
                line.margin_rate = 0.0

            # Keep the exact manually entered subtotal.
            # Setting margin_rate above can trigger chained onchanges that recompute
            # subtotal from rounded unit price and produce values like 6000.33.
            line.manual_sale_price_override = False
            line.manual_subtotal_override = True
            line.manual_subtotal_value = subtotal
            line.price_subtotal = subtotal

    @api.depends('rfq_id', 'lead_id', 'product_id', 'partner_id')
    def _compute_rfq_display_name(self):
        for line in self:
            rfq = line.rfq_id.exists() or line._find_best_rfq()
            line.rfq_display_name = rfq.name if rfq else False

    def _auto_assign_rfq(self):
        for line in self.filtered(lambda l: not l.rfq_id and l.lead_id and l.product_id):
            rfq = line._find_best_rfq()
            if rfq:
                line.rfq_id = rfq.id
                if rfq.currency_id and not line.currency_id:
                    line.currency_id = rfq.currency_id.id

    def _find_best_rfq(self):
        self.ensure_one()
        if not self.lead_id or not self.product_id:
            return self.env['purchase.order']

        po_line_domain = [
            ('order_id.crm_lead_id', '=', self.lead_id.id),
            ('product_id', '=', self.product_id.id),
            ('display_type', '=', False),
        ]
        if self.partner_id:
            po_line_domain.append(('order_id.partner_id', '=', self.partner_id.id))

        po_line = self.env['purchase.order.line'].sudo().search(
            po_line_domain,
            order='order_id desc, id desc',
            limit=1,
        )
        if po_line:
            return po_line.order_id

        po_domain = [('crm_lead_id', '=', self.lead_id.id)]
        if self.partner_id:
            po_domain.append(('partner_id', '=', self.partner_id.id))
        return self.env['purchase.order'].sudo().search(
            po_domain,
            order='date_order desc, id desc',
            limit=1,
        )
