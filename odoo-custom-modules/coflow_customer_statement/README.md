# Müşteri Ekstresi (Customer Statement) - Odoo 19

Türkiye'de yaygın olarak kullanılan **Müşteri Ekstresi** raporunu Odoo 19 için sunan kapsamlı bir modül.

## Özellikler

- Partner bazında ekstre oluşturma
- Tarih aralığı seçimi
- Açılış bakiyesi hesaplama
- Kümülatif bakiye (Running Balance)
- Fatura satır detayları gösterme
- Vade analizi (Aging Summary)
- Çoklu filtreleme seçenekleri
- PDF rapor çıktısı
- Excel/CSV export
- E-posta ile gönderim
- Multi-company ve multi-currency desteği
- Türkçe arayüz

---

## Kurulum

### 1. Modülü İndirin

```bash
# Git ile klonlama
git clone https://github.com/zeynelagca/odoo-custom-modules.git
cd odoo-custom-modules
git checkout 19.0
```

### 2. Modülü Odoo'ya Ekleyin

Modül klasörünü Odoo'nun `addons` dizinine kopyalayın veya `odoo.conf` dosyasında `addons_path`'e ekleyin:

```ini
[options]
addons_path = /path/to/odoo/addons,/path/to/odoo-custom-modules
```

### 3. Odoo'yu Yeniden Başlatın

```bash
sudo systemctl restart odoo
```

### 4. Modülü Yükleyin

1. Odoo'ya giriş yapın
2. **Uygulamalar** menüsüne gidin
3. "Müşteri Ekstresi" veya "Customer Statement" arayın
4. **Yükle** butonuna tıklayın

---

## Kullanım Kılavuzu

### Yöntem 1: Menüden Erişim

1. **Muhasebe** > **Raporlar** > **Müşteri Ekstresi** menüsüne gidin
2. Wizard açılacaktır

### Yöntem 2: Partner Formundan Erişim

1. **Satış** > **Müşteriler** menüsüne gidin
2. Bir müşteri seçin
3. Üst menüdeki **Müşteri Ekstresi** butonuna tıklayın

### Wizard Ayarları

#### Filtreler

| Alan | Açıklama |
|------|----------|
| **Şirket** | Çoklu şirket yapısında hangi şirket için rapor alınacağı |
| **Müşteriler** | Ekstre alınacak müşteri(ler) |
| **Başlangıç Tarihi** | Raporun başlangıç tarihi |
| **Bitiş Tarihi** | Raporun bitiş tarihi |

#### Seçenekler

| Alan | Açıklama | Varsayılan |
|------|----------|------------|
| **Hareket Durumu** | Hangi durumdaki hareketlerin gösterileceği | Sadece Onaylı |
| **Ödemeleri Dahil Et** | Ödeme kayıtlarını dahil eder | Evet |
| **Ödeme Durumu** | Hangi ödemelerin dahil edileceği | Tüm Ödemeler |
| **Sadece Açık Kalemler** | Kapanmamış işlemleri gösterir | Hayır |
| **Açılış Bakiyesi Dahil** | Dönem öncesi bakiyeyi gösterir | Evet |
| **Döviz Bilgisi Göster** | Yabancı para birimini gösterir | Hayır |
| **Fatura Satırlarını Göster** | Her fatura için ürün detaylarını gösterir | Hayır |
| **Partner Bazında Grupla** | Her partner için ayrı sayfa oluşturur | Evet |

### Çıktı Seçenekleri

| Buton | İşlev |
|-------|-------|
| **Önizle** | Raporu ekranda önizler |
| **PDF** | PDF formatında indirir |
| **Excel/CSV** | Excel veya CSV formatında indirir |
| **E-posta Gönder** | Müşteriye e-posta ile gönderir |

---

## Hareket Durumu Filtreleri

### Hareket Durumu

- **Sadece Onaylı (Posted)**: Yalnızca onaylanmış muhasebe fişleri
- **Taslak + Onaylı**: Hem taslak hem de onaylanmış fişler
- **Tümü**: Taslak, onaylı ve iptal edilmiş tüm fişler

### Ödeme Durumu

- **Tüm Ödemeler**: Tüm ödeme kayıtları
- **Sadece Onaylı Ödemeler**: Yalnızca onaylanmış ödemeler
- **Sadece Eşleştirilmiş Ödemeler**: Faturalarla eşleştirilmiş ödemeler

---

## Rapor İçeriği

### Ana Tablo Kolonları

| Kolon | Açıklama |
|-------|----------|
| Tarih | İşlem tarihi |
| Belge No | Fatura/fiş numarası |
| Referans | İşlem referansı |
| Açıklama | İşlem açıklaması |
| Vade | Vade tarihi |
| Borç | Borç tutarı |
| Alacak | Alacak tutarı |
| Bakiye | Kümülatif bakiye |

### Fatura Satır Detayları (Opsiyonel)

"Fatura Satırlarını Göster" seçeneği aktifken her fatura için:

| Kolon | Açıklama |
|-------|----------|
| Ürün Kodu | Ürün referans kodu |
| Ürün/Hizmet | Ürün veya hizmet adı |
| Miktar | Satır miktarı |
| Birim | Ölçü birimi |
| Birim Fiyat | Birim fiyatı |
| İsk.% | İskonto yüzdesi |
| KDV | Uygulanan vergiler |
| Toplam | Satır toplamı |

### Vade Analizi

Rapor sonunda açık kalemler için vade analizi:

- **0-30 Gün (Güncel)**: Son 30 gün içinde vadesi gelen
- **31-60 Gün**: 31-60 gün vadesi geçmiş
- **61-90 Gün**: 61-90 gün vadesi geçmiş
- **90+ Gün**: 90 günden fazla vadesi geçmiş

---

## Teknik Bilgiler

### Bağımlılıklar

- `account`: Muhasebe modülü
- `mail`: E-posta modülü

### Modeller

| Model | Açıklama |
|-------|----------|
| `coflow.customer.statement.wizard` | Ana wizard modeli |
| `coflow.customer.statement.line` | Önizleme satırları |

### Güvenlik Grupları

- **Müşteri Ekstresi Kullanıcısı**: Rapor erişimi
- Muhasebe yöneticileri otomatik olarak erişime sahiptir

---

## Sık Sorulan Sorular

### Neden bazı işlemler görünmüyor?

1. **Hareket Durumu** filtresini kontrol edin
2. Tarih aralığını kontrol edin
3. İşlemlerin seçilen müşteriye ait olduğundan emin olun

### E-posta gönderilemiyor?

1. Odoo'da e-posta sunucusu yapılandırılmış olmalı
2. Müşterinin e-posta adresi tanımlı olmalı

### Excel yerine CSV indiriliyor?

`xlsxwriter` Python paketi yüklü değilse otomatik olarak CSV'ye geçer:

```bash
pip install xlsxwriter
```

---

## Lisans

LGPL-3

## Geliştirici

**Coflow Teknoloji**
https://coflow.com.tr

---

## Sürüm Notları

### 19.0.1.0.0

- İlk sürüm
- Odoo 19 uyumlu
- Fatura satır detayları özelliği
- Esnek hareket/ödeme durum filtreleri
- PDF, Excel, CSV ve E-posta çıktıları
