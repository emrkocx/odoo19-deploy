# -*- coding: utf-8 -*-
from odoo import api, models


class CustomerStatementReport(models.AbstractModel):
    _name = 'report.coflow_customer_statement.report_customer_statement'
    _description = 'Müşteri Ekstresi Rapor'

    @api.model
    def _get_report_values(self, docids, data=None):
        """
        QWeb raporu için veri hazırla
        """
        if data and data.get('wizard_id'):
            wizard = self.env['coflow.customer.statement.wizard'].browse(data['wizard_id'])
        else:
            wizard = self.env['coflow.customer.statement.wizard'].browse(docids)

        if not wizard.exists():
            return {}

        partners_data = []

        for partner in wizard.partner_ids:
            partner_statement = wizard._prepare_statement_data(partner)
            aging = wizard._compute_aging_summary(partner)

            partners_data.append({
                'partner': partner,
                'statement': partner_statement,
                'aging': aging,
            })

        return {
            'doc_ids': docids,
            'doc_model': 'coflow.customer.statement.wizard',
            'docs': wizard,
            'data': data,
            'partners_data': partners_data,
            'company': wizard.company_id,
            'date_from': wizard.date_from,
            'date_to': wizard.date_to,
            'move_state_filter': wizard.move_state_filter,
            'include_payments': wizard.include_payments,
            'payment_state_filter': wizard.payment_state_filter,
            'only_unreconciled': wizard.only_unreconciled,
            'show_foreign_currency': wizard.show_foreign_currency,
            'include_initial_balance': wizard.include_initial_balance,
            'show_invoice_lines': wizard.show_invoice_lines,
        }
