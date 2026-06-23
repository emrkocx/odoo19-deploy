# -*- coding: utf-8 -*-
import base64
import json
from decimal import Decimal, InvalidOperation, ROUND_DOWN

from odoo import api, fields, models, _
from odoo.exceptions import UserError
from lxml import etree


class CrmLead(models.Model):
    _inherit = 'crm.lead'

    _FINANCIAL_TRUNC_DIGITS = 3

    _SALE_TERMS_CROSS_SYNC_FIELDS = (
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
    )

    _PURCHASE_READONLY_LEAD_FIELDS = {
        'name',
        'partner_id',
        'partner_name',
        'contact_name',
        'email_from',
        'phone',
        'description',
    }

    def _get_tcmb_effective_buying_rate_value(self, currency, company, date):
        """Return TRY per 1 unit using TCMB effective buying if available on res.currency.rate."""
        self.ensure_one()
        if not currency or currency.name == 'TRY':
            return 1.0
        CurrencyRate = self.env['res.currency.rate']
        if 'tcmb_effective_buying' not in CurrencyRate._fields:
            return False

        rate_recs = CurrencyRate.search([
            ('currency_id', '=', currency.id),
            ('name', '<=', date),
            '|',
            ('company_id', '=', company.id if company else False),
            ('company_id', '=', False),
        ], order='name desc, company_id desc', limit=30)
        for rate_rec in rate_recs:
            buying = rate_rec.tcmb_effective_buying
            if buying and buying > 0:
                return buying

        # res.currency.rate records may not have tcmb_effective_buying backfilled; fall back
        # to the current value stored directly on the currency record.
        if hasattr(currency, 'tcmb_effective_buying'):
            current_buy = currency.tcmb_effective_buying
            if current_buy and current_buy > 0:
                return current_buy
        return False

    def _convert_amount_for_sales_quote_eur(self, amount, source_currency, target_currency, company, date):
        """Prefer TCMB effective buying for conversions used while creating sales quote from mukayese."""
        self.ensure_one()
        amount = amount or 0.0
        if not source_currency or not target_currency or source_currency == target_currency:
            return amount

        conversion_date = fields.Date.to_date(date) if date else fields.Date.context_today(self)
        company = company or self.company_id or self.env.company

        # Use TCMB effective buying cross via TRY when possible.
        source_buy = self._get_tcmb_effective_buying_rate_value(source_currency, company, conversion_date)
        target_buy = self._get_tcmb_effective_buying_rate_value(target_currency, company, conversion_date)
        if source_buy and target_buy:
            if source_currency.name == 'TRY':
                return self._truncate_financial_value(amount / target_buy if target_buy else 0.0, 3)
            if target_currency.name == 'TRY':
                return self._truncate_financial_value(amount * source_buy, 3)
            return self._truncate_financial_value((amount * source_buy) / target_buy if target_buy else 0.0, 3)

        return self._truncate_financial_value(
            source_currency._convert(amount, target_currency, company, conversion_date)
        )

    crm_order_sequence = fields.Char(
        string=_('CRM Sipariş Sırası'),
        readonly=True,
        copy=False,
        index=True,
    )
    product_ids = fields.One2many(
        comodel_name='crm.lead.product',
        inverse_name='lead_id',
        string=_('Ürünler'),
        help=_('RFQ oluşturulurken kullanılacak ürünler'),
    )
    product_count = fields.Integer(
        string=_('Ürün Sayısı'),
        compute='_compute_product_count',
    )
    rfq_ids = fields.One2many(
        comodel_name='purchase.order',
        inverse_name='crm_lead_id',
        string='RFQ\'lar',
        help='Bu lead ile ilişkili Satınalma Talepleri (RFQ)',
    )
    sale_terms = fields.Text(
        string='Satış Şartları',
        tracking=True,
    )
    purchase_terms = fields.Text(
        string='Satınalma Şartları',
        tracking=True,
    )
    alternative_product_ids = fields.One2many(
        comodel_name='crm.lead.alternative.product',
        inverse_name='lead_id',
        string='Mukayese (Alternatif) Ürünleri',
        help='Bu lead ile ilişkili mukayese ürünleri',
    )
    mkf_user_note = fields.Text(
        string='MKF Açıklaması',
        copy=False,
        tracking=True,
    )
    sale_payment_term_id = fields.Many2one(
        comodel_name='account.payment.term',
        string='Ödeme Şekli',
    )
    sale_delivery_time_days = fields.Integer(
        string='Teslim Süresi (Gün)',
    )
    sale_delivery_method = fields.Selection(
        selection=[
            ('road', 'Karayolu'),
            ('rail', 'Demiryolu'),
            ('sea', 'Denizyolu'),
            ('air', 'Havayolu'),
            ('pickup', 'Elden Teslim'),
        ],
        string='Teslim Şekli',
    )
    sale_delivery_location = fields.Char(
        string='Teslim Yeri',
    )
    sale_transportation_included = fields.Boolean(
        string='Nakliye Dahildir',
    )
    sale_vat_included = fields.Boolean(
        string='Hesaba KDV Dahildir',
    )
    sale_advance_rate = fields.Float(
        string='Avans Oranı (%)',
    )
    sale_installation_required = fields.Boolean(
        string='Montaj Gereklidir',
        default=False,
    )
    sale_special_order_terms = fields.Text(
        string='Sipariş Özel Şartları',
    )
    purchase_payment_term_id = fields.Many2one(
        comodel_name='account.payment.term',
        string='Ödeme Şekli',
    )
    purchase_delivery_time_days = fields.Integer(
        string='Teslim Süresi (Gün)',
    )
    purchase_delivery_method = fields.Selection(
        selection=[
            ('road', 'Karayolu'),
            ('rail', 'Demiryolu'),
            ('sea', 'Denizyolu'),
            ('air', 'Havayolu'),
            ('pickup', 'Elden Teslim'),
        ],
        string='Teslim Şekli',
    )
    purchase_delivery_location = fields.Char(
        string='Teslim Yeri',
    )
    purchase_transportation_included = fields.Boolean(
        string='Nakliye Dahildir',
    )
    purchase_vat_included = fields.Boolean(
        string='Hesaba KDV Dahildir',
    )
    purchase_advance_rate = fields.Float(
        string='Avans Oranı (%)',
    )
    purchase_installation_required = fields.Boolean(
        string='Montaj Gereklidir',
        default=False,
    )
    purchase_special_order_terms = fields.Text(
        string='Sipariş Özel Şartları',
    )
    rfq_count = fields.Integer(
        string='RFQ Sayısı',
        compute='_compute_rfq_count',
    )
    requested_stage_id = fields.Many2one(
        comodel_name='crm.stage',
        string='Talep Edilen Aşama',
        tracking=True,
    )
    stage_requester_id = fields.Many2one(
        comodel_name='res.users',
        string='Talep Eden',
        tracking=True,
    )
    stage_request_date = fields.Datetime(
        string='Talep Tarihi',
        tracking=True,
    )
    purchase_picking_ids = fields.Many2many(
        comodel_name='stock.picking',
        string='Tüm Hareketler',
        compute='_compute_purchase_picking_data',
        readonly=True,
    )
    purchase_picking_count = fields.Integer(
        string='Tüm Hareketler Sayısı',
        compute='_compute_purchase_picking_data',
    )
    purchase_expected_revenue = fields.Monetary(
        string='Beklenen Maliyet (KDV Dahil)',
        compute='_compute_purchase_expected_amounts',
        currency_field='company_currency',
    )
    purchase_expected_untaxed_amount = fields.Monetary(
        string='Beklenen Maliyet (KDV Hariç)',
        compute='_compute_purchase_expected_amounts',
        currency_field='company_currency',
    )
    ordered_purchase_cost_amount = fields.Monetary(
        string='Sipariş Geçilen Kalemlerin Maliyeti',
        compute='_compute_ordered_purchase_cost_amount',
        currency_field='company_currency',
    )
    sale_expected_untaxed_amount = fields.Monetary(
        string='Beklenen Gelir (KDV Hariç)',
        compute='_compute_sale_data',
        currency_field='company_currency',
    )
    comparison_expected_revenue = fields.Monetary(
        string='Mukayese Toplamı (KDV Dahil)',
        compute='_compute_comparison_amounts',
        currency_field='company_currency',
    )
    comparison_expected_untaxed_amount = fields.Monetary(
        string='Mukayese Toplamı (KDV Hariç)',
        compute='_compute_comparison_amounts',
        currency_field='company_currency',
    )
    expected_profit_amount = fields.Monetary(
        string='Beklenen Kar',
        compute='_compute_expected_profit_amount',
        currency_field='company_currency',
    )
    customer_order_untaxed_amount = fields.Monetary(
        string='Müşteri Siparişi KDV Hariç Toplamı',
        compute='_compute_sale_data',
        currency_field='company_currency',
    )
    ordered_purchase_cost_untaxed_amount = fields.Monetary(
        string='Tedarikçi Siparişleri KDV Hariç Toplamı',
        compute='_compute_ordered_purchase_cost_amount',
        currency_field='company_currency',
    )
    expected_profit_untaxed_amount = fields.Monetary(
        string='Brüt Kâr (KDV Hariç)',
        compute='_compute_expected_profit_amount',
        currency_field='company_currency',
    )
    x_budget_amount = fields.Monetary(
        string='Bütçe',
        currency_field='x_budget_currency_id',
        groups='sales_team.group_sale_salesman,sales_team.group_sale_manager,coflow_crm_rfq_products_v19.group_crm_full_access,coflow_crm_rfq_products_v19.group_crm_extended_user',
    )
    x_budget_currency_id = fields.Many2one(
        comodel_name='res.currency',
        string='Bütçe Para Birimi',
        default=lambda self: self.env.company.currency_id,
        groups='sales_team.group_sale_salesman,sales_team.group_sale_manager,coflow_crm_rfq_products_v19.group_crm_full_access,coflow_crm_rfq_products_v19.group_crm_extended_user',
    )
    x_budget_currency_tracking_id = fields.Many2one(
        comodel_name='res.currency',
        string='Bütçe Para Birimi Takip',
        store=False,
    )
    purchase_user_ids = fields.Many2many(
        comodel_name='res.users',
        string='Satın Alma Temsilcisi',
    )

    @api.model_create_multi
    def create(self, vals_list):
        """Generate CRM order sequence on create"""
        for vals in vals_list:
            if not vals.get('crm_order_sequence'):
                self._ensure_crm_lead_sequence_range()
                vals['crm_order_sequence'] = self.env['ir.sequence'].next_by_code('crm.lead.order') or '/'
        return super().create(vals_list)

    def _update_revenues_from_so(self, order):
        self._sync_expected_revenue_from_sale_orders(orders=order)

    def _truncate_financial_value(self, value, digits=None):
        digits = self._FINANCIAL_TRUNC_DIGITS if digits is None else digits
        if value in (False, None):
            return 0.0
        try:
            quant = Decimal("1").scaleb(-int(digits))
            return float(Decimal(str(value)).quantize(quant, rounding=ROUND_DOWN))
        except (InvalidOperation, TypeError, ValueError):
            return float(value or 0.0)

    def _convert_company_amount_truncated(self, amount, source_currency, target_currency, company, date):
        normalized_amount = self._truncate_financial_value(amount or 0.0)
        if not source_currency or not target_currency or source_currency == target_currency:
            return normalized_amount
        conversion_company = company or self.env.company
        conversion_date = fields.Date.to_date(date) if date else fields.Date.context_today(self)
        conversion_rate = source_currency._get_conversion_rate(
            source_currency,
            target_currency,
            conversion_company,
            conversion_date,
        )
        truncated_rate = self._truncate_financial_value(conversion_rate)
        converted = normalized_amount * truncated_rate
        return self._truncate_financial_value(converted)

    def _sync_expected_revenue_from_sale_orders(self, orders=None, log_message=True):
        sale_order_domain = self._get_lead_sale_order_domain()
        for lead in self:
            relevant_orders = orders if orders is not None else lead.order_ids
            relevant_orders = relevant_orders.filtered_domain(sale_order_domain)
            company = lead.company_id or self.env.company
            company_currency = lead.company_currency or company.currency_id or self.env.company.currency_id
            total_amount = 0.0
            total_untaxed = 0.0
            for order in relevant_orders:
                source_currency = order.currency_id or company_currency
                conversion_date = order.date_order or fields.Date.today()
                converted_total = lead._convert_company_amount_truncated(
                    order.amount_total or 0.0,
                    source_currency,
                    company_currency,
                    order.company_id or company,
                    conversion_date,
                )
                converted_untaxed = lead._convert_company_amount_truncated(
                    order.amount_untaxed or 0.0,
                    source_currency,
                    company_currency,
                    order.company_id or company,
                    conversion_date,
                )
                total_amount += converted_total
                total_untaxed += converted_untaxed

            old_total = lead.expected_revenue or 0.0
            lead.expected_revenue = lead._truncate_financial_value(total_amount)
            lead.customer_order_untaxed_amount = lead._truncate_financial_value(total_untaxed)
            if log_message and abs((old_total or 0.0) - (lead.expected_revenue or 0.0)) >= 1e-9:
                lead._track_set_log_message(
                    _('Expected revenue has been updated based on the linked Sales Orders.')
                )

    def _is_purchase_restricted_user(self):
        is_purchase_user = (
            self.env.user.has_group('purchase.group_purchase_user')
            or self.env.user.has_group('coflow_crm_rfq_products_v19.group_purchase_rfq')
        )
        is_manager = (
            self.env.user.has_group('base.group_system')
            or self.env.user.has_group('sales_team.group_sale_manager')
            or self.env.user.has_group('coflow_crm_rfq_products_v19.group_crm_full_access')
            or self.env.user.has_group('coflow_crm_rfq_products_v19.group_crm_extended_user')
        )
        return is_purchase_user and not is_manager

    def write(self, vals):
        if self._is_purchase_restricted_user() and (self._PURCHASE_READONLY_LEAD_FIELDS & set(vals.keys())):
            raise UserError(_(
                "Satınalma kullanıcıları CRM kartında Kart Adı, Kontak, E-Posta, Telefon ve Notlar alanlarını değiştiremez."
            ))
        return super().write(vals)

    def read(self, fields=None, load='_classic_read'):
        if not self.env.context.get('skip_expected_revenue_sync'):
            should_sync = not fields or 'expected_revenue' in fields
            if should_sync:
                self.with_context(skip_expected_revenue_sync=True)._sync_expected_revenue_from_sale_orders(
                    log_message=False
                )
        return super().read(fields=fields, load=load)

    @api.model
    def fields_get(self, allfields=None, attributes=None):
        res = super().fields_get(allfields=allfields, attributes=attributes)
        if not self._is_purchase_restricted_user():
            return res

        for field_name in self._PURCHASE_READONLY_LEAD_FIELDS:
            if field_name in res:
                res[field_name]['readonly'] = True
        return res

    @api.model
    def get_view(self, view_id=None, view_type='form', **options):
        res = super().get_view(view_id=view_id, view_type=view_type, **options)
        if not self._is_purchase_restricted_user():
            return res

        arch = etree.fromstring(res['arch'])
        tag = arch.tag
        if view_type == 'kanban' or tag == 'kanban':
            arch.set('create', 'false')
            arch.set('quick_create', 'false')
        elif view_type in ('list', 'tree') or tag in ('list', 'tree'):
            arch.set('create', 'false')
        elif view_type == 'form' or tag == 'form':
            for node in arch.xpath("//field[@name='name' or @name='partner_id' or @name='partner_name' or @name='contact_name' or @name='email_from' or @name='phone' or @name='description']"):
                node.set('readonly', '1')
                modifiers_raw = node.get('modifiers')
                if modifiers_raw:
                    try:
                        modifiers = json.loads(modifiers_raw)
                    except Exception:
                        modifiers = {}
                else:
                    modifiers = {}
                modifiers['readonly'] = True
                node.set('modifiers', json.dumps(modifiers))

        res['arch'] = etree.tostring(arch, encoding='unicode')
        return res

    @api.depends('product_ids')
    def _compute_product_count(self):
        for lead in self:
            lead.product_count = len(lead.product_ids)

    @api.depends('rfq_ids')
    def _compute_rfq_count(self):
        for lead in self:
            lead.rfq_count = len(lead.rfq_ids)

    @api.depends('rfq_ids', 'rfq_ids.picking_ids', 'order_ids', 'order_ids.picking_ids')
    def _compute_purchase_picking_data(self):
        pickings_by_lead = {lead.id: self.env['stock.picking'].browse() for lead in self}
        if pickings_by_lead:
            lead_ids = list(pickings_by_lead.keys())
            pickings = self.env['stock.picking'].search([
                '|',
                '&', ('purchase_id.crm_lead_id', 'in', lead_ids), ('picking_type_code', '=', 'incoming'),
                '&', ('sale_id.opportunity_id', 'in', lead_ids), ('picking_type_code', '=', 'outgoing'),
            ])
            for picking in pickings:
                lead = picking.purchase_id.crm_lead_id or picking.sale_id.opportunity_id
                if lead:
                    pickings_by_lead[lead.id] |= picking
        for lead in self:
            lead.purchase_picking_ids = pickings_by_lead[lead.id]
            lead.purchase_picking_count = len(pickings_by_lead[lead.id])

    @api.depends(
        'rfq_ids',
        'rfq_ids.state',
        'rfq_ids.currency_id',
        'rfq_ids.date_order',
        'rfq_ids.order_line',
        'rfq_ids.order_line.display_type',
        'rfq_ids.order_line.price_subtotal',
        'rfq_ids.order_line.price_total',
    )
    def _compute_purchase_expected_amounts(self):
        for lead in self:
            company = lead.company_id or self.env.company
            company_currency = lead.company_currency or company.currency_id or self.env.company.currency_id
            total_amount = 0.0
            untaxed_amount = 0.0
            rfqs = lead.rfq_ids.filtered(lambda rfq: rfq.state != 'cancel')
            for rfq in rfqs:
                source_currency = rfq.currency_id or company_currency
                conversion_date = rfq.date_order or fields.Date.today()
                for line in rfq.order_line.filtered(lambda l: not l.display_type):
                    untaxed_amount += lead._convert_company_amount_truncated(
                        line.price_subtotal or 0.0,
                        source_currency,
                        company_currency,
                        rfq.company_id or company,
                        conversion_date,
                    )
                    total_amount += lead._convert_company_amount_truncated(
                        line.price_total or 0.0,
                        source_currency,
                        company_currency,
                        rfq.company_id or company,
                        conversion_date,
                    )
            lead.purchase_expected_revenue = lead._truncate_financial_value(total_amount)
            lead.purchase_expected_untaxed_amount = lead._truncate_financial_value(untaxed_amount)

    @api.depends(
        'rfq_ids',
        'rfq_ids.state',
        'rfq_ids.currency_id',
        'rfq_ids.date_order',
        'rfq_ids.order_line',
        'rfq_ids.order_line.display_type',
        'rfq_ids.order_line.crm_sale_confirmed_state',
        'rfq_ids.order_line.price_subtotal',
        'rfq_ids.order_line.price_total',
    )
    def _compute_ordered_purchase_cost_amount(self):
        for lead in self:
            company = lead.company_id or self.env.company
            company_currency = lead.company_currency or company.currency_id or self.env.company.currency_id
            total_amount = 0.0
            untaxed_amount = 0.0
            supplier_orders = lead.rfq_ids.filtered(lambda rfq: rfq.state in ('purchase', 'done'))
            for rfq in supplier_orders:
                source_currency = rfq.currency_id or company_currency
                conversion_date = rfq.date_order or fields.Date.today()
                for line in rfq.order_line.filtered(lambda l: not l.display_type and l.crm_sale_confirmed_state):
                    untaxed_amount += lead._convert_company_amount_truncated(
                        line.price_subtotal or 0.0,
                        source_currency,
                        company_currency,
                        rfq.company_id or company,
                        conversion_date,
                    )
                    total_amount += lead._convert_company_amount_truncated(
                        line.price_total or 0.0,
                        source_currency,
                        company_currency,
                        rfq.company_id or company,
                        conversion_date,
                    )

            lead.ordered_purchase_cost_amount = lead._truncate_financial_value(total_amount)
            lead.ordered_purchase_cost_untaxed_amount = lead._truncate_financial_value(untaxed_amount)

    @api.depends(
        'expected_revenue',
        'purchase_expected_revenue',
        'customer_order_untaxed_amount',
        'purchase_expected_untaxed_amount',
    )
    def _compute_expected_profit_amount(self):
        for lead in self:
            lead.expected_profit_amount = lead._truncate_financial_value(
                (lead.expected_revenue or 0.0) - (lead.purchase_expected_revenue or 0.0)
            )
            lead.expected_profit_untaxed_amount = lead._truncate_financial_value(
                (lead.customer_order_untaxed_amount or 0.0) - (lead.purchase_expected_untaxed_amount or 0.0)
            )

    @api.onchange('x_budget_amount', 'x_budget_currency_id')
    def _onchange_x_budget_currency_id(self):
        for lead in self:
            if not lead.x_budget_currency_id:
                continue
            new_currency = lead.x_budget_currency_id
            previous_currency = (
                lead.x_budget_currency_tracking_id
                or lead._origin.x_budget_currency_id
                or lead.company_currency
                or lead.company_id.currency_id
                or self.env.company.currency_id
            )
            if not previous_currency:
                lead.x_budget_currency_tracking_id = new_currency
                continue
            if previous_currency == new_currency:
                lead.x_budget_currency_tracking_id = new_currency
                continue
            if lead.x_budget_amount in (False, None):
                lead.x_budget_currency_tracking_id = new_currency
                continue

            company = lead.company_id or self.env.company
            conversion_date = fields.Date.context_today(lead)
            lead.x_budget_amount = lead._truncate_financial_value(previous_currency._convert(
                lead.x_budget_amount or 0.0,
                new_currency,
                company,
                conversion_date,
            ))
            lead.x_budget_currency_tracking_id = new_currency


    @api.depends(
        'order_ids.state',
        'order_ids.currency_id',
        'order_ids.amount_total',
        'order_ids.date_order',
        'order_ids.company_id',
        'alternative_product_ids',
        'alternative_product_ids.currency_id',
        'alternative_product_ids.sale_price_unit',
        'alternative_product_ids.product_qty',
        'alternative_product_ids.lead_id.company_id',
    )
    def _compute_sale_data(self):
        super()._compute_sale_data()
        for lead in self:
            lead._sync_expected_revenue_from_sale_orders(log_message=False)
            company = lead.company_id or self.env.company
            company_currency = lead.company_currency or company.currency_id or self.env.company.currency_id
            conversion_date = fields.Date.context_today(lead)

            # CRM smart button (action_view_sale_order) should display VAT-included total.
            sale_orders = lead.order_ids.filtered_domain(lead._get_lead_sale_order_domain())
            lead.sale_amount_total = lead._truncate_financial_value(sum(
                lead._truncate_financial_value((order.currency_id or company_currency)._convert(
                    order.amount_total or 0.0,
                    company_currency,
                    order.company_id or company,
                    order.date_order or conversion_date,
                ))
                for order in sale_orders
            ))

            lead.sale_expected_untaxed_amount = lead._truncate_financial_value(sum(
                lead._truncate_financial_value((line.currency_id or company_currency)._convert(
                    (line.sale_price_unit or 0.0) * (line.product_qty or 0.0),
                    company_currency,
                    company,
                    conversion_date,
                ))
                for line in lead.alternative_product_ids
            ))

    @api.depends(
        'alternative_product_ids',
        'alternative_product_ids.currency_id',
        'alternative_product_ids.price_unit',
        'alternative_product_ids.price_subtotal',
        'alternative_product_ids.product_id',
        'alternative_product_ids.product_qty',
        'alternative_product_ids.has_purchase_snapshot',
        'alternative_product_ids.purchase_price_subtotal_snapshot',
        'alternative_product_ids.purchase_price_total_snapshot',
        'alternative_product_ids.purchase_price_subtotal_display',
        'alternative_product_ids.purchase_price_total_display',
        'alternative_product_ids.rfq_id',
        'alternative_product_ids.rfq_id.order_line',
        'alternative_product_ids.rfq_id.order_line.price_subtotal',
        'alternative_product_ids.rfq_id.order_line.price_total',
        'alternative_product_ids.rfq_id.order_line.product_id',
        'alternative_product_ids.rfq_id.order_line.product_qty',
        'alternative_product_ids.rfq_id.order_line.display_type',
        'partner_id',
        'company_id',
    )
    def _compute_comparison_amounts(self):
        for lead in self:
            company = lead.company_id or self.env.company
            company_currency = lead.company_currency or company.currency_id or self.env.company.currency_id
            untaxed_amount = 0.0
            total_amount = 0.0
            conversion_date = fields.Date.context_today(lead)
            for line in lead.alternative_product_ids:
                source_currency = line.currency_id or company_currency
                untaxed = line.purchase_price_subtotal_display
                line_total = line.purchase_price_total_display
                if untaxed is False or untaxed is None:
                    untaxed = line.price_subtotal or (line.price_unit or 0.0) * (line.product_qty or 0.0)
                if line_total is False or line_total is None:
                    line_total = untaxed

                untaxed_amount += lead._truncate_financial_value(source_currency._convert(
                    untaxed,
                    company_currency,
                    company,
                    conversion_date,
                ))
                total_amount += lead._truncate_financial_value(source_currency._convert(
                    line_total,
                    company_currency,
                    company,
                    conversion_date,
                ))

            lead.comparison_expected_untaxed_amount = lead._truncate_financial_value(untaxed_amount)
            lead.comparison_expected_revenue = lead._truncate_financial_value(total_amount)

    def action_view_rfqs(self):
        """RFQ'ları görüntüle"""
        self.ensure_one()
        action = self.env['ir.actions.act_window']._for_xml_id('purchase.purchase_rfq')
        accessible_rfqs = self.rfq_ids.exists()
        action['domain'] = [('id', 'in', accessible_rfqs.ids)]
        action['context'] = {
            'default_crm_lead_id': self.id,
            'search_default_draft': 1,
        }
        action.pop('res_id', None)
        if len(accessible_rfqs) == 1:
            action['views'] = [(False, 'form')]
            action['res_id'] = accessible_rfqs.id
        return action

    def action_view_purchase_pickings(self):
        """Bu lead ile iliskili tum alim ve teslimat hareketlerini goruntule"""
        self.ensure_one()
        action = self.env['ir.actions.act_window']._for_xml_id('stock.action_picking_tree_all')
        action['domain'] = [
            '|',
            '&', ('purchase_id.crm_lead_id', '=', self.id), ('picking_type_code', '=', 'incoming'),
            '&', ('sale_id.opportunity_id', '=', self.id), ('picking_type_code', '=', 'outgoing'),
        ]
        if len(self.purchase_picking_ids) == 1:
            action['views'] = [(False, 'form')]
            action['res_id'] = self.purchase_picking_ids.id
        return action

    def action_open_currency_rates_popup(self):
        self.ensure_one()
        wizard = self.env['crm.currency.rate.popup'].create({
            'company_id': self.company_id.id or self.env.company.id,
            'as_of_date': fields.Date.context_today(self),
        })
        return {
            'type': 'ir.actions.act_window',
            'name': _('Canlı Kurlar'),
            'res_model': 'crm.currency.rate.popup',
            'view_mode': 'form',
            'res_id': wizard.id,
            'target': 'new',
        }

    def action_request_stage_change(self):
        self.ensure_one()
        action = self.env['ir.actions.act_window']._for_xml_id(
            'coflow_crm_rfq_products_v19.crm_lead_stage_request_wizard_action'
        )
        action['context'] = {
            'default_lead_id': self.id,
            'current_stage_id': self.stage_id.id,
        }
        return action

    def action_request_permission(self):
        """Backward-compatible alias for old button bindings."""
        return self.action_request_stage_change()

    def action_approve_stage_change(self):
        self.ensure_one()
        if not self.requested_stage_id:
            raise UserError(_('Onaylanacak bir a??ama talebi yoktur.'))
        if not self._is_user_allowed_for_stage(self.requested_stage_id):
            raise UserError(_('Bu a??amaya ta????ma yetkiniz yoktur.'))
        # Approve the requested stage change, then auto-move to Supplier (Research).
        self.write({'stage_id': self.requested_stage_id.id})
        target_stage = self._get_stage_by_name('Tedarik?i (Ara?t?rma)')
        if not target_stage:
            raise UserError(_(
                'Hedef a??ama bulunamad??: "Tedarik??i (Ara??t??rma)". L??tfen CRM a??amalar??n?? kontrol edin.'
            ))
        if self.stage_id != target_stage:
            self.write({'stage_id': target_stage.id})
        self.message_post(body=_('A??ama talebi onayland??.'))
        self._clear_stage_request_activities()
        return True

    def _get_stage_by_name(self, name):
        Stage = self.env['crm.stage']
        name_domain = [('name', '=', name)]
        stage = False
        if self.team_id:
            stage = Stage.search(
                name_domain + [('team_ids', 'in', self.team_id.id)],
                limit=1,
                order='sequence, id',
            )
        if not stage:
            stage = Stage.search(
                name_domain + [('team_ids', '=', False)],
                limit=1,
                order='sequence, id',
            )
        if not stage:
            stage = Stage.search(name_domain, limit=1, order='sequence, id')
        return stage

    def action_create_rfq(self):
        """Lead'den yeni RFQ oluştur"""
        self.ensure_one()

        # Yeni RFQ her zaman lead ürün satırlarından başlasın.
        # alternative_product_ids (mukayese/eski RFQ satırları) burada kullanılırsa
        # kullanıcı yeni RFQ açarken yanlışlıkla eski RFQ satırları gelir.
        order_lines = self._prepare_order_lines_from_lead_products()
        if not order_lines and self.alternative_product_ids:
            # Lead ürün satırı yoksa mevcut davranışı tamamen bozmayalım.
            order_lines = self._prepare_order_lines_from_alternative_products()

        return {
            'type': 'ir.actions.act_window',
            'name': _('Yeni RFQ Oluştur'),
            'res_model': 'purchase.order',
            'view_mode': 'form',
            'target': 'current',
            'context': {
                'create': False,
                'skip_vendor_price_from_crm': True,
                'default_crm_lead_id': self.id,
                'default_action_user_id': self.env.user.id,
                'default_origin': self.name,
                'default_sale_terms': self.sale_terms,
                'default_purchase_terms': self.purchase_terms,
                'default_sale_payment_term_id': self.sale_payment_term_id.id,
                'default_sale_delivery_time_days': self.sale_delivery_time_days,
                'default_sale_delivery_method': self.sale_delivery_method,
                'default_sale_delivery_location': self.sale_delivery_location,
                'default_sale_transportation_included': self.sale_transportation_included,
                'default_sale_vat_included': self.sale_vat_included,
                'default_sale_advance_rate': self.sale_advance_rate,
                'default_sale_installation_required': self.sale_installation_required,
                'default_sale_special_order_terms': self.sale_special_order_terms,
                'default_purchase_payment_term_id': self.purchase_payment_term_id.id,
                'default_purchase_delivery_time_days': self.purchase_delivery_time_days,
                'default_purchase_delivery_method': self.purchase_delivery_method,
                'default_purchase_delivery_location': self.purchase_delivery_location,
                'default_purchase_transportation_included': self.purchase_transportation_included,
                'default_purchase_vat_included': self.purchase_vat_included,
                'default_purchase_advance_rate': self.purchase_advance_rate,
                'default_purchase_installation_required': self.purchase_installation_required,
                'default_purchase_special_order_terms': self.purchase_special_order_terms,
                'default_order_line': order_lines,
            },
        }

    def action_create_rfq_from_alternatives(self):
        """Mukayese ürünlerinden satış teklifi oluştur"""
        self.ensure_one()

        if not self.alternative_product_ids:
            raise UserError(_('Mukayese ürünleri eklemeden satış teklifi oluşturamazsınız.'))

        if not self.partner_id:
            raise UserError(_('Satış teklifi oluşturmak için müşteri seçilmelidir.'))

        selected_lines = self.alternative_product_ids.filtered(lambda l: l.is_selected)
        if not selected_lines:
            raise UserError(_('Satış teklifi oluşturmak için en az bir ürün seçmelisiniz.'))

        target_currency = self.env['res.currency'].search([('name', '=', 'EUR')], limit=1)
        if not target_currency:
            raise UserError(_('EUR para birimi bulunamadı.'))

        company = self.company_id or self.env.company
        conversion_date = fields.Date.today()
        pricelist_model = self.env['product.pricelist'].sudo().with_context(active_test=False)
        target_pricelist = pricelist_model.search([
            ('currency_id', '=', target_currency.id),
            '|', ('company_id', '=', company.id), ('company_id', '=', False),
        ], order='company_id desc, id', limit=1) or pricelist_model.search([
            ('currency_id', '=', target_currency.id),
        ], order='company_id desc, id', limit=1)
        if not target_pricelist:
            target_pricelist = pricelist_model.create({
                'name': _('%s Fiyat Listesi (CRM Otomatik)') % (target_currency.name or ''),
                'currency_id': target_currency.id,
                'company_id': company.id,
            })

        converted_order_lines = []
        for line in selected_lines:
            source_amount = line.sale_price_unit or line.price_unit or 0.0
            source_currency = line.currency_id or company.currency_id
            converted_amount = self._convert_amount_for_sales_quote_eur(
                source_amount,
                source_currency=source_currency,
                target_currency=target_currency,
                company=company,
                date=conversion_date,
            )
            converted_amount = self._truncate_financial_value(converted_amount, 3)
            converted_order_lines.append((0, 0, {
                'product_id': line.product_id.id,
                'name': line.name,
                'tsf_description': line.name,
                'product_uom_qty': line.product_qty,
                'product_uom_id': line.product_uom_id.id,
                'line_currency_id': target_currency.id,
                'line_price_unit': converted_amount,
                'price_unit': converted_amount,
                'pricing_base_currency_id': source_currency.id,
                'pricing_base_unit_price': source_amount,
            }))

        sequence_name = self.env['ir.sequence'].next_by_code('sale.order.crm') or '/'

        sale_order = self.env['sale.order'].create({
            'name': sequence_name,
            'partner_id': self.partner_id.id,
            'currency_id': target_currency.id,
            'pricelist_id': target_pricelist.id,
            'origin': self.crm_order_sequence or self.name,
            'opportunity_id': self.id,
            'sale_terms': self.sale_terms,
            'sale_payment_term_id': self.sale_payment_term_id.id,
            'sale_delivery_time_days': self.sale_delivery_time_days,
            'sale_delivery_method': self.sale_delivery_method,
            'sale_delivery_location': self.sale_delivery_location,
            'sale_transportation_included': self.sale_transportation_included,
            'sale_vat_included': self.sale_vat_included,
            'sale_advance_rate': self.sale_advance_rate,
            'sale_installation_required': self.sale_installation_required,
            'sale_special_order_terms': self.sale_special_order_terms,
            'order_line': converted_order_lines,
            'x_requires_manager_approval': True,
            'x_manager_approved': False,
        })

        selected_lines.write({
            'is_selected': False,
            'sale_action_user_id': self.env.user.id,
        })
        for alt_line, sale_line in zip(selected_lines, sale_order.order_line.filtered(lambda l: not l.display_type)):
            alt_line.sale_order_line_id = sale_line.id

        return {
            'type': 'ir.actions.act_window',
            'name': _('Yeni Satış Teklifi'),
            'res_model': 'sale.order',
            'view_mode': 'form',
            'target': 'current',
            'res_id': sale_order.id,
        }

    def action_print_mkf_from_crm(self):
        """CRM kartindan MKF yazdir."""
        self.ensure_one()

        selected_lines_raw = self.alternative_product_ids.filtered(lambda line: line.is_selected)
        missing_rfq_lines = selected_lines_raw.filtered(lambda line: not line.rfq_id)
        for line in missing_rfq_lines:
            rfq = line._find_best_rfq()
            if rfq:
                line.rfq_id = rfq.id

        selected_lines = self.alternative_product_ids.filtered(lambda line: line.is_selected and line.rfq_id)
        selected_rfqs = selected_lines.mapped('rfq_id')
        if not selected_rfqs:
            raise UserError(_('MKF yazdirmak icin Mukayese satirindan en az bir urun secin.'))

        # Use one selected RFQ as report anchor, but allow printing selected items across different RFQs.
        report_rfq = selected_rfqs[0]
        return self._action_print_mkf_report(report_rfq, selected_lines, target_rfq_filter=False)

    def _action_print_mkf_report(self, target_rfq, selected_lines, target_rfq_filter=None):
        self.ensure_one()
        report_rfq = target_rfq or selected_lines[:1].rfq_id or self.rfq_ids[:1]
        if not report_rfq:
            raise UserError(_('MKF yazdirma islemi icin uygun bir RFQ bulunamadi.'))
        report = self.env.ref('coflow_crm_rfq_products_v19.action_report_purchase_order_mkf_custom').with_context(
            mkf_selected_alt_line_ids=selected_lines.ids,
            mkf_target_rfq_id=target_rfq_filter and target_rfq_filter.id or False,
        )
        pdf_content, _ = report._render_qweb_pdf(report.report_name, report_rfq.ids)
        self._save_pdf_as_attachment(
            filename=f"{report_rfq._get_mkf_reference_name() or ('MKF-%s' % report_rfq.id)}.pdf",
            pdf_content=pdf_content,
        )
        return report.report_action(report_rfq)

    def _find_stage_by_names(self, stage_names):
        self.ensure_one()
        if not stage_names:
            return self.env['crm.stage']
        Stage = self.env['crm.stage']
        for stage_name in stage_names:
            if not stage_name:
                continue
            domain = [('name', 'ilike', stage_name)]
            stage = self.env['crm.stage']
            if self.team_id:
                stage = Stage.search(
                    domain + [('team_ids', 'in', self.team_id.id)],
                    order='sequence, id',
                    limit=1,
                )
            if not stage:
                stage = Stage.search(
                    domain + [('team_ids', '=', False)],
                    order='sequence, id',
                    limit=1,
                )
            if not stage:
                stage = Stage.search(domain, order='sequence, id', limit=1)
            if stage:
                return stage
        return self.env['crm.stage']

    def _move_to_manager_approval_stage_on_quote(self):
        for lead in self:
            target_stage = lead._find_manager_approval_stage()
            if target_stage and lead.stage_id != target_stage:
                vals = {'stage_id': target_stage.id}
                # Always store the current lane for deterministic rollback after approval.
                if lead.stage_id:
                    vals.update({
                        'requested_stage_id': lead.stage_id.id,
                        'stage_requester_id': self.env.user.id,
                        'stage_request_date': fields.Datetime.now(),
                    })
                lead.with_context(
                    skip_stage_authorization=True,
                    crm_clean_skip_stage_sync=True,
                ).write(vals)

    def _move_to_sales_quote_stage_on_manager_approval(self):
        for lead in self:
            target_stage = lead._find_stage_by_names([
                'Satış Teklifi Gönderilecek (Satış)',
                'Satis Teklifi Gonderilecek (Satis)',
                'Satış Teklifi Gönderilecek',
                'Satis Teklifi Gonderilecek',
            ])
            if target_stage and lead.stage_id != target_stage:
                # crm_clean_skip_stage_sync=True → _crm_clean_setup_sync_after_stage_change()
                # çalışmaz; yönetici onayı sırasında satış siparişi otomatik onaylanmasın.
                lead.with_context(
                    skip_stage_authorization=True,
                    crm_clean_skip_stage_sync=True,
                ).write({
                    'stage_id': target_stage.id,
                    'requested_stage_id': False,
                    'stage_requester_id': False,
                    'stage_request_date': False,
                })
            elif lead.requested_stage_id:
                lead.with_context(
                    skip_stage_authorization=True,
                    crm_clean_skip_stage_sync=True,
                ).write({
                    'requested_stage_id': False,
                    'stage_requester_id': False,
                    'stage_request_date': False,
                })

    def _find_manager_approval_stage(self):
        self.ensure_one()
        stage = self._find_stage_by_names([
            'Teklif Onay (Yönetici)',
            'Teklif Onay (Yonetici)',
            'Teklif Onay Yönetici',
            'Teklif Onay',
            'Onay (Yönetici)',
            'Onay',
        ])
        if stage:
            return stage

        # Fallback: pick any stage that looks like approval lane.
        Stage = self.env['crm.stage']
        domain = ['|', ('name', 'ilike', 'onay'), ('name', 'ilike', 'yönetici')]
        if self.team_id:
            stage = Stage.search(domain + [('team_ids', 'in', self.team_id.id)], order='sequence, id', limit=1)
            if stage:
                return stage
        stage = Stage.search(domain + [('team_ids', '=', False)], order='sequence, id', limit=1)
        if stage:
            return stage
        return Stage.search(domain, order='sequence, id', limit=1)

    def _find_sales_quote_stage(self):
        self.ensure_one()
        stage = self._find_stage_by_names([
            'Teklif Hazırla (Satış)',
            'Teklif Hazirla (Satis)',
            'Teklif Hazırla Satış',
            'Teklif Hazirla Satis',
            'Teklif Hazırla',
            'Teklif Hazirla',
        ])
        if stage:
            return stage

        Stage = self.env['crm.stage']
        # Last-resort fallback: any stage that looks like "teklif hazirla".
        domain = ['|', ('name', 'ilike', 'teklif haz'), ('name', 'ilike', 'hazirla')]
        if self.team_id:
            stage = Stage.search(domain + [('team_ids', 'in', self.team_id.id)], order='sequence, id', limit=1)
            if stage:
                return stage
        stage = Stage.search(domain + [('team_ids', '=', False)], order='sequence, id', limit=1)
        if stage:
            return stage
        return Stage.search(domain, order='sequence, id', limit=1)


    def _find_supplier_research_stage(self):
        self.ensure_one()
        stage = self._find_stage_by_names([
            'Tedarikçi (Araştırma)',
            'Tedarikci (Arastirma)',
            'Tedarikçi Arastirma',
            'Tedarikci Arastirma',
        ])
        if stage:
            return stage

        Stage = self.env['crm.stage']
        domain = ['|', ('name', 'ilike', 'tedarik'), ('name', 'ilike', 'araşt')]
        if self.team_id:
            stage = Stage.search(domain + [('team_ids', 'in', self.team_id.id)], order='sequence, id', limit=1)
            if stage:
                return stage
        stage = Stage.search(domain + [('team_ids', '=', False)], order='sequence, id', limit=1)
        if stage:
            return stage
        return Stage.search(domain, order='sequence, id', limit=1)

    def _prepare_order_lines_from_lead_products(self, exclude_product_ids=None):
        order_lines = []
        exclude_product_ids = exclude_product_ids or set()
        for product_line in self.product_ids:
            if product_line.product_id.id in exclude_product_ids:
                continue
            order_lines.append((0, 0, {
                'product_id': product_line.product_id.id,
                'name': product_line.name,
                'product_qty': product_line.product_qty,
                'product_uom_id': (
                    product_line.product_uom_id.id
                    if product_line.product_uom_id
                    else product_line.product_id.uom_id.id
                ),
                'price_unit': 0.0,  # Will be filled by vendor
                'technical_price_unit': -1.0,
                'tax_ids': [(6, 0, [])],
                'date_planned': False,
            }))
        return order_lines

    def _prepare_order_lines_from_alternative_products(self, lines=None):
        order_lines = []
        lines = lines or self.alternative_product_ids
        for line in lines:
            order_lines.append((0, 0, {
                'product_id': line.product_id.id,
                'name': line.name,
                'product_qty': line.product_qty,
                'product_uom_id': (
                    line.product_uom_id.id
                    if line.product_uom_id
                    else line.product_id.uom_id.id
                ),
                'price_unit': 0.0,
                'technical_price_unit': -1.0,
                'tax_ids': [(6, 0, [])],
                'date_planned': False,
            }))
        return order_lines

    def write(self, vals):
        if not self.env.context.get('skip_stage_authorization') and 'stage_id' in vals and vals.get('stage_id'):
            target_stage = self.env['crm.stage'].browse(vals['stage_id'])
            if not self._is_user_allowed_for_stage(target_stage):
                raise UserError(_('Bu aşamaya taşıma yetkiniz yoktur.'))
            vals = dict(vals)
            vals.update({
                'requested_stage_id': False,
                'stage_requester_id': False,
                'stage_request_date': False,
            })
        res = super().write(vals)
        changed_sale_term_fields = [
            field_name for field_name in self._SALE_TERMS_CROSS_SYNC_FIELDS if field_name in vals
        ]
        if changed_sale_term_fields and not self.env.context.get('skip_sale_terms_cross_sync'):
            for lead in self:
                lead_sudo = lead.sudo()
                sync_vals = {}
                for field_name in changed_sale_term_fields:
                    field = lead_sudo._fields[field_name]
                    value = lead_sudo[field_name]
                    sync_vals[field_name] = value.id if field.type == 'many2one' else value

                related_sale_orders = lead_sudo.order_ids.filtered(
                    lambda order: any(order[field_name] != lead_sudo[field_name] for field_name in changed_sale_term_fields)
                )
                if related_sale_orders:
                    related_sale_orders.with_context(skip_sale_terms_cross_sync=True).write(sync_vals)
                related_purchase_orders = lead_sudo.rfq_ids.filtered(
                    lambda order: any(order[field_name] != lead_sudo[field_name] for field_name in changed_sale_term_fields)
                )
                if related_purchase_orders:
                    related_purchase_orders.with_context(skip_sale_terms_cross_sync=True).write(sync_vals)
        return res

    def _is_user_allowed_for_stage(self, stage):
        if not stage:
            return True
        if not stage.allowed_user_ids and not stage.allowed_group_ids:
            return True
        user = self.env.user
        if stage.allowed_user_ids and user in stage.allowed_user_ids:
            return True
        if stage.allowed_group_ids and any(group in stage.allowed_group_ids for group in user.groups_id):
            return True
        return False

    def _clear_stage_request_activities(self):
        activities = self.env['mail.activity'].search([
            ('res_model', '=', self._name),
            ('res_id', 'in', self.ids),
            ('summary', '=', _('Aşama değişiklik talebi')),
        ])
        if activities:
            activities.action_feedback(_('Aşama talebi onaylandı.'))

    def _prepare_sale_order_lines_from_alternative_products(self, lines):
        order_lines = []
        for line in lines:
            margin_multiplier = 1 + (line.margin_rate or 0.0)
            sale_price_unit = line.sale_price_unit or (line.price_unit * margin_multiplier)
            order_lines.append((0, 0, {
                'product_id': line.product_id.id,
                'name': line.name,
                'tsf_description': line.name,
                'product_uom_qty': line.product_qty,
                'product_uom_id': line.product_uom_id.id,
                'line_currency_id': line.currency_id.id,
                'line_price_unit': sale_price_unit,
                'price_unit': sale_price_unit,
            }))
        return order_lines

    def _lock_for_crm_doc_sequence(self):
        if not self.ids:
            return
        # Serialize CRM-based document numbering per CRM lead.
        self.env.cr.execute(
            "SELECT id FROM crm_lead WHERE id IN %s FOR UPDATE",
            [tuple(self.ids)],
        )

    def _get_crm_code_for_documents(self):
        self.ensure_one()
        code = self.crm_order_sequence or self.name
        if not code:
            return False
        return code[3:] if code.startswith('CRM') else code

    def _ensure_crm_lead_sequence_range(self, target_date=None):
        seq = self.env.ref('coflow_crm_rfq_products_v19.seq_crm_lead_order', raise_if_not_found=False)
        if not seq or not seq.use_date_range:
            return
        date = target_date or fields.Date.context_today(self)
        range_domain = [
            ('sequence_id', '=', seq.id),
            ('date_from', '<=', date),
            ('date_to', '>=', date),
        ]
        if self.env['ir.sequence.date_range'].search_count(range_domain):
            return
        self.env['ir.sequence.date_range'].create({
            'sequence_id': seq.id,
            'date_from': date,
            'date_to': date,
            'number_next': 1,
        })

    def _cron_ensure_crm_lead_sequence_range(self):
        self._ensure_crm_lead_sequence_range()

    def _get_next_crm_doc_suffix(self, doc_prefix, model_name, lead_field):
        self.ensure_one()
        crm_code = self._get_crm_code_for_documents()
        if not crm_code:
            return 1
        prefix = f"{doc_prefix}{crm_code}-"
        records = self.env[model_name].sudo().with_context(active_test=False).search([
            (lead_field, '=', self.id),
            ('name', 'like', f"{prefix}%"),
        ])
        max_suffix = 0
        for name in records.mapped('name'):
            if not name or not name.startswith(prefix):
                continue
            suffix_str = name[len(prefix):]
            if suffix_str.isdigit():
                max_suffix = max(max_suffix, int(suffix_str))
        return max_suffix + 1

    def _save_pdf_as_attachment(self, filename, pdf_content):
        self.ensure_one()
        if not filename or not pdf_content:
            return self.env['ir.attachment']

        attachment_model = self.env['ir.attachment'].sudo()
        existing = attachment_model.search([
            ('res_model', '=', self._name),
            ('res_id', '=', self.id),
            ('name', '=', filename),
            ('mimetype', '=', 'application/pdf'),
        ], limit=1)
        values = {
            'name': filename,
            'type': 'binary',
            'datas': base64.b64encode(pdf_content),
            'res_model': self._name,
            'res_id': self.id,
            'mimetype': 'application/pdf',
        }
        if existing:
            existing.write(values)
            return existing
        return attachment_model.create(values)

    def action_print_general_pdf(self):
        self.ensure_one()
        report = self.env.ref('coflow_crm_rfq_products_v19.action_report_crm_lead_general')
        pdf_content, _ = report._render_qweb_pdf(report.report_name, self.ids)
        self._save_pdf_as_attachment(
            filename=f"CRM - {self.name or self.id}.pdf",
            pdf_content=pdf_content,
        )
        return report.report_action(self)

    def action_open_rfq_comparison(self):
        self.ensure_one()
        all_rfq_ids = self.sudo().rfq_ids.ids
        accessible_rfqs = self.env['purchase.order'].search([
            ('id', 'in', all_rfq_ids),
            ('state', '!=', 'cancel'),
        ])
        if all_rfq_ids and not accessible_rfqs:
            raise UserError(_(
                'Bu CRM kartina bagli RFQ kayitlari bulundu ancak mevcut kullanici bu kayitlara erisemiyor. '
                'Lutfen sirket erisimlerini ve satin alma kayit yetkilerini kontrol edin.'
            ))

        order_lines = self.env['purchase.order.line'].search([
            ('order_id', 'in', accessible_rfqs.ids),
            ('display_type', '=', False),
            ('state', '!=', 'cancel'),
        ])
        order_lines = order_lines.filtered(lambda line: line.order_id.exists())
        if not order_lines:
            raise UserError(_('Bu CRM kartina bagli RFQ urun satiri bulunamadi.'))

        view_id = self.env.ref(
            'coflow_crm_rfq_products_v19.purchase_order_line_compare_tree_try'
        ).id
        search_view_id = self.env.ref(
            'coflow_crm_rfq_products_v19.purchase_order_line_compare_search_crm'
        ).id
        return {
            'name': _('CRM Mukayese'),
            'type': 'ir.actions.act_window',
            'view_mode': 'list',
            'res_model': 'purchase.order.line',
            'views': [(view_id, 'list')],
            'search_view_id': [search_view_id, 'search'],
            'domain': [('id', 'in', order_lines.ids)],
            'context': dict(
                self.env.context,
                search_default_groupby_product=True,
                crm_lead_id=self.id,
            ),
        }
