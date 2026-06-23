# -*- coding: utf-8 -*-
from odoo import models


class ResPartner(models.Model):
    _inherit = 'res.partner'

    def action_open_customer_statement(self):
        """
        Partner formundan müşteri ekstresi wizard'ını aç
        """
        self.ensure_one()

        return {
            'type': 'ir.actions.act_window',
            'name': 'Müşteri Ekstresi',
            'res_model': 'coflow.customer.statement.wizard',
            'view_mode': 'form',
            'target': 'new',
            'context': {
                'default_partner_ids': [(6, 0, [self.id])],
                'default_company_id': self.env.company.id,
            },
        }
