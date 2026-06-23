# -*- coding: utf-8 -*-
from decimal import Decimal, InvalidOperation, ROUND_DOWN

from odoo import api, fields, models
from odoo.tools.float_utils import float_compare


class SaleOrderLine(models.Model):
    _inherit = 'sale.order.line'

    @staticmethod
    def _truncate_rate_3_digits(value):
        if value in (False, None):
            return 0.0
        try:
            return float(Decimal(str(value)).quantize(Decimal("0.001"), rounding=ROUND_DOWN))
        except (InvalidOperation, TypeError, ValueError):
            return float(value or 0.0)

    def _convert_using_effective_buying_rate(self, amount, source_currency, target_currency, company, date):
        self.ensure_one()
        amount = amount or 0.0
        if not source_currency or not target_currency or source_currency == target_currency:
            return amount

        lead = self.order_id.opportunity_id
        conversion_company = company or self.order_id.company_id or self.env.company
        conversion_date = fields.Date.to_date(date) if date else fields.Date.context_today(self)

        if lead and hasattr(lead, '_get_tcmb_effective_buying_rate_value'):
            source_buy = lead._get_tcmb_effective_buying_rate_value(source_currency, conversion_company, conversion_date)
            target_buy = lead._get_tcmb_effective_buying_rate_value(target_currency, conversion_company, conversion_date)
            if not source_buy and hasattr(source_currency, 'tcmb_effective_buying') and source_currency.tcmb_effective_buying > 0:
                source_buy = source_currency.tcmb_effective_buying
            if not target_buy and hasattr(target_currency, 'tcmb_effective_buying') and target_currency.tcmb_effective_buying > 0:
                target_buy = target_currency.tcmb_effective_buying
            if source_buy and target_buy:
                if source_currency.name == 'TRY':
                    return self._truncate_rate_3_digits(amount / target_buy if target_buy else 0.0)
                if target_currency.name == 'TRY':
                    return self._truncate_rate_3_digits(amount * source_buy)
                return self._truncate_rate_3_digits((amount * source_buy) / target_buy if target_buy else 0.0)

        return self._truncate_rate_3_digits(
            source_currency._convert(amount, target_currency, conversion_company, conversion_date)
        )

    def _crm_alt_matches_sale_line_core(self, alt_line):
        self.ensure_one()
        if not alt_line or self.display_type or self.product_id != alt_line.product_id:
            return False

        qty_rounding = self.product_uom_id.rounding or alt_line.product_uom_id.rounding or 0.01
        return float_compare(
            self.product_uom_qty or 0.0,
            alt_line.product_qty or 0.0,
            precision_rounding=qty_rounding,
        ) == 0

    def _crm_alt_matches_sale_line(self, alt_line):
        self.ensure_one()
        if not self._crm_alt_matches_sale_line_core(alt_line):
            return False
        if alt_line.sale_order_line_id == self:
            return True

        order_currency = self.order_id.currency_id
        source_currency = alt_line.currency_id or order_currency
        company = self.order_id.company_id or self.env.company
        date = self.order_id.date_order or fields.Date.context_today(self)
        alt_amount = alt_line.sale_price_unit or alt_line.price_unit or 0.0
        converted_amount = alt_amount
        if source_currency and order_currency and source_currency != order_currency:
            converted_amount = source_currency._convert(
                alt_amount,
                order_currency,
                company,
                date,
            )

        price_rounding = order_currency.rounding if order_currency else 0.01
        sale_amount = self.line_price_unit or self.price_unit or 0.0
        return float_compare(
            converted_amount,
            sale_amount,
            precision_rounding=price_rounding,
        ) == 0

    def _filter_lines_for_crm_selected_procurement(self):
        allowed_lines = self.env['sale.order.line']
        alt_model = self.env['crm.lead.alternative.product']

        for order in self.mapped('order_id'):
            order_lines = self.filtered(lambda line: line.order_id == order)
            lead = order.opportunity_id
            if not lead:
                allowed_lines |= order_lines
                continue

            order_alt_lines = alt_model.search([
                ('lead_id', '=', lead.id),
                '|',
                ('sale_order_line_id', 'in', order_lines.ids),
                ('sale_order_line_id', '=', False),
            ])
            if not order_alt_lines:
                # Mukayese baglantisi olmayan CRM tekliflerinde mevcut davranisi koru.
                allowed_lines |= order_lines
                continue

            selected_alt_lines = order_alt_lines.filtered(lambda alt: alt.purchase_order_line_id)
            selected_sale_lines = selected_alt_lines.mapped('sale_order_line_id')
            fallback_sale_lines = order_lines.filtered(
                lambda sale_line: any(
                    not alt.sale_order_line_id and sale_line._crm_alt_matches_sale_line(alt)
                    for alt in selected_alt_lines
                )
            )
            selected_sale_lines |= fallback_sale_lines
            allowed_lines |= selected_sale_lines

        return allowed_lines

    tsf_description = fields.Text(
        string='Açıklama',
        compute='_compute_tsf_description',
        inverse='_inverse_tsf_description',
        readonly=False,
    )
    product_code_name = fields.Char(
        string='Ürün',
        compute='_compute_product_code_name',
        store=True,
    )
    tsf_description_manual = fields.Boolean(
        string='Açıklama Manuel',
        default=False,
        copy=False,
    )
    tsf_description_manual_value = fields.Text(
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
    line_price_subtotal = fields.Monetary(
        string='Ara Toplam',
        currency_field='line_currency_id',
        compute='_compute_line_price_subtotal',
        store=True,
    )
    discounted_line_price_unit = fields.Monetary(
        string='Birim Fiyat İndirimli',
        currency_field='line_currency_id',
        compute='_compute_discounted_line_price_unit',
        store=True,
    )
    pricing_base_currency_id = fields.Many2one(
        comodel_name='res.currency',
        string='Baz Döviz',
        copy=False,
    )
    pricing_base_unit_price = fields.Monetary(
        string='Baz Birim Fiyat',
        currency_field='pricing_base_currency_id',
        copy=False,
    )
    manual_pricing_currency_id = fields.Many2one(
        comodel_name='res.currency',
        string='Son Manuel Fiyat Dövizi',
        copy=False,
    )
    manual_pricing_unit_price = fields.Monetary(
        string='Son Manuel Birim Fiyat',
        currency_field='manual_pricing_currency_id',
        copy=False,
    )

    def _build_tsf_description(self):
        self.ensure_one()
        if not self.product_id:
            return ''
        variant_details = self.product_id._get_variant_description_text()
        sale_description = (
            self.product_id.description_sale
            or self.product_id.product_tmpl_id.description_sale
            or ''
        )
        return '\n'.join(part for part in [variant_details, sale_description] if part)

    @api.depends(
        'product_template_id',
        'product_template_id.name',
        'product_template_id.default_code',
        'product_id',
        'product_id.product_tmpl_id',
        'product_id.product_tmpl_id.name',
        'product_id.product_tmpl_id.default_code',
    )
    def _compute_product_code_name(self):
        for line in self:
            template = line.product_template_id or line.product_id.product_tmpl_id
            if not template:
                line.product_code_name = ''
                continue
            code = (template.default_code or '').strip()
            line.product_code_name = f'[{code}] {template.name}' if code else (template.name or '')

    @api.depends(
        'product_id',
        'product_template_attribute_value_ids',
        'product_id.product_template_variant_value_ids',
        'product_id.product_template_attribute_value_ids',
        'product_id.product_tmpl_id.attribute_line_ids.attribute_id',
        'product_id.product_tmpl_id.attribute_line_ids.value_ids',
        'product_id.description_sale',
        'product_id.product_tmpl_id.description_sale',
        'tsf_description_manual',
        'tsf_description_manual_value',
    )
    def _compute_tsf_description(self):
        for line in self:
            if line.tsf_description_manual:
                line.tsf_description = line.tsf_description_manual_value or ''
            else:
                line.tsf_description = line._build_tsf_description()

    def _inverse_tsf_description(self):
        for line in self:
            default_description = line._build_tsf_description()
            line.tsf_description_manual = bool(line.tsf_description and line.tsf_description != default_description)
            line.tsf_description_manual_value = line.tsf_description if line.tsf_description_manual else False

    @api.depends('line_price_unit', 'product_uom_qty', 'discount')
    def _compute_line_price_subtotal(self):
        for line in self:
            discount_amount = line._truncate_rate_3_digits(
                (line.line_price_unit or 0.0) * ((line.discount or 0.0) / 100.0)
            )
            discounted_unit_price = (line.line_price_unit or 0.0) - discount_amount
            line.line_price_subtotal = (
                discounted_unit_price
                * (line.product_uom_qty or 0.0)
            )

    @api.depends('line_price_unit', 'discount')
    def _compute_discounted_line_price_unit(self):
        for line in self:
            discount_amount = line._truncate_rate_3_digits(
                (line.line_price_unit or 0.0) * ((line.discount or 0.0) / 100.0)
            )
            line.discounted_line_price_unit = (line.line_price_unit or 0.0) - discount_amount

    @api.depends('product_uom_qty', 'discount', 'price_unit', 'tax_ids', 'currency_id')
    def _compute_amount(self):
        for line in self:
            if line.display_type:
                line.price_subtotal = 0.0
                line.price_tax = 0.0
                line.price_total = 0.0
                continue

            quantity = line.product_uom_qty or 0.0
            unit_price = line.price_unit or 0.0
            currency = line.currency_id or line.order_id.currency_id
            discount_amount = line._truncate_rate_3_digits(unit_price * ((line.discount or 0.0) / 100.0))
            effective_unit_price = unit_price - discount_amount
            taxes_res = line.tax_ids.compute_all(
                effective_unit_price,
                currency=currency,
                quantity=quantity,
                product=line.product_id,
                partner=line.order_id.partner_shipping_id,
            )

            subtotal = taxes_res['total_excluded']
            tax_amount = taxes_res['total_included'] - taxes_res['total_excluded']
            total = taxes_res['total_included']

            if currency:
                subtotal = currency.round(subtotal)
                tax_amount = currency.round(tax_amount)
                total = currency.round(total)

            line.price_subtotal = subtotal
            line.price_tax = tax_amount
            line.price_total = total

    def _convert_line_price_to_order_currency(self, line_currency, amount, order_currency, company, date):
        if not line_currency or not order_currency:
            return amount
        if line_currency == order_currency:
            return amount
        return line_currency._convert(amount, order_currency, company, date)

    @api.onchange('order_id', 'order_id.currency_id')
    def _onchange_order_currency_set_line_currency(self):
        for line in self:
            if line.order_id and line.order_id.currency_id:
                # Sales flow: line currency is always the order currency.
                line.line_currency_id = line.order_id.currency_id
                if line.line_price_unit is False:
                    line.line_price_unit = line.price_unit

    @api.onchange('product_id')
    def _onchange_product_id_set_tsf_description(self):
        for line in self:
            if line.product_id:
                line.tsf_description_manual = False
                line.tsf_description_manual_value = False
                line.tsf_description = line._build_tsf_description()

    @api.onchange('line_currency_id', 'line_price_unit')
    def _onchange_line_currency_or_price(self):
        for line in self:
            if not line.line_currency_id or not line.order_id:
                continue
            forced_currency = line.order_id.currency_id
            if forced_currency and line.line_currency_id != forced_currency:
                line.line_currency_id = forced_currency
            company = line.order_id.company_id or self.env.company
            date = line.order_id.date_order or fields.Date.context_today(line)
            order_currency = line.order_id.currency_id
            if order_currency:
                # Sales line currency is always tied to the order currency.
                # After a pricelist/currency onchange, allow the next manual unit-price edit
                # to become the new pricing base instead of restoring the stale _origin value.
                line.pricing_base_currency_id = order_currency
                line.pricing_base_unit_price = line.line_price_unit or 0.0
                line.manual_pricing_currency_id = order_currency
                line.manual_pricing_unit_price = line.line_price_unit or 0.0
            line.price_unit = line._convert_line_price_to_order_currency(
                line.line_currency_id,
                line.line_price_unit or 0.0,
                order_currency,
                company,
                date,
            )

    @api.onchange('price_unit')
    def _onchange_price_unit_sync_custom_price_fields(self):
        for line in self:
            if line.display_type or not line.order_id:
                continue
            order_currency = line.order_id.currency_id
            if not order_currency:
                continue
            line.line_currency_id = order_currency
            line.line_price_unit = line.price_unit or 0.0
            line.pricing_base_currency_id = order_currency
            line.pricing_base_unit_price = line.price_unit or 0.0
            line.manual_pricing_currency_id = order_currency
            line.manual_pricing_unit_price = line.price_unit or 0.0

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            order_id = vals.get('order_id')
            if order_id:
                order = self.env['sale.order'].browse(order_id)
                if order:
                    # Enforce sales line currency from order/pricelist currency.
                    vals['line_currency_id'] = order.currency_id.id
                    vals.setdefault('pricing_base_currency_id', order.currency_id.id)
            if 'tsf_description' in vals:
                sample_line = self.new({
                    'product_id': vals.get('product_id'),
                    'product_uom_id': vals.get('product_uom_id'),
                })
                is_manual = bool(vals.get('tsf_description') and vals.get('tsf_description') != sample_line._build_tsf_description())
                vals['tsf_description_manual'] = is_manual
                vals['tsf_description_manual_value'] = vals.get('tsf_description') if is_manual else False
            if vals.get('line_currency_id') and vals.get('line_price_unit') is not None and order_id:
                order = self.env['sale.order'].browse(order_id)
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
                    vals.setdefault('pricing_base_unit_price', vals.get('line_price_unit') or 0.0)
                    vals.setdefault('manual_pricing_currency_id', order.currency_id.id)
                    vals.setdefault('manual_pricing_unit_price', vals.get('line_price_unit') or 0.0)
            if vals.get('line_price_unit') is None and vals.get('price_unit') is not None and vals.get('line_currency_id'):
                vals['line_price_unit'] = vals.get('price_unit')
                vals.setdefault('pricing_base_unit_price', vals.get('line_price_unit') or 0.0)
                if order_id:
                    order = self.env['sale.order'].browse(order_id)
                    if order and order.currency_id:
                        vals.setdefault('manual_pricing_currency_id', order.currency_id.id)
                        vals.setdefault('manual_pricing_unit_price', vals.get('price_unit') or 0.0)
        return super().create(vals_list)

    def write(self, vals):
        vals = dict(vals)
        if 'product_id' in vals and 'tsf_description' not in vals:
            vals['tsf_description_manual'] = False
            vals['tsf_description_manual_value'] = False
        if 'tsf_description' in vals:
            sample_product_id = vals.get('product_id') or (self[:1].product_id.id if self else False)
            sample_product_uom_id = vals.get('product_uom_id') or (self[:1].product_uom_id.id if self[:1].product_uom_id else False)
            sample_line = self.new({
                'product_id': sample_product_id,
                'product_uom_id': sample_product_uom_id,
            })
            is_manual = bool(vals.get('tsf_description') and vals.get('tsf_description') != sample_line._build_tsf_description())
            vals['tsf_description_manual'] = is_manual
            vals['tsf_description_manual_value'] = vals.get('tsf_description') if is_manual else False
        if any(key in vals for key in ('line_currency_id', 'line_price_unit', 'price_unit')) and not vals.get('display_type'):
            if len(self) > 1:
                for line in self:
                    line_vals = dict(vals)
                    order_currency = line.order_id.currency_id
                    line_vals['line_currency_id'] = order_currency.id
                    line_currency = order_currency
                    company = line.order_id.company_id or self.env.company
                    date = line.order_id.date_order or fields.Date.context_today(line)
                    line_price_unit = line_vals.get('line_price_unit')
                    if line_price_unit is None and 'price_unit' in line_vals:
                        line_price_unit = line_vals.get('price_unit')
                    if line_price_unit is None:
                        line_price_unit = line.line_price_unit
                    line_vals['price_unit'] = line._convert_line_price_to_order_currency(
                        line_currency,
                        line_price_unit or 0.0,
                        order_currency,
                        company,
                        date,
                    )
                    if 'line_price_unit' in line_vals:
                        line_vals['pricing_base_currency_id'] = order_currency.id
                        line_vals['pricing_base_unit_price'] = line_vals.get('line_price_unit') or 0.0
                        line_vals['manual_pricing_currency_id'] = order_currency.id
                        line_vals['manual_pricing_unit_price'] = line_vals.get('line_price_unit') or 0.0
                    elif 'price_unit' in line_vals:
                        line_vals['line_price_unit'] = line_vals.get('price_unit') or 0.0
                        line_vals['pricing_base_currency_id'] = order_currency.id
                        line_vals['pricing_base_unit_price'] = line_vals.get('price_unit') or 0.0
                        line_vals['manual_pricing_currency_id'] = order_currency.id
                        line_vals['manual_pricing_unit_price'] = line_vals.get('price_unit') or 0.0
                    super(SaleOrderLine, line).write(line_vals)
                return True

            line = self
            order_currency = line.order_id.currency_id
            vals = dict(vals)
            vals['line_currency_id'] = order_currency.id
            line_currency = order_currency
            company = line.order_id.company_id or self.env.company
            date = line.order_id.date_order or fields.Date.context_today(line)
            line_price_unit = vals.get('line_price_unit')
            if line_price_unit is None and 'price_unit' in vals:
                line_price_unit = vals.get('price_unit')
            if line_price_unit is None:
                line_price_unit = line.line_price_unit
            vals['price_unit'] = line._convert_line_price_to_order_currency(
                line_currency,
                line_price_unit or 0.0,
                order_currency,
                company,
                date,
            )
            if 'line_price_unit' in vals:
                vals['pricing_base_currency_id'] = order_currency.id
                vals['pricing_base_unit_price'] = vals.get('line_price_unit') or 0.0
                vals['manual_pricing_currency_id'] = order_currency.id
                vals['manual_pricing_unit_price'] = vals.get('line_price_unit') or 0.0
            elif 'price_unit' in vals:
                vals['line_price_unit'] = vals.get('price_unit') or 0.0
                vals['pricing_base_currency_id'] = order_currency.id
                vals['pricing_base_unit_price'] = vals.get('price_unit') or 0.0
                vals['manual_pricing_currency_id'] = order_currency.id
                vals['manual_pricing_unit_price'] = vals.get('price_unit') or 0.0
        res = super().write(vals)
        tracked_keys = {
            'line_price_unit',
            'price_unit',
            'discount',
            'pricing_base_currency_id',
            'pricing_base_unit_price',
            'product_uom_qty',
            'product_id',
            'product_uom_id',
        }
        if tracked_keys & set(vals.keys()):
            self._sync_linked_crm_alternative_sale_values()
        return res

    def _sync_linked_crm_alternative_sale_values(self):
        alt_model = self.env['crm.lead.alternative.product']
        for line in self.filtered(lambda item: not item.display_type):
            linked_alt_lines = alt_model.search([('sale_order_line_id', '=', line.id)])
            if not linked_alt_lines:
                continue

            source_currency = (
                line.pricing_base_currency_id
                or line.line_currency_id
                or line.order_id.currency_id
            )
            source_amount = line.pricing_base_unit_price
            if source_amount in (False, None):
                source_amount = (
                    line.line_price_unit
                    if line.line_price_unit not in (False, None)
                    else line.price_unit
                )
            discounted_source_amount = (source_amount or 0.0) * (1.0 - ((line.discount or 0.0) / 100.0))

            company = line.order_id.company_id or self.env.company
            date = line.order_id.date_order or fields.Date.context_today(line)

            for alt_line in linked_alt_lines:
                target_currency = alt_line.currency_id or source_currency
                converted_sale_price = discounted_source_amount
                if source_currency and target_currency and source_currency != target_currency:
                    converted_sale_price = line._convert_using_effective_buying_rate(
                        discounted_source_amount,
                        source_currency=source_currency,
                        target_currency=target_currency,
                        company=company,
                        date=date,
                    )
                converted_sale_price = self._truncate_rate_3_digits(converted_sale_price)

                alt_line.write({
                    'product_id': line.product_id.id,
                    'product_qty': line.product_uom_qty,
                    'product_uom_id': line.product_uom_id.id,
                    'sale_price_unit': converted_sale_price,
                })

    def _action_launch_stock_rule(self, *, previous_product_uom_qty=False):
        lines_to_procure = self._filter_lines_for_crm_selected_procurement()
        if not lines_to_procure:
            return True
        return super(SaleOrderLine, lines_to_procure)._action_launch_stock_rule(
            previous_product_uom_qty=previous_product_uom_qty
        )
