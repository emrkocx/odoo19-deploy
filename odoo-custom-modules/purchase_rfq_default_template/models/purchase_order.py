from odoo import models


class PurchaseOrder(models.Model):
    _inherit = 'purchase.order'

    def action_rfq_send(self):
        result = super().action_rfq_send()

        # Yalnızca "Teklif Talebi Gönder" akışı için geçerli (send_rfq=True)
        if self.env.context.get('send_rfq', False) and isinstance(result, dict):
            ctx = dict(result.get('context') or {})
            default_template = self.env['mail.template'].browse(308).exists()
            if default_template:
                ctx['default_template_id'] = default_template.id
                ctx['default_use_template'] = True
            else:
                ctx['default_template_id'] = False
                ctx['default_use_template'] = False
            result['context'] = ctx

        return result
