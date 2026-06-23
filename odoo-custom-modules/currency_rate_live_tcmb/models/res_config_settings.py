# -*- coding: utf-8 -*-

import datetime
import logging
from dateutil.relativedelta import relativedelta
from lxml import etree

import requests

from odoo import api, fields, models
from odoo.exceptions import UserError
from odoo.tools.translate import _

MAP_CURRENCIES = {
    'US Dollar': 'USD',
    'UAE Dirham': 'AED',
    'Argentine Peso': 'ARS',
    'Australian Dollar': 'AUD',
    'Bangladesh Taka': 'BDT',
    'Bahrani Dinar': 'BHD',
    'Bahraini Dinar': 'BHD',
    'Brunei Dollar': 'BND',
    'Brazilian Real': 'BRL',
    'Botswana Pula': 'BWP',
    'Belarus Rouble': 'BYN',
    'Canadian Dollar': 'CAD',
    'Swiss Franc': 'CHF',
    'Chilean Peso': 'CLP',
    'Chinese Yuan - Offshore': 'CNY',
    'Chinese Yuan': 'CNY',
    'Colombian Peso': 'COP',
    'Czech Koruna': 'CZK',
    'Danish Krone': 'DKK',
    'Algerian Dinar': 'DZD',
    'Egypt Pound': 'EGP',
    'Euro': 'EUR',
    'GB Pound': 'GBP',
    'Pound Sterling': 'GBP',
    'Hongkong Dollar': 'HKD',
    'Hungarian Forint': 'HUF',
    'Indonesia Rupiah': 'IDR',
    'Indian Rupee': 'INR',
    'Iceland Krona': 'ISK',
    'Jordan Dinar': 'JOD',
    'Jordanian Dinar': 'JOD',
    'Japanese Yen': 'JPY',
    'Japanese Yen 100': 'JPY',
    'Kenya Shilling': 'KES',
    'Korean Won': 'KRW',
    'Kuwaiti Dinar': 'KWD',
    'Kazakhstan Tenge': 'KZT',
    'Lebanon Pound': 'LBP',
    'Sri Lanka Rupee': 'LKR',
    'Moroccan Dirham': 'MAD',
    'Macedonia Denar': 'MKD',
    'Mexican Peso': 'MXN',
    'Malaysia Ringgit': 'MYR',
    'Nigerian Naira': 'NGN',
    'Norwegian Krone': 'NOK',
    'NewZealand Dollar': 'NZD',
    'Omani Rial': 'OMR',
    'Omani Riyal': 'OMR',
    'Peru Sol': 'PEN',
    'Philippine Piso': 'PHP',
    'Pakistan Rupee': 'PKR',
    'Polish Zloty': 'PLN',
    'Qatari Riyal': 'QAR',
    'Serbian Dinar': 'RSD',
    'Russia Rouble': 'RUB',
    'Saudi Riyal': 'SAR',
    'Swedish Krona': 'SWK',
    'Singapore Dollar': 'SGD',
    'Thai Baht': 'THB',
    'Tunisian Dinar': 'TND',
    'Turkish Lira': 'TRY',
    'Trin Tob Dollar': 'TTD',
    'Taiwan Dollar': 'TWD',
    'Tanzania Shilling': 'TZS',
    'Uganda Shilling': 'UGX',
    'Vietnam Dong': 'VND',
    'South Africa Rand': 'ZAR',
    'Zambian Kwacha': 'ZMW',
    'دولار امريكي': 'USD',
    'بيسو ارجنتيني': 'ARS',
    'دولار استرالي': 'AUD',
    'تاكا بنغلاديشية': 'BDT',
    'دينار بحريني': 'BHD',
    'دولار بروناي': 'BND',
    'ريال برازيلي': 'BRL',
    'بولا بوتسواني': 'BWP',
    'روبل بلاروسي': 'BYN',
    'دولار كندي': 'CAD',
    'فرنك سويسري': 'CHF',
    'بيزو تشيلي': 'CLP',
    'يوان صيني - الخارج': 'CNY',
    'يوان صيني': 'CNY',
    'بيزو كولومبي': 'COP',
    'كرونة تشيكية': 'CZK',
    'كرون دانماركي': 'DKK',
    'دينار جزائري': 'DZD',
    'جينيه مصري': 'EGP',
    'يورو': 'EUR',
    'جنيه استرليني': 'GBP',
    'دولار هونج كونج': 'HKD',
    'فورنت هنغاري': 'HUF',
    'روبية اندونيسية': 'IDR',
    'روبية هندية': 'INR',
    'كرونة آيسلندية': 'ISK',
    'دينار أردني': 'JOD',
    'ين ياباني': 'JPY',
    'شلن كيني': 'KES',
    'ون كوري': 'KRW',
    'دينار كويتي': 'KWD',
    'تينغ كازاخستاني': 'KZT',
    'ليرة لبنانية': 'LBP',
    'روبية سريلانكي': 'LKR',
    'درهم مغربي': 'MAD',
    'دينار مقدوني': 'MKD',
    'بيسو مكسيكي': 'MXN',
    'رينغيت ماليزي': 'MYR',
    'نيرا نيجيري': 'NGN',
    'كرون نرويجي': 'NOK',
    'دولار نيوزيلندي': 'NZD',
    'ريال عماني': 'OMR',
    'سول بيروفي': 'PEN',
    'بيسو فلبيني': 'PHP',
    'روبية باكستانية': 'PKR',
    'زلوتي بولندي': 'PLN',
    'ريال قطري': 'QAR',
    'دينار صربي': 'RSD',
    'روبل روسي': 'RUB',
    'ريال سعودي': 'SAR',
    'كرونة سويدية': 'SWK',
    'دولار سنغافوري': 'SGD',
    'بات تايلندي': 'THB',
    'دينار تونسي': 'TND',
    'ليرة تركية': 'TRY',
    'دولار تريندادي': 'TTD',
    'دولار تايواني': 'TWD',
    'شلن تنزاني': 'TZS',
    'شلن اوغندي': 'UGX',
    'دونغ فيتنامي': 'VND',
    'راند جنوب أفريقي': 'ZAR',
    'كواشا زامبي': 'ZMW',
}

_logger = logging.getLogger(__name__)


# countries, provider_code, description
CURRENCY_PROVIDER_SELECTION = [
    (['TR'], 'tcmb', 'Turkey Republic Central Bank'),
    (['AE'], 'cbuae', 'UAE Central Bank'),
]


CBUAE_URL = "https://centralbank.ae/umbraco/Surface/Exchange/GetExchangeRateAllCurrency"


class ResCompany(models.Model):
    _inherit = 'res.company'

    currency_interval_unit = fields.Selection(
        selection=[
            ('manually', 'Manually'),
            ('daily', 'Daily'),
            ('weekly', 'Weekly'),
            ('monthly', 'Monthly')
        ],
        default='daily',
        required=True,
        string='Interval Unit',
    )
    currency_next_execution_date = fields.Date(string="Next Execution Date")
    
    currency_provider = fields.Selection(
        selection=[(provider_code, desc) for dummy, provider_code, desc in CURRENCY_PROVIDER_SELECTION],
        string='Service Provider',
        compute='_compute_currency_provider',
        readonly=False,
        store=True,
    )

    @api.depends('country_id')
    def _compute_currency_provider(self):
        code_providers = {
            country: provider_code
            for countries, provider_code, dummy in CURRENCY_PROVIDER_SELECTION
            for country in countries
        }
        for record in self:
            record.currency_provider = code_providers.get(record.country_id.code, 'tcmb')

    def update_currency_rates(self):
        active_currencies = self.env['res.currency'].search([])
        rslt = True
        for currency_provider, companies in self._group_by_provider().items():
            parse_function = getattr(companies, '_parse_' + currency_provider + '_data')
            try:
                parse_results = parse_function(active_currencies)
                companies._generate_currency_rates(parse_results)
            except UserError:
                # Let manual calls show explicit functional errors to the user.
                if self.env.context.get('raise_user_error'):
                    raise
                rslt = False
                _logger.warning("Currency update failed for provider %s with a functional error.", currency_provider)
            except Exception:
                rslt = False
                _logger.exception('Unable to connect to the online exchange rate platform %s. The web service may be temporary down.', currency_provider)
        return rslt

    def _get_next_currency_update_date(self, from_date=None):
        self.ensure_one()
        base_date = fields.Date.to_date(from_date) if from_date else fields.Date.today()
        if self.currency_interval_unit == 'daily':
            return base_date + relativedelta(days=+1)
        if self.currency_interval_unit == 'weekly':
            return base_date + relativedelta(weeks=+1)
        if self.currency_interval_unit == 'monthly':
            return base_date + relativedelta(months=+1)
        return False

    def _get_tcmb_xml_root_for_date(self, target_date, xml_cache=None):
        """Return parsed TCMB XML root for a date, with small backward fallback for weekends/holidays."""
        self.ensure_one()
        xml_cache = xml_cache if xml_cache is not None else {}
        if isinstance(target_date, str):
            target_date = fields.Date.to_date(target_date)
        if not target_date:
            return False, False

        for delta_days in range(0, 8):
            candidate_date = target_date - datetime.timedelta(days=delta_days)
            cache_key = fields.Date.to_string(candidate_date)
            if cache_key in xml_cache:
                return xml_cache[cache_key], candidate_date

            if candidate_date == fields.Date.today():
                url = 'https://www.tcmb.gov.tr/kurlar/today.xml'
            else:
                url = 'https://www.tcmb.gov.tr/kurlar/%s/%s.xml' % (
                    candidate_date.strftime('%Y%m'),
                    candidate_date.strftime('%d%m%Y'),
                )
            try:
                response = requests.get(url, timeout=20)
                response.raise_for_status()
                root = etree.fromstring(response.text.encode())
                xml_cache[cache_key] = root
                return root, candidate_date
            except Exception:
                xml_cache[cache_key] = False
                continue
        return False, False

    def backfill_tcmb_effective_columns(self, target_dates=None):
        """Backfill TCMB effective buying/selling fields on res.currency.rate rows."""
        self.ensure_one()
        if self.currency_provider != 'tcmb':
            raise UserError(_("This action is only available for TCMB service provider."))

        normalized_dates = False
        if target_dates:
            normalized_dates = set()
            for value in target_dates:
                if not value:
                    continue
                normalized_dates.add(fields.Date.to_date(value))

        Rate = self.env['res.currency.rate']
        domain = [
            '|',
            ('company_id', '=', self.id),
            ('company_id', '=', False),
            ('currency_id.name', '!=', 'TRY'),
        ]
        if normalized_dates:
            domain.append(('name', 'in', [fields.Date.to_string(d) for d in normalized_dates]))
        rates = Rate.search(domain, order='name desc')
        if not rates:
            return {'updated': 0, 'scanned': 0, 'skipped': 0}

        rates_to_fill = rates.filtered(lambda r: not (r.tcmb_effective_buying and r.tcmb_effective_selling))
        if not rates_to_fill:
            return {'updated': 0, 'scanned': len(rates), 'skipped': len(rates)}

        xml_cache = {}
        updated = 0
        skipped = 0

        # Group rows by date to reuse a single TCMB XML file per date.
        rows_by_date = {}
        for rate in rates_to_fill:
            rows_by_date.setdefault(rate.name, self.env['res.currency.rate'])
            rows_by_date[rate.name] |= rate

        for rate_date, date_rows in rows_by_date.items():
            root, source_date = self._get_tcmb_xml_root_for_date(rate_date, xml_cache=xml_cache)
            if root is False:
                skipped += len(date_rows)
                continue

            tcmb_by_code = {}
            for currency in root:
                code = currency.attrib.get('Kod')
                if not code:
                    continue
                raw_buy = (currency.findtext('BanknoteBuying') or '').strip()
                raw_sell = (currency.findtext('BanknoteSelling') or '').strip()
                try:
                    buy_val = float(raw_buy.replace(',', '.')) if raw_buy else False
                except (TypeError, ValueError):
                    buy_val = False
                try:
                    sell_val = float(raw_sell.replace(',', '.')) if raw_sell else False
                except (TypeError, ValueError):
                    sell_val = False
                tcmb_by_code[code] = (buy_val if (buy_val and buy_val > 0) else False,
                                      sell_val if (sell_val and sell_val > 0) else False)

            for rate in date_rows:
                buy_val, sell_val = tcmb_by_code.get(rate.currency_id.name, (False, False))
                if not buy_val and not sell_val:
                    skipped += 1
                    continue
                vals = {}
                if buy_val:
                    vals['tcmb_effective_buying'] = buy_val
                if sell_val:
                    vals['tcmb_effective_selling'] = sell_val
                if vals:
                    rate.write(vals)
                    updated += 1
                else:
                    skipped += 1

        return {'updated': updated, 'scanned': len(rates), 'skipped': skipped}

    def _group_by_provider(self):
        rslt = {}
        for company in self.search([]):
            if not company.currency_provider:
                continue

            if rslt.get(company.currency_provider):
                rslt[company.currency_provider] += company
            else:
                rslt[company.currency_provider] = company
        return rslt

    def _generate_currency_rates(self, parsed_data):
        Currency = self.env['res.currency']
        CurrencyRate = self.env['res.currency.rate']
        currency_map = {
            currency.name: currency
            for currency in Currency.search([('name', 'in', list(parsed_data.keys()))])
        }

        for company in self:
            rate_info = parsed_data.get(company.currency_id.name, None)

            if not rate_info:
                raise UserError(_("Your main currency (%s) is not supported by this exchange rate provider. Please choose another one.", company.currency_id.name))

            base_currency_rate = rate_info[0]

            rates_by_date = {}
            for currency, rate_info in parsed_data.items():
                currency_object = currency_map.get(currency)
                if not currency_object:
                    continue
                if not base_currency_rate:
                    raise UserError(_("Received invalid base currency rate for company %s.", company.display_name))
                rate = rate_info[0]
                date_rate = rate_info[1]
                extra_rate_vals = {}
                if len(rate_info) > 2:
                    extra_rate_vals = {
                        'tcmb_effective_buying': rate_info[2],
                        'tcmb_effective_selling': rate_info[3],
                    }

                rate_value = rate / base_currency_rate
                date_key = fields.Date.to_date(date_rate)
                if date_key not in rates_by_date:
                    existing_rates = CurrencyRate.search([
                        ('company_id', '=', company.id),
                        ('name', '=', date_key),
                    ])
                    rates_by_date[date_key] = {r.currency_id.id: r for r in existing_rates}

                already_existing_rate = rates_by_date[date_key].get(currency_object.id)
                if already_existing_rate:
                    already_existing_rate.rate = rate_value
                    if extra_rate_vals:
                        already_existing_rate.write(extra_rate_vals)
                else:
                    created_rate = CurrencyRate.create({
                        'currency_id': currency_object.id,
                        'rate': rate_value,
                        'name': date_key,
                        'company_id': company.id,
                        **extra_rate_vals,
                    })
                    rates_by_date[date_key][currency_object.id] = created_rate

   
    def _parse_tcmb_data(self, available_currencies):
        """Parse function for Turkish Central bank provider
        * The webservice returns the following currency rates:
        - USD, AUD, DKK, EUR, GBP, CHF, SEK, CAD, KWD, NOK, SAR,
        - JPY, BGN, RON, RUB, IRR, CNY, PKR, QAR, KRW, AZN, AED
        """
        server_url = 'https://www.tcmb.gov.tr/kurlar/today.xml'
        available_currency_names = set(available_currencies.mapped('name'))

        try:
            res = requests.get(server_url, timeout=30)
            res.raise_for_status()
            root = etree.fromstring(res.text.encode())
            rate_date = fields.Date.to_string(datetime.datetime.strptime(root.attrib['Date'], '%m/%d/%Y'))
        except Exception as exc:
            raise UserError(_("TCMB verisi alınamadı: %s") % exc) from exc

        def _parse_tcmb_amount(raw_value):
            raw_value = (raw_value or '').strip()
            if not raw_value:
                return False
            try:
                amount = float(raw_value.replace(',', '.'))
            except (TypeError, ValueError):
                return False
            return amount if amount > 0 else False

        currency_by_code = {currency.name: currency for currency in available_currencies}
        tcmb_effective_vals = {}
        rslt = {}
        for currency in root:
            currency_code = currency.attrib.get('Kod')
            if currency_code not in available_currency_names:
                continue

            # Use ONLY TCMB effective cash selling rate (Efektif Satis / BanknoteSelling).
            # Do not fall back to ForexSelling/ForexBuying.
            parsed_buying = _parse_tcmb_amount(currency.findtext('BanknoteBuying'))
            parsed_selling = _parse_tcmb_amount(currency.findtext('BanknoteSelling'))
            tcmb_effective_vals[currency_code] = {
                'tcmb_effective_buying': parsed_buying,
                'tcmb_effective_selling': parsed_selling,
                'tcmb_effective_rate_date': rate_date,
            }
            if not parsed_selling:
                continue
            parsed_rate = parsed_selling
            rslt[currency_code] = (1 / parsed_rate, rate_date, parsed_buying, parsed_selling)

        if not rslt:
            raise UserError(_("TCMB'den geçerli döviz kuru verisi alınamadı."))
        rslt['TRY'] = (1.0, rate_date, 1.0, 1.0)

        for code, vals in tcmb_effective_vals.items():
            currency_record = currency_by_code.get(code)
            if currency_record:
                currency_record.write(vals)
        if currency_by_code.get('TRY'):
            currency_by_code['TRY'].write({
                'tcmb_effective_buying': 1.0,
                'tcmb_effective_selling': 1.0,
                'tcmb_effective_rate_date': rate_date,
            })

        return rslt
    
    def _parse_cbuae_data(self, available_currencies):
        ''' This method is used to update the currencies by using UAE Central Bank service provider.
            Exchange rates are expressed as 1 unit of the foreign currency converted into AED
        '''
        try:
            response = requests.get(CBUAE_URL, timeout=30)
            response.raise_for_status()
        except Exception as exc:
            raise UserError(_("CBUAE verisi alınamadı: %s") % exc) from exc

        htmlelem = etree.fromstring(response.content, etree.HTMLParser(encoding='utf-8'))
        rates_entries = htmlelem.xpath("//table/tbody//tr")
        available_currency_names = set(available_currencies.mapped('name'))
        rslt = {}
        for rate_entry in rates_entries:
            # line structure is <td>Currency Description</td><td>rate</td>
            if len(rate_entry) < 3:
                continue
            currency_desc = (rate_entry[1].text or '').strip()
            currency_code = MAP_CURRENCIES.get(currency_desc)
            try:
                rate = float((rate_entry[2].text or '').replace(',', '').strip())
            except (TypeError, ValueError):
                continue
            if rate <= 0:
                continue
            if currency_code in available_currency_names:
                rslt[currency_code] = (1.0/rate, fields.Date.today())

        if 'AED' in available_currency_names:
            rslt['AED'] = (1.0, fields.Date.today())
        if not rslt:
            raise UserError(_("CBUAE'den geçerli döviz kuru verisi alınamadı."))
        return rslt

    @api.model
    def run_update_currency(self):
        """ This method is called from a cron job to update currency rates.
        """
        today = fields.Date.today()
        records = self.search([
            ('currency_interval_unit', '!=', 'manually'),
            '|',
            ('currency_next_execution_date', '=', False),
            ('currency_next_execution_date', '<=', today),
        ])
        if records:
            for record in records:
                next_update = record._get_next_currency_update_date(from_date=today)
                if not next_update:
                    record.currency_next_execution_date = False
                    continue
                if record.update_currency_rates():
                    record.currency_next_execution_date = next_update

        # Some integrations may create today's rate rows without TCMB effective values.
        # Ensure those missing effective values are auto-filled each cron run.
        tcmb_companies = self.search([('currency_provider', '=', 'tcmb')])
        for company in tcmb_companies:
            try:
                company.backfill_tcmb_effective_columns(target_dates=[today])
            except Exception:
                _logger.exception(
                    "TCMB effective backfill failed for company %s during scheduled run.",
                    company.display_name,
                )


class ResConfigSettings(models.TransientModel):
    _inherit = 'res.config.settings'

    currency_interval_unit = fields.Selection(related="company_id.currency_interval_unit", readonly=False)
    currency_provider = fields.Selection(related="company_id.currency_provider", readonly=False)
    currency_next_execution_date = fields.Date(related="company_id.currency_next_execution_date", readonly=False)
    
    @api.onchange('currency_interval_unit')
    def onchange_currency_interval_unit(self):
        #as the onchange is called upon each opening of the settings, we avoid overwriting
        #the next execution date if it has been already set
        if self.company_id.currency_next_execution_date:
            return
        self.currency_next_execution_date = self.company_id._get_next_currency_update_date()

    def update_currency_rates_manually(self):
        self.ensure_one()

        if not self.company_id.with_context(raise_user_error=True).update_currency_rates():
            raise UserError(_('Unable to connect to the online exchange rate platform. The web service may be temporary down. Please try again in a moment.'))
        self.company_id.currency_next_execution_date = self.company_id._get_next_currency_update_date()

    def backfill_tcmb_effective_columns_manually(self):
        self.ensure_one()
        result = self.company_id.with_context(raise_user_error=True).backfill_tcmb_effective_columns()
        return {
            'type': 'ir.actions.client',
            'tag': 'display_notification',
            'params': {
                'title': _('TCMB Backfill Completed'),
                'message': _('Updated: %(updated)s, Scanned: %(scanned)s, Skipped: %(skipped)s', **result),
                'type': 'success',
                'sticky': False,
            }
        }
