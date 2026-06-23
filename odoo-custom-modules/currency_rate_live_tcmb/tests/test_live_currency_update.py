import datetime
from unittest.mock import patch

from odoo import fields
from odoo.exceptions import UserError
from odoo.tests.common import TransactionCase


class _MockResponse:
    def __init__(self, text):
        self.text = text
        self.content = text.encode("utf-8")

    def raise_for_status(self):
        return None


class TestLiveCurrencyUpdate(TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.try_currency = cls.env.ref("base.TRY")
        cls.usd_currency = cls.env.ref("base.USD")
        cls.test_company = cls.env.company
        cls._old_currency_id = cls.test_company.currency_id
        cls._old_provider = cls.test_company.currency_provider
        cls._old_interval = cls.test_company.currency_interval_unit
        cls._old_next_date = cls.test_company.currency_next_execution_date
        cls.test_company.write({
            "currency_id": cls.try_currency.id,
            "currency_provider": "tcmb",
            "currency_interval_unit": "daily",
            "currency_next_execution_date": fields.Date.today(),
        })

    @classmethod
    def tearDownClass(cls):
        cls.test_company.write({
            "currency_id": cls._old_currency_id.id,
            "currency_provider": cls._old_provider,
            "currency_interval_unit": cls._old_interval,
            "currency_next_execution_date": cls._old_next_date,
        })
        super().tearDownClass()

    def _today_tcmb_xml(self):
        return """<?xml version="1.0" encoding="UTF-8"?>
<Tarih_Date Date="02/11/2026" Bulten_No="2026/29">
    <Currency Kod="USD" CurrencyCode="USD">
        <Unit>1</Unit>
        <ForexBuying>36.5000</ForexBuying>
        <ForexSelling>36.6000</ForexSelling>
        <BanknoteSelling>36.9000</BanknoteSelling>
    </Currency>
    <Currency Kod="EUR" CurrencyCode="EUR">
        <Unit>1</Unit>
        <ForexBuying>39.1000</ForexBuying>
        <ForexSelling>39.2500</ForexSelling>
        <BanknoteSelling>39.8000</BanknoteSelling>
    </Currency>
</Tarih_Date>"""

    @patch("odoo.addons.currency_rate_live_tcmb.models.res_config_settings.requests.get")
    def test_manual_update_creates_company_rate(self, mock_get):
        mock_get.return_value = _MockResponse(self._today_tcmb_xml())
        self.test_company.update_currency_rates()

        rate = self.env["res.currency.rate"].search([
            ("currency_id", "=", self.usd_currency.id),
            ("company_id", "=", self.test_company.id),
            ("name", "=", fields.Date.from_string("2026-02-11")),
        ], limit=1)
        self.assertTrue(rate, "USD rate was not created for the target company.")
        self.assertGreater(rate.rate, 0.0, "USD rate must be a positive value.")
        self.assertAlmostEqual(rate.rate, 1 / 36.9, places=8)

    @patch("odoo.addons.currency_rate_live_tcmb.models.res_config_settings.requests.get")
    def test_cron_updates_due_company(self, mock_get):
        mock_get.return_value = _MockResponse(self._today_tcmb_xml())
        self.test_company.currency_next_execution_date = fields.Date.today()
        self.env["res.company"].run_update_currency()

        rate = self.env["res.currency.rate"].search([
            ("currency_id", "=", self.usd_currency.id),
            ("company_id", "=", self.test_company.id),
        ], limit=1)
        self.assertTrue(rate, "Cron update did not create/update currency rates.")
        self.assertEqual(
            self.test_company.currency_next_execution_date,
            fields.Date.today() + datetime.timedelta(days=1),
            "Successful cron run must schedule the next execution date.",
        )

    @patch("odoo.addons.currency_rate_live_tcmb.models.res_config_settings.requests.get")
    def test_cron_failure_keeps_due_date_for_retry(self, mock_get):
        mock_get.side_effect = UserError("TCMB unavailable")
        today = fields.Date.today()
        self.test_company.currency_next_execution_date = today

        self.env["res.company"].run_update_currency()

        self.assertEqual(
            self.test_company.currency_next_execution_date,
            today,
            "Failed cron run must keep the company due so the next cron can retry.",
        )
