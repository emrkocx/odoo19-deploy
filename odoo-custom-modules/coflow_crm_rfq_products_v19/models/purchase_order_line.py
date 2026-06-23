# -*- coding: utf-8 -*-
from decimal import Decimal, InvalidOperation, ROUND_DOWN

from odoo import _, api, fields, models
from odoo.exceptions import UserError
from odoo.tools import float_round, get_lang
from odoo.tools.float_utils import float_compare


class PurchaseOrderLine(models.Model):
    _inherit = 'purchase.order.line'

    _accountable_required_fields = models.Constraint(
        'CHECK(display_type IS NOT NULL OR is_downpayment OR (product_id IS NOT NULL AND product_uom_id IS NOT NULL))',
        'Missing required fields on accountable purchase order line.',
    )

    RFQ_DISPLAY_PRECISION_DIGITS = 3

    def _truncate_rfq_precision(self, value, digits=None):
        digits = self.RFQ_DISPLAY_PRECISION_DIGITS if digits is None else digits
        if value in (False, None):
            return 0.0
        try:
            quant = Decimal("1").scaleb(-int(digits))
            return float(Decimal(str(value)).quantize(quant, rounding=ROUND_DOWN))
        except (InvalidOperation, TypeError, ValueError):
            return float(value or 0.0)

    ttf_description = fields.Text(
        string='Açıklama',
        compute='_compute_ttf_description',
        inverse='_inverse_ttf_description',
        readonly=False,
    )
    product_code_name = fields.Char(
        string='Ürün',
        compute='_compute_product_code_name',
        store=True,
    )
    ttf_description_manual = fields.Boolean(
        string='Açıklama Manuel',
        default=False,
        copy=False,
    )
    ttf_description_manual_value = fields.Text(
        string='Manuel Açıklama Değeri',
        copy=False,
    )
    line_currency_id = fields.Many2one(
        comodel_name='res.currency',
        string='Satır Para Birimi',
    )
    line_price_unit = fields.Monetary(
        string='Birim Fiyat',
        currency_field='line_currency_id',
    )
    original_currency_id = fields.Many2one(
        comodel_name='res.currency',
        string=_('Orijinal Para Birimi'),
        copy=False,
    )
    original_price_unit = fields.Monetary(
        string=_('Orijinal Birim Fiyat'),
        currency_field='original_currency_id',
        copy=False,
    )
    line_price_subtotal = fields.Monetary(
        string='Ara Toplam',
        currency_field='line_currency_id',
        compute='_compute_line_price_subtotal',
        store=True,
    )
    line_price_total = fields.Monetary(
        string='KDV Dahil Toplam',
        currency_field='line_currency_id',
        compute='_compute_line_price_total',
        store=True,
    )
    company_currency_id = fields.Many2one(
        comodel_name='res.currency',
        related='company_id.currency_id',
        string='Şirket Para Birimi',
        store=True,
        readonly=True,
    )
    line_price_unit_try = fields.Monetary(
        string='Birim Fiyat (TL)',
        currency_field='tl_currency_id',
        compute='_compute_line_price_try_values',
        store=False,
    )
    line_price_subtotal_try = fields.Monetary(
        string='Tutar (TL)',
        currency_field='tl_currency_id',
        compute='_compute_line_price_try_values',
        store=False,
    )
    tl_currency_id = fields.Many2one(
        comodel_name='res.currency',
        string='TL Para Birimi',
        compute='_compute_tl_currency_id',
    )
    tl_karsiligi = fields.Monetary(
        string='TL Karşılığı',
        currency_field='tl_currency_id',
        compute='_compute_tl_karsiligi',
        readonly=True,
        store=True,
        copy=False,
    )
    discounted_tl_karsiligi = fields.Monetary(
        string='İndirimli Birim Fiyat TL Karşılığı',
        currency_field='tl_currency_id',
        compute='_compute_discounted_tl_karsiligi',
        readonly=True,
        store=True,
        copy=False,
    )
    line_net_subtotal_try = fields.Monetary(
        string='KDV Hariç Net Toplam (TL)',
        currency_field='tl_currency_id',
        compute='_compute_line_net_subtotal_try',
        readonly=True,
        store=False,
    )
    crm_alt_selected = fields.Boolean(
        string=_('CRM Seçili'),
        compute="_compute_crm_alt_selected",
        search="_search_crm_alt_selected",
    )
    crm_alt_selected_state = fields.Boolean(
        string=_('CRM Seçili Durumu'),
        default=False,
        copy=False,
    )
    crm_sale_confirmed_state = fields.Boolean(
        string=_('Satış Siparişi Oluştu'),
        compute='_compute_crm_sale_confirmed_state',
    )
    preselection_state = fields.Boolean(
        string=_('Ön Seçim'),
        default=False,
        copy=False,
    )
    price_unit_product_uom_stored = fields.Float(
        string=_('Birim Fiyat'),
        digits="Product Price",
        compute="_compute_price_unit_product_uom_stored",
        store=True,
    )
    price_unit_product_uom_try = fields.Monetary(
        string=_('Birim Fiyat (TL)'),
        currency_field='tl_currency_id',
        compute='_compute_price_unit_product_uom_try',
        store=True,
    )
    price_unit_try = fields.Monetary(
        string='Birim Fiyat (TL)',
        currency_field='tl_currency_id',
        compute='_compute_compare_amounts_try',
        store=True,
    )
    price_subtotal_try = fields.Monetary(
        string='Ara Toplam (TL)',
        currency_field='tl_currency_id',
        compute='_compute_compare_amounts_try',
        store=True,
    )
    price_total_try = fields.Monetary(
        string='Toplam (TL)',
        currency_field='tl_currency_id',
        compute='_compute_compare_amounts_try',
        store=True,
    )
    product_qty = fields.Float(
        aggregator=False,
    )
    delivery_time_days = fields.Integer(
        string='Teslim Süresi (Gün)',
        related='order_id.purchase_delivery_time_days',
        readonly=True,
        store=False,
        aggregator=False,
    )
    effective_tax_rate = fields.Float(
        string='Efektif Vergi Oranı',
        compute='_compute_effective_tax_rate',
        digits=(16, 2),
    )

    @api.depends('product_qty', 'product_uom_id', 'company_id', 'order_id.partner_id')
    def _compute_price_unit_and_date_planned_and_name(self):
        for line in self:
            if (
                not line.product_id
                or line.invoice_lines
                or not line.company_id
                or self.env.context.get('skip_uom_conversion')
                or (line.technical_price_unit != line.price_unit)
            ):
                continue
            params = line._get_select_sellers_params()

            # Keep Expected Arrival empty unless the user sets it manually.
            # The standard purchase behavior auto-fills it from vendor delay/today.

            if not line.selected_seller_id:
                unavailable_seller = line.product_id.seller_ids.filtered(
                    lambda s: s.partner_id == line.order_id.partner_id
                )
                if not unavailable_seller and line.price_unit and line.product_uom_id == line._origin.product_uom_id:
                    continue
                line.discount = 0
                po_line_uom = line.product_uom_id or line.product_id.uom_id
                price_unit = line.env['account.tax']._fix_tax_included_price_company(
                    line.product_id.uom_id._compute_price(line.product_id.standard_price, po_line_uom),
                    line.product_id.supplier_taxes_id,
                    line.tax_ids,
                    line.company_id,
                )
                price_unit = line.product_id.cost_currency_id._convert(
                    price_unit,
                    line.currency_id,
                    line.company_id,
                    line.date_order or fields.Date.context_today(line),
                    False,
                )
                line.price_unit = line.technical_price_unit = float_round(
                    price_unit,
                    precision_digits=max(
                        line.currency_id.decimal_places,
                        self.env['decimal.precision'].precision_get('Product Price'),
                    ),
                )

            elif line.selected_seller_id:
                price_unit = line.env['account.tax']._fix_tax_included_price_company(
                    line.selected_seller_id.price,
                    line.product_id.supplier_taxes_id,
                    line.tax_ids,
                    line.company_id,
                ) if line.selected_seller_id else 0.0
                price_unit = line.selected_seller_id.currency_id._convert(
                    price_unit,
                    line.currency_id,
                    line.company_id,
                    line.date_order or fields.Date.context_today(line),
                    False,
                )
                price_unit = float_round(
                    price_unit,
                    precision_digits=max(
                        line.currency_id.decimal_places,
                        self.env['decimal.precision'].precision_get('Product Price'),
                    ),
                )
                line.price_unit = line.technical_price_unit = line.selected_seller_id.product_uom_id._compute_price(
                    price_unit,
                    line.product_uom_id,
                )
                line.discount = line.selected_seller_id.discount or 0.0

            default_names = []
            vendors = line.product_id._prepare_sellers(params=params)
            product_ctx = {'seller_id': None, 'partner_id': None, 'lang': get_lang(line.env, line.partner_id.lang).code}
            default_names.append(line._get_product_purchase_description(line.product_id.with_context(product_ctx)))
            for vendor in vendors:
                product_ctx = {'seller_id': vendor.id, 'lang': get_lang(line.env, line.partner_id.lang).code}
                default_names.append(line._get_product_purchase_description(line.product_id.with_context(product_ctx)))
            if not line.name or line.name in default_names:
                product_ctx = {'seller_id': line.selected_seller_id.id, 'lang': get_lang(line.env, line.partner_id.lang).code}
                line.name = line._get_product_purchase_description(line.product_id.with_context(product_ctx))

    def _create_or_update_picking(self):
        eligible_lines = self.filtered(
            lambda line: line in line.order_id._get_receipt_creation_lines()
        )
        if eligible_lines:
            return super(PurchaseOrderLine, eligible_lines)._create_or_update_picking()
        return None

    def _get_effective_tax_ids(self):
        self.ensure_one()
        taxes = self.tax_ids
        if taxes:
            return taxes
        return self.order_id.company_id.account_purchase_tax_id

    def _get_effective_tax_details(self, currency=None, unit_price=None):
        self.ensure_one()
        source_currency = currency or self.line_currency_id or self.order_id.currency_id or self.company_currency_id
        price = unit_price if unit_price is not None else (
            self.line_price_unit if self.line_price_unit not in (False, None) else self.price_unit
        )
        price = (price or 0.0) * (1.0 - ((self.discount or 0.0) / 100.0))
        quantity = self.product_qty or 0.0
        taxes = self._get_effective_tax_ids()
        if not taxes:
            total = (price or 0.0) * quantity
            return {
                'total_excluded': total,
                'total_included': total,
            }
        return taxes.compute_all(
            price or 0.0,
            currency=source_currency,
            quantity=quantity,
            product=self.product_id,
            partner=self.order_id.partner_id,
        )

    def _prepare_base_line_for_taxes_computation(self):
        self.ensure_one()
        company = self.order_id.company_id or self.env.company
        return self.env['account.tax']._prepare_base_line_for_taxes_computation(
            self,
            tax_ids=self._get_effective_tax_ids(),
            quantity=self.product_qty,
            partner_id=self.order_id.partner_id,
            currency_id=self.order_id.currency_id or company.currency_id,
            rate=self.order_id.currency_rate,
            name=self.name,
        )

    @api.depends('tax_ids', 'order_id.company_id', 'order_id.company_id.account_purchase_tax_id')
    def _compute_effective_tax_rate(self):
        for line in self:
            taxes = line._get_effective_tax_ids().filtered(
                lambda tax: tax.amount_type in ('percent', 'division')
            )
            line.effective_tax_rate = sum(taxes.mapped('amount')) if taxes else 0.0

    def _match_alt_line_by_legacy_key(self, alt_lines):
        self.ensure_one()
        precision_rounding = self.product_uom_id.rounding or self.product_id.uom_id.rounding or 0.01
        return alt_lines.filtered(
            lambda alt: float_compare(
                alt.product_qty or 0.0,
                self.product_qty or 0.0,
                precision_rounding=precision_rounding,
            ) == 0
        )[:1]

    def _build_ttf_description(self):
        self.ensure_one()
        if not self.product_id:
            return ''
        variant_details = self.product_id._get_variant_description_text()
        purchase_description = (
            self.product_id.description_purchase
            or self.product_id.product_tmpl_id.description_purchase
            or ''
        )
        return '\n'.join(part for part in [variant_details, purchase_description] if part)

    @api.depends('product_id', 'product_id.name', 'product_id.default_code')
    def _compute_product_code_name(self):
        for line in self:
            product = line.product_id
            if not product:
                line.product_code_name = ''
                continue
            code = (product.default_code or '').strip()
            line.product_code_name = f'[{code}] {product.name}' if code else (product.name or '')

    @api.depends(
        'product_id',
        'product_id.product_template_variant_value_ids',
        'product_id.product_template_attribute_value_ids',
        'product_template_attribute_value_ids',
        'product_id.product_tmpl_id.attribute_line_ids.attribute_id',
        'product_id.product_tmpl_id.attribute_line_ids.value_ids',
        'product_id.description_purchase',
        'product_id.product_tmpl_id.description_purchase',
        'ttf_description_manual',
        'ttf_description_manual_value',
    )
    def _compute_ttf_description(self):
        for line in self:
            if line.ttf_description_manual:
                line.ttf_description = line.ttf_description_manual_value or ''
            else:
                line.ttf_description = line._build_ttf_description()

    def _inverse_ttf_description(self):
        for line in self:
            default_description = line._build_ttf_description()
            line.ttf_description_manual = bool(line.ttf_description and line.ttf_description != default_description)
            line.ttf_description_manual_value = line.ttf_description if line.ttf_description_manual else False

    @api.depends(
        'line_price_unit',
        'line_currency_id',
        'price_unit',
        'price_subtotal',
        'price_total',
        'discount',
        'order_id.currency_id',
        'order_id.date_order',
        'order_id.company_id',
        'company_currency_id',
        'tl_currency_id',
    )
    def _compute_compare_amounts_try(self):
        for line in self:
            source_currency = line.line_currency_id or line.order_id.currency_id
            target_currency = line.tl_currency_id or line.company_currency_id or line.order_id.company_id.currency_id
            company = line.order_id.company_id or line.company_id or self.env.company
            conversion_date = line._get_historical_rate_date()
            if not source_currency or not target_currency:
                line.price_unit_try = 0.0
                line.price_subtotal_try = 0.0
                line.price_total_try = 0.0
                continue
            tax_details = line._get_effective_tax_details(
                currency=source_currency,
                unit_price=line.line_price_unit if line.line_price_unit not in (False, None) else line.price_unit,
            )
            base_unit_price = line.line_price_unit if line.line_price_unit not in (False, None) else (line.price_unit or 0.0)
            discount_factor = 1.0 - ((line.discount or 0.0) / 100.0)
            discounted_unit_price = line._truncate_rfq_precision(
                (base_unit_price or 0.0) * discount_factor,
                digits=self.RFQ_DISPLAY_PRECISION_DIGITS,
            )
            price_unit_try = line._convert_currency_amount(
                discounted_unit_price,
                source_currency=source_currency,
                target_currency=target_currency,
                company=company,
                date=conversion_date,
            )
            price_subtotal_try = line._convert_currency_amount(
                tax_details['total_excluded'] or 0.0,
                source_currency=source_currency,
                target_currency=target_currency,
                company=company,
                date=conversion_date,
            )
            price_total_try = line._convert_currency_amount(
                tax_details['total_included'] or 0.0,
                source_currency=source_currency,
                target_currency=target_currency,
                company=company,
                date=conversion_date,
            )
            line.price_unit_try = line._truncate_rfq_precision(
                price_unit_try,
                digits=self.RFQ_DISPLAY_PRECISION_DIGITS,
            )
            line.price_subtotal_try = line._truncate_rfq_precision(
                price_subtotal_try,
                digits=self.RFQ_DISPLAY_PRECISION_DIGITS,
            )
            if abs(line.effective_tax_rate or 0.0) < 1e-9:
                line.price_total_try = line.price_subtotal_try
            else:
                line.price_total_try = line._truncate_rfq_precision(
                    price_total_try,
                    digits=self.RFQ_DISPLAY_PRECISION_DIGITS,
                )

    @api.depends("order_id.crm_lead_id", "order_id.partner_id", "product_id", "product_qty", "product_uom_id")
    def _compute_crm_alt_selected(self):
        for line in self:
            line.crm_alt_selected = False

        lines = self.filtered(lambda l: l.order_id.crm_lead_id and l.product_id)
        if not lines:
            return

        lead_ids = lines.mapped("order_id.crm_lead_id").ids
        order_ids = lines.mapped("order_id").ids
        product_ids = lines.mapped("product_id").ids
        partner_ids = lines.mapped("order_id.partner_id").ids
        alt_lines = self.env["crm.lead.alternative.product"].search([
            ("lead_id", "in", lead_ids),
            ("rfq_id", "in", order_ids),
            ("product_id", "in", product_ids),
            ("partner_id", "in", partner_ids + [False]),
            ("is_selected", "=", True),
        ])
        selected_line_ids = set(alt_lines.mapped("purchase_order_line_id").ids)
        selected_keys = {
            (alt.rfq_id.id, alt.product_id.id, alt.partner_id.id or False, alt.product_qty, alt.product_uom_id.id or False)
            for alt in alt_lines.filtered(lambda a: not a.purchase_order_line_id)
        }
        for line in lines:
            key = (
                line.order_id.id,
                line.product_id.id,
                line.order_id.partner_id.id or False,
                line.product_qty,
                line.product_uom_id.id or False,
            )
            line.crm_alt_selected = (line.id in selected_line_ids) or (key in selected_keys)

    def _search_crm_alt_selected(self, operator, value):
        if operator not in ('=', '!=') or value not in (True, False):
            raise UserError(_("CRM Seçili alanı sadece doğru/yanlış filtresi ile aranabilir."))

        alt_lines = self.env["crm.lead.alternative.product"].search([
            ("purchase_order_line_id", "!=", False),
            ("is_selected", "=", True),
        ])
        selected_line_ids = alt_lines.mapped("purchase_order_line_id").ids
        positive = [("id", "in", selected_line_ids)] if selected_line_ids else [("id", "=", 0)]
        negative = [("id", "not in", selected_line_ids)] if selected_line_ids else []

        wants_selected = (operator == '=' and value) or (operator == '!=' and not value)
        return positive if wants_selected else negative

    @api.depends('order_id.crm_lead_id', 'order_id.crm_lead_id.order_ids.state')
    def _compute_crm_sale_confirmed_state(self):
        for line in self:
            line.crm_sale_confirmed_state = line._has_confirmed_sale_from_line()

    def _get_related_crm_alt_lines(self):
        self.ensure_one()
        lead = self.order_id.crm_lead_id
        if not lead or not self.product_id:
            return self.env['crm.lead.alternative.product']

        partner_id = self.order_id.partner_id.id if self.order_id.partner_id else False
        alt_model = self.env['crm.lead.alternative.product']
        alt_lines = alt_model.search([
            ('purchase_order_line_id', '=', self.id),
            ('is_from_sales_transfer', '=', True),
        ])
        if alt_lines:
            return alt_lines

        legacy_alt_lines = alt_model.search([
            ('lead_id', '=', lead.id),
            ('rfq_id', '=', self.order_id.id),
            ('product_id', '=', self.product_id.id),
            ('partner_id', '=', partner_id),
            ('purchase_order_line_id', '=', False),
            ('is_from_sales_transfer', '=', True),
        ])
        return self._match_alt_line_by_legacy_key(legacy_alt_lines)

    def _sale_line_matches_alt_line(self, sale_line, alt_line):
        self.ensure_one()
        if not sale_line or sale_line.display_type or sale_line.order_id.state != 'sale':
            return False
        if sale_line.product_id != alt_line.product_id:
            return False

        qty_rounding = sale_line.product_uom_id.rounding or alt_line.product_uom_id.rounding or 0.01
        if float_compare(
            sale_line.product_uom_qty or 0.0,
            alt_line.product_qty or 0.0,
            precision_rounding=qty_rounding,
        ) != 0:
            return False
        if alt_line.sale_order_line_id == sale_line:
            return True

        source_currency = sale_line.pricing_base_currency_id or sale_line.order_id.currency_id
        target_currency = alt_line.currency_id or source_currency
        source_amount = sale_line.pricing_base_unit_price
        if source_amount in (False, None):
            source_amount = sale_line.line_price_unit or sale_line.price_unit or 0.0
        company = sale_line.order_id.company_id or self.env.company
        date = sale_line.order_id.date_order or fields.Date.context_today(sale_line)
        converted_amount = source_amount or 0.0
        if source_currency and target_currency and source_currency != target_currency:
            converted_amount = source_currency._convert(
                source_amount or 0.0,
                target_currency,
                company,
                date,
            )
        price_rounding = 10 ** (-self.RFQ_DISPLAY_PRECISION_DIGITS)
        alt_amount = alt_line.sale_price_unit or alt_line.price_unit or 0.0
        return float_compare(
            converted_amount,
            alt_amount,
            precision_rounding=price_rounding,
        ) == 0

    def _has_confirmed_sale_from_line(self):
        self.ensure_one()
        alt_lines = self._get_related_crm_alt_lines()
        if not alt_lines:
            return False

        for alt_line in alt_lines:
            sale_line = alt_line.sale_order_line_id
            if (
                sale_line
                and sale_line.order_id.state == 'sale'
                and sale_line.product_id == alt_line.product_id
                and float_compare(
                    sale_line.product_uom_qty or 0.0,
                    alt_line.product_qty or 0.0,
                    precision_rounding=sale_line.product_uom_id.rounding or alt_line.product_uom_id.rounding or 0.01,
                ) == 0
            ):
                return True
            if sale_line and self._sale_line_matches_alt_line(sale_line, alt_line):
                return True

            fallback_sale_lines = alt_line.lead_id.order_ids.filtered(
                lambda order: order.state == 'sale'
            ).mapped('order_line').filtered(
                lambda sale_order_line: self._sale_line_matches_alt_line(sale_order_line, alt_line)
            )
            if fallback_sale_lines:
                alt_line.sale_order_line_id = fallback_sale_lines[0].id
                return True
        return False

    @api.depends("display_type", "price_unit", "product_uom_id", "product_id")
    def _compute_price_unit_product_uom_stored(self):
        for line in self:
            if line.display_type or not line.product_uom_id or not line.product_id:
                line.price_unit_product_uom_stored = 0.0
                continue
            line.price_unit_product_uom_stored = line.product_uom_id._compute_price(
                line.price_unit, line.product_id.uom_id
            )

    @api.depends(
        'price_unit_product_uom_stored',
        'order_id.currency_id',
        'order_id.date_order',
        'order_id.company_id',
        'company_currency_id',
        'tl_currency_id',
    )
    def _compute_price_unit_product_uom_try(self):
        for line in self:
            order_currency = line.order_id.currency_id
            target_currency = line.tl_currency_id or line.company_currency_id or line.order_id.company_id.currency_id
            company = line.order_id.company_id or line.company_id or self.env.company
            conversion_date = line.order_id.date_order or fields.Date.context_today(line)
            if not order_currency or not target_currency:
                line.price_unit_product_uom_try = 0.0
                continue
            line.price_unit_product_uom_try = line._convert_currency_amount(
                line.price_unit_product_uom_stored or 0.0,
                source_currency=order_currency,
                target_currency=target_currency,
                company=company,
                date=conversion_date,
            )

    @api.depends(
        'line_price_unit',
        'price_unit',
        'discount',
        'price_subtotal',
        'line_currency_id',
        'product_qty',
        'order_id.date_order',
        'order_id.company_id',
        'company_currency_id',
        'tl_currency_id',
    )
    def _compute_line_price_try_values(self):
        for line in self:
            target_currency = line.tl_currency_id or line.company_currency_id
            source_currency = line.line_currency_id or line.order_id.currency_id
            if not source_currency or not target_currency:
                line.line_price_unit_try = 0.0
                line.line_price_subtotal_try = 0.0
                continue

            amount = line.line_price_unit or 0.0
            conversion_date = line.order_id.date_order or fields.Date.context_today(line)
            tax_details = line._get_effective_tax_details(
                currency=source_currency,
                unit_price=amount,
            )

            if source_currency == target_currency:
                unit_rate_try = 1.0
            else:
                # Birim Fiyat (TL): 1 birim yabancı para -> TL kuru
                unit_rate_try = line._convert_line_amount_to_company_currency(
                    1.0,
                    date=conversion_date,
                    target_currency=target_currency,
                    source_currency=source_currency,
                )

            # Keep unit exchange display and round with Odoo currency precision.
            line.line_price_unit_try = line._truncate_rfq_precision(
                unit_rate_try,
                digits=self.RFQ_DISPLAY_PRECISION_DIGITS,
            )
            subtotal_try = line._convert_currency_amount(
                tax_details['total_excluded'] or 0.0,
                source_currency=source_currency,
                target_currency=target_currency,
                company=(line.order_id.company_id or line.company_id or self.env.company),
                date=conversion_date,
            )
            line.line_price_subtotal_try = line._truncate_rfq_precision(
                subtotal_try,
                digits=self.RFQ_DISPLAY_PRECISION_DIGITS,
            )

    @api.depends('price_subtotal', 'discount', 'line_price_unit', 'price_unit', 'line_currency_id', 'product_qty')
    def _compute_line_price_subtotal(self):
        for line in self:
            source_currency = line.line_currency_id or line.order_id.currency_id or line.company_currency_id
            if not source_currency:
                line.line_price_subtotal = 0.0
                continue
            line.line_price_subtotal = line._get_effective_tax_details(
                currency=source_currency,
                unit_price=line.line_price_unit if line.line_price_unit not in (False, None) else line.price_unit,
            )['total_excluded'] or 0.0

    @api.depends('price_total', 'discount', 'line_price_unit', 'price_unit', 'line_currency_id', 'product_qty')
    def _compute_line_price_total(self):
        for line in self:
            source_currency = line.line_currency_id or line.order_id.currency_id or line.company_currency_id
            if not source_currency:
                line.line_price_total = 0.0
                continue
            line.line_price_total = line._get_effective_tax_details(
                currency=source_currency,
                unit_price=line.line_price_unit if line.line_price_unit not in (False, None) else line.price_unit,
            )['total_included'] or 0.0


    @api.depends_context('company')
    def _compute_tl_currency_id(self):
        try_currency = self.env.ref('base.TRY', raise_if_not_found=False)
        if not try_currency:
            try_currency = self.env['res.currency'].search([('name', '=', 'TRY')], limit=1)
        for line in self:
            line.tl_currency_id = try_currency or line.company_currency_id

    def _get_historical_rate_date(self):
        self.ensure_one()
        # Keep all TRY conversion fields aligned on the PO date.
        return self.order_id.date_order or fields.Date.context_today(self)

    @api.depends(
        'line_currency_id',
        'line_price_unit',
        'original_currency_id',
        'original_price_unit',
        'product_qty',
        'line_price_unit_try',
        'order_id.date_order',
        'order_id.company_id',
        'company_currency_id',
    )
    def _compute_tl_karsiligi(self):
        for line in self:
            source_currency = line.line_currency_id or line.order_id.currency_id
            target_currency = line.tl_currency_id or line.company_currency_id
            company = line.order_id.company_id or line.company_id or self.env.company
            conversion_date = line._get_historical_rate_date()
            if not source_currency or not target_currency:
                line.tl_karsiligi = False
                continue
            converted_amount = line._convert_currency_amount(
                line.line_price_unit or 0.0,
                source_currency=source_currency,
                target_currency=target_currency,
                company=company,
                date=conversion_date,
            )
            line.tl_karsiligi = line._truncate_rfq_precision(
                converted_amount,
                digits=self.RFQ_DISPLAY_PRECISION_DIGITS,
            )

    @api.depends(
        'tl_karsiligi',
        'discount',
        'tl_currency_id',
        'line_price_unit',
        'price_unit',
        'line_currency_id',
        'order_id.date_order',
        'order_id.company_id',
        'company_currency_id',
    )
    def _compute_discounted_tl_karsiligi(self):
        for line in self:
            source_currency = line.line_currency_id or line.order_id.currency_id
            target_currency = line.tl_currency_id or line.company_currency_id
            company = line.order_id.company_id or line.company_id or self.env.company
            conversion_date = line._get_historical_rate_date()
            if not source_currency or not target_currency:
                line.discounted_tl_karsiligi = 0.0
                continue
            unit_price = line.line_price_unit if line.line_price_unit not in (False, None) else (line.price_unit or 0.0)
            discount_factor = 1.0 - ((line.discount or 0.0) / 100.0)
            discounted_unit = line._truncate_rfq_precision(
                (unit_price or 0.0) * discount_factor,
                digits=self.RFQ_DISPLAY_PRECISION_DIGITS,
            )
            line.discounted_tl_karsiligi = line._convert_currency_amount(
                discounted_unit,
                source_currency=source_currency,
                target_currency=target_currency,
                company=company,
                date=conversion_date,
            )

    @api.depends(
        'product_qty',
        'line_price_unit',
        'price_unit',
        'discount',
        'line_currency_id',
        'tax_ids',
        'order_id.company_id',
        'order_id.company_id.account_purchase_tax_id',
        'tl_currency_id',
        'company_currency_id',
        'order_id.date_order',
    )
    def _compute_line_net_subtotal_try(self):
        for line in self:
            source_currency = line.line_currency_id or line.order_id.currency_id
            target_currency = line.tl_currency_id or line.company_currency_id
            company = line.order_id.company_id or line.company_id or self.env.company
            conversion_date = line._get_historical_rate_date()
            if not source_currency or not target_currency:
                line.line_net_subtotal_try = 0.0
                continue
            tax_details = line._get_effective_tax_details(
                currency=source_currency,
                unit_price=line.line_price_unit if line.line_price_unit not in (False, None) else line.price_unit,
            )
            line.line_net_subtotal_try = line._convert_currency_amount(
                tax_details['total_excluded'] or 0.0,
                source_currency=source_currency,
                target_currency=target_currency,
                company=company,
                date=conversion_date,
            )


    def _convert_line_amount_to_company_currency(self, amount, date, target_currency=None, source_currency=None):
        self.ensure_one()
        source_currency = source_currency or self.line_currency_id
        target_currency = target_currency or self.tl_currency_id or self.company_currency_id
        company = self.order_id.company_id or self.company_id or self.env.company
        conversion_date = date or fields.Date.context_today(self)
        if not source_currency or not target_currency:
            return 0.0
        if source_currency == target_currency:
            return self._truncate_rfq_precision(
                amount,
                digits=self.RFQ_DISPLAY_PRECISION_DIGITS,
            )
        try:
            converted = self._convert_currency_amount(
                amount,
                source_currency=source_currency,
                target_currency=target_currency,
                company=company,
                date=conversion_date,
            )
        except Exception:
            raise UserError(
                _("%(source)s → %(target)s için %(date)s tarihli kur bulunamadı, lütfen kur girin.") % {
                    'source': source_currency.name,
                    'target': target_currency.name,
                    'date': conversion_date,
                }
            )
        return self._truncate_rfq_precision(
            converted,
            digits=self.RFQ_DISPLAY_PRECISION_DIGITS,
        )

    def _convert_line_price_to_order_currency(self, line_currency, amount, order_currency, company, date):
        if not line_currency or not order_currency:
            return amount
        if line_currency == order_currency:
            return amount
        return self._convert_currency_amount(
            amount,
            source_currency=line_currency,
            target_currency=order_currency,
            company=company,
            date=date,
        )

    def _convert_order_price_to_line_currency(self, order_currency, amount, line_currency, company, date):
        if not line_currency or not order_currency:
            return amount
        if line_currency == order_currency:
            return amount
        return self._convert_currency_amount(
            amount,
            source_currency=order_currency,
            target_currency=line_currency,
            company=company,
            date=date,
        )

    def _prepare_price_from_original(self, target_currency, company, date):
        self.ensure_one()
        base_currency = self.original_currency_id or self.line_currency_id or self.order_id.currency_id
        base_amount = self.original_price_unit
        if base_amount in (False, None):
            base_amount = self.line_price_unit or 0.0
        if not base_currency or not target_currency:
            return self._truncate_rfq_precision(base_amount or 0.0)
        if base_currency == target_currency:
            return self._truncate_rfq_precision(base_amount or 0.0)
        converted = self._convert_currency_amount(
            base_amount or 0.0,
            source_currency=base_currency,
            target_currency=target_currency,
            company=company,
            date=date,
        )
        return self._truncate_rfq_precision(converted)

    def _get_tcmb_effective_selling_rate_value(self, currency, company, date):
        """Return TRY per 1 unit using TCMB effective selling if available on res.currency.rate."""
        if not currency or currency.name == 'TRY':
            return 1.0
        CurrencyRate = self.env['res.currency.rate']
        domain = [
            ('currency_id', '=', currency.id),
            ('name', '<=', date),
            '|',
            ('company_id', '=', company.id if company else False),
            ('company_id', '=', False),
        ]
        if 'tcmb_effective_selling' not in CurrencyRate._fields:
            return False

        rate_recs = CurrencyRate.search(domain, order='name desc, company_id desc', limit=30)
        for rate_rec in rate_recs:
            tcmb_sell = rate_rec.tcmb_effective_selling
            if tcmb_sell and tcmb_sell > 0:
                return tcmb_sell
        return False

    def _convert_currency_amount(self, amount, source_currency, target_currency, company, date):
        """Use TCMB effective selling for TRY conversions on RFQ screens; fallback to Odoo conversion.

        Input amount is NOT pre-truncated so that subtotal/total conversions (e.g. 0.4392 GBP)
        keep full precision before multiplying by the rate. Only the output is truncated to 3
        decimal places so all displayed values are consistent.
        """
        raw = amount or 0.0
        if not source_currency or not target_currency:
            return self._truncate_rfq_precision(raw)
        if source_currency == target_currency:
            return self._truncate_rfq_precision(raw)

        sample_line = self[:1]
        company = company or sample_line.order_id.company_id or sample_line.company_id or self.env.company
        conversion_date = (
            fields.Date.to_date(date)
            if date
            else fields.Date.context_today(sample_line or self.env.company)
        )

        # Prefer explicit TCMB effective selling rates when one side is TRY.
        if source_currency.name == 'TRY' and target_currency.name != 'TRY':
            target_sell = self._get_tcmb_effective_selling_rate_value(target_currency, company, conversion_date)
            if target_sell:
                return self._truncate_rfq_precision(raw / target_sell)
        elif target_currency.name == 'TRY' and source_currency.name != 'TRY':
            source_sell = self._get_tcmb_effective_selling_rate_value(source_currency, company, conversion_date)
            if source_sell:
                return self._truncate_rfq_precision(raw * source_sell)

        converted = source_currency._convert(raw, target_currency, company, conversion_date)
        return self._truncate_rfq_precision(converted)

    @api.onchange('product_id')
    def onchange_product_id(self):
        if not self.order_id.crm_lead_id:
            res = super().onchange_product_id()
            if self.product_id:
                self.ttf_description_manual = False
                self.ttf_description_manual_value = False
                self.ttf_description = self._build_ttf_description()
            return res
        if not self.product_id or (self.env.context.get('origin_po_id') and self.product_qty):
            return
        res = super().onchange_product_id()
        self.price_unit = 0.0
        if hasattr(self, 'technical_price_unit'):
            self.technical_price_unit = -1.0
        self.tax_ids = False
        self.ttf_description_manual = False
        self.ttf_description_manual_value = False
        self.ttf_description = self._build_ttf_description()
        return res

    @api.onchange('order_id', 'order_id.currency_id')
    def _onchange_order_currency_set_line_currency(self):
        for line in self:
            if not line.line_currency_id:
                line.line_currency_id = line.order_id.line_currency_id or line.order_id.currency_id
            if line.line_price_unit is False:
                line.line_price_unit = line.price_unit
            if not line.original_currency_id:
                line.original_currency_id = line.order_id.currency_id or line.line_currency_id
            if line.original_price_unit in (False, None):
                line.original_price_unit = (
                    line.price_unit
                    if line.price_unit not in (False, None)
                    else (line.line_price_unit or 0.0)
                )

    @api.onchange('line_currency_id')
    def _onchange_line_currency(self):
        for line in self:
            if not line.line_currency_id or not line.order_id:
                continue
            company = line.order_id.company_id or self.env.company
            date = line.order_id.date_order or fields.Date.context_today(line)
            if not line.original_currency_id:
                line.original_currency_id = line._origin.line_currency_id or line.order_id.currency_id or line.line_currency_id
            if line.original_price_unit in (False, None):
                line.original_price_unit = line._origin.line_price_unit if line._origin and line._origin.id else (line.line_price_unit or 0.0)

            line.line_price_unit = line._prepare_price_from_original(line.line_currency_id, company, date)

            # Preserve canonical order-currency price on pure currency switch.
            if line.price_unit in (False, None):
                base_currency = line.original_currency_id or line.line_currency_id
                base_amount = line.original_price_unit if line.original_price_unit not in (False, None) else (line.line_price_unit or 0.0)
                line.price_unit = line._convert_line_price_to_order_currency(
                    base_currency,
                    base_amount or 0.0,
                    line.order_id.currency_id,
                    company,
                    date,
                )

    @api.onchange('line_price_unit')
    def _onchange_line_price_unit(self):
        for line in self:
            if not line.line_currency_id or not line.order_id:
                continue
            company = line.order_id.company_id or self.env.company
            date = line.order_id.date_order or fields.Date.context_today(line)

            # Currency-switch auto conversion guard:
            # If current line price equals the conversion of the canonical base (original_*),
            # do not recompute order-currency price from the rounded foreign value.
            if (
                line.original_currency_id
                and line.original_price_unit not in (False, None)
                and line.line_currency_id != line.original_currency_id
            ):
                expected_auto_price = line._prepare_price_from_original(line.line_currency_id, company, date)
                rounded_expected = float_round(
                    expected_auto_price or 0.0,
                    precision_digits=self.RFQ_DISPLAY_PRECISION_DIGITS,
                )
                rounded_current = float_round(
                    line.line_price_unit or 0.0,
                    precision_digits=self.RFQ_DISPLAY_PRECISION_DIGITS,
                )
                if rounded_current == rounded_expected:
                    # Keep canonical order-currency price untouched on auto currency switch.
                    continue

            line.price_unit = line._convert_line_price_to_order_currency(
                line.line_currency_id,
                line.line_price_unit or 0.0,
                line.order_id.currency_id,
                company,
                date,
            )
            # Manual line-price edit defines the canonical reference for future currency switches.
            # This preserves round-trip behavior (e.g. EUR 100 -> USD -> EUR returns to 100).
            line.original_currency_id = line.line_currency_id or line.order_id.currency_id
            line.original_price_unit = line.line_price_unit or 0.0

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if not vals.get('product_uom_id') and vals.get('product_id'):
                product = self.env['product.product'].browse(vals['product_id'])
                if product:
                    vals['product_uom_id'] = product.uom_id.id
            if 'ttf_description' in vals:
                line = self.new({
                    'product_id': vals.get('product_id'),
                    'product_uom_id': vals.get('product_uom_id'),
                })
                is_manual = bool(vals.get('ttf_description') and vals.get('ttf_description') != line._build_ttf_description())
                vals['ttf_description_manual'] = is_manual
                vals['ttf_description_manual_value'] = vals.get('ttf_description') if is_manual else False
            if not vals.get('line_currency_id') and vals.get('order_id'):
                order = self.env['purchase.order'].browse(vals['order_id'])
                if order:
                    vals['line_currency_id'] = (order.line_currency_id or order.currency_id).id
            if vals.get('line_currency_id') and vals.get('line_price_unit') is not None and vals.get('order_id'):
                order = self.env['purchase.order'].browse(vals['order_id'])
                if order:
                    company = order.company_id or self.env.company
                    date = order.date_order or fields.Date.context_today(order)
                    line_currency = self.env['res.currency'].browse(vals['line_currency_id'])
                    vals['price_unit'] = self._convert_line_price_to_order_currency(
                        line_currency,
                        vals.get('line_price_unit') or 0.0,
                        order.currency_id,
                        company,
                        date,
                    )
                    vals.setdefault('original_currency_id', vals['line_currency_id'])
                    vals.setdefault('original_price_unit', vals.get('line_price_unit') or 0.0)
            if vals.get('line_price_unit') is None and vals.get('price_unit') is not None and vals.get('line_currency_id') and vals.get('order_id'):
                order = self.env['purchase.order'].browse(vals['order_id'])
                line_currency = self.env['res.currency'].browse(vals['line_currency_id'])
                company = order.company_id or self.env.company
                date = order.date_order or fields.Date.context_today(order)
                vals['line_price_unit'] = self._convert_order_price_to_line_currency(
                    order.currency_id,
                    vals.get('price_unit') or 0.0,
                    line_currency,
                    company,
                    date,
                )
            if not vals.get('original_currency_id') and vals.get('line_currency_id'):
                vals['original_currency_id'] = vals['line_currency_id']
            if vals.get('original_price_unit') in (False, None) and vals.get('line_price_unit') is not None:
                vals['original_price_unit'] = vals.get('line_price_unit') or 0.0
        records = super().create(vals_list)
        for line in records.filtered(lambda l: not l.display_type):
            if not line.original_currency_id:
                line.original_currency_id = line.line_currency_id or line.order_id.currency_id
            if line.original_price_unit in (False, None):
                line.original_price_unit = line.line_price_unit if line.line_price_unit not in (False, None) else (line.price_unit or 0.0)
        return records

    def write(self, vals):
        vals = dict(vals)
        if 'product_id' in vals and 'ttf_description' not in vals:
            vals['ttf_description_manual'] = False
            vals['ttf_description_manual_value'] = False
        if 'ttf_description' in vals:
            sample_product_id = vals.get('product_id') or (self[:1].product_id.id if self else False)
            sample_product_uom_id = vals.get('product_uom_id') or (self[:1].product_uom_id.id if self[:1].product_uom_id else False)
            line = self.new({
                'product_id': sample_product_id,
                'product_uom_id': sample_product_uom_id,
            })
            is_manual = bool(vals.get('ttf_description') and vals.get('ttf_description') != line._build_ttf_description())
            vals['ttf_description_manual'] = is_manual
            vals['ttf_description_manual_value'] = vals.get('ttf_description') if is_manual else False
        triggered = any(key in vals for key in ('line_currency_id', 'line_price_unit', 'price_unit'))
        if triggered and not vals.get('display_type'):
            force_original_conversion = self.env.context.get('force_original_conversion')
            for line in self:
                line_vals = dict(vals)
                order_currency = line.order_id.currency_id
                company = line.order_id.company_id or self.env.company
                date = line.order_id.date_order or fields.Date.context_today(line)
                target_line_currency = self.env['res.currency'].browse(
                    line_vals.get('line_currency_id') or line.line_currency_id.id or order_currency.id
                ) or order_currency

                original_currency = line.original_currency_id or line.line_currency_id or order_currency
                original_price = line.original_price_unit
                if original_price in (False, None):
                    original_price = line.line_price_unit if line.line_price_unit not in (False, None) else (line.price_unit or 0.0)

                has_line_price = 'line_price_unit' in line_vals
                has_order_price = 'price_unit' in line_vals and not has_line_price
                currency_changed = bool(
                    line_vals.get('line_currency_id')
                    and line.line_currency_id
                    and line_vals.get('line_currency_id') != line.line_currency_id.id
                )

                if force_original_conversion or (currency_changed and not has_line_price and not has_order_price):
                    line_price_unit = line._prepare_price_from_original(target_line_currency, company, date)
                    line_vals['line_price_unit'] = line_price_unit
                    line_vals['price_unit'] = line._convert_line_price_to_order_currency(
                        target_line_currency,
                        line_price_unit,
                        order_currency,
                        company,
                        date,
                    )
                    line_vals.setdefault('original_currency_id', original_currency.id)
                    line_vals.setdefault('original_price_unit', original_price)
                else:
                    if has_line_price:
                        line_price_unit = line_vals.get('line_price_unit') or 0.0
                        # If this is only a currency switch and original reference is canonical
                        # order currency, keep canonical price_unit from original reference.
                        if currency_changed and original_currency == order_currency and original_price not in (False, None):
                            expected_line_price = line._prepare_price_from_original(target_line_currency, company, date)
                            if float_round(
                                expected_line_price or 0.0,
                                precision_digits=self.RFQ_DISPLAY_PRECISION_DIGITS,
                            ) == float_round(
                                line_price_unit or 0.0,
                                precision_digits=self.RFQ_DISPLAY_PRECISION_DIGITS,
                            ):
                                line_vals['price_unit'] = original_price or 0.0
                                line_vals.setdefault('original_currency_id', order_currency.id)
                                line_vals.setdefault('original_price_unit', original_price or 0.0)
                                super(PurchaseOrderLine, line).write(line_vals)
                                continue
                    elif has_order_price:
                        line_price_unit = line._convert_order_price_to_line_currency(
                            order_currency,
                            line_vals.get('price_unit') or 0.0,
                            target_line_currency,
                            company,
                            date,
                        )
                        line_vals['line_price_unit'] = line_price_unit
                    else:
                        line_price_unit = line.line_price_unit or 0.0
                    if not currency_changed:
                        if has_line_price:
                            line_vals['original_currency_id'] = target_line_currency.id
                            line_vals['original_price_unit'] = line_price_unit or 0.0
                        else:
                            line_vals['original_currency_id'] = order_currency.id
                            line_vals['original_price_unit'] = line_vals.get(
                                'price_unit',
                                line._convert_line_price_to_order_currency(
                                    target_line_currency,
                                    line_price_unit,
                                    order_currency,
                                    company,
                                    date,
                                ),
                            )
                    line_vals['price_unit'] = line._convert_line_price_to_order_currency(
                        target_line_currency,
                        line_price_unit,
                        order_currency,
                        company,
                        date,
                    )
                super(PurchaseOrderLine, line).write(line_vals)
            res = True
        else:
            res = super().write(vals)

        if 'product_id' in vals and not vals.get('product_uom_id'):
            for line in self.filtered(lambda l: l.product_id and not l.product_uom_id):
                line.product_uom_id = line.product_id.uom_id
        return res

    def action_choose(self):
        self._get_compare_order_lines()._sync_compare_scope_to_crm(selected_lines=self)
        return {
            'type': 'ir.actions.client',
            'tag': 'display_notification',
            'params': {
                'title': _('Seçim Güncellendi'),
                'message': _('Seçili satır CRM mukayese için işaretlendi.'),
                'sticky': False,
            }
        }

    def action_sync_to_crm_mukayese(self):
        lines = self
        if not lines:
            active_ids = self.env.context.get('active_ids', [])
            lines = self.browse(active_ids)
        lines = lines.exists().filtered(lambda line: not line.display_type)
        if not lines:
            raise UserError(_("CRM Mukayese'ye aktarmak icin satir secilemedi."))

        lead_ids = lines.mapped('order_id.crm_lead_id').filtered(lambda l: l)
        if not lead_ids:
            raise UserError(_("Bu satirlar bir CRM firsatiyla iliskili degil."))
        if len(lead_ids) > 1:
            raise UserError(_("Lutfen ayni CRM firsatina ait satirlari secin."))
        lines._get_compare_order_lines()._sync_compare_scope_to_crm(selected_lines=lines)
        lines.write({'preselection_state': False})
        return {
            'type': 'ir.actions.client',
            'tag': 'display_notification',
            'params': {
                'title': 'Aktarıldı',
                'message': 'Seçili satırlar CRM Mukayese sekmesine aktarıldı.',
                'sticky': False,
            }
        }

    def action_confirm_sync_to_crm_mukayese(self, selection_reason):
        self._get_compare_order_lines()._sync_compare_scope_to_crm(
            selected_lines=self,
            selection_reason=selection_reason,
        )
        self.write({'preselection_state': False})
        return {
            'type': 'ir.actions.act_window',
            'tag': 'display_notification',
            'params': {
                'title': 'Aktarıldı',
                'message': 'Seçili satırlar CRM Mukayese sekmesine aktarıldı.',
                'sticky': False,
            },
        }

    def action_print_mkf_from_purchase_line(self):
        ctx = self.env.context

        # selected_lines: kullanıcının işaretlediği satırlar (PDF'de bold olacak)
        selected_lines = self
        if not selected_lines:
            active_ids = ctx.get('active_ids', [])
            selected_lines = self.browse(active_ids)
        selected_lines = selected_lines.exists().filtered(lambda line: not line.display_type)

        # compare_lines: raporda gösterilecek TÜM satırlar.
        # Öncelik sırası:
        #   1. crm_lead_id context'teyse → lead'in tüm RFQ satırları (CRM sayfasından açıldı)
        #   2. purchase_order_id context'teyse → o order + alternative_po_ids satırları
        #   3. Seçili satırların order grubundan türet
        crm_lead_id = ctx.get('crm_lead_id')
        purchase_order_id = ctx.get('purchase_order_id')

        if crm_lead_id:
            lead = self.env['crm.lead'].browse(crm_lead_id).exists()
            if not lead:
                raise UserError(_("Context'teki CRM firsati bulunamadi."))
            all_rfqs = lead.sudo().rfq_ids
            compare_lines = self.env['purchase.order.line'].search([
                ('order_id', 'in', all_rfqs.ids),
                ('display_type', '=', False),
            ])
        elif purchase_order_id:
            compare_lines = self._get_compare_order_lines()
        else:
            compare_lines = selected_lines._get_compare_order_lines() if selected_lines else self.env['purchase.order.line']

        if not compare_lines:
            raise UserError(_("MKF yazdirma islemi icin satir bulunamadi."))

        # Lead tespiti
        if crm_lead_id:
            lead_rec = self.env['crm.lead'].browse(crm_lead_id).exists()
            if not lead_rec:
                raise UserError(_("Bu satirlar bir CRM firsatiyla iliskili degil."))
            lead = lead_rec
        else:
            lead_ids = compare_lines.mapped('order_id.crm_lead_id').filtered(lambda l: l)
            if not lead_ids:
                raise UserError(_("Bu satirlar bir CRM firsatiyla iliskili degil."))
            if len(lead_ids) > 1:
                raise UserError(_("Lutfen ayni CRM firsatina ait satirlari secin."))
            lead = lead_ids[0]

        report_rfq = self.env['purchase.order'].browse(purchase_order_id).exists() if purchase_order_id else self.env['purchase.order']
        if not report_rfq:
            report_rfq = (selected_lines[:1] or compare_lines[:1]).order_id

        return lead.with_context(
            mkf_purchase_line_ids=compare_lines.ids,
            mkf_selected_purchase_line_ids=selected_lines.ids,  # [] = bold yok
        )._action_print_mkf_report(
            report_rfq,
            self.env['crm.lead.alternative.product'],
            target_rfq_filter=False,
        )

    def action_open_user_note_wizard(self):
        lines = self._get_compare_order_lines()
        lead_ids = lines.mapped('order_id.crm_lead_id').filtered(lambda l: l)
        if not lead_ids:
            lead_ids = self.mapped('order_id.crm_lead_id').filtered(lambda l: l)
        if not lead_ids:
            raise UserError(_("Bu ekran bir CRM fırsatıyla ilişkili değil."))
        if len(lead_ids) > 1:
            raise UserError(_("Lütfen aynı CRM fırsatına ait satırlarda işlem yapın."))
        lead = lead_ids[0]
        wizard = self.env['crm.lead.alternative.product.note.wizard'].create({
            'lead_id': lead.id,
            'user_note': lead.mkf_user_note,
        })
        action = self.env['ir.actions.act_window']._for_xml_id(
            'coflow_crm_rfq_products_v19.action_crm_lead_alternative_product_note_wizard'
        )
        action.update({
            'name': _('Açıklama Ekle'),
            'res_id': wizard.id,
            'view_mode': 'form',
            'target': 'new',
        })
        return action

    def _get_compare_order_lines(self):
        ctx = self.env.context
        purchase_order_id = ctx.get('purchase_order_id')
        if purchase_order_id:
            order = self.env['purchase.order'].browse(purchase_order_id)
            return (order | order.alternative_po_ids).mapped('order_line').filtered(lambda l: not l.display_type)
        if self:
            return (self.order_id | self.order_id.alternative_po_ids).mapped('order_line').filtered(
                lambda l: not l.display_type
            )
        active_domain = ctx.get('active_domain')
        if active_domain:
            return self.search(active_domain)
        active_ids = ctx.get('active_ids')
        if active_ids:
            return self.browse(active_ids)
        return self
    def _sync_chosen_alternatives_to_crm(self, selection_reason=None):
        alt_model = self.env['crm.lead.alternative.product']
        try_currency = self.env.ref('base.TRY', raise_if_not_found=False) or self.env['res.currency'].search(
            [('name', '=', 'TRY')],
            limit=1,
        )
        lines = self.filtered(lambda l: l.order_id.crm_lead_id and l.product_id)
        lines.write({'crm_alt_selected_state': True})
        for line in lines:
            lead = line.order_id.crm_lead_id
            partner_id = line.order_id.partner_id.id if line.order_id.partner_id else False
            target_currency = try_currency or line.tl_currency_id or line.company_currency_id or self.env.company.currency_id
            # Keep CRM mukayese values identical to the compare list values shown to users.
            unit_price_try = line.price_unit_try or 0.0
            subtotal_try = line.price_subtotal_try or 0.0
            total_try = line.price_total_try if line.price_total_try not in (False, None) else subtotal_try

            domain = [('purchase_order_line_id', '=', line.id)]
            legacy_domain = [
                ('lead_id', '=', lead.id),
                ('rfq_id', '=', line.order_id.id),
                ('product_id', '=', line.product_id.id),
                ('partner_id', '=', partner_id),
                ('purchase_order_line_id', '=', False),
            ]
            vals = {
                'lead_id': lead.id,
                'rfq_id': line.order_id.id,
                'purchase_order_line_id': line.id,
                'currency_id': target_currency.id,
                'product_id': line.product_id.id,
                'name': line.name,
                'product_qty': line.product_qty,
                'product_uom_id': line.product_uom_id.id,
                'price_unit': unit_price_try,
                'purchase_qty_snapshot': line.product_qty,
                'purchase_price_unit_snapshot': unit_price_try,
                'purchase_price_subtotal_snapshot': subtotal_try,
                'purchase_price_total_snapshot': total_try,
                'has_purchase_snapshot': True,
                'partner_id': partner_id,
                'is_selected': True,
                'is_from_sales_transfer': True,
            }
            if selection_reason is not None:
                vals['selection_reason'] = selection_reason
            alt_line = alt_model.search(domain, limit=1)
            if not alt_line:
                alt_line = line._match_alt_line_by_legacy_key(alt_model.search(legacy_domain))
            if alt_line:
                alt_line.write(vals)
            else:
                alt_model.create(vals)

    def _sync_compare_scope_to_crm(self, selected_lines=None, selection_reason=None):
        alt_model = self.env['crm.lead.alternative.product']
        selected_lines = (selected_lines or self).exists()
        compare_lines = self._get_compare_order_lines().filtered(
            lambda l: l.order_id.crm_lead_id and l.product_id and not l.display_type
        )
        selected_lines = compare_lines.filtered(lambda line: line.id in selected_lines.ids)
        selected_line_ids = set(selected_lines.ids)
        compare_lines.write({'crm_alt_selected_state': False})
        selected_lines.write({'crm_alt_selected_state': True})

        transferred_lines = alt_model.search([
            ('purchase_order_line_id', 'in', compare_lines.ids),
            ('is_from_sales_transfer', '=', True),
        ])
        transferred_lines.filtered(
            lambda alt: alt.purchase_order_line_id.id not in selected_line_ids
        ).unlink()

        legacy_transferred_lines = alt_model.search([
            ('lead_id', 'in', compare_lines.mapped('order_id.crm_lead_id').ids),
            ('rfq_id', 'in', compare_lines.mapped('order_id').ids),
            ('purchase_order_line_id', '=', False),
            ('is_from_sales_transfer', '=', True),
        ])
        legacy_transferred_lines.filtered(
            lambda alt: not any(
                line.order_id.crm_lead_id == alt.lead_id
                and line.order_id == alt.rfq_id
                and line.product_id == alt.product_id
                and (line.order_id.partner_id.id or False) == (alt.partner_id.id or False)
                for line in selected_lines
            )
        ).unlink()

        if selected_lines:
            selected_lines._sync_chosen_alternatives_to_crm(selection_reason=selection_reason)


    def _sync_unselected_alternatives_to_crm(self):
        alt_model = self.env['crm.lead.alternative.product']
        product_ids = self.product_id.ids
        related_lines = (self.order_id | self.order_id.alternative_po_ids).mapped('order_line')
        lines = related_lines.filtered(
            lambda l: l.id not in self.ids and l.product_id.id in product_ids and l.order_id.crm_lead_id
        )
        lines.write({'crm_alt_selected_state': False})
        for line in lines:
            lead = line.order_id.crm_lead_id
            partner_id = line.order_id.partner_id.id if line.order_id.partner_id else False
            alt_line = alt_model.search([('purchase_order_line_id', '=', line.id)], limit=1)
            if not alt_line:
                legacy_domain = [
                    ('lead_id', '=', lead.id),
                    ('rfq_id', '=', line.order_id.id),
                    ('product_id', '=', line.product_id.id),
                    ('partner_id', '=', partner_id),
                    ('purchase_order_line_id', '=', False),
                ]
                alt_line = line._match_alt_line_by_legacy_key(alt_model.search(legacy_domain))
            if alt_line:
                alt_line.write({'is_selected': False, 'purchase_order_line_id': line.id})
