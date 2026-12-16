# Yakıt fişi doğrulama raporu

Ekteki görsel onay ekranını gösteriyor. OCR denemesinde gereksinim metnindeki değerlerle üretilen bir fiş görseli kullanıldı. Net, düşük ışıklı ve eğik kopyalar ile benzin ve LPG için farklı satır düzenleri denendi.

## Tesseract çıktısı

Net örnek görselden okunan satırlar aşağıdadır. Otomatik testte bu görüntü Tesseract 5 ile yerel olarak işlendi.

```text
BOSTANCILAR PETROL
TARİH 21.06.2024 SAAT 18:16
PLAKA 52ACG293
VP DIESEL
ALINAN YAKIT 18,440 L
BİRİM FİYAT 40,68 TL/L
YAKIT İŞLEM TUTARI 750,00 TL
KDV 125,00 TL
AYLIK İŞLEM TOPLAMI 1.250,00 TL
FİŞ NO 01327
```

| Alan | Ayrıştırılan değer | Kullanımı |
| --- | --- | --- |
| İstasyon | BOSTANCILAR PETROL | Düzenlenebilir kayıt alanı |
| Plaka | 52 ACG 293 | Yalnızca oturum sahibinin araçları arasında öneri |
| Tarih ve saat | 21.06.2024, 18:16 | Kullanıcı doğrulaması ve kayıt sıralaması |
| Ürün ve kategori | VP DIESEL, Motorin | Ürün adı fiş bilgisinde kalır |
| Miktar | 18,440 L | Üç ondalık basamakla saklanır |
| Birim fiyat | 40,68 TL/L | Dört ondalık basamağa kadar saklanır |
| Yakıt tutarı | 750,00 TL | Kullanıcı onayından sonra yakıt harcaması |
| KDV | 125,00 TL | Kontrol alanı |
| Aylık işlem toplamı | 1.250,00 TL | Fişteki ayrı kontrol alanı |
| Fiş numarası | 01327 | Benzer fiş kontrolü |

18,440 × 40,68 = 750,1392 TL. 0,1392 TL fark tanımlanan yuvarlama toleransı içindedir. OCR önerisi fişteki 750,00 TL değerini korudu. Market ürünü içeren ikinci örnekte yakıt satırındaki 1.842,75 TL seçildi. İndirimli üçüncü örnekte fişin 490,00 TL tahsilatı önerildi ve tutar farkı kullanıcı onayına bırakıldı.

## Doğrulanan senaryolar

| Alan | Sonuç |
| --- | --- |
| OCR | Net, düşük ışıklı ve eğik örnek, Türkçe metin, virgül/nokta, farklı benzin ve LPG fiş biçimleri |
| Alan ayrıştırma | İşlem tutarı, KDV, aylık toplam, farklı yakıt türleri, market kalemi, indirim, çoklu ürün ve düşük güven |
| Kilometre | Elle doldurma, gösterge görüntüsünden ODO okuma, değiştirilebilir değer, düşük kilometre uyarısı, geçmiş tarihli kaydın araçtaki güncel veriyi değiştirmemesi |
| Analiz | İlk dolumda yetersiz veri, iki tam dolum arası ölçüm, kısmi dolumları toplama, TL/km, 100 km, bu ayın harcaması, iki aralığın karşılaştırması, yolculuk tahmini ve düzenleme sonrası yeniden hesaplama |
| Güvenlik | Oturum sahibinden farklı araç veya fiş erişimi reddedildi, fotoğraf saklama izni ve silme, bozuk görüntü, tür ve boyut kontrolü, süresi dolan kayıt, aynı fotoğraf veya aynı onay isteği ile mükerrer kayıt kontrolü |
| Tarayıcı | Edge ile masaüstü ve 390 px mobil genişlik, yükleme, onay, analiz, araç seçimi, geçmiş, fiş görüntüleme, düzeltme ve manuel kayıt |
| Yerel önizleme | MySQL önizleme şemasına yeni tablo eklendi, litre ve fiyat hassasiyeti doğrulandı, özet ve geçmiş uçları 200 yanıtladı |
| Otomatik kontroller | 24 test geçti. Geçici MySQL gerektiren mevcut servis eşzamanlılık testi SQLite koşusunda atlandı. İstemci lint ve üretim derlemesi başarılı. |

İlk koşuda kullanılan test yazı tipi bazı Türkçe harfleri farklı işaretlerle çizdi ve bazı sayıları yanlış okumaya neden oldu. Türkçe karakterleri destekleyen bir fiş yazı tipiyle test yenilendi. Önizlemedeki ilk şema geçişinde fiş tablosunun kullanıcı tablosuna bağımlılığı eksik yüklenmişti. Model kaydı eklendikten sonra geçiş tamamlandı.

Fiziksel telefon kamerası, gerçek saha fişlerinin tüm çeşitleri ve ayrı PostgreSQL kurulumu bu çalıştırmada doğrulanmadı. Gösterge OCR’si toplam kilometre etiketiyle birlikte okunan değeri önerir. Belirsiz gösterge değerleri elle girilebilir.

## Uygulama dosyaları

- `sunucu/servisler/yakit_fisi_ocr.py` görüntü doğrultma, kontrast iyileştirme, Tesseract satırları ve güven değerleri.
- `sunucu/servisler/yakit_fisi_ayristir.py` Türkçe sayı biçimleri, plaka ve yakıt türü normalizasyonu, işlem tutarı seçimi.
- `sunucu/servisler/yakit_fisi_servisi.py` kullanıcıya bağlı taslak, dosya özeti, onay, kilometre kontrolü ve kayıt entegrasyonu.
- `sunucu/servisler/yakit_analizi.py` tam depo aralıkları, kilometre maliyetleri ve karşılaştırma.
- `sunucu/yonlendiriciler/yakit_yonlendirici.py`, `sunucu/semalar/yakit_sema.py`, `sunucu/servisler/yakit_servisi.py` ve `sunucu/servisler/istatistik_servisi.py` mevcut yakıt API’si ve masraf hesaplarına bağlantı.
- `sunucu/modeller/yakit_takibi.py`, `migrations/yakit_fisleri.py`, `sunucu/servis_gorevleri.py` ve `Dockerfile` veri modeli, geçiş, geçici dosya temizliği ve Türkçe OCR kurulumu.
- `istemci/src/sayfalar/YakitTakibi.jsx` ve `istemci/src/bilesenler/yakit/` fiş, manuel kayıt, geçmiş ve analiz ekranları.
- `tests/test_yakit_fisleri.py` sentetik OCR görselleri, analiz hesapları ve API senaryoları.
