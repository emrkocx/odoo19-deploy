import re

from dateutil.relativedelta import relativedelta

from odoo import api, fields, models
from odoo.tools import email_normalize, html2plaintext

from ..hooks import (
    _configure_automations,
    _configure_sources,
    _configure_stages,
    _configure_tags,
    _configure_teams,
    _enable_leads,
)


class CrmLead(models.Model):
    _inherit = "crm.lead"

    crm_flow_activity_key = fields.Char(copy=False)
    stage_is_lost = fields.Boolean(related="stage_id.is_lost_stage", readonly=True)
    stage_is_completed = fields.Boolean(related="stage_id.is_completed_stage", readonly=True)
    stage_is_invoice = fields.Boolean(related="stage_id.is_invoice_stage", readonly=True)

    # Kontak e-posta ve telefonu (firmadan ayrı göstermek için)
    contact_email = fields.Char(
        related='partner_id.email',
        string='Kontak E-Postası',
        readonly=True,
    )
    contact_phone = fields.Char(
        related='partner_id.phone',
        string='Kontak Telefonu',
        readonly=True,
    )

    product_line_ids = fields.One2many(
        "crm.lead.product.line",
        "lead_id",
        string="Products",
        copy=True,
    )

    def _crm_clean_setup_stage_activity_map(self):
        return {
            "Yeni Lead": {
                "activity_xmlid": "mail.mail_activity_data_todo",
                "summary": "Yeni leadi değerlendir",
                "note": "Lead kaydını değerlendir ve ilk temas planını oluştur.",
                "deadline_days": 1,
                "key": "new_lead",
            },
            "İletişime Geçildi": {
                "activity_xmlid": "mail.mail_activity_data_call",
                "summary": "Telefon görüşmesini tamamla",
                "note": "Müşteriyle ilk telefon görüşmesini yap ve ihtiyaçları netleştir.",
                "deadline_days": 0,
                "key": "contacted",
            },
            "Teklif Hazırlanıyor": {
                "activity_xmlid": "mail.mail_activity_data_todo",
                "summary": "Teklifi hazırla",
                "note": "Teklif içeriğini ve fiyatlamayı tamamla.",
                "deadline_days": 1,
                "key": "prepare_quote",
            },
            "Teklif Gönderildi": {
                "activity_xmlid": "mail.mail_activity_data_email",
                "summary": "Teklif follow-up yap",
                "note": "Gönderilen teklif için geri dönüş takibi yap.",
                "deadline_days": 2,
                "key": "quote_followup",
            },
            "Müşteri Bekleniyor": {
                "activity_xmlid": "mail.mail_activity_data_todo",
                "summary": "Müşteri geri dönüşünü kontrol et",
                "note": "Bekleyen müşteri geri dönüşünü takip et.",
                "deadline_days": 3,
                "key": "waiting_customer",
            },
            "Pazarlık": {
                "activity_xmlid": "mail.mail_activity_data_meeting",
                "summary": "Pazarlık toplantısını planla",
                "note": "Pazarlık aşaması için toplantı veya görüşme organize et.",
                "deadline_days": 1,
                "key": "negotiation",
            },
        }

    def _crm_clean_setup_activity_summaries(self):
        return [vals["summary"] for vals in self._crm_clean_setup_stage_activity_map().values()]

    def _crm_clean_setup_clear_stage_activities(self):
        summaries = self._crm_clean_setup_activity_summaries()
        activities = self.env["mail.activity"].search([
            ("res_model", "=", "crm.lead"),
            ("res_id", "in", self.ids),
            ("summary", "in", summaries),
        ])
        if activities:
            activities.unlink()

    def _crm_clean_setup_prepare_sale_order_line_vals(self):
        self.ensure_one()
        return [
            (
                0,
                0,
                {
                    "product_id": line.product_id.id,
                    "name": line.name or line.product_id.display_name,
                    "product_uom_qty": line.product_uom_qty or 1.0,
                    "price_unit": line.price_unit or line.product_id.lst_price,
                },
            )
            for line in self.product_line_ids.filtered("product_id")
        ]

    def _crm_clean_setup_prepare_sale_order_vals(self):
        self.ensure_one()
        vals = {
            "partner_id": self.partner_id.id,
            "opportunity_id": self.id,
            "origin": self.name,
        }
        if self.company_id:
            vals["company_id"] = self.company_id.id
        if self.team_id:
            vals["team_id"] = self.team_id.id
        if self.user_id:
            vals["user_id"] = self.user_id.id
        order_lines = self._crm_clean_setup_prepare_sale_order_line_vals()
        if order_lines:
            vals["order_line"] = order_lines
        return vals

    def _crm_clean_setup_ensure_partner(self):
        for lead in self.filtered(lambda l: not l.partner_id and (l.partner_name or l.contact_name or l.email_from)):
            partner = lead._find_matching_partner()
            if not partner:
                lead.with_context(default_user_id=lead.user_id.id)._handle_partner_assignment(
                    create_missing=True,
                    with_parent=False,
                )
                partner = lead.partner_id or lead._find_matching_partner()
            if partner and not lead.partner_id:
                lead.partner_id = partner.id

    def _crm_clean_setup_sync_sale_documents(self):
        sale_order_model = self.env["sale.order"]
        for lead in self:
            if lead.type != "opportunity":
                continue
            if lead.order_ids.filtered_domain(lead._get_lead_sale_order_domain()):
                continue

            lead._crm_clean_setup_ensure_partner()
            if not lead.partner_id:
                continue

            quotations = lead.order_ids.filtered(lambda order: order.state in ("draft", "sent"))
            if quotations:
                quotation = quotations[:1]
                if quotation.order_line:
                    quotation.action_confirm()
                continue

            sale_order_model.create(lead._crm_clean_setup_prepare_sale_order_vals())

    def _crm_clean_setup_sync_after_stage_change(self):
        model_id = self.env["ir.model"]._get_id("crm.lead")
        mapping = self._crm_clean_setup_stage_activity_map()
        for lead in self:
            if not lead.stage_id:
                continue
            if lead.stage_id.is_lost_stage:
                lead.with_context(crm_clean_skip_stage_sync=True).write({
                    "probability": 0,
                    "automated_probability": 0,
                    "crm_flow_activity_key": False,
                })
                lead._crm_clean_setup_clear_stage_activities()
                continue
            if lead.stage_id.is_won:
                lead._crm_clean_setup_clear_stage_activities()
                lead.crm_flow_activity_key = False
                lead._crm_clean_setup_sync_sale_documents()
                continue

            config = mapping.get(lead.stage_id.name)
            if not config:
                continue

            lead._crm_clean_setup_clear_stage_activities()
            activity_type = self.env.ref(config["activity_xmlid"], raise_if_not_found=False)
            if not activity_type:
                continue

            deadline = fields.Date.context_today(lead) + relativedelta(days=config["deadline_days"])
            self.env["mail.activity"].create({
                "res_model_id": model_id,
                "res_id": lead.id,
                "activity_type_id": activity_type.id,
                "user_id": lead.user_id.id or self.env.user.id,
                "summary": config["summary"],
                "note": config["note"],
                "date_deadline": deadline,
            })
            lead.crm_flow_activity_key = config["key"]

    def _crm_clean_setup_apply_source_assignment(self):
        for lead in self.filtered(lambda l: l.source_id.crm_default_user_id and not l.user_id):
            lead.with_context(crm_clean_skip_assignment=True).write({
                "user_id": lead.source_id.crm_default_user_id.id,
            })

    @api.model
    def _crm_clean_setup_get_initial_stage(self, team_id=False):
        return self._stage_find(team_id=team_id, domain=[("fold", "=", False)], limit=1)

    @api.model
    def _crm_clean_setup_message_fingerprint(self, msg_dict):
        subject = (msg_dict.get("subject") or "").strip().casefold()
        email_from = email_normalize(msg_dict.get("from") or msg_dict.get("email_from") or "", strict=False) or ""
        body = html2plaintext(msg_dict.get("body") or "")
        body = re.sub(r"\s+", " ", body).strip().casefold()
        return subject, email_from, body

    @api.model
    def _crm_clean_setup_find_recent_mail_duplicate(self, msg_dict, custom_values=None):
        custom_values = custom_values or {}
        subject, email_from, body = self._crm_clean_setup_message_fingerprint(msg_dict)
        if not subject and not email_from and not body:
            return self.browse()

        team_id = custom_values.get("team_id")
        lead_type = custom_values.get("type")
        recent_domain = [("create_date", ">=", fields.Datetime.subtract(fields.Datetime.now(), minutes=10))]
        if team_id:
            recent_domain.append(("team_id", "=", team_id))
        if lead_type:
            recent_domain.append(("type", "=", lead_type))
        if email_from:
            recent_domain.append(("email_normalized", "=", email_from))
        if subject:
            recent_domain.append(("name", "=", msg_dict.get("subject")))

        recent_leads = self.search(recent_domain, order="id desc", limit=10)
        for lead in recent_leads:
            lead_subject, lead_email, lead_body = self._crm_clean_setup_message_fingerprint({
                "subject": lead.name,
                "email_from": lead.email_from,
                "body": lead.description,
            })
            if (lead_subject, lead_email, lead_body) == (subject, email_from, body):
                return lead
        return self.browse()

    @api.model
    def message_new(self, msg_dict, custom_values=None):
        custom_values = dict(custom_values or {})
        if not custom_values.get("stage_id"):
            initial_stage = self._crm_clean_setup_get_initial_stage(team_id=custom_values.get("team_id"))
            if initial_stage:
                custom_values["stage_id"] = initial_stage.id

        duplicate_lead = self._crm_clean_setup_find_recent_mail_duplicate(msg_dict, custom_values=custom_values)
        if duplicate_lead:
            return duplicate_lead

        if not custom_values.get("description") and msg_dict.get("body"):
            custom_values["description"] = html2plaintext(msg_dict.get("body"))

        return super().message_new(msg_dict, custom_values=custom_values)

    @api.onchange('commercial_partner_id')
    def _onchange_commercial_partner_id(self):
        """Firma seçilince:
        1. Yıldızlı (default) kontak varsa → partner_id'ye otomatik set et.
        2. Kontak yoksa → e-posta ve telefonu firmadan doldur.
        """
        super()._onchange_commercial_partner_id()
        for lead in self:
            if not lead.commercial_partner_id:
                continue
            company = lead.commercial_partner_id
            # Yıldızlı kontak varsa otomatik seç (partner_id zaten seçili değilse)
            default_contact = getattr(company, 'default_contact_id', False)
            if default_contact and not lead.partner_id:
                lead.partner_id = default_contact
                # email/phone _compute_email_from tarafından partner üzerinden doldurulur
                continue
            # Yıldızlı kontak yok ve partner_id de yok → firmadan doldur
            if not lead.partner_id:
                if company.email:
                    lead.email_from = company.email
                if company.phone:
                    lead.phone = company.phone

    @api.depends('partner_id.email', 'partner_id.commercial_partner_id.email')
    def _compute_email_from(self):
        """E-postayı kontak yerine firmadan al.

        Bağımlılık zinciri: partner_id → res.partner.commercial_partner_id (stored) → email.
        crm.lead.commercial_partner_id (stored olmayan) kullanılmaz — SQL hatası verir.
        """
        for lead in self:
            # res.partner.commercial_partner_id: kontak ise parent şirket, şirket ise kendisi
            company = lead.partner_id.commercial_partner_id
            if company and company.email:
                lead.email_from = company.email
            elif lead.partner_id.email:
                lead.email_from = lead.partner_id.email

    def _inverse_email_from(self):
        """Lead e-postasını partner kaydına geri yazmayı engelle.
        Firma e-postası lead'den bağımsız olmalı.
        """
        pass  # senkronizasyonu kapat

    @api.depends('partner_id.phone', 'partner_id.commercial_partner_id.phone')
    def _compute_phone(self):
        """Telefonu kontak yerine firmadan al.

        Bağımlılık zinciri: partner_id → res.partner.commercial_partner_id (stored) → phone.
        crm.lead.commercial_partner_id (stored olmayan) kullanılmaz — SQL hatası verir.
        """
        for lead in self:
            company = lead.partner_id.commercial_partner_id
            if company and company.phone:
                lead.phone = company.phone
            elif lead.partner_id.phone:
                lead.phone = lead.partner_id.phone

    def _inverse_phone(self):
        """Lead telefonunu partner kaydına geri yazmayı engelle.
        Firma telefonu lead'den bağımsız olmalı.
        """
        pass  # senkronizasyonu kapat

    @api.depends('email_from', 'partner_id')
    def _compute_partner_email_update(self):
        """Uyarı rozetini tamamen kapat — e-posta sync devre dışı."""
        self.partner_email_update = False

    @api.depends('phone', 'partner_id')
    def _compute_partner_phone_update(self):
        """Uyarı rozetini tamamen kapat — telefon sync devre dışı."""
        self.partner_phone_update = False

    @api.depends('partner_id', 'partner_name')
    def _compute_commercial_partner_id(self):
        """Firma alanını düzelt: partner_id firmanın kendisiyse de commercial_partner_id'yi doldur.
        Base compute, partner_id == commercial_partner_id olduğunda False döndürür — bu Firma
        alanını boş gösterir. Burada bu durumu yakalayıp firmayı gösteriyoruz.
        """
        super()._compute_commercial_partner_id()
        for lead in self:
            if not lead.commercial_partner_id and lead.partner_id and lead.partner_id.is_company:
                lead.commercial_partner_id = lead.partner_id

    @api.model_create_multi
    def create(self, vals_list):
        """Firma seçilip kontak girilmediğinde Odoo base create,
        partner_id'yi otomatik olarak firmaya set eder (crm_lead.py line ~818).
        Bu davranış Kontak alanında firma adının görünmesine yol açar.
        Bunu önlemek için: commercial_partner_id var ama partner_id yoksa,
        commercial_partner_id'yi vals'dan çıkarıp partner_name'i set ediyoruz.
        Böylece partner_id False kalır, commercial_partner_id ise partner_name
        üzerinden name-matching ile çözümlenir.
        """
        clean_vals_list = []
        for vals in vals_list:
            cv = dict(vals)
            if not cv.get("stage_id"):
                initial_stage = self._crm_clean_setup_get_initial_stage(team_id=cv.get("team_id"))
                if initial_stage:
                    cv["stage_id"] = initial_stage.id
            # Sadece firma seçilmiş, kontak girilmemiş → partner_id auto-set'i engelle
            if not cv.get("partner_id") and cv.get("commercial_partner_id"):
                company = self.env["res.partner"].browse(cv["commercial_partner_id"])
                if company.is_company:
                    # commercial_partner_id'yi kaldır (base create artık partner_id set etmez)
                    # partner_name'i set et (Firma alanı name-matching ile çözümlenir)
                    cv["partner_name"] = cv.get("partner_name") or company.name
                    del cv["commercial_partner_id"]
            clean_vals_list.append(cv)
        leads = super().create(clean_vals_list)
        leads._crm_clean_setup_apply_source_assignment()
        leads._crm_clean_setup_sync_after_stage_change()
        return leads

    @api.model
    def _crm_clean_setup_refresh_configuration(self):
        _enable_leads(self.env)
        _configure_teams(self.env)
        _configure_sources(self.env)
        _configure_tags(self.env)
        _configure_stages(self.env)
        _configure_automations(self.env)
        return True

    def write(self, vals):
        stage_changed = "stage_id" in vals and not self.env.context.get("crm_clean_skip_stage_sync")
        source_changed = "source_id" in vals and not self.env.context.get("crm_clean_skip_assignment")
        result = super().write(vals)
        if source_changed:
            self._crm_clean_setup_apply_source_assignment()
        if stage_changed:
            self._crm_clean_setup_sync_after_stage_change()
        return result
