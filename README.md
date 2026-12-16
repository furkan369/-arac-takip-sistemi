# Akıllı Araç Takip Sistemi

Araç sahipleri için bakım, yakıt ve harcama takibi. Servis işletmeleri için araç kabulü, iş emirleri, personel ve bakım planları.

## 1. Mevcut proje analizi

İstemci React 19.2, Vite 7, React Router 7.12, TanStack Query 5.90 ve Axios 1.13 kullanıyor. CSS Modules, koyu tema, PWA kabuğu, React Hook Form, Zod ve Recharts mevcut. Genel Bakış ve araç detay ekranları bireysel bakım, yakıt, harcama ve istatistik akışlarını sunuyor. Yan menüdeki bazı bağlantılar için ayrı sayfa bulunmuyordu. Bu işlemler mevcut araç detayından kullanılabilir.

Backend, projenin sabitlediği FastAPI 0.104.1 ve SQLAlchemy 2.0.23 ile `/api/v1` altında çalışıyor. Dağıtım çalışma zamanı Python 3.11. MySQL ve PostgreSQL bağlantısı destekleniyor. Mevcut modeller `kullanicilar`, `araclar`, `bakimlar`, `harcamalar`, `yakit_takibi` ve `hatirlaticilar`. Araçlar sahip kullanıcı kimliği, ayrı araç kimliği ve benzersiz plaka ile tutuluyordu. Bcrypt ve JWT, `admin` ve `kullanici` rollerine dayanıyordu. Kilometre değeri elle kaydediliyordu. Telematik veya OBD-II beslemesi saptanmadı.

Araç oluşturma sabit bir kullanıcı kimliğine yazıyordu. Geçici içe aktarma API’si giriş istemeden toplu silme içeriyordu. Özel CORS katmanı istek kaynağını herkese yansıtıyordu. Araç oluşturmadaki model dışı alan, kilometre güncellemedeki istek alanı ve eski araç detayındaki tarih tipleri olağan işlemlerde hata çıkarabiliyordu. Bu noktalar düzeltildi ve geçici içe aktarma rotası kaldırıldı. Paketlenmiş sunucu imajı eski veri dökümünü içermez.

## 2. Teknik tasarım

### Veri ve erişim

- Mevcut `araclar.id` ortak anahtardır. Yeni servis kaydı, sahip hesapla eşleşene kadar boş sahip kimliğiyle tutulur. Normalleştirilmiş plaka benzersizdir. Şasi numarası isteğe bağlıdır. Yönetici doğrulanmış plaka değişikliğini gerekçeyle kaydedebilir. Geçmiş aynı araç kimliğiyle bağlı kalır.
- `servis_isletmeleri`, `servis_uyeleri` ve `servis_araclari` işletme, roller ve açık araç erişimini modeller. İş emri işletme-araç ilişkisine bileşik yabancı anahtarla bağlıdır. İzinli işletme ortak araç kimlik bilgilerini ve son kilometreyi, kendi fotoğraflarını ve kendi işlemlerini görür. Araç sahibi tamamlanmış servis kayıtlarını ve kendi bireysel bakım kayıtlarını tek tarihe göre sıralanmış görünümde görür.
- Yönetici bir işletme ve ilk işletme sahibini oluşturur. İşletme sahibi personel daveti oluşturur, usta erişimini kaldırabilir ve doğruladığı araç sahibine eşleştirme kodu verir. Davetler 24 saat geçerlidir, tek kullanımlıktır ve özeti saklanır. Bir başka servise erişimi araç sahibi o işletmenin koduyla açıp kapatabilir. Servis, mevcut bir araçla karşılaşırsa sahibinden erişim alır.
- `servis_is_emirleri` çoklu işlem, parça, malzeme, işçilik, maliyet ve dosya ilişkilerini tutar. Tamamlanan kayıt için düzeltme gerektiğinde işletme sahibi gerekçeli iptal ve yeni kayıt akışını kullanır. İptal edilen kayıt ve işlem izi korunur. İş emri gönderimi aynı istek kimliğiyle tekrarlanabilir.
- Kilometre geçmişinde tarih, kaynak, önceki değer ve varsa düzeltme gerekçesi tutulur. Sahip düzeltmesi tamamlanmış bakım kilometrelerinin altına inemez. Aynı aracı değiştiren kilometre, davet ve iş emri işlemleri sunucu veritabanında araç satırı üzerinden sıralanır.
- Fotoğraflar ve belgeler kimliği doğrulanmış API ile sunulur. Dosya türü, içerik ve 5 MB sınırı kontrol edilir. Fotoğraflar EXIF’siz JPEG olarak saklanır. PDF’ler indirme olarak sunulur. Bağlanmamış görüntüler ve süresi dolan davetler arka plan göreviyle temizlenir. Sonuç ve dosya erişimi işletme ya da araç sahipliği ile kontrol edilir.

### Fotoğraf analizi

| Yöntem | Kurulum ve maliyet | Kullanım kararı |
| --- | --- | --- |
| Pillow + Tesseract | Yerel CPU, OCR dil verisi ve tek sistem çalıştırılabilir dosyası. Fotoğraflar sunucu dışına gönderilmez. | İlk sürüm. Boyut ve keskinlik kontrolü, kontrast iyileştirme, eğim denemeleri, metin bölgesi ve güven puanı. [Tesseract komut satırı](https://tesseract-ocr.github.io/tessdoc/Command-Line-Usage.html) |
| OpenCV kontur/perspektif | CPU, ek native modül. Okunabilirlik ışık, fiziksel çerçeve ve arka plana bağlı. | Plaka adaylarını ayrı hizalayıp büyütür ve görünür amblemleri şekil şablonlarıyla karşılaştırır. [OpenCV kontur dokümanı](https://docs.opencv.org/4.x/da/d0c/tutorial_bounding_rects_circles.html) [OpenCV şablon eşleştirme](https://docs.opencv.org/4.x/de/da9/tutorial_template_matching.html) |
| PaddleOCR veya EasyOCR | Metin bölgesi ve karakter tanıma modelleri, ek ML çalışma zamanı ve model ağırlıkları. CPU mümkün. | Düşük ışık, eğik çekim ve yanlış okuma oranı aynı veri setinde ölçüldükten sonra değerlendirilecek. [PaddleOCR](https://github.com/PaddlePaddle/PaddleOCR) [EasyOCR](https://github.com/JaidedAI/EasyOCR) |
| YOLO tabanlı plaka/amblem algılama | Eğitim ya da doğrulanmış model, lisans ve sürüm yönetimi gerekir. Gecikme donanım ve model boyutuna bağlıdır. | Zor sahnelerde plaka bölgesi ve yazısız amblem sınıflandırması için ileri aşama. [Ultralytics model ve lisans dokümanı](https://docs.ultralytics.com/) |

Plaka adayı OCR metin kutusundan veya OpenCV ile çıkarılan ayrı plaka bölgesinden okunur. Standart Türkiye sivil plaka dizilimine göre normalize edilir. Birden çok adayda, düşük güvende ve OCR erişilemediğinde operatör plakayı girebilir. Örneğin ayrı okunan son grupta `O` ve `0` karışırsa aynı aday farklı kırpımlarda tekrar aranır ve operatör onayına sunulur. [Tescil plakası dizilimleri](https://resmigazete.gov.tr/eskiler/2014/02/20140219-8.htm)

Marka önerisi görünür marka yazısından veya plaka yakınındaki amblemden gelebilir. Audi, BMW, Honda, Hyundai, Mazda, Mitsubishi, Renault, Toyota ve Volkswagen için Simple Icons 16.38.0 referanslarından türetilen raster maskeler kullanılır. Eşleşme eşiği veya en yakın iki marka arasındaki fark yetersizse manuel giriş sunulur. [Simple Icons](https://github.com/simple-icons/simple-icons) [Simple Icons proje lisansı](https://github.com/simple-icons/simple-icons/blob/develop/LICENSE.md)

### Bakım ve bildirimler

Periyodik bakım varsayılan olarak işlem kilometresine 10.000 km ekler. Özel kilometre aralığı, mutlak hedef veya tarih kaydedilebilir. Son tamamlanmış plan tür bazında değerlendirilir. 1.000 km veya 7 gün içinde yaklaşma, hedefe ulaşınca bakım zamanı ve aşınca gecikme gösterilir. Aynı kullanıcı, döngü ve seviye için benzersiz bildirim bulunur. Yeni aktif döngü eski bildirimin listeden çıkmasını sağlar. Kilometre ölçüldüğünde veya servis kaydı tamamlandığında değerlendirme işlemle birlikte yazılır. Takvim değerlendirmesi ve geçici dosya temizliği zamanlanmış komutla yapılır.

### API yüzeyi

| Yol | İşlem |
| --- | --- |
| `/api/v1/servis/isletmeler` | Üye işletmeleri, yönetici tarafından işletme kurulumu |
| `/api/v1/servis/{servis_id}/panel` | Yetkili araçlar ve işlem özetleri |
| `/api/v1/servis/{servis_id}/fotograf-analiz`, `/plaka-ara`, `/araclar` | Fotoğraftan aday, doğrulanmış plaka, araç kabulü |
| `/api/v1/servis/{servis_id}/personel`, `/personel-davet` | İşletme sahibi personel yönetimi |
| `/api/v1/servis/{servis_id}/araclar/{arac_id}/is-emirleri` | İş emri, tamamlaması, gerekçeli iptal ve dosya |
| `/api/v1/aracim/esle`, `/aracim/araclar` | Davetle eşleştirme, araç, kilometre, geçmiş ve servis izinleri |
| `/api/v1/aracim/bildirimler` | Aktif bakım bildirimleri ve okunma durumu |

OpenAPI dokümantasyonu `/docs` yolundadır.

## 3. Önceliklendirilmiş plan

1. **İlk sürüm.** Mevcut verinin korunması, sunucuda erişim denetimi, gerçek yerel OCR ve manuel kabul, yetkili servis işlemi, sahip eşleştirmesi ve uygulama içi bildirimler.
2. **Pilot sonrası.** İzinli saha fotoğraflarında plaka ve amblem kalibrasyonu, sahiplik devrinde geçmişin hangi parçalarının aktarılacağına dair onay süreci, servis kaydı itirazı, plaka yeniden tahsisi, kurumsal saklama ve imha iş akışı. Üretim giriş hız sınırı, e-posta doğrulama, dosya taraması, yedek geri dönüş tatbikatı ve izleme.
3. **İleri aşama.** Güvenilir veri kaynağı bulunursa telematik veya OBD-II kilometre beslemesi, izinli web push, ardından talebe göre e-posta veya mobil bildirim. Masaüstü ve mobil bağlantı kesintisinde hata ve tekrar deneme sağlanır. Çevrimdışı kayıt eşitlemesi ayrı aşamadır.

Sahiplik devri veya emekliye alınan plakanın yeniden tahsisinde işletme, ruhsat ve kimlik doğrulamasını uygulama dışında yürütür. MVP, mevcut bir sahip hesabının üzerine yeni bir eşleştirme yazılmasına izin vermez. Saklama ve imha süreleri ile ilgili kişi başvurularının işletim süreci veri sorumlusu tarafından belirlenir. [KVKK silme ve anonimleştirme rehberi](https://www.kvkk.gov.tr/Icerik/2038/kisisel-verilerin-silinmesi-yok-edilmesi-veya-anonim-hale-getirilmesi)

## 4. Kurulum ve kullanım

`.env.example` dosyasını temel alarak kendi `.env` dosyanızı, veritabanı ayarlarını ve güçlü bir `SECRET_KEY` değerini tanımlayın. Üretimde `HATA_AYIKLAMA_MODU=False` kullanın ve `ISTEMCI_KOKENLERI` alanına istemcinin HTTPS origin’ini yazın. Geliştirme ortamında istemci 5173 numaralı porttan erişilir. Doğrudan servis çağrısında `VITE_API_URL` değeri `/api/v1` ile bitmelidir.

```bash
python -m pip install -r requirements.txt
python tablolari_olustur.py
python -m migrations.servis_platformu
python -m uvicorn sunucu.ana:uygulama --reload --port 8000
```

Mevcut bir kurulumda migration’ı önce yedekten alınan bir kopyada, sonra canlı veritabanında tek bir yönetim işlemi olarak çalıştırın. Migration, aynı biçime düşen birden fazla kayıt saptarsa araç ID’lerini bildirip durur. Birleştirme kararı işletme tarafından doğrulanmalıdır. Boş kurulumda `python -m sunucu.ilk_yonetici` ile ilk yönetici parolasını etkileşimli tanımlayın.

```bash
cd istemci
npm ci
npm run dev
```

Docker imajı Tesseract ile Türkçe ve İngilizce OCR dil verilerini kurar. Docker dışında Tesseract 5’i ve `tur` ile `eng` dil verilerini kurun. Gerekirse `TESSERACT_YOLU` ile çalıştırılabilir dosyayı, `TESSDATA_PREFIX` ile dil verisi klasörünü belirtin. [Tesseract kurulum dokümanı](https://tesseract-ocr.github.io/tessdoc/Installation.html)

Mevcut kurulumda `python -m migrations.yakit_fisleri` çalıştırın. Bu geçiş fiş tablosunu ekler, litre hassasiyetini üç ve litre fiyatı hassasiyetini dört ondalık basamağa çıkarır.

Yakıt ekranı fotoğrafı yerel OCR ile okuyup düzeltilebilir bir taslak açar. Kullanıcı araç, kilometre ve depo durumunu onayladığında yakıt kaydı oluşturulur. Tam depo analizinde başlangıç dolumu hariç sonraki kısmi ve tam dolumlar kullanılır. Fiş görüntüsü ancak kullanıcı saklamayı seçerse yakıt geçmişinde kalır. Onaylanmamış taslaklar 24 saat sonra erişime kapanır ve zamanlanan servis göreviyle silinir. Kart numarası, vergi kimliği ve ham OCR metni kayıt alanı olarak saklanmaz.

Yönetici **Servis paneli → İşletme oluştur** ekranında mevcut bir kullanıcıyı işletme sahibi olarak seçer. Usta **Servis paneli** ekranından personel davetini kabul eder. Servis kaydından sonra işletme sahibi eşleştirme kodunu doğruladığı araç sahibine verir. Araç sahibi **Aracım** ekranında kodu ve plakayı girer. Önceden hesabında olan araç için **Servis erişimi** alanından işletmenin erişim kodunu kullanabilir.

`python -m sunucu.servis_gorevleri` komutunu sunucudaki zamanlayıcıyla düzenli çalıştırın. Örneğin saatte bir çalıştırma, takvim uyarılarını aynı saat içinde işler. PostgreSQL ve MySQL 8 güncel döngü sorgularında pencere fonksiyonlarını kullanır.

## 5. Test ve kalite kontrolü

```bash
python -m pip install "httpx>=0.24,<0.28"
python -m unittest discover -s tests -v
cd istemci
npm run build
```

Testler varsayılan olarak bellekte SQLite şeması açar. `VIBE_TEST_MYSQL_URL` verildiğinde yalnızca standart port dışında, loopback üzerinde `vibe_servis_test_<12 hex karakter>` desenine uyan geçici şemayı kabul eder. Eşzamanlılık testi MySQL koşusunda, gerçek OCR testi Tesseract bulunduğunda çalışır. Testler plaka normalizasyonu, manuel akış, tekil kayıt, dosya erişimi, davetler, roller, işletme izolasyonu, eski kayıtların migration’ı ve bakım bildirimlerini kapsar. OCR testi kontrollü bir test görseliyle yürütülür. Işık, kir, yansıma, perspektif ve farklı araçlar için saha doğruluk ölçümü gerekir.

## 6. Son değerlendirme

Python 3.11, dağıtımda kullanılan paketler, MySQL 8.0.44 ve gerçek Tesseract 5.5.3 ile 11 otomatik test geçti. Edge’de fotoğraf yükleme, plaka onayı, servis kaydı, sahip eşleştirmesi, 59.000 km uyarısı ve bildirimi okuma masaüstü ve mobil genişlikte doğrulandı. Üretim istemci derlemesi başarılı. Genel ESLint çalıştırmasında eski araç formu, yakıt formu ve tema modülleri dahil mevcut modüllerde 8 hata ve 1 uyarı bulunuyor.

Migration izole bir test veritabanında uygulandı. Canlı çalışma öncesi PostgreSQL ortamı, fiziksel telefon kamerası ve saha fotoğrafları ile pilot doğrulama gerekir. Geniş marka ve amblem sürümü kapsamı, sahiplik devri, itiraz ve uygulama dışı bildirimler sonraki sürüm kapsamındadır.
