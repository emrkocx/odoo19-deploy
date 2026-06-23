from odoo import api, SUPERUSER_ID


def migrate(cr, version):
    env = api.Environment(cr, SUPERUSER_ID, {})
    views = env['ir.ui.view'].search([
        ('model', '=', 'crm.lead'),
        ('arch_db', 'like', 'action_view_purchase_orders'),
    ])
    views.unlink()
