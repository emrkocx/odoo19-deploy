# -*- coding: utf-8 -*-
from odoo import _, fields, models
from odoo.exceptions import UserError


class CrmLeadStageRequestWizard(models.TransientModel):
    _name = 'crm.lead.stage.request.wizard'
    _description = _('CRM Aşama Değişiklik Talebi')

    lead_id = fields.Many2one(
        comodel_name='crm.lead',
        string='Fırsat',
        required=True,
    )
    target_stage_id = fields.Many2one(
        comodel_name='crm.stage',
        string='Hedef Aşama',
        required=True,
    )

    def action_confirm(self):
        self.ensure_one()
        lead = self.lead_id
        if not lead:
            raise UserError(_('Fırsat bulunamadı.'))
        if self.target_stage_id == lead.stage_id:
            raise UserError(_('Hedef aşama mevcut aşama ile aynı olamaz.'))

        stage = self.target_stage_id
        if not stage.allowed_user_ids and not stage.allowed_group_ids:
            lead.write({'stage_id': stage.id})
            lead.message_post(body=_('Aşama değiştirildi (yetki kısıtı yok).'))
            return {'type': 'ir.actions.act_window_close'}

        allowed_users = stage.allowed_user_ids | stage.allowed_group_ids.mapped('user_ids')
        if not allowed_users:
            raise UserError(_('Bu aşama için yetkili kullanıcı tanımlı değildir.'))

        lead.write({
            'requested_stage_id': stage.id,
            'stage_requester_id': self.env.user.id,
            'stage_request_date': fields.Datetime.now(),
        })

        eval_stage = self._get_evaluation_stage(lead)
        lead.with_context(skip_stage_authorization=True).write({'stage_id': eval_stage.id})

        activity_type = self.env.ref('mail.mail_activity_data_todo')
        for user in allowed_users:
            self.env['mail.activity'].create({
                'activity_type_id': activity_type.id,
                'res_model_id': self.env['ir.model']._get_id('crm.lead'),
                'res_id': lead.id,
                'user_id': user.id,
                'summary': _('Aşama değişiklik talebi'),
                'note': _(
                    'Aşama değişiklik talebi: "%(stage)s". Talep eden: %(user)s.'
                ) % {
                    'stage': stage.display_name,
                    'user': self.env.user.display_name,
                },
            })

        lead.message_post(
            body=_('Aşama değişiklik talebi oluşturuldu: %s') % stage.display_name,
            partner_ids=allowed_users.mapped('partner_id').ids,
        )
        return {'type': 'ir.actions.act_window_close'}

    def _get_evaluation_stage(self, lead):
        target_stage_name = 'Değerlendirme (Yönetici)'
        Stage = self.env['crm.stage']
        stage = False
        name_domain = [('name', 'ilike', target_stage_name)]
        if lead.team_id:
            stage = Stage.search(
                name_domain + [('team_ids', 'in', lead.team_id.id)],
                limit=1,
                order='sequence, id',
            )
        if not stage:
            stage = Stage.search(
                name_domain + [('team_ids', '=', False)],
                limit=1,
                order='sequence, id',
            )
        if not stage:
            stage = Stage.search(
                name_domain,
                limit=1,
                order='sequence, id',
            )
        if not stage:
            raise UserError(_(
                'Hedef aşama bulunamadı: "%s". Lütfen CRM aşamalarını kontrol edin.'
            ) % target_stage_name)
        return stage
