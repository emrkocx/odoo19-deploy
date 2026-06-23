# -*- coding: utf-8 -*-
from odoo import _, fields, models
from odoo.exceptions import UserError


class CrmLeadAlternativeProductNoteWizard(models.TransientModel):
    _name = 'crm.lead.alternative.product.note.wizard'
    _description = _('CRM MKF Açıklama Sihirbazı')

    lead_id = fields.Many2one(
        comodel_name='crm.lead',
        string='Fırsat',
        required=True,
        readonly=True,
        ondelete='cascade',
    )
    user_note = fields.Text(
        string='MKF Açıklaması',
    )

    def action_save(self):
        self.ensure_one()
        if not self.lead_id:
            raise UserError(_('Açıklamanın kaydedileceği fırsat bulunamadı.'))
        self.lead_id.mkf_user_note = self.user_note
        return {'type': 'ir.actions.act_window_close'}
