# -*- coding: utf-8 -*-
from odoo import api, fields, models
from odoo.fields import Domain


class CrmLead(models.Model):
    _inherit = 'crm.lead'

    purchase_order_ids = fields.One2many(
        comodel_name='purchase.order',
        inverse_name='crm_lead_id',
        string='Satinalma Siparisleri',
    )
    purchase_order_count = fields.Integer(
        string='Satinalma Siparis Sayisi',
        compute='_compute_purchase_order_count',
    )

    @api.depends('purchase_order_ids')
    def _compute_purchase_order_count(self):
        for lead in self:
            lead.purchase_order_count = len(lead.purchase_order_ids.exists())

    def action_view_purchase_orders(self):
        self.ensure_one()
        action = self.env['ir.actions.actions']._for_xml_id(
            'crm_purchase_orders.action_crm_purchase_orders'
        )
        action['domain'] = Domain.AND([
            [('crm_lead_id', '=', self.id)],
            action.get('domain', []),
        ])
        action['context'] = {
            'default_crm_lead_id': self.id,
        }
        action.pop('res_id', None)
        orders = self.purchase_order_ids.exists()
        if len(orders) == 1:
            action['views'] = [
                (self.env.ref('purchase.purchase_order_form').id, 'form'),
            ]
            action['res_id'] = orders.id
        return action
