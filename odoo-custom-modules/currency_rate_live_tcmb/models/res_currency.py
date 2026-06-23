# -*- coding: utf-8 -*-

from odoo import fields, models


class ResCurrency(models.Model):
    _inherit = 'res.currency'

    tcmb_effective_buying = fields.Float(
        string='TCMB Efektif Alis',
        digits=(12, 6),
        readonly=True,
        help='TCMB today.xml kaynagindan gelen son Efektif Alis (BanknoteBuying) degeri.',
    )
    tcmb_effective_selling = fields.Float(
        string='TCMB Efektif Satis',
        digits=(12, 6),
        readonly=True,
        help='TCMB today.xml kaynagindan gelen son Efektif Satis (BanknoteSelling) degeri.',
    )
    tcmb_effective_rate_date = fields.Date(
        string='TCMB Kur Tarihi',
        readonly=True,
        help='TCMB effective alis/satis degerlerinin alindigi tarih.',
    )


class ResCurrencyRate(models.Model):
    _inherit = 'res.currency.rate'

    tcmb_effective_buying = fields.Float(
        string='TCMB Efektif Alis',
        digits=(12, 6),
        readonly=True,
        help='Bu tarihli kur satiri icin TCMB BanknoteBuying degeri.',
    )
    tcmb_effective_selling = fields.Float(
        string='TCMB Efektif Satis',
        digits=(12, 6),
        readonly=True,
        help='Bu tarihli kur satiri icin TCMB BanknoteSelling degeri.',
    )
