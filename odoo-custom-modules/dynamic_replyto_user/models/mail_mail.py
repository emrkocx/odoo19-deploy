from odoo import api, models
from odoo.tools import formataddr


class MailMail(models.Model):
    _inherit = "mail.mail"

    @api.model
    def _get_current_user_sender_values(self):
        user = self.env.user
        if not user.email:
            return {}
        return {
            "email_from": formataddr((user.name or "", user.email)),
            "reply_to": user.email,
        }

    @api.model_create_multi
    def create(self, vals_list):
        sender_values = self._get_current_user_sender_values()
        if sender_values:
            for values in vals_list:
                email_from = values.get("email_from") or ""
                if not email_from or "notifications@" in email_from.lower():
                    values["email_from"] = sender_values["email_from"]
                    values["reply_to"] = sender_values["reply_to"]
                elif not values.get("reply_to"):
                    values["reply_to"] = sender_values["reply_to"]
        return super().create(vals_list)

    def _send(
        self,
        auto_commit=False,
        raise_exception=False,
        smtp_session=None,
        alias_domain_id=False,
        mail_server=False,
        post_send_callback=None,
    ):
        sender_values = self._get_current_user_sender_values()
        if sender_values:
            for mail in self:
                email_from = mail.email_from or ""
                if not email_from or "notifications@" in email_from.lower():
                    mail.email_from = sender_values["email_from"]
                    mail.reply_to = sender_values["reply_to"]
                elif not mail.reply_to:
                    mail.reply_to = sender_values["reply_to"]
        return super()._send(
            auto_commit=auto_commit,
            raise_exception=raise_exception,
            smtp_session=smtp_session,
            alias_domain_id=alias_domain_id,
            mail_server=mail_server,
            post_send_callback=post_send_callback,
        )
