# -*- coding: utf-8 -*-
from odoo import _, fields, models
from odoo.exceptions import UserError


class CrmMukayeseSyncReasonWizard(models.TransientModel):
    _name = 'crm.mukayese.sync.reason.wizard'
    _description = _('CRM Mukayese Senkronizasyon Nedeni Sihirbazı')

    lead_id = fields.Many2one(
        comodel_name='crm.lead',
        string=_('CRM Fırsat'),
        readonly=True,
    )
    purchase_line_ids = fields.Many2many(
        comodel_name='purchase.order.line',
        string=_('Seçili Satırlar'),
        readonly=True,
    )
    selection_reason = fields.Text(
        string=_('Neden Bunu Seçtiniz?'),
        required=True,
    )

    def action_confirm(self):
        self.ensure_one()
        if not self.purchase_line_ids:
            raise UserError(_('Aktarim icin secili satir bulunamadi.'))
        return self.purchase_line_ids.action_confirm_sync_to_crm_mukayese(self.selection_reason)

    def action_cancel(self):
        return {'type': 'ir.actions.act_window_close'}
