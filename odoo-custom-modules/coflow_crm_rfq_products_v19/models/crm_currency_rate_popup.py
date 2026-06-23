# -*- coding: utf-8 -*-
import json
import logging
import time
import urllib.request
from datetime import datetime
from decimal import Decimal, InvalidOperation, ROUND_DOWN
from threading import Lock

from odoo import _, api, fields, models
from odoo.exceptions import UserError

_logger = logging.getLogger(__name__)

_LIVE_RATES_CACHE_TTL_SECONDS = 300
_LIVE_RATES_CACHE = {
    'expires_at': 0.0,
    'payload': None,
}
_LIVE_RATES_LOCK = Lock()


class CrmCurrencyRatePopup(models.TransientModel):
    _name = 'crm.currency.rate.popup'
    _description = _('CRM Canlı Kur Penceresi')

    company_id = fields.Many2one(
        comodel_name='res.company',
        string=_('Şirket'),
        required=True,
        default=lambda self: self.env.company,
        readonly=True,
    )
    as_of_date = fields.Date(
        string='Kur Tarihi',
        default=fields.Date.context_today,
        required=True,
    )
    try_currency_id = fields.Many2one(
        comodel_name='res.currency',
        string='Baz Para Birimi',
        required=True,
        domain=[('active', '=', True)],
    )
    rate_line_ids = fields.One2many(
        comodel_name='crm.currency.rate.popup.line',
        inverse_name='wizard_id',
        string='Kurlar',
        readonly=True,
    )

    @api.model
    def _truncate_rate_precision(self, value, digits=3):
        if value in (False, None):
            return 0.0
        try:
            quant = Decimal("1").scaleb(-int(digits))
            return float(Decimal(str(value)).quantize(quant, rounding=ROUND_DOWN))
        except (InvalidOperation, TypeError, ValueError):
            return float(value or 0.0)

    @api.model
    def default_get(self, fields_list):
        values = super().default_get(fields_list)
        base_currency = self._get_default_base_currency()
        values['try_currency_id'] = base_currency.id
        return values

    @api.model_create_multi
    def create(self, vals_list):
        base_currency = self._get_default_base_currency()
        for vals in vals_list:
            vals.setdefault('try_currency_id', base_currency.id)
        records = super().create(vals_list)
        records._rebuild_rate_lines()
        return records

    def action_reload_rates(self):
        self.ensure_one()
        self.as_of_date = fields.Date.context_today(self)
        self._rebuild_rate_lines()
        return {
            'type': 'ir.actions.act_window',
            'name': _('Canlı Kurlar'),
            'res_model': self._name,
            'view_mode': 'form',
            'res_id': self.id,
            'target': 'new',
        }

    def action_apply_selected_date(self):
        self.ensure_one()
        self._rebuild_rate_lines()
        return {
            'type': 'ir.actions.act_window',
            'name': _('Canlı Kurlar'),
            'res_model': self._name,
            'view_mode': 'form',
            'res_id': self.id,
            'target': 'new',
        }

    @api.onchange('try_currency_id')
    def _onchange_base_currency_or_date(self):
        for wizard in self.filtered('try_currency_id'):
            wizard._rebuild_rate_lines()

    def _get_default_base_currency(self):
        base_currency = self.env['res.currency'].search([('name', '=', 'EUR')], limit=1)
        if not base_currency:
            raise UserError(_('EUR para birimi bulunamadi. Lutfen EUR para birimini aktif edin.'))
        return base_currency

    @api.model
    def _get_live_rates_api_url(self):
        api_url = self.env['ir.config_parameter'].sudo().get_param('coflow_crm.live_rates_api_url')
        return api_url or 'https://open.er-api.com/v6/latest/USD'

    @api.model
    def _extract_rate_date(self, payload):
        today = fields.Date.context_today(self)
        if not isinstance(payload, dict):
            return today

        date_candidate = payload.get('date')
        if date_candidate:
            try:
                parsed_date = fields.Date.to_date(date_candidate)
                if parsed_date:
                    return parsed_date
            except Exception:
                pass

        ts_candidate = payload.get('time_last_update_unix') or payload.get('timestamp')
        if ts_candidate:
            try:
                return datetime.utcfromtimestamp(float(ts_candidate)).date()
            except (TypeError, ValueError, OSError):
                pass

        dt_candidate = payload.get('time_last_update_utc') or payload.get('updated_at')
        if dt_candidate:
            try:
                parsed_dt = fields.Datetime.to_datetime(dt_candidate)
                if parsed_dt:
                    return parsed_dt.date()
            except Exception:
                pass

        return today

    @api.model
    def _fetch_live_rates(self):
        now = time.time()
        with _LIVE_RATES_LOCK:
            cached_payload = _LIVE_RATES_CACHE.get('payload')
            if cached_payload and _LIVE_RATES_CACHE.get('expires_at', 0.0) > now:
                return cached_payload

        api_url = self._get_live_rates_api_url()
        try:
            with urllib.request.urlopen(api_url, timeout=15) as response:
                raw_data = response.read().decode('utf-8')
        except Exception as exc:
            _logger.warning("Live currency API request failed (%s): %s", api_url, exc)
            raise UserError(_('Canli kur servisine baglanilamadi. Lutfen daha sonra tekrar deneyin.'))

        try:
            payload = json.loads(raw_data)
        except Exception as exc:
            _logger.warning("Live currency API JSON parse failed (%s): %s", api_url, exc)
            raise UserError(_('Canli kur verisi okunamadi. API yaniti gecersiz formatta.'))

        if not isinstance(payload, dict):
            raise UserError(_('Canli kur verisi gecersiz.'))

        if payload.get('success') is False or payload.get('result') == 'error':
            raise UserError(_('Canli kur servisi hata dondurdu. Lutfen API ayarlarini kontrol edin.'))

        api_base, api_rates = self._parse_live_rates_payload(payload)

        normalized_rates = {}
        for code, value in api_rates.items():
            currency_code = (str(code or '')).upper().strip()
            if not currency_code:
                continue
            try:
                numeric_rate = float(value)
            except (TypeError, ValueError):
                continue
            if numeric_rate <= 0.0:
                continue
            normalized_rates[currency_code] = numeric_rate

        if not normalized_rates:
            raise UserError(_('Canli kur verisinde kullanilabilir kur bulunamadi.'))

        normalized_rates[api_base] = 1.0
        cached_payload = {
            'base': api_base,
            'rates': normalized_rates,
            'rate_date': self._extract_rate_date(payload),
        }
        with _LIVE_RATES_LOCK:
            _LIVE_RATES_CACHE['payload'] = cached_payload
            _LIVE_RATES_CACHE['expires_at'] = now + _LIVE_RATES_CACHE_TTL_SECONDS
        return cached_payload

    @api.model
    def _parse_live_rates_payload(self, payload):
        def _pick_base(data):
            if not isinstance(data, dict):
                return ''
            candidates = [
                data.get('base'),
                data.get('base_code'),
                data.get('base_currency'),
                data.get('source'),
            ]
            query = data.get('query')
            if isinstance(query, dict):
                candidates.extend([query.get('base'), query.get('from')])
            for value in candidates:
                base = (str(value or '')).upper().strip()
                if base:
                    return base
            return ''

        def _normalize_rates(raw_rates, base):
            if not isinstance(raw_rates, dict):
                return {}
            normalized = {}
            for code, value in raw_rates.items():
                currency_code = (str(code or '')).upper().strip()
                if not currency_code:
                    continue
                try:
                    numeric_rate = float(value)
                except (TypeError, ValueError):
                    continue
                if numeric_rate <= 0.0:
                    continue
                normalized[currency_code] = numeric_rate

            # Some APIs return quotes like {"USDTRY": 35.0} instead of {"TRY": 35.0}
            if normalized:
                return normalized
            if not base:
                return {}

            converted = {}
            for pair, value in raw_rates.items():
                pair_code = (str(pair or '')).upper().strip()
                if len(pair_code) != 6:
                    continue
                if not pair_code.startswith(base):
                    continue
                target_code = pair_code[-3:]
                try:
                    numeric_rate = float(value)
                except (TypeError, ValueError):
                    continue
                if numeric_rate <= 0.0:
                    continue
                converted[target_code] = numeric_rate
            return converted

        if not isinstance(payload, dict):
            raise UserError(_('Canli kur verisi gecersiz.'))

        # Direct format: {"base": "...", "rates": {...}}
        base = _pick_base(payload)
        rates = _normalize_rates(payload.get('rates'), base)
        if base and rates:
            return base, rates

        # Common alternatives:
        # {"base_code": "...", "conversion_rates": {...}}
        rates = _normalize_rates(payload.get('conversion_rates'), base)
        if base and rates:
            return base, rates

        # {"source": "...", "quotes": {"USDTRY": ...}}
        rates = _normalize_rates(payload.get('quotes'), base)
        if base and rates:
            return base, rates

        # Nested format: {"data": {"base": "...", "rates": {...}}}
        nested = payload.get('data')
        if isinstance(nested, dict):
            nested_base = _pick_base(nested) or base
            nested_rates = _normalize_rates(nested.get('rates'), nested_base)
            if not nested_rates:
                nested_rates = _normalize_rates(nested.get('conversion_rates'), nested_base)
            if not nested_rates:
                nested_rates = _normalize_rates(nested.get('quotes'), nested_base)
            if nested_base and nested_rates:
                return nested_base, nested_rates

            # Some APIs put rates directly under "data": {"TRY": ..., "USD": ...}
            direct_data_rates = _normalize_rates(nested, nested_base)
            if nested_base and direct_data_rates:
                return nested_base, direct_data_rates

        raise UserError(_('Canli kur verisinde base veya rates alani eksik. API response formati desteklenmiyor.'))

    def _compute_cross_rates(self, base_currency):
        self.ensure_one()
        if not base_currency:
            raise UserError(_('Baz para birimi secilmelidir.'))
        company = self.company_id or self.env.company
        rate_date = self.as_of_date or fields.Date.context_today(self)
        cross_rates = {}
        currencies = self.env['res.currency'].search([('active', '=', True)], order='name')
        for currency in currencies:
            try:
                cross_rates[(currency.name or '').upper()] = base_currency._convert(
                    1.0,
                    currency,
                    company,
                    rate_date,
                    round=False,
                )
            except Exception:
                continue
        return cross_rates

    def _rebuild_rate_lines(self):
        for wizard in self:
            base_currency = wizard.try_currency_id or wizard._get_default_base_currency()
            wizard.rate_line_ids.unlink()
            rate_date = wizard.as_of_date or fields.Date.context_today(wizard)
            cross_rates = wizard._compute_cross_rates(base_currency)
            tcmb_effective_map = wizard._get_tcmb_effective_values_map(rate_date)
            tcmb_cross_rates = wizard._compute_tcmb_cross_rates(base_currency, tcmb_effective_map)

            currencies = self.env['res.currency'].search([
                ('active', '=', True),
                ('name', 'in', list(cross_rates.keys())),
            ], order='name')
            line_commands = []
            for currency in currencies:
                currency_code = (currency.name or '').upper()
                rate_value = tcmb_cross_rates.get(currency_code, cross_rates.get(currency_code))
                note = False
                if rate_value is None:
                    continue
                line_commands.append((0, 0, {
                    'currency_id': currency.id,
                    'rate_to_try': wizard._truncate_rate_precision(rate_value, 3),
                    'rate_date': rate_date,
                    'tcmb_effective_buying': wizard._truncate_rate_precision(
                        tcmb_effective_map.get(currency.id, {}).get('buying'), 3
                    ),
                    'tcmb_effective_selling': wizard._truncate_rate_precision(
                        tcmb_effective_map.get(currency.id, {}).get('selling'), 3
                    ),
                    'note': note,
                }))

            wizard.update({
                'try_currency_id': base_currency.id,
                'as_of_date': rate_date,
                'rate_line_ids': line_commands,
            })

    def _compute_tcmb_cross_rates(self, base_currency, tcmb_effective_map):
        """Return cross rates based on TCMB effective selling values when available."""
        self.ensure_one()
        if not base_currency:
            return {}

        base_currency_code = (base_currency.name or '').upper()
        base_selling = (tcmb_effective_map.get(base_currency.id) or {}).get('selling')
        if not base_selling:
            return {}

        rates = {base_currency_code: 1.0}
        for currency in self.env['res.currency'].search([('active', '=', True)]):
            code = (currency.name or '').upper()
            if not code:
                continue
            if currency.id == base_currency.id:
                rates[code] = 1.0
                continue
            selling = (tcmb_effective_map.get(currency.id) or {}).get('selling')
            if selling:
                rates[code] = base_selling / selling
            elif code == 'TRY':
                rates[code] = base_selling
        return rates

    def _get_tcmb_effective_values_map(self, rate_date):
        """Return {currency_id: {'buying': x, 'selling': y}} from res.currency.rate if fields exist."""
        CurrencyRate = self.env['res.currency.rate']
        if 'tcmb_effective_buying' not in CurrencyRate._fields or 'tcmb_effective_selling' not in CurrencyRate._fields:
            return {}

        company = self.company_id or self.env.company
        rates = CurrencyRate.search([
            ('name', '<=', rate_date),
            '|',
            ('company_id', '=', company.id),
            ('company_id', '=', False),
        ], order='name desc, company_id desc')

        result = {}
        for rate in rates:
            if rate.currency_id.id in result:
                continue
            buying = rate.tcmb_effective_buying or False
            selling = rate.tcmb_effective_selling or False
            if not buying and not selling:
                # Skip empty/zero rows and fall back to previous available day.
                continue
            result[rate.currency_id.id] = {
                'buying': buying,
                'selling': selling,
            }
        return result


class CrmCurrencyRatePopupLine(models.TransientModel):
    _name = 'crm.currency.rate.popup.line'
    _description = _('CRM Canlı Kur Pencere Satırı')
    _order = 'currency_id'

    wizard_id = fields.Many2one(
        comodel_name='crm.currency.rate.popup',
        string=_('Sihirbaz'),
        required=True,
        ondelete='cascade',
    )
    currency_id = fields.Many2one(
        comodel_name='res.currency',
        string=_('Döviz'),
        required=True,
        readonly=True,
    )
    rate_to_try = fields.Float(
        string=_('1 Baz Karşılığı'),
        digits=(16, 3),
        readonly=True,
    )
    rate_date = fields.Date(
        string='Kur Tarihi',
        readonly=True,
    )
    tcmb_effective_buying = fields.Float(
        string=_('Efektif Alış'),
        digits=(16, 3),
        readonly=True,
    )
    tcmb_effective_selling = fields.Float(
        string=_('Efektif Satış'),
        digits=(16, 3),
        readonly=True,
    )
    note = fields.Char(
        string='Not',
        readonly=True,
    )
