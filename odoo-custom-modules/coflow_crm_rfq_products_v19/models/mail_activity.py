# -*- coding: utf-8 -*-
from odoo import models, _
from odoo.tools import is_html_empty
from odoo.tools.misc import get_lang


class MailActivity(models.Model):
    _inherit = 'mail.activity'

    def _get_notification_model_description(self):
        self.ensure_one()
        model_description = self.env['ir.model']._get(self.res_model).display_name
        if self.res_model != 'sale.order':
            return model_description

        sale_order = self.env['sale.order'].browse(self.res_id)
        if sale_order.exists() and sale_order.state in ('draft', 'sent'):
            return _('Satış Teklifi')
        return model_description

    def action_notify(self):
        for activity in self.filtered('res_model'):
            if activity.user_id.lang:
                # Send the notification in the assigned user's language.
                activity = activity.with_context(lang=activity.user_id.lang)

            model_description = activity._get_notification_model_description()
            body = activity.env['ir.qweb']._render(
                'mail.message_activity_assigned',
                {
                    'activity': activity,
                    'model_description': model_description,
                    'is_html_empty': is_html_empty,
                },
                minimal_qcontext=True,
            )
            record = activity.env[activity.res_model].browse(activity.res_id)
            if activity.user_id:
                record.message_notify(
                    partner_ids=activity.user_id.partner_id.ids,
                    body=body,
                    model_description=model_description,
                    email_layout_xmlid='mail.mail_notification_layout',
                    subject=_(
                        '"%(activity_name)s: %(summary)s" assigned to you',
                        activity_name=activity.res_name,
                        summary=activity.summary or activity.activity_type_id.name or '',
                    ),
                    subtitles=[
                        _('Activity: %s', activity.activity_type_id.name or _('Todo')),
                        _('Deadline: %s', activity.date_deadline.strftime(get_lang(activity.env).date_format)),
                    ],
                )
