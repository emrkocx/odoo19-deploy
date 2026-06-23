# -*- coding: utf-8 -*-

from odoo import models


class SaleOrder(models.Model):
    _inherit = 'sale.order'

    def action_manager_approve(self):
        res = super().action_manager_approve()

        # Run the stage transition only for manager/full-access approvals.
        if not self.env.user.has_group('coflow_crm_rfq_products_v19.group_crm_full_access'):
            return res

        target_stage = self.env['crm.stage'].search([
            ('name', 'in', [
                'Satış Teklifi Gönderilecek (Satış)',
                'Satış Teklifi Gönderilecek',
            ]),
        ], order='sequence, id', limit=1)
        if not target_stage:
            return res

        related_leads = self.sudo()._get_related_leads()
        for lead in related_leads.sudo():
            if lead.stage_id != target_stage:
                lead.with_context(
                    skip_stage_authorization=True,
                    crm_clean_skip_stage_sync=True,
                ).write({
                    'stage_id': target_stage.id,
                })
        return res
