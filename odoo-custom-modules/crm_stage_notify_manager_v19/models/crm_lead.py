import re
import unicodedata

from odoo import fields, models


STAGE_TO_GROUP_XMLID = {
    "degerlendirme yonetici": "coflow_crm_rfq_products_v19.group_crm_full_access",
    "evaluation manager": "coflow_crm_rfq_products_v19.group_crm_full_access",
    "tedarikci arastirma satinalma": "purchase.group_purchase_user",
    "supplier research purchase": "purchase.group_purchase_user",
    "mukayese onayi yonetici": "coflow_crm_rfq_products_v19.group_crm_full_access",
    "comparison approval manager": "coflow_crm_rfq_products_v19.group_crm_full_access",
    "satis teklifi hazirla satis": "sales_team.group_sale_salesman",
    "prepare sales quotation sales": "sales_team.group_sale_salesman",
    "prepare sales quote sales": "sales_team.group_sale_salesman",
    "satis teklif onayi yonetici": "coflow_crm_rfq_products_v19.group_crm_full_access",
    "sales quotation approval manager": "coflow_crm_rfq_products_v19.group_crm_full_access",
    "sales quote approval manager": "coflow_crm_rfq_products_v19.group_crm_full_access",
    "satis teklifi gonderilecek satis": "sales_team.group_sale_salesman",
    "sales quotation to be sent sales": "sales_team.group_sale_salesman",
    "sales quote to be sent sales": "sales_team.group_sale_salesman",
    "siparise donenler satis": "sales_team.group_sale_salesman",
    "converted to order sales": "sales_team.group_sale_salesman",
    "converted orders sales": "sales_team.group_sale_salesman",
    "uretim asamasinda satinalma": "purchase.group_purchase_user",
    "in production purchase": "purchase.group_purchase_user",
    "production stage purchase": "purchase.group_purchase_user",
    "proforma fatura satis": "sales_team.group_sale_salesman",
    "proforma invoice sales": "sales_team.group_sale_salesman",
    "teslim edildi satis": "sales_team.group_sale_salesman",
    "delivered sales": "sales_team.group_sale_salesman",
    "musteri red": "sales_team.group_sale_salesman",
    "customer rejection": "sales_team.group_sale_salesman",
    "customer rejected": "sales_team.group_sale_salesman",
}

TR_CHAR_MAP = str.maketrans({
    "ı": "i",
    "İ": "i",
    "ş": "s",
    "Ş": "s",
    "ğ": "g",
    "Ğ": "g",
    "ü": "u",
    "Ü": "u",
    "ö": "o",
    "Ö": "o",
    "ç": "c",
    "Ç": "c",
})

STAGE_GROUP_KEYWORDS = (
    (("yonetici", "manager"), "coflow_crm_rfq_products_v19.group_crm_full_access"),
    (("satinalma", "purchase", "tedarikci", "supplier", "procurement"), "purchase.group_purchase_user"),
    (("satis", "sales", "proforma", "teslim", "delivered", "musteri red", "customer reject"), "sales_team.group_sale_salesman"),
)


class CrmLead(models.Model):
    _inherit = "crm.lead"

    @staticmethod
    def _normalize_stage_name(name):
        normalized = (name or "").casefold()
        normalized = normalized.translate(TR_CHAR_MAP)
        normalized = "".join(
            ch for ch in unicodedata.normalize("NFKD", normalized) if not unicodedata.combining(ch)
        )
        normalized = re.sub(r"[^\w\s]", " ", normalized, flags=re.UNICODE)
        normalized = re.sub(r"\s+", " ", normalized, flags=re.UNICODE).strip()
        normalized = re.sub(r"^\d+\s*", "", normalized, flags=re.UNICODE)
        return normalized.strip()

    def _get_stage_group_xmlid(self, stage):
        normalized_name = self._normalize_stage_name(stage.name)
        direct = STAGE_TO_GROUP_XMLID.get(normalized_name)
        if direct:
            return direct
        if normalized_name.startswith("musteri red"):
            return "sales_team.group_sale_salesman"
        if normalized_name.startswith("customer reject"):
            return "sales_team.group_sale_salesman"
        for keywords, group_xmlid in STAGE_GROUP_KEYWORDS:
            if any(keyword in normalized_name for keyword in keywords):
                return group_xmlid
        return False

    def _get_notification_users(self, group_xmlid):
        """Resolve target users per stage-group rule."""
        self.ensure_one()
        if group_xmlid == "sales_team.group_sale_salesman":
            users = self.user_id
        elif group_xmlid == "purchase.group_purchase_user":
            users = self.purchase_user_ids if "purchase_user_ids" in self._fields else self.env["res.users"]
        else:
            group = self.env.ref(group_xmlid, raise_if_not_found=False)
            if not group:
                return self.env["res.users"]
            users = group.user_ids
        return users.filtered(lambda u: u.active and not u.share)

    def write(self, vals):
        if "stage_id" not in vals:
            return super().write(vals)

        old_stage_by_lead = {
            lead.id: {
                "id": lead.stage_id.id,
                "name": lead.stage_id.name or "",
            }
            for lead in self
        }
        res = super().write(vals)

        changed_leads = self.filtered(
            lambda lead: (old_stage_by_lead.get(lead.id) or {}).get("id") != lead.stage_id.id
        )
        if not changed_leads:
            return res

        todo_activity = self.env.ref("mail.mail_activity_data_todo", raise_if_not_found=False)
        if not todo_activity:
            return res

        model_id = self.env["ir.model"]._get_id("crm.lead")
        deadline = fields.Date.context_today(self)
        activity_vals = []
        for lead in changed_leads:
            group_xmlid = self._get_stage_group_xmlid(lead.stage_id)
            if not group_xmlid:
                continue
            users = lead._get_notification_users(group_xmlid)
            if not users:
                continue
            old_stage_name = (old_stage_by_lead.get(lead.id) or {}).get("name") or "Belirsiz"
            new_stage_name = lead.stage_id.name or "Belirsiz"
            summary = "CRM Aşama: %s -> %s" % (old_stage_name, new_stage_name)
            for user in users:
                activity_vals.append({
                    "res_model_id": model_id,
                    "res_id": lead.id,
                    "activity_type_id": todo_activity.id,
                    "summary": summary,
                    "note": "Fırsat %s '%s' aşamasından '%s' aşamasına geçti."
                            % (lead.name or "", old_stage_name, new_stage_name),
                    "user_id": user.id,
                    "date_deadline": deadline,
                })

        if activity_vals:
            self.env["mail.activity"].create(activity_vals)
        return res
