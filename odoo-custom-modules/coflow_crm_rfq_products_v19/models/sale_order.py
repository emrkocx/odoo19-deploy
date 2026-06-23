import logging
import re
from decimal import Decimal, InvalidOperation, ROUND_DOWN, ROUND_HALF_UP

from markupsafe import Markup
from odoo import _, api, fields, models
from odoo.exceptions import UserError
from odoo.tools import formatLang, html_escape

_logger = logging.getLogger(__name__)


class SaleOrder(models.Model):
    _inherit = 'sale.order'

    def _truncate_rate_precision(self, value, digits=3):
        if value in (False, None):
            return 0.0
        try:
            quant = Decimal("1").scaleb(-int(digits))
            return float(Decimal(str(value)).quantize(quant, rounding=ROUND_DOWN))
        except (InvalidOperation, TypeError, ValueError):
            return float(value or 0.0)

    amount_discount_total = fields.Monetary(
        string='İndirim',
        currency_field='currency_id',
        compute='_compute_discount_summary_amounts',
    )
    amount_untaxed_gross = fields.Monetary(
        string='Vergi Hariç Tutar (Brüt)',
        currency_field='currency_id',
        compute='_compute_discount_summary_amounts',
    )
    amount_untaxed_net = fields.Monetary(
        string='Vergi Hariç Net Tutar',
        currency_field='currency_id',
        compute='_compute_discount_summary_amounts',
    )
    has_discount_total = fields.Boolean(
        string='İndirim Var',
        compute='_compute_discount_summary_amounts',
    )
    sale_totals_summary_html = fields.Html(
        string='Toplam Özeti',
        compute='_compute_sale_totals_summary_html',
        sanitize=False,
    )

    def _format_document_core_name(self, name):
        if not name:
            return ''
        if re.match(r'^[A-Z]-', name):
            return name
        if len(name) > 1 and name[0].isalpha() and name[1].isdigit():
            return f"{name[0]}-{name[1:]}"
        return name

    def _get_stf_procurement_reference_name(self):
        self.ensure_one()
        lead = self.opportunity_id or getattr(self, 'crm_lead_id', False)
        if not lead:
            return self._format_document_core_name(self.name or '')

        alt_lines = self.env['crm.lead.alternative.product'].sudo().search([
            ('lead_id', '=', lead.id),
            ('sale_order_line_id', 'in', self.order_line.ids),
            ('purchase_order_line_id', '!=', False),
        ], order='id')
        rfq = alt_lines.mapped('purchase_order_line_id.order_id')[:1]
        if not rfq:
            rfq = lead.rfq_ids.sorted(
                key=lambda order: (order.create_date or fields.Datetime.now(), order.id)
            )[:1]
        if rfq:
            return rfq._get_procurement_reference_name()

        crm_code = lead._get_crm_code_for_documents()
        if crm_code:
            crm_code = crm_code.lstrip('-')
            suffix = (self.name or '').rsplit('-', 1)[-1]
            if suffix.isdigit():
                return f"P-{crm_code}-{int(suffix):03d}"
            return f"P-{crm_code}-001"

        return self._format_document_core_name(self.name or '')

    def _get_stf_reference_name(self):
        self.ensure_one()
        base_name = self._get_stf_procurement_reference_name()
        if not base_name:
            return ''
        return f"STF-{base_name}"

    def _creation_message(self):
        self.ensure_one()
        return _('Satış Teklifi Oluşturuldu')

    def _notify_get_groups(self, message, groups):
        groups = super()._notify_get_groups(message, groups)
        self.ensure_one()
        for _group_name, _group_method, group_data in groups:
            button_access = group_data.get('button_access')
            if button_access:
                button_access['title'] = _('Teklifi Görüntüle')
        return groups

    def _notify_get_recipients_groups(self, message, model_description, msg_vals=False):
        groups = super()._notify_get_recipients_groups(
            message, model_description, msg_vals=msg_vals
        )
        self.ensure_one()
        for _group_name, _group_method, group_data in groups:
            button_access = group_data.get('button_access')
            if button_access:
                button_access['title'] = _('Teklifi Görüntüle')
        return groups

    def _notify_get_recipients_groups_fillup(self, groups, model_description, msg_vals=False):
        groups = super()._notify_get_recipients_groups_fillup(
            groups, model_description, msg_vals=msg_vals
        )
        self.ensure_one()
        for _group_name, _group_func, group_data in groups:
            button_access = group_data.get('button_access')
            if button_access:
                button_access['title'] = _('Teklifi Görüntüle')
        return groups

    sale_terms = fields.Text(string='Satış Şartları')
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
            ('exwork', 'Fabrika Teslim (Exwork)'),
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

    x_requires_manager_approval = fields.Boolean(
        string=_('Yönetici Onayı Gerekli'),
        default=False,
        copy=False,
    )
    x_manager_approved = fields.Boolean(
        string=_('Yönetici Onayladı'),
        default=False,
        copy=False,
    )
    crm_revision_index = fields.Integer(
        string=_('CRM Revizyon İndeksi'),
        readonly=True,
        copy=False,
    )
    crm_revision_code = fields.Char(
        string=_('CRM Revizyonu'),
        compute='_compute_crm_revision_code',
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
        'opportunity_id.stage_id.is_won',
        'opportunity_id.stage_id.is_lost_stage',
        'opportunity_id.stage_id.is_completed_stage',
        'opportunity_id.stage_id.is_invoice_stage',
    )
    def _compute_crm_stage_label(self):
        for order in self:
            stage = order.opportunity_id.stage_id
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

    @api.model
    def _get_default_eur_pricelist(self):
        eur_currency = self.env['res.currency'].search([('name', '=', 'EUR')], limit=1)
        if not eur_currency:
            return self.env['product.pricelist']
        company = self.env.company
        pricelist_model = self.env['product.pricelist'].sudo().with_context(active_test=False)
        return pricelist_model.search([
            ('currency_id', '=', eur_currency.id),
            '|', ('company_id', '=', company.id), ('company_id', '=', False),
        ], order='company_id desc, id', limit=1) or pricelist_model.search([
            ('currency_id', '=', eur_currency.id),
        ], order='company_id desc, id', limit=1)

    @api.model
    def default_get(self, fields_list):
        values = super().default_get(fields_list)
        if not values.get('pricelist_id'):
            eur_pricelist = self._get_default_eur_pricelist()
            if eur_pricelist:
                values['pricelist_id'] = eur_pricelist.id
        return values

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

    @api.depends('amount_undiscounted', 'amount_untaxed', 'currency_id', 'order_line.line_price_subtotal', 'order_line.display_type')
    def _compute_discount_summary_amounts(self):
        def _round_3(value):
            return float(Decimal(str(value or 0.0)).quantize(Decimal("0.001"), rounding=ROUND_HALF_UP))

        for order in self:
            currency = order.currency_id or order.company_id.currency_id
            rounding = currency.rounding if currency else 0.01
            priced_lines = order.order_line.filtered(lambda line: not line.display_type)
            undiscounted = sum(
                _round_3((line.price_unit or 0.0) * (line.product_uom_qty or 0.0))
                for line in priced_lines
            )
            net_untaxed = sum(_round_3(line.line_price_subtotal or 0.0) for line in priced_lines)
            discount_total = max(0.0, undiscounted - net_untaxed)
            if currency:
                discount_total = currency.round(discount_total)
            order.amount_untaxed_gross = undiscounted
            order.amount_discount_total = discount_total
            order.amount_untaxed_net = net_untaxed
            order.has_discount_total = discount_total > (rounding / 2.0)

    @api.depends(
        'amount_undiscounted',
        'amount_untaxed_gross',
        'amount_discount_total',
        'amount_untaxed_net',
        'amount_total',
        'amount_tax',
        'tax_totals',
        'currency_id',
    )
    def _compute_sale_totals_summary_html(self):
        for order in self:
            currency = order.currency_id or order.company_id.currency_id
            if not currency:
                order.sale_totals_summary_html = False
                continue

            def _fmt(amount):
                return formatLang(self.env, amount or 0.0, currency_obj=currency)

            rows = [
                (_('Vergi Hariç Tutar'), _fmt(order.amount_untaxed_gross or 0.0), True),
            ]
            if order.has_discount_total:
                rows.append(( _('İndirim'), _fmt(order.amount_discount_total), False))
                rows.append(( _('Vergi Hariç Net Tutar'), _fmt(order.amount_untaxed_net), False))

            tax_groups = []
            for subtotal in (order.tax_totals or {}).get('subtotals') or []:
                tax_groups.extend(subtotal.get('tax_groups') or [])
            tax_total_for_summary = 0.0
            for tax_group in tax_groups:
                group_tax_amount = tax_group.get('tax_amount_currency') or 0.0
                tax_total_for_summary += group_tax_amount
                rows.append((
                    tax_group.get('group_name') or _('KDV'),
                    _fmt(group_tax_amount),
                    False,
                ))
            if not tax_groups and order.amount_tax:
                tax_total_for_summary = order.amount_tax
                rows.append(( _('KDV'), _fmt(order.amount_tax), False))

            summary_total = (order.amount_untaxed_net or 0.0) + (tax_total_for_summary or 0.0)
            rows.append(( _('Toplam'), _fmt(summary_total), True))

            html_rows = []
            for label, amount, strong in rows:
                row_class = 'fw-bold' if strong else ''
                html_rows.append(Markup(
                    '<tr>'
                    '<td class="{row_class}" style="padding: 2px 0 2px 16px; white-space: nowrap;">{label}</td>'
                    '<td class="{row_class}" style="padding: 2px 0 2px 24px; text-align: right; white-space: nowrap;">{amount}</td>'
                    '</tr>'
                ).format(
                    row_class=row_class,
                    label=html_escape(label),
                    amount=html_escape(amount),
                ))
            order.sale_totals_summary_html = Markup(
                '<table style="margin-left: auto; width: auto;"><tbody>{rows}</tbody></table>'
            ).format(rows=Markup('').join(html_rows))

    @api.model_create_multi
    def create(self, vals_list):
        eur_pricelist = self._get_default_eur_pricelist()
        revision_counts = {}
        for vals in vals_list:
            if eur_pricelist and not vals.get('pricelist_id'):
                vals['pricelist_id'] = eur_pricelist.id
            if 'x_requires_manager_approval' not in vals and 'x_manager_approved' not in vals:
                vals['x_requires_manager_approval'] = True
                vals['x_manager_approved'] = False
            opportunity_id = vals.get('opportunity_id')
            if opportunity_id and not vals.get('crm_revision_index'):
                if opportunity_id not in revision_counts:
                    revision_counts[opportunity_id] = self.search_count([
                        ('opportunity_id', '=', opportunity_id),
                    ])
                revision_counts[opportunity_id] += 1
                vals['crm_revision_index'] = revision_counts[opportunity_id]
        orders = super().create(vals_list)
        # Ensure CRM-based numbering even if default sequence already set name.
        orders_to_number = orders.filtered(lambda o: o.opportunity_id)
        for order in orders_to_number:
            lead = order.opportunity_id
            crm_code = lead._get_crm_code_for_documents()
            if not crm_code:
                continue
            expected_prefix = f"S{crm_code}-"
            if order.name and order.name.startswith(expected_prefix):
                continue
            lead._lock_for_crm_doc_sequence()
            next_suffix = lead._get_next_crm_doc_suffix(
                doc_prefix='S',
                model_name='sale.order',
                lead_field='opportunity_id',
            )
            order.name = f"S{crm_code}-{next_suffix:03d}"
        return orders

    def _compute_crm_revision_code(self):
        for order in self:
            revision_index = order.crm_revision_index
            if not revision_index and order.opportunity_id:
                sorted_orders = order.opportunity_id.order_ids.sorted(
                    key=lambda so: (so.create_date or fields.Datetime.now(), so.id)
                )
                for index, sale_order in enumerate(sorted_orders, start=1):
                    if sale_order.id == order.id:
                        revision_index = index
                        break
            if order.name and revision_index:
                order.crm_revision_code = f"{order.name}.{revision_index:02d}"
            else:
                order.crm_revision_code = order.name or False

    def action_quotation_sent(self):
        self._check_manager_approval_or_raise()
        return super().action_quotation_sent()

    def action_quotation_send(self):
        self._check_manager_approval_or_raise()
        return super().action_quotation_send()

    def action_confirm(self):
        self._check_manager_approval_or_raise()
        pre_states = {order.id: order.state for order in self}
        result = super().action_confirm()
        confirmed_orders = self.filtered(
            lambda order: pre_states.get(order.id) != 'sale' and order.state == 'sale'
        )
        for order in confirmed_orders:
            order.message_post(body=_('Satış Siparişi Oluşturuldu'))
        confirmed_orders._mark_related_rfqs_sale_approved_ready()
        return result

    def action_draft(self):
        # When a canceled CRM-linked order is turned back into quotation,
        # restart approval flow to prevent direct send/confirm.
        was_canceled = {order.id: order.state == 'cancel' for order in self}
        res = super().action_draft()
        orders_to_reapprove = self.filtered(
            lambda o: was_canceled.get(o.id) and o.state == 'draft'
        )
        if orders_to_reapprove:
            orders_to_reapprove = orders_to_reapprove.sudo()
            orders_to_reapprove.write({
                'x_requires_manager_approval': True,
                'x_manager_approved': False,
            })
            related_leads = orders_to_reapprove._get_related_leads().sudo()
            if related_leads:
                related_leads._move_to_manager_approval_stage_on_quote()
            orders_to_reapprove.invalidate_recordset(['x_manager_approved', 'x_requires_manager_approval'])
            orders_to_reapprove._schedule_manager_approval_activity()
        return res

    def action_manager_approve(self):
        if not self.env.user.has_group('coflow_crm_rfq_products_v19.group_crm_full_access'):
            raise UserError(_('Bu işlem için CRM tam erişim yetkisi gereklidir.'))
        orders = self.sudo()
        orders.write({
            'x_manager_approved': True,
            'x_requires_manager_approval': False,
        })
        related_leads = orders._get_related_leads().sudo()
        if related_leads:
            related_leads._move_to_sales_quote_stage_on_manager_approval()
        orders.invalidate_recordset(['x_manager_approved', 'x_requires_manager_approval'])
        for order in orders:
            requester = order.create_uid
            if requester and requester.partner_id:
                if requester.partner_id not in order.message_partner_ids:
                    order.message_subscribe(partner_ids=[requester.partner_id.id])
                order.message_post(
                    body=_('Yönetici onayı verildi.'),
                    subtype_xmlid='mail.mt_comment',
                    partner_ids=[requester.partner_id.id],
                )
                todo_type = self.env.ref('mail.mail_activity_data_todo', raise_if_not_found=False)
                if todo_type:
                    order.activity_schedule(
                        activity_type_id=todo_type.id,
                        user_id=requester.id,
                        summary=_('Yönetici onayı verildi.'),
                        note=_('Yönetici onayı verildi.'),
                        date_deadline=fields.Date.today(),
                    )
        todo_type = self.env.ref('mail.mail_activity_data_todo', raise_if_not_found=False)
        if todo_type:
            activities = self.activity_ids.filtered(
                lambda a: a.activity_type_id == todo_type
                and a.summary == _('CRM Mukayese üzerinden yeni satış teklifi oluşturuldu, yönetici onayı bekliyor.')
            )
            if activities:
                activities.action_done()
        return {'type': 'ir.actions.client', 'tag': 'reload'}

    def action_request_manager_approval(self):
        orders = self.sudo()
        orders.write({
            'x_requires_manager_approval': True,
            'x_manager_approved': False,
        })
        related_leads = orders._get_related_leads()
        if related_leads:
            related_leads._move_to_manager_approval_stage_on_quote()
        orders.invalidate_recordset(['x_manager_approved', 'x_requires_manager_approval'])
        orders._schedule_manager_approval_activity()

    def _mark_related_rfqs_sale_approved_ready(self):
        rfqs = self.mapped('opportunity_id.rfq_ids').sudo().filtered(
            lambda rfq: rfq.state in ('draft', 'sent', 'to approve', 'purchase')
        )
        if not rfqs:
            return
        for rfq in rfqs:
            order_lines = rfq.order_line.filtered(lambda line: not line.display_type)
            has_selected_line = any(line._has_confirmed_sale_from_line() for line in order_lines)
            if has_selected_line:
                rfq.crm_sales_approval_state = 'sale_approved_ready'
                rfq.message_post(body=_('Bağlı satış siparişi onaylandı. RFQ durumu "Satış Onaylandı - Sipariş Geçilebilir" olarak işaretlendi.'))
            else:
                rfq.crm_sales_approval_state = 'sale_not_selected'
                rfq.message_post(body=_('Bağlı satış siparişi onaylandı ancak bu RFQ üzerinden hiçbir kalem seçilmedi. RFQ durumu "Sipariş Uygun Görülmedi" olarak işaretlendi.'))

    def _check_manager_approval_or_raise(self):
        for order in self:
            order_sudo = order.sudo()
            order_sudo.invalidate_recordset(['x_manager_approved', 'x_requires_manager_approval'])
            if order_sudo.x_manager_approved:
                continue
            if not order_sudo.x_requires_manager_approval:
                order_sudo.write({
                    'x_requires_manager_approval': True,
                    'x_manager_approved': False,
                })
                order_sudo.invalidate_recordset(['x_manager_approved', 'x_requires_manager_approval'])
                order_sudo._schedule_manager_approval_activity()
            raise UserError(_('Yönetici onayı bekleniyor'))

    def _schedule_manager_approval_activity(self):
        todo_type = self.env.ref('mail.mail_activity_data_todo', raise_if_not_found=False)
        manager_group = self.env.ref('sales_team.group_sale_manager', raise_if_not_found=False)
        if not todo_type or not manager_group:
            return
        users = manager_group.user_ids
        summary = _('CRM Mukayese üzerinden yeni satış teklifi oluşturuldu, yönetici onayı bekliyor.')
        for order in self.filtered('x_requires_manager_approval'):
            existing = order.activity_ids.filtered(
                lambda a: a.activity_type_id == todo_type
                and a.user_id in users
                and a.summary == summary
            )
            existing_user_ids = set(existing.mapped('user_id').ids)
            for user in users:
                if user.id in existing_user_ids:
                    continue
                order.activity_schedule(
                    activity_type_id=todo_type.id,
                    user_id=user.id,
                    summary=summary,
                    note=summary,
                    date_deadline=fields.Date.today(),
                )

    def _auto_mark_related_leads_won(self):
        leads = self._get_related_leads()
        if not leads:
            return
        for lead in leads:
            if lead.stage_id and lead.stage_id.is_won:
                continue
            won_stage = self._get_won_stage_for_lead(lead)
            if not won_stage:
                _logger.warning(
                    "No won stage found for crm.lead %s (team_id=%s).",
                    lead.id,
                    lead.team_id.id if lead.team_id else None,
                )
                continue
            lead_ctx = lead.with_context(skip_stage_authorization=True).sudo()
            lead_ctx.write({'stage_id': won_stage.id})
            lead_ctx.message_post(
                body='Teklif e-posta ile gönderildi, otomatik olarak Kazanıldı aşamasına alındı.'
            )

    def _get_related_leads(self):
        leads = self.env['crm.lead']
        for order in self:
            lead = False
            if hasattr(order, 'opportunity_id'):
                lead = order.opportunity_id
            if not lead and hasattr(order, 'crm_lead_id'):
                lead = order.crm_lead_id
            if lead:
                leads |= lead
        return leads

    def _get_won_stage_for_lead(self, lead):
        domain = [('is_won', '=', True)]
        if lead.team_id:
            domain += ['|', ('team_ids', 'in', lead.team_id.id), ('team_ids', '=', False)]
        return self.env['crm.stage'].search(domain, order='sequence, id', limit=1)

    @api.onchange('pricelist_id')
    def _onchange_pricelist_id_recompute_line_currency_amounts(self):
        for order in self:
            if not order.pricelist_id:
                continue

            target_currency = order.currency_id
            if not target_currency:
                continue

            company = order.company_id or self.env.company
            date = order.date_order or fields.Date.context_today(order)
            previous_currency = order._origin.currency_id or order.currency_id

            for line in order.order_line.filtered(lambda l: not l.display_type):
                source_currency = line.line_currency_id or previous_currency or target_currency
                source_amount = line.line_price_unit

                if (
                    line.manual_pricing_currency_id
                    and previous_currency
                    and line.manual_pricing_currency_id == previous_currency
                    and line.manual_pricing_unit_price not in (False, None)
                ):
                    source_currency = line.manual_pricing_currency_id
                    source_amount = line.manual_pricing_unit_price
                elif source_amount in (False, None):
                    source_amount = line.price_unit
                if source_amount in (False, None):
                    source_currency = line.pricing_base_currency_id or source_currency
                    source_amount = line.pricing_base_unit_price
                if source_amount in (False, None):
                    source_amount = 0.0

                # Treat the currently visible line amount as the new conversion base.
                line.pricing_base_currency_id = source_currency
                line.pricing_base_unit_price = source_amount or 0.0

                if source_currency != target_currency:
                    converted_amount = source_currency._convert(
                        source_amount or 0.0,
                        target_currency,
                        company,
                        date,
                    )
                else:
                    converted_amount = source_amount or 0.0
                converted_amount = order._truncate_rate_precision(converted_amount, 3)
                line.price_unit = converted_amount
                line.line_price_unit = converted_amount
                line.line_currency_id = target_currency

    def _sync_order_line_crm_alternatives(self):
        for order in self:
            order.order_line._sync_linked_crm_alternative_sale_values()

    def write(self, vals):
        res = super().write(vals)
        if {'pricelist_id', 'currency_id', 'order_line'} & set(vals.keys()):
            self._sync_order_line_crm_alternatives()
        if 'sale_terms' not in vals or self.env.context.get('skip_sale_terms_cross_sync'):
            return res

        for order in self:
            lead = (order.opportunity_id or getattr(order, 'crm_lead_id', False)).sudo()
            if not lead:
                continue
            if lead.sale_terms != order.sale_terms:
                lead.with_context(skip_sale_terms_cross_sync=True).write({
                    'sale_terms': order.sale_terms,
                })
            related_purchase_orders = lead.rfq_ids.sudo().filtered(
                lambda rfq: rfq.sale_terms != order.sale_terms
            )
            if related_purchase_orders:
                related_purchase_orders.with_context(skip_sale_terms_cross_sync=True).write({
                    'sale_terms': order.sale_terms,
                })
            sibling_sale_orders = lead.order_ids.sudo().filtered(
                lambda sale_order: sale_order.id != order.id and sale_order.sale_terms != order.sale_terms
            )
            if sibling_sale_orders:
                sibling_sale_orders.with_context(skip_sale_terms_cross_sync=True).write({
                    'sale_terms': order.sale_terms,
                })
        return res
