# Currency Rate Live TCMB (Odoo 19)

## Kurulum

1. `custom_addons` yolunda modülün yüklü olduğundan emin olun.
2. Modülü upgrade edin:

```bash
./venv/bin/python ./odoo-bin -c odoo19.conf -d <db_name> -u currency_rate_live_tcmb --stop-after-init
```

## Odoo 19 Uyum Notları

- Ayarlar ekranı `account.res_config_settings_view_form` üzerinden `update_exchange_rates` alanına entegre edildi.
- `Update now` butonu `res.config.settings.update_currency_rates_manually` metodunu çağırır.
- Cron kaydı `res.company.run_update_currency()` ile şirket bazında çalışır.
- Menü: `Muhasebe > Yapılandırma > Live Currency Rates`
  - Bu ekranda servis/interval/next run alanları ve bugünkü kur satırları görülebilir.
  - Aynı ekrandaki `Update now` butonu anlık güncelleme yapar.
- Sağlayıcılar:
  - TCMB: `https://www.tcmb.gov.tr/kurlar/today.xml`
  - CBUAE: `https://centralbank.ae/umbraco/Surface/Exchange/GetExchangeRateAllCurrency`

## Test

Temel testler dış servise çıkmadan (mock ile) çalışır:

```bash
./venv/bin/python ./odoo-bin -c odoo19.conf -d <db_name> -i currency_rate_live_tcmb --test-enable --stop-after-init
```
