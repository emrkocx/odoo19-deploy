# -*- coding: utf-8 -*-
import re
from collections import defaultdict
from datetime import datetime

from odoo import SUPERUSER_ID, api, fields, models, _
from odoo.exceptions import UserError
from odoo.tools import float_is_zero
from odoo.tools.safe_eval import safe_eval
from odoo.tools.float_utils import float_round


class PurchaseOrder(models.Model):
    _inherit = 'purchase.order'

    vendor_contact_id = fields.Many2one(
        'res.partner',
        string='Tedarikçi Kontak',
        domain="[('parent_id', '=', partner_id), ('type', '=', 'contact')]",
        help='Tedarikçi firmanın ilgili kişisi (isteğe bağlı).',
    )

    @api.onchange('partner_id')
    def _onchange_partner_id_reset_vendor_contact(self):
        """Tedarikçi değiştiğinde:
        1. Önceki kontak seçimini sıfırla.
        2. Tedarikçi firmanın yıldızlı (default) kontağı varsa otomatik seç.
        """
        self.vendor_contact_id = False
        if self.partner_id:
            default_contact = getattr(self.partner_id, 'default_contact_id', False)
            if default_contact:
                self.vendor_contact_id = default_contact

    x_crm_konu = fields.Char(
        string='CRM Konu',
        compute='_compute_x_crm_konu',
        store=True,
    )
    amount_discount_total = fields.Monetary(
        string='İndirim',
        currency_field='currency_id',
        compute='_compute_discount_summary_amounts',
    )
    has_discount_total = fields.Boolean(
        string='İndirim Var',
        compute='_compute_discount_summary_amounts',
    )

    def _format_tr_currency_amount(self, amount, currency=None):
        self.ensure_one()
        currency = currency or self.currency_id or self.company_id.currency_id or self.env.company.currency_id
        decimals = currency.decimal_places if currency else 2
        formatted_amount = f"{(amount or 0.0):,.{decimals}f}".replace(",", "_").replace(".", ",").replace("_", ".")
        if not currency or not currency.symbol:
            return formatted_amount
        return f"{formatted_amount} {currency.symbol}"

    def _format_document_core_name(self, name):
        if not name:
            return ""
        if re.match(r'^[A-Z]-', name):
            return name
        if len(name) > 1 and name[0].isalpha() and name[1].isdigit():
            return f"{name[0]}-{name[1:]}"
        return name

    @api.depends('origin')
    def _compute_x_crm_konu(self):
        for order in self:
            crm_name = False

            sale_order = getattr(order, 'sale_order_id', False)
            if sale_order:
                opportunity = getattr(sale_order, 'opportunity_id', False)
                crm_name = getattr(opportunity, 'name', False) or False

            if not crm_name:
                opportunity = getattr(order, 'opportunity_id', False)
                crm_name = getattr(opportunity, 'name', False) or False

            crm_name = crm_name or order.origin or False

            if crm_name and '-' in crm_name:
                crm_name = crm_name.split('-', 1)[1].strip()

            order.x_crm_konu = crm_name or False

    def _get_procurement_reference_name(self):
        self.ensure_one()
        lead = self.crm_lead_id
        if not lead:
            return self._format_document_core_name(self.name or "")

        crm_code = lead._get_crm_code_for_documents()
        if not crm_code:
            return self._format_document_core_name(self.name or "")
        crm_code = crm_code.lstrip("-")

        rfqs = lead.rfq_ids.sorted(key=lambda order: (order.create_date or fields.Datetime.now(), order.id))
        suffix = 1
        for index, rfq in enumerate(rfqs, start=1):
            if rfq.id == self.id:
                suffix = index
                break
        return f"P-{crm_code}-{suffix:03d}"

    def _get_document_reference_name(self, doc_prefix):
        self.ensure_one()
        base_name = self._get_procurement_reference_name()
        if not base_name:
            return ""
        return f"{doc_prefix}-{base_name}"

    def _get_mkf_reference_name(self):
        self.ensure_one()
        return self._get_document_reference_name('MKF')

    def _get_ttf_reference_name(self):
        self.ensure_one()
        return self._get_document_reference_name('TTF')

    def _get_tsf_reference_name(self):
        self.ensure_one()
        return self._get_document_reference_name('TSF')

    def _format_tax_rate_label(self, rate):
        self.ensure_one()
        rounded = float_round(rate or 0.0, precision_digits=2)
        if abs(rounded - round(rounded)) < 1e-9:
            printable = str(int(round(rounded)))
        else:
            printable = ('%.2f' % rounded).rstrip('0').rstrip('.').replace('.', ',')
        return _('KDV %%{rate}').format(rate=printable)

    def _get_effective_tax_group_values(self):
        self.ensure_one()
        company = self.company_id
        order_currency = self.currency_id or company.currency_id
        company_currency = company.currency_id
        conversion_date = fields.Date.to_date(self.date_order) if self.date_order else fields.Date.context_today(self)
        buckets = defaultdict(lambda: {'tax_amount_currency': 0.0, 'tax_amount': 0.0})

        for line in self.order_line.filtered(lambda item: not item.display_type):
            taxes = line._get_effective_tax_ids().filtered(
                lambda tax: tax.amount_type in ('percent', 'division')
            )
            if not taxes:
                continue

            effective_rate = float_round(sum(taxes.mapped('amount')), precision_digits=2)
            if abs(effective_rate) < 1e-9:
                continue

            source_currency = line.line_currency_id or order_currency or company_currency
            unit_price = line.line_price_unit if line.line_price_unit not in (False, None) else line.price_unit
            tax_details = line._get_effective_tax_details(
                currency=source_currency,
                unit_price=unit_price,
            )
            tax_amount = (tax_details['total_included'] or 0.0) - (tax_details['total_excluded'] or 0.0)
            if abs(tax_amount) < 1e-9:
                continue

            tax_amount_currency = tax_amount
            if source_currency != order_currency:
                tax_amount_currency = line._convert_currency_amount(
                    tax_amount,
                    source_currency=source_currency,
                    target_currency=order_currency,
                    company=company,
                    date=conversion_date,
                )

            tax_amount_company_currency = tax_amount_currency
            if order_currency != company_currency:
                tax_amount_company_currency = line._convert_currency_amount(
                    tax_amount_currency,
                    source_currency=order_currency,
                    target_currency=company_currency,
                    company=company,
                    date=conversion_date,
                )

            buckets[effective_rate]['tax_amount_currency'] += tax_amount_currency
            buckets[effective_rate]['tax_amount'] += tax_amount_company_currency

        return [
            {
                'rate': rate,
                'group_name': self._format_tax_rate_label(rate),
                'tax_amount_currency': float_round(
                    values['tax_amount_currency'],
                    precision_rounding=order_currency.rounding,
                ),
                'tax_amount': float_round(
                    values['tax_amount'],
                    precision_rounding=company_currency.rounding,
                ),
            }
            for rate, values in sorted(buckets.items(), key=lambda item: item[0])
        ]

    def _get_mkf_vendor_order(self, purchase_lines, rfqs=None):
        self.ensure_one()
        purchase_lines = purchase_lines.filtered(lambda line: not line.display_type)
        rfqs = rfqs or self.env['purchase.order']

        vendors = (purchase_lines.mapped('order_id').mapped('partner_id') or rfqs.mapped('partner_id')).sorted('name')
        if not vendors or not purchase_lines:
            return vendors

        line_rows = list(dict.fromkeys([
            (
                line.product_id.id or False,
                round((line.product_qty or 0.0), 6),
                line.product_uom_id.id or False,
            )
            for line in purchase_lines
        ]))

        vendor_keys = {}
        for vendor in vendors:
            vendor_lines = purchase_lines.filtered(lambda line: line.order_id.partner_id == vendor)
            positions = []
            for index, row_key in enumerate(line_rows):
                if vendor_lines.filtered(
                    lambda line: (
                        (line.product_id.id or False) == row_key[0]
                        and round((line.product_qty or 0.0), 6) == row_key[1]
                        and (line.product_uom_id.id or False) == row_key[2]
                    )
                ):
                    positions.append(index)
            vendor_keys[vendor.id] = (positions, vendor.name or '')

        return vendors.sorted(key=lambda vendor: vendor_keys.get(vendor.id, ([], vendor.name or '')))

    @api.depends(
        'order_line.discount',
        'order_line.product_qty',
        'order_line.line_price_unit',
        'order_line.price_unit',
        'order_line.line_currency_id',
        'currency_id',
        'company_id',
        'date_order',
    )
    def _compute_discount_summary_amounts(self):
        for order in self:
            currency = order.currency_id or order.company_id.currency_id
            company = order.company_id or self.env.company
            conversion_date = fields.Date.to_date(order.date_order) if order.date_order else fields.Date.context_today(order)
            discount_total = 0.0

            for line in order.order_line.filtered(lambda item: not item.display_type):
                source_currency = line.line_currency_id or order.currency_id or company.currency_id
                unit_price = line.line_price_unit if line.line_price_unit not in (False, None) else line.price_unit
                gross_subtotal = (unit_price or 0.0) * (line.product_qty or 0.0)
                net_subtotal = line._get_effective_tax_details(
                    currency=source_currency,
                    unit_price=unit_price,
                )['total_excluded'] or 0.0
                line_discount_total = gross_subtotal - net_subtotal
                if abs(line_discount_total) < 1e-9:
                    continue
                if source_currency != currency:
                    line_discount_total = line._convert_currency_amount(
                        line_discount_total,
                        source_currency=source_currency,
                        target_currency=currency,
                        company=company,
                        date=conversion_date,
                    )
                discount_total += line_discount_total

            if currency:
                discount_total = currency.round(discount_total)
                rounding = currency.rounding
            else:
                rounding = 0.01
            order.amount_discount_total = max(0.0, discount_total)
            order.has_discount_total = order.amount_discount_total > (rounding / 2.0)

    crm_sales_approval_state = fields.Selection(
        selection=[
            ('sale_approved_ready', 'Satış Onaylandı - Sipariş Geçilebilir'),
            ('sale_not_selected', 'Sipariş Uygun Görülmedi'),
        ],
        string='Satış Onay Durumu',
        copy=False,
        tracking=True,
    )

    def _get_receipt_creation_lines(self):
        self.ensure_one()
        lines = self.order_line.filtered(lambda line: not line.display_type)
        confirmed_lines = lines.filtered('crm_sale_confirmed_state')
        return confirmed_lines or lines

    def _creation_message(self):
        self.ensure_one()
        if self.state in ('draft', 'sent'):
            return _("Teklif Talep Formu Oluşturuldu.")
        return super()._creation_message()

    def _notify_get_groups(self, message, groups):
        groups = super()._notify_get_groups(message, groups)
        self.ensure_one()
        if self.state in ('draft', 'sent'):
            for _group_name, _group_method, group_data in groups:
                button_access = group_data.get('button_access')
                if button_access:
                    button_access['title'] = _('Teklif Talebini Görüntüle')
        return groups

    def _notify_get_recipients_groups(self, message, model_description, msg_vals=False):
        groups = super()._notify_get_recipients_groups(
            message, model_description, msg_vals=msg_vals
        )
        self.ensure_one()
        if self.state in ('draft', 'sent'):
            for _group_name, _group_method, group_data in groups:
                button_access = group_data.get('button_access')
                if button_access:
                    button_access['title'] = _('Teklif Talebini Görüntüle')
        return groups

    def _notify_get_recipients_groups_fillup(self, groups, model_description, msg_vals=False):
        groups = super()._notify_get_recipients_groups_fillup(
            groups, model_description, msg_vals=msg_vals
        )
        self.ensure_one()
        if self.state in ('draft', 'sent'):
            for _group_name, _group_func, group_data in groups:
                button_access = group_data.get('button_access')
                if button_access:
                    button_access['title'] = _('Teklif Talebini Görüntüle')
        return groups

    def action_rfq_send(self):
        self.ensure_one()
        tracked_orders = self.filtered(lambda order: order.state in ('draft', 'sent'))
        result = super().action_rfq_send()

        # Only apply selected-lines template for "Send PO" flow (send_rfq=False).
        # For "Send RFQ" flow (send_rfq=True), let the standard RFQ template through.
        if isinstance(result, dict) and not self.env.context.get('send_rfq', False):
            raw_context = result.get('context') or {}
            if isinstance(raw_context, str):
                try:
                    raw_context = safe_eval(raw_context, {})
                except Exception:
                    raw_context = {}
            action_context = dict(raw_context or {})
            default_template = self.env.ref(
                'coflow_crm_rfq_products_v19.email_template_edi_purchase_done_selected',
                raise_if_not_found=False,
            )
            if default_template:
                action_context['default_template_id'] = default_template.id
                action_context['default_use_template'] = True
                action_context['default_model'] = 'purchase.order'
                action_context['default_res_ids'] = [self.id]
            else:
                action_context['default_template_id'] = False
                action_context['default_use_template'] = False
            result['context'] = action_context

        for order in tracked_orders.exists():
            order.message_post(body=_("Teklif Talep Formu Oluşturuldu."))
        return result

    def get_selected_amount_total_for_mail(self):
        self.ensure_one()
        total_amount, _currency = self._get_selected_amount_total_and_currency_for_mail()
        return total_amount

    def _get_selected_lines_for_mail(self):
        self.ensure_one()
        return self.order_line.filtered(
            lambda line: not line.display_type and (line.crm_alt_selected_state or line.crm_alt_selected)
        )

    def _get_selected_currency_for_mail(self):
        self.ensure_one()
        selected_lines = self._get_selected_lines_for_mail()
        return (
            selected_lines[:1].line_currency_id
            or self.currency_id
            or self.company_id.currency_id
            or self.env.company.currency_id
        )

    def _get_selected_amount_total_and_currency_for_mail(self):
        self.ensure_one()
        selected_lines = self._get_selected_lines_for_mail()
        display_currency = self._get_selected_currency_for_mail()
        if not selected_lines:
            return 0.0, display_currency

        company = self.company_id or self.env.company
        conversion_date = self.date_order or fields.Date.context_today(self)
        total_amount = 0.0
        for line in selected_lines:
            source_currency = line.line_currency_id or self.currency_id or company.currency_id
            tax_details = line._get_effective_tax_details(
                currency=source_currency,
                unit_price=line.line_price_unit if line.line_price_unit not in (False, None) else line.price_unit,
            )
            line_total = tax_details.get('total_included') or 0.0
            if source_currency != display_currency:
                line_total = line._convert_currency_amount(
                    line_total,
                    source_currency=source_currency,
                    target_currency=display_currency,
                    company=company,
                    date=conversion_date,
                )
            total_amount += line_total

        if display_currency:
            total_amount = float_round(
                total_amount,
                precision_rounding=display_currency.rounding,
            )
        return total_amount, display_currency

    def _get_vendor_contact_for_mail(self):
        self.ensure_one()
        partner = self.partner_id
        if partner and partner.parent_id and not partner.is_company:
            return partner
        company_partner = partner.commercial_partner_id if partner else self.env['res.partner']
        child_contacts = company_partner.with_context(active_test=False).child_ids
        prioritized = child_contacts.filtered(
            lambda p: (not p.is_company) and p.type in ('contact', 'other', 'invoice', 'delivery')
        )
        if prioritized:
            return prioritized[0]
        fallback = child_contacts.filtered(lambda p: not p.is_company)
        return fallback[:1]

    def get_vendor_contact_name_for_mail(self):
        self.ensure_one()
        contact = self._get_vendor_contact_for_mail()
        return (contact and contact.name) or self.partner_id.name or ''

    def get_selected_amount_total_for_mail_display(self):
        self.ensure_one()
        total_amount, display_currency = self._get_selected_amount_total_and_currency_for_mail()
        return self._format_tr_currency_amount(total_amount, currency=display_currency)

    def button_confirm(self):
        pre_states = {order.id: order.state for order in self}
        result = super().button_confirm()
        confirmed_orders = self.filtered(
            lambda order: pre_states.get(order.id) != 'purchase' and order.state == 'purchase'
        )
        for order in confirmed_orders:
            order.message_post(body=_("Satınalma Siparişi oluşturuldu."))
        return result

    def _create_picking(self):
        stock_picking = self.env['stock.picking']
        for order in self.filtered(lambda po: po.state == 'purchase'):
            receipt_lines = order._get_receipt_creation_lines()
            if any(product.type == 'consu' for product in receipt_lines.product_id):
                order = order.with_company(order.company_id)
                pickings = order.picking_ids.filtered(lambda picking: picking.state not in ('done', 'cancel'))
                if not pickings:
                    picking = stock_picking.with_user(SUPERUSER_ID).create(order._prepare_picking())
                    pickings = picking
                else:
                    picking = pickings[0]
                moves = receipt_lines._create_stock_moves(picking)
                moves = moves.filtered(lambda move: move.state not in ('done', 'cancel'))._action_confirm()
                seq = 0
                for move in sorted(moves, key=lambda move: move.date):
                    seq += 5
                    move.sequence = seq
                moves._action_assign()
                forward_pickings = self.env['stock.picking']._get_impacted_pickings(moves)
                (pickings | forward_pickings).action_confirm()
                picking.message_post_with_source(
                    'mail.message_origin_link',
                    render_values={'self': picking, 'origin': order},
                    subtype_xmlid='mail.mt_note',
                )
        return True

    @api.depends('order_line.price_subtotal', 'order_line.line_price_subtotal_try', 'company_id', 'currency_id')
    def _amount_all(self):
        super()._amount_all()
        try_currency = self.env.ref('base.TRY', raise_if_not_found=False)
        if not try_currency:
            try_currency = self.env['res.currency'].search([('name', '=', 'TRY')], limit=1)
        for order in self:
            if not order.currency_id or not try_currency or order.currency_id != try_currency:
                continue
            lines = order.order_line.filtered(lambda l: not l.display_type)
            untaxed_try = float_round(
                sum(lines.mapped('line_price_subtotal_try')),
                precision_rounding=order.currency_id.rounding,
            )
            total_try = float_round(
                sum(lines.mapped('price_total_try')),
                precision_rounding=order.currency_id.rounding,
            )
            order.amount_untaxed = untaxed_try
            order.amount_total = total_try
            order.amount_tax = float_round(
                total_try - untaxed_try,
                precision_rounding=order.currency_id.rounding,
            )

    @api.depends_context('lang')
    @api.depends(
        'order_line.price_subtotal',
        'order_line.discount',
        'currency_id',
        'company_id',
        'order_line.tax_ids',
        'order_line.effective_tax_rate',
        'order_line.line_price_unit',
        'order_line.product_qty',
        'order_line.line_currency_id',
        'amount_discount_total',
    )
    def _compute_tax_totals(self):
        super()._compute_tax_totals()
        for order in self:
            if not order.company_id or not order.tax_totals:
                continue

            subtotals = order.tax_totals.get('subtotals') or []
            if not subtotals:
                continue

            template_group = (subtotals[0].get('tax_groups') or [{}])[0]
            tax_groups = order._get_effective_tax_group_values()
            subtotals[0]['formatted_amount'] = order._format_tr_currency_amount(
                subtotals[0].get('base_amount_currency'),
                order.currency_id,
            )
            subtotals[0]['tax_groups'] = [
                {
                    **template_group,
                    'id': f"effective_tax_{index}_{tax_group['rate']}",
                    'group_name': tax_group['group_name'],
                    'tax_amount_currency': tax_group['tax_amount_currency'],
                    'tax_amount': tax_group['tax_amount'],
                    'formatted_tax_amount': order._format_tr_currency_amount(
                        tax_group['tax_amount_currency'],
                        order.currency_id,
                    ),
                }
                for index, tax_group in enumerate(tax_groups)
            ]
            for subtotal in subtotals[1:]:
                subtotal['tax_groups'] = []
            order.tax_totals['has_tax_groups'] = bool(subtotals[0]['tax_groups'])
            order.tax_totals['discount_amount_currency'] = order.amount_discount_total or 0.0
            order.tax_totals['show_discount_amount'] = bool(order.has_discount_total)
            order.tax_totals['discount_label'] = _('İndirim Tutarı')
            order.tax_totals['formatted_amount_total'] = order._format_tr_currency_amount(
                order.tax_totals.get('total_amount_currency'),
                order.currency_id,
            )

    def init(self):
        """Force legacy TTF report actions to use the current template.
        This handles stale database action ids that may remain after upgrades.
        """
        purchase_model = self.env.ref('purchase.model_purchase_order', raise_if_not_found=False)
        ttf_paperformat = self.env.ref(
            'coflow_crm_rfq_products_v19.paperformat_purchase_order_ttf_v2',
            raise_if_not_found=False,
        )
        reports = self.env['ir.actions.report'].sudo().search([
            ('model', '=', 'purchase.order'),
            ('name', '=', 'TTF Yazdır'),
        ])
        if reports:
            vals = {
                'report_name': 'coflow_crm_rfq_products_v19.ttf_template_v3',
                'report_file': 'coflow_crm_rfq_products_v19.ttf_template_v3',
            }
            if purchase_model:
                vals['binding_model_id'] = purchase_model.id
                vals['binding_type'] = 'report'
            reports.write(vals)
            for lang in ('en_US', 'tr_TR'):
                reports.with_context(lang=lang).sudo().write({
                    'print_report_name': "'%s' % (object._get_ttf_reference_name() or '')"
                })

        standard_report = self.env.ref('purchase.action_report_purchase_order', raise_if_not_found=False)
        if standard_report:
            vals = {
                'report_name': 'coflow_crm_rfq_products_v19.sf_template_v1',
                'report_file': 'coflow_crm_rfq_products_v19.sf_template_v1',
            }
            if ttf_paperformat:
                vals['paperformat_id'] = ttf_paperformat.id
            standard_report.sudo().write(vals)
            for lang in ('en_US', 'tr_TR'):
                standard_report.with_context(lang=lang).sudo().write({
                    'print_report_name': "'%s' % (object._get_tsf_reference_name() or '')"
                })

    def action_print_ttf_v3(self):
        self.ensure_one()
        return self.env.ref('coflow_crm_rfq_products_v19.action_report_purchase_order_ttf_v3').report_action(self)

    action_user_id = fields.Many2one(
        comodel_name='res.users',
        string='İşlemi Yapan',
        default=lambda self: self.env.user,
        copy=False,
        tracking=True,
    )
    crm_lead_id = fields.Many2one(
        comodel_name='crm.lead',
        string='CRM Fırsat',
        index=True,
        ondelete='set null',
        tracking=True,
        copy=True,  # Alternatif oluştururken kopyalansın
        help='Bu RFQ ile ilişkili CRM Lead/Fırsat',
    )
    crm_stage_label = fields.Selection(
        selection=[
            ('won', 'Kazanıldı'),
            ('lost', 'Kaybedildi'),
            ('completed', 'Tamamlandı'),
            ('invoice', 'Fatura'),
        ],
        string='Etiket',
        compute='_compute_crm_stage_label',
        store=True,
    )

    @api.depends(
        'crm_lead_id.stage_id.is_won',
        'crm_lead_id.stage_id.is_lost_stage',
        'crm_lead_id.stage_id.is_completed_stage',
        'crm_lead_id.stage_id.is_invoice_stage',
    )
    def _compute_crm_stage_label(self):
        for order in self:
            stage = order.crm_lead_id.stage_id
            if stage.is_won:
                order.crm_stage_label = 'won'
            elif stage.is_lost_stage:
                order.crm_stage_label = 'lost'
            elif stage.is_completed_stage:
                order.crm_stage_label = 'completed'
            elif stage.is_invoice_stage:
                order.crm_stage_label = 'invoice'
            else:
                order.crm_stage_label = False
    sale_terms = fields.Text(string="Satış Şartları")
    purchase_terms = fields.Text(string="Satınalma Şartları")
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

    currency_id_display = fields.Many2one(
        comodel_name='res.currency',
        string=_('Para Birimi (Görüntüleme)'),
        related='currency_id',
        readonly=True,
    )
    amount_total_display = fields.Monetary(
        string=_('Toplam (Görüntüleme)'),
        currency_field='currency_id_display',
        compute='_compute_amount_total_display',
        readonly=True,
    )
    amount_untaxed_display = fields.Monetary(
        string=_('KDV Hariç Toplam (Görüntüleme)'),
        currency_field='currency_id_display',
        compute='_compute_amount_total_display',
        readonly=True,
    )
    line_currency_id = fields.Many2one(
        comodel_name='res.currency',
        string='Satır Dövizi',
        help='Varsayılan satır dövizi. Mevcut satır fiyatlarını otomatik çevirmeden yeni satırlara uygulanır.',
    )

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

    def get_tender_best_lines(self):
        """Keep standard behavior but tolerate missing planned dates."""
        product_to_best_price_line = defaultdict(lambda: self.env['purchase.order.line'])
        product_to_best_date_line = defaultdict(lambda: self.env['purchase.order.line'])
        product_qty_to_best_price_unit = defaultdict(lambda: self.env['purchase.order.line'])
        po_alternatives = self | self.alternative_po_ids

        for line in po_alternatives.order_line:
            if not line.product_qty or line.state in ['cancel', 'purchase']:
                continue

            product_uom = line.product_uom_id or getattr(line, 'product_uom', False)
            qty_rounding = (product_uom.rounding if product_uom else 0.0001) or 0.0001
            qty_key = float_round(line.product_qty or 0.0, precision_rounding=qty_rounding)
            unit_group_key = (line.product_id.id, product_uom.id if product_uom else False, qty_key)

            if line.price_total_cc:
                if not product_to_best_price_line[line.product_id]:
                    product_to_best_price_line[line.product_id] = line
                else:
                    price_subtotal = line.price_total_cc
                    current_price_subtotal = product_to_best_price_line[line.product_id][0].price_total_cc
                    if current_price_subtotal > price_subtotal:
                        product_to_best_price_line[line.product_id] = line
                    elif current_price_subtotal == price_subtotal:
                        product_to_best_price_line[line.product_id] |= line

            price_unit_display = None
            for fname in ('price_unit_try', 'line_price_unit_try', 'line_price_unit', 'price_unit'):
                if fname in line._fields:
                    val = line[fname]
                    if val not in (False, None):
                        price_unit_display = val
                        break
            if price_unit_display is None and line.product_qty and line.price_total_cc:
                price_unit_display = line.price_total_cc / line.product_qty
            if price_unit_display is not None:
                current_price_unit_line = product_qty_to_best_price_unit[unit_group_key]
                current_price_unit = None
                if current_price_unit_line:
                    best_line = current_price_unit_line[0]
                    for fname in ('price_unit_try', 'line_price_unit_try', 'line_price_unit', 'price_unit'):
                        if fname in best_line._fields:
                            best_val = best_line[fname]
                            if best_val not in (False, None):
                                current_price_unit = best_val
                                break
                    if current_price_unit is None and best_line.product_qty and best_line.price_total_cc:
                        current_price_unit = best_line.price_total_cc / best_line.product_qty

                if current_price_unit is None or current_price_unit > price_unit_display:
                    product_qty_to_best_price_unit[unit_group_key] = line
                elif float_is_zero((current_price_unit - price_unit_display), precision_rounding=line.company_currency_id.rounding):
                    product_qty_to_best_price_unit[unit_group_key] |= line

            current_best_line = product_to_best_date_line[line.product_id]
            if not current_best_line:
                product_to_best_date_line[line.product_id] = line
                continue

            current_date = current_best_line[0].date_planned or datetime.max
            line_date = line.date_planned or datetime.max
            if current_date > line_date:
                product_to_best_date_line[line.product_id] = line
            elif current_date == line_date:
                product_to_best_date_line[line.product_id] |= line

        best_price_ids = set()
        best_date_ids = set()
        best_price_unit_ids = set()
        for lines in product_to_best_price_line.values():
            best_price_ids.update(lines.ids)
        for lines in product_to_best_date_line.values():
            best_date_ids.update(lines.ids)
        for lines in product_qty_to_best_price_unit.values():
            best_price_unit_ids.update(lines.ids)
        return list(best_price_ids), list(best_date_ids), list(best_price_unit_ids)

    def action_compare_alternative_lines(self):
        """Force compare action to use module-specific TRY compare list view."""
        self.ensure_one()
        ctx = dict(
            self.env.context,
            search_default_groupby_product=True,
            search_default_crm_selected=True,
            purchase_order_id=self.id,
        )
        view_id = self.env.ref(
            'coflow_crm_rfq_products_v19.purchase_order_line_compare_tree_try'
        ).id
        search_view_id = self.env.ref(
            'coflow_crm_rfq_products_v19.purchase_order_line_compare_search_crm'
        ).id
        return {
            'name': _('Compare Order Lines'),
            'type': 'ir.actions.act_window',
            'view_mode': 'list',
            'res_model': 'purchase.order.line',
            'views': [(view_id, 'list')],
            'search_view_id': [search_view_id, 'search'],
            'domain': [('order_id', 'in', (self | self.alternative_po_ids).ids), ('display_type', '=', False)],
            'context': ctx,
        }


    @api.onchange('crm_lead_id')
    def _onchange_crm_lead_id_clear_pricing(self):
        if not self.crm_lead_id:
            return
        for line in self.order_line.filtered(lambda l: not l.display_type):
            line.price_unit = 0.0
            if hasattr(line, 'technical_price_unit'):
                line.technical_price_unit = -1.0
            line.tax_ids = False

    @api.depends('amount_total')
    def _compute_amount_total_display(self):
        for order in self:
            order.amount_untaxed_display = order.amount_untaxed
            order.amount_total_display = order.amount_total

    @api.onchange('line_currency_id')
    def _onchange_line_currency_id_apply_to_lines(self):
        for order in self:
            if not order.line_currency_id:
                continue
            for line in order.order_line.filtered(lambda l: not l.display_type and not l.line_currency_id):
                line.line_currency_id = order.line_currency_id
                if line.line_price_unit is False:
                    line.line_price_unit = line.price_unit

    @api.onchange('currency_id')
    def _onchange_currency_id_recompute_lines_from_original(self):
        for order in self:
            if not order.currency_id:
                continue
            company = order.company_id or self.env.company
            conversion_date = order.date_order or fields.Date.context_today(order)
            for line in order.order_line.filtered(lambda l: not l.display_type):
                current_line_currency = line.line_currency_id or order._origin.currency_id or order.currency_id
                if not line.original_currency_id:
                    line.original_currency_id = current_line_currency
                if line.original_price_unit in (False, None):
                    line.original_price_unit = line.line_price_unit or line.price_unit or 0.0

                line.line_currency_id = order.currency_id
                line.line_price_unit = line._prepare_price_from_original(order.currency_id, company, conversion_date)
                line.price_unit = line.line_price_unit

    def _apply_original_price_on_currency_change(self):
        for order in self:
            if not order.currency_id:
                continue
            for line in order.order_line.filtered(lambda l: not l.display_type):
                line.with_context(force_original_conversion=True).write({
                    'line_currency_id': order.currency_id.id,
                })

    def write(self, vals):
        res = super().write(vals)
        if 'currency_id' in vals:
            self._apply_original_price_on_currency_change()
        if 'line_currency_id' in vals:
            for order in self.filtered('line_currency_id'):
                for line in order.order_line.filtered(lambda l: not l.display_type and not l.line_currency_id):
                    line.with_context(skip_line_currency_mass_update=True).write({
                        'line_currency_id': order.line_currency_id.id,
                    })
        if 'sale_terms' in vals and not self.env.context.get('skip_sale_terms_cross_sync'):
            for order in self.filtered('crm_lead_id'):
                lead = order.crm_lead_id.sudo()
                if lead.sale_terms != order.sale_terms:
                    lead.with_context(skip_sale_terms_cross_sync=True).write({
                        'sale_terms': order.sale_terms,
                    })
                sibling_purchase_orders = lead.rfq_ids.filtered(
                    lambda rfq: rfq.id != order.id and rfq.sale_terms != order.sale_terms
                )
                if sibling_purchase_orders:
                    sibling_purchase_orders.with_context(skip_sale_terms_cross_sync=True).write({
                        'sale_terms': order.sale_terms,
                    })
                related_sale_orders = lead.order_ids.sudo().filtered(
                    lambda sale_order: sale_order.sale_terms != order.sale_terms
                )
                if related_sale_orders:
                    related_sale_orders.with_context(skip_sale_terms_cross_sync=True).write({
                        'sale_terms': order.sale_terms,
                    })
        return res


    def action_create_alternative_from_crm(self):
        """
        CRM Lead formundaki RFQ listesinden Alternative RFQ oluşturma wizard'ını aç.
        Bu metod Odoo'nun standart 'purchase.order.make.alternative' wizard'ını kullanır.
        """
        self.ensure_one()

        # Check if the alternative wizard model exists
        wizard_model = 'purchase.order.make.alternative'
        if wizard_model not in self.env:
            raise UserError(_(
                "Alternatif RFQ özelliği bu Odoo versiyonunda mevcut değil.\n\n"
                "Bu özelliği kullanmak için:\n"
                "1. 'purchase_requisition' modülünün yüklü olduğundan emin olun\n"
                "2. Odoo 19'da bu özellik değişmiş veya kaldırılmış olabilir\n\n"
                "Lütfen sistem yöneticinize başvurun."
            ))

        # Purchase Agreements özelliğinin aktif olup olmadığını kontrol et
        # Odoo 18'de bu özellik 'purchase.group_purchase_alternatives' grubu ile kontrol edilir
        if not self.env.user.has_group('purchase.group_purchase_alternatives'):
            # Ayar action'ına yönlendir
            raise UserError(_(
                "Alternatif RFQ özelliğini kullanmak için 'Purchase Agreements' ayarı aktif olmalıdır.\n\n"
                "Ayarı aktifleştirmek için:\n"
                "Satınalma > Yapılandırma > Ayarlar > Siparişler > Purchase Agreements\n\n"
                "Bu ayar aktifleştirildiğinde alternatif RFQ oluşturabilirsiniz."
            ))

        # State kontrolü - sadece draft veya sent durumlarında alternatif oluşturulabilir
        if self.state not in ('draft', 'sent'):
            raise UserError(_(
                "Alternatif RFQ sadece 'Taslak' veya 'Gönderildi' durumundaki RFQ'lar için oluşturulabilir.\n"
                "Mevcut durum: %s"
            ) % dict(self._fields['state'].selection).get(self.state, self.state))

        # Odoo standart wizard'ını aç
        # Context'e default_crm_lead_id ekliyoruz ki wizard yeni RFQ oluştururken
        # crm_lead_id otomatik olarak set edilsin
        return {
            'type': 'ir.actions.act_window',
            'name': _('Alternatif Oluştur'),
            'res_model': wizard_model,
            'view_mode': 'form',
            'target': 'new',
            'context': {
                'active_model': 'purchase.order',
                'active_id': self.id,
                'active_ids': [self.id],
                # crm_lead_id'yi alternatif RFQ'ya aktarmak için
                'default_crm_lead_id': self.crm_lead_id.id if self.crm_lead_id else False,
                # Satış şartlarını alternatif RFQ'ya aktarmak için
                'default_sale_terms': self.sale_terms,
                'default_sale_payment_term_id': self.sale_payment_term_id.id,
                'default_sale_delivery_time_days': self.sale_delivery_time_days,
                'default_sale_delivery_method': self.sale_delivery_method,
                'default_sale_delivery_location': self.sale_delivery_location,
                'default_sale_transportation_included': self.sale_transportation_included,
                'default_sale_vat_included': self.sale_vat_included,
                'default_sale_advance_rate': self.sale_advance_rate,
                'default_sale_installation_required': self.sale_installation_required,
                'default_sale_special_order_terms': self.sale_special_order_terms,
                # Satınalma şartlarını alternatif RFQ'ya aktarmak için
                'default_purchase_terms': self.purchase_terms,
                'default_purchase_payment_term_id': self.purchase_payment_term_id.id,
                'default_purchase_delivery_time_days': self.purchase_delivery_time_days,
                'default_purchase_delivery_method': self.purchase_delivery_method,
                'default_purchase_delivery_location': self.purchase_delivery_location,
                'default_purchase_transportation_included': self.purchase_transportation_included,
                'default_purchase_vat_included': self.purchase_vat_included,
                'default_purchase_advance_rate': self.purchase_advance_rate,
                'default_purchase_installation_required': self.purchase_installation_required,
                'default_purchase_special_order_terms': self.purchase_special_order_terms,
                # Wizard'ın default'larını da geç
                'default_origin_po_id': self.id,
                'default_copy_products': True,
            },
        }

    @api.model_create_multi
    def create(self, vals_list):
        origin_po_id = self.env.context.get('default_origin_po_id')
        lead_id_from_context = self.env.context.get('default_crm_lead_id')
        for vals in vals_list:
            vals.setdefault('action_user_id', self.env.user.id)
        if origin_po_id:
            origin_po = self.env['purchase.order'].browse(origin_po_id)
            if origin_po:
                for vals in vals_list:
                    if not vals.get('crm_lead_id'):
                        vals['crm_lead_id'] = origin_po.crm_lead_id.id
                    purchase_defaults = {
                        'purchase_terms': origin_po.purchase_terms,
                        'purchase_payment_term_id': origin_po.purchase_payment_term_id.id,
                        'purchase_delivery_time_days': origin_po.purchase_delivery_time_days,
                        'purchase_delivery_method': origin_po.purchase_delivery_method,
                        'purchase_delivery_location': origin_po.purchase_delivery_location,
                        'purchase_transportation_included': origin_po.purchase_transportation_included,
                        'purchase_vat_included': origin_po.purchase_vat_included,
                        'purchase_advance_rate': origin_po.purchase_advance_rate,
                        'purchase_installation_required': origin_po.purchase_installation_required,
                        'purchase_special_order_terms': origin_po.purchase_special_order_terms,
                    }
                    for field_name, value in purchase_defaults.items():
                        if field_name not in vals:
                            vals[field_name] = value
        elif lead_id_from_context:
            lead = self.env['crm.lead'].browse(lead_id_from_context)
            if lead:
                for vals in vals_list:
                    if not vals.get('crm_lead_id'):
                        vals['crm_lead_id'] = lead.id
                    sale_defaults = {
                        'sale_terms': lead.sale_terms,
                        'sale_payment_term_id': lead.sale_payment_term_id.id,
                        'sale_delivery_time_days': lead.sale_delivery_time_days,
                        'sale_delivery_method': lead.sale_delivery_method,
                        'sale_delivery_location': lead.sale_delivery_location,
                        'sale_transportation_included': lead.sale_transportation_included,
                        'sale_vat_included': lead.sale_vat_included,
                        'sale_advance_rate': lead.sale_advance_rate,
                        'sale_installation_required': lead.sale_installation_required,
                        'sale_special_order_terms': lead.sale_special_order_terms,
                    }
                    purchase_defaults = {
                        'purchase_terms': lead.purchase_terms,
                        'purchase_payment_term_id': lead.purchase_payment_term_id.id,
                        'purchase_delivery_time_days': lead.purchase_delivery_time_days,
                        'purchase_delivery_method': lead.purchase_delivery_method,
                        'purchase_delivery_location': lead.purchase_delivery_location,
                        'purchase_transportation_included': lead.purchase_transportation_included,
                        'purchase_vat_included': lead.purchase_vat_included,
                        'purchase_advance_rate': lead.purchase_advance_rate,
                        'purchase_installation_required': lead.purchase_installation_required,
                        'purchase_special_order_terms': lead.purchase_special_order_terms,
                    }
                    for field_name, value in {**sale_defaults, **purchase_defaults}.items():
                        if field_name not in vals:
                            vals[field_name] = value
        orders = super().create(vals_list)

        # Ensure CRM-based numbering even if default sequence already set name.
        orders_to_number = orders.filtered(lambda o: o.crm_lead_id)
        for order in orders_to_number:
            lead = order.crm_lead_id
            crm_code = lead._get_crm_code_for_documents()
            if not crm_code:
                continue
            expected_prefix = f"P{crm_code}-"
            if order.name and order.name.startswith(expected_prefix):
                continue
            lead._lock_for_crm_doc_sequence()
            next_suffix = lead._get_next_crm_doc_suffix(
                doc_prefix='P',
                model_name='purchase.order',
                lead_field='crm_lead_id',
            )
            order.name = f"P{crm_code}-{next_suffix:03d}"

        return orders
