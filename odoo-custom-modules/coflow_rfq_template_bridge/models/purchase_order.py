# -*- coding: utf-8 -*-

from odoo import models
from odoo.tools.safe_eval import safe_eval


class PurchaseOrder(models.Model):
    _inherit = 'purchase.order'

    def action_rfq_send(self):
        self.ensure_one()
        result = super().action_rfq_send()

        if not isinstance(result, dict):
            return result

        raw_context = result.get('context') or {}
        if isinstance(raw_context, str):
            try:
                raw_context = safe_eval(raw_context, {})
            except Exception:
                raw_context = {}
        action_context = dict(raw_context or {})

        template = self.env.ref('purchase.email_template_edi_purchase', raise_if_not_found=False)
        if template:
            action_context.update({
                'default_template_id': template.id,
                'default_use_template': True,
                'default_model': 'purchase.order',
                'default_res_ids': [self.id],
            })

        result['context'] = action_context
        return result
