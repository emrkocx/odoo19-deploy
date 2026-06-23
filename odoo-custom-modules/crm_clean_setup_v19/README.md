# CRM Clean Setup v19

Bu modül temiz Odoo 19 CRM veritabanı için aşağıdaki kurulumları yapar:

- Lead ve Opportunity akışını aktif eder
- İstenen pipeline aşamalarını sıralı şekilde kurar
- Kazanıldı ve Kaybedildi terminal aşamalarını yapılandırır
- Lead source ve CRM tag kayıtlarını oluşturur
- Stage değişiminde otomatik aktivite üretir
- Source bazlı varsayılan satış temsilcisi atamasını destekler
- Opportunity üzerinden standart quotation ve sales order akışını `sale_crm` ile çalıştırır

Atama notu:

- Clean DB içinde yalnız `admin` kullanıcısı bulunduğu için kaynak bazlı otomatik atama için sadece altyapı kurulmuştur.
- `CRM > Configuration > Lead Sources` ekranından her kaynak için `Default Salesperson` tanımlandığında atama otomatik çalışır.
