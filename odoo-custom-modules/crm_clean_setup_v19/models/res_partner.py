from odoo import api, models


class ResPartner(models.Model):
    """
    Patch: partner_display_name_hide_company context key'ini display_name
    hesaplamasının cache anahtarına ekle. Bu olmadan, view context'inde
    partner_display_name_hide_company kullanılsa bile cache'den eski değer
    döndüğü için firma adı kontak alanında görünmeye devam eder.
    """
    _inherit = 'res.partner'

    @api.depends('complete_name', 'email', 'vat', 'state_id', 'country_id', 'commercial_company_name')
    @api.depends_context(
        'show_address', 'partner_show_db_id',
        'show_email', 'show_vat', 'lang', 'formatted_display_name',
        'partner_display_name_hide_company',   # <-- eksik olan bu
    )
    def _compute_display_name(self):
        return super()._compute_display_name()
