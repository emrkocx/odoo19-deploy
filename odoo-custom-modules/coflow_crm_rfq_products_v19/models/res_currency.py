# -*- coding: utf-8 -*-
import logging
import urllib.request
import xml.etree.ElementTree as ET

from odoo import api, fields, models

_logger = logging.getLogger(__name__)


class ResCurrency(models.Model):
    _inherit = 'res.currency'

    @api.model
    def _cron_update_tcmb_rates(self):
        rates = self._tcmb_fetch_rates()
        if not rates:
            _logger.warning("TCMB rates could not be fetched; skipping update.")
            return False

        companies = self.env['res.company'].sudo().search([])
        for company in companies:
            if company.currency_id.name not in ('TRY', 'TL'):
                continue
            date = fields.Date.context_today(self.with_company(company))
            for code, rate in rates.items():
                currency = self.sudo().search([('name', '=', code)], limit=1)
                effective_buy = (rate or {}).get('effective_buying')
                effective_sell = (rate or {}).get('effective_selling')
                if not currency or not effective_sell:
                    continue
                rate_value = 1.0 / effective_sell
                existing = self.env['res.currency.rate'].sudo().search([
                    ('currency_id', '=', currency.id),
                    ('company_id', '=', company.id),
                    ('name', '=', date),
                ], limit=1)
                vals = {'rate': rate_value}
                RateModel = self.env['res.currency.rate']
                if 'tcmb_effective_buying' in RateModel._fields and effective_buy:
                    vals['tcmb_effective_buying'] = effective_buy
                if 'tcmb_effective_selling' in RateModel._fields and effective_sell:
                    vals['tcmb_effective_selling'] = effective_sell
                if existing:
                    existing.write(vals)
                else:
                    self.env['res.currency.rate'].sudo().create({
                        'currency_id': currency.id,
                        'company_id': company.id,
                        'name': date,
                        **vals,
                    })
        return True

    @api.model
    def _tcmb_fetch_rates(self):
        url = 'https://www.tcmb.gov.tr/kurlar/today.xml'
        try:
            with urllib.request.urlopen(url, timeout=15) as response:
                data = response.read()
        except Exception as exc:
            _logger.warning("TCMB rates fetch failed: %s", exc)
            return {}

        try:
            root = ET.fromstring(data)
        except ET.ParseError as exc:
            _logger.warning("TCMB rates parse failed: %s", exc)
            return {}

        rates = {}
        for currency in root.findall('Currency'):
            code = currency.get('CurrencyCode')
            if not code:
                continue
            raw_buy = (currency.findtext('BanknoteBuying') or '').strip()
            raw_sell = (currency.findtext('BanknoteSelling') or '').strip()
            if not raw_sell:
                continue
            try:
                effective_sell = float(raw_sell.replace(',', '.'))
            except ValueError:
                continue
            if effective_sell <= 0:
                continue
            try:
                effective_buy = float(raw_buy.replace(',', '.')) if raw_buy else 0.0
            except ValueError:
                effective_buy = 0.0
            rates[code] = {
                'effective_buying': effective_buy if effective_buy > 0 else False,
                'effective_selling': effective_sell,
            }
        return rates
