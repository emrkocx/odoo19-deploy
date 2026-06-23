# CRM Lead to RFQ with Alternative Support

## Genel Bakış

Bu modül CRM Lead'lerden RFQ (Request for Quotation) oluşturma ve Odoo'nun standart Alternative RFQ özelliğini CRM arayüzünden kullanma imkanı sağlar.

**Teknik Ad:** `coflow_crm_rfq_products`  
**Versiyon:** 19.0.1.0.0  
**Lisans:** LGPL-3  
**Yazar:** Coflow Teknoloji  
**Website:** https://coflow.com.tr

## Odoo 19 Uyumluluğu

Bu modül Odoo 19.0 ile tam uyumludur:
- Güncellenmiş ORM API'leri kullanılır
- Deprecated metodlar kullanılmaz
- Python 3.10+ uyumlu

## Özellikler

### 1. CRM Lead - RFQ Entegrasyonu
- CRM Lead formunda "RFQ'lar" sekmesi
- Lead'e bağlı tüm RFQ'ların listesi
- Lead'den doğrudan yeni RFQ oluşturma
- RFQ smart button'u ile hızlı erişim

### 2. Alternative RFQ Desteği
- CRM'deki RFQ listesinden "Alternatif Oluştur" butonu
- Odoo'nun standart `purchase.order.make.alternative` wizard'ını kullanır
- Vendor seçimi, ürün kopyalama seçenekleri standart wizard'dan gelir
- Oluşturulan alternatif RFQ otomatik olarak aynı Lead'e bağlanır

### 3. Akıllı Güvenlik Kontrolleri
- "Alternatif Oluştur" butonu sadece `purchase.group_purchase_user` yetkisine sahip kullanıcılara görünür
- Purchase Agreements ayarı kapalıysa kullanıcıya anlaşılır uyarı mesajı
- Alternatif sadece Draft veya Sent durumundaki RFQ'lar için oluşturulabilir

## Kurulum

### Gereksinimler
- Odoo 18.0
- Kurulu modüller: `crm`, `purchase`, `product`

### Kurulum Adımları
1. Modülü addons klasörüne kopyalayın
2. Odoo'yu yeniden başlatın
3. Uygulamalar menüsünden modülü yükleyin

### Purchase Agreements Aktivasyonu (Zorunlu)
Alternative RFQ özelliğini kullanmak için:
1. **Satınalma > Yapılandırma > Ayarlar** menüsüne gidin
2. **Siparişler** bölümünde **Purchase Agreements** seçeneğini aktifleştirin
3. Kaydedin

## Kullanım

### Lead'den RFQ Oluşturma
1. CRM > Lead'ler menüsünden bir Lead açın
2. "RFQ'lar" sekmesine gidin
3. "Yeni RFQ Oluştur" butonuna tıklayın
4. Tedarikçi ve ürünleri ekleyip kaydedin

### Alternative RFQ Oluşturma
1. CRM Lead formunda "RFQ'lar" sekmesine gidin
2. Mevcut bir RFQ satırında "Alternatif Oluştur" (📋) butonuna tıklayın
3. Açılan standart wizard'da:
   - Alternatif tedarikçi seçin
   - "Copy Products" seçeneğini işaretli bırakın (opsiyonel)
   - "Create Alternative" butonuna tıklayın
4. Yeni RFQ oluşturulur ve otomatik olarak aynı Lead'e bağlanır

### RFQ Görüntüleme
- Lead formundaki smart button'dan tüm RFQ'lara ulaşabilirsiniz
- Purchase Order formunda "CRM Fırsat" alanı görünür
- RFQ listesinde "CRM Fırsatlı/Fırsatsız" filtreleri kullanılabilir

## Teknik Detaylar

### Modeller

#### crm.lead (Inherit)
| Alan | Tip | Açıklama |
|------|-----|----------|
| rfq_ids | One2many | Lead'e bağlı RFQ'lar |
| rfq_count | Integer (computed) | RFQ sayısı |

#### purchase.order (Inherit)
| Alan | Tip | Açıklama |
|------|-----|----------|
| crm_lead_id | Many2one | İlişkili CRM Lead |

### Wizard

#### purchase.order.make.alternative (Inherit)
Standart Odoo wizard'ı inherit edilerek `crm_lead_id`'nin yeni oluşturulan alternative RFQ'ya otomatik olarak aktarılması sağlanır.

### Güvenlik Grupları
- `purchase.group_purchase_user`: Alternative oluşturma butonu erişimi
- `purchase.group_purchase_alternatives`: Alternative özelliği aktif mi kontrolü
- `crm.group_crm_user`: CRM Lead erişimi

## Ekran Görüntüleri

### CRM Lead - RFQ Sekmesi
```
┌─────────────────────────────────────────────────────────────────┐
│ Lead: Büyük Müşteri Talebi                                      │
├─────────────────────────────────────────────────────────────────┤
│ [Lead] [Ekstra Bilgi] [RFQ'lar]                                 │
├─────────────────────────────────────────────────────────────────┤
│ [+ Yeni RFQ Oluştur]                                            │
│                                                                  │
│ RFQ No     │ Tedarikçi  │ Tarih     │ Toplam  │ Durum │ Aksiyon │
│ PO00001    │ ABC Ltd    │ 2024-01-15│ 5.000 ₺ │ Taslak│ [📋]    │
│ PO00002    │ XYZ AŞ     │ 2024-01-16│ 4.800 ₺ │ Taslak│ [📋]    │
└─────────────────────────────────────────────────────────────────┘
```

## SSS (Sık Sorulan Sorular)

**S: "Alternatif Oluştur" butonu görünmüyor**
C: Purchase Agreements ayarının aktif olduğundan ve `purchase.group_purchase_user` grubuna dahil olduğunuzdan emin olun.

**S: Alternatif RFQ oluşturduğumda CRM Lead bağlantısı kopuyor**
C: Bu modül tam olarak bu sorunu çözer. Wizard inherit edilerek `crm_lead_id` otomatik olarak aktarılır.

**S: Onaylanmış PO için alternatif oluşturamıyorum**
C: Bu beklenen davranıştır. Alternatifler sadece Draft veya Sent durumundaki RFQ'lar için oluşturulabilir.

## Değişiklik Geçmişi

### 19.0.1.0.0 (2025)
- Odoo 19.0 uyumluluğu
- Güncellenmiş ORM API desteği
- Python 3.10+ uyumlu

### 18.0.1.0.0 (2024)
- İlk sürüm
- CRM Lead - RFQ entegrasyonu
- Alternative RFQ standart wizard desteği
- crm_lead_id propagasyonu

## Destek

Teknik destek için: info@coflow.com.tr

---
**Coflow Teknoloji** - Odoo Çözüm Ortağınız
