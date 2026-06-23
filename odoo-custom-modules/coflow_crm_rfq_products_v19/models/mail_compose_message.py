# -*- coding: utf-8 -*-
from odoo import models


class MailComposeMessage(models.TransientModel):
    _inherit = 'mail.compose.message'

    def _action_send_mail_comment(self, res_ids):
        return super()._action_send_mail_comment(res_ids)
