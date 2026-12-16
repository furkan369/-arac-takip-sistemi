# Product

<!-- impeccable:product-schema 1 -->

## Platform

web

## Users

- **Birincil Kullanıcı — Oto Servis İşletmeleri (`service_owner`, `service_staff`):** Günlük operasyon sırasında doğrudan aracın başında telefonla araç kabulü yapan, plaka/marka okutan, bakım iş emri açan, parça/işçilik/tahsilat yöneten ve ofis tarafında aylık ciro, maliyet, alacak ve personel yetkilerini takip eden oto servis sahipleri ve çalışan ustalar.
- **İkincil Kullanıcı — Bireysel Araç Sahipleri (`individual_owner`):** Servisin verdiği tek kullanımlık eşleştirme kodu ile aracını hesabına bağlayan; aracının doğrulanmış bakım geçmişini, yerel OCR ile yakıt fişlerini, harcamalarını ve bakım hatırlatmalarını takip eden sürücüler.
- **Sistem Yöneticisi (`platform_admin`):** Servis işletmelerinin doğrulama durumunu ve platform düzeyindeki temel yönetim işlemlerini yürüten yetkili.

## Product Purpose

Kontrol Sende, oto servis işletmelerinin araç kabulünden bakım kaydına ve tahsilat/kârlılık takibine kadar tüm atölye operasyonunu hızlı, hatasız ve tek akışta yönetmesini; servislerin kaydettiği araçların ise güvenli eşleştirme koduyla sahiplerine şeffaf bir dijital bakım ve yakıt takip defteri olarak açılmasını sağlar.

**Başarı ölçütleri:**
- Ustanın aracın başında telefondan tek fotoğrafla plakayı/markayı okuyup ikinci kez fotoğraf yüklemeden iş emri oluşturabilmesi.
- Mükerrer araç kaydı oluşmaması ve geçmiş bakım kayıtlarının üzerine yazılmaması.
- Ciro (satış), parça/doğrudan maliyet, işçilik, tahsilat, kalan alacak ve brüt kârın birbirine karıştırılmadan doğru izlenmesi.
- Araç sahibinin kendi aracına ait onaylı servis geçmişine ulaşabilmesi, ancak başka servislerin kayıtlarına veya servisin iç maliyet/kâr verilerine erişememesi.

## Positioning

Kontrol Sende, **B2B (oto servis) öncelikli** bir araç bakım ve servis yönetim platformudur: servisler araçları ve bakım kayıtlarını sisteme girer, araç sahipleri ise tek kullanımlık eşleştirme koduyla bu doğrulanmış dijital servis defterine dahil olur.

Komşu ürünlerden ayrışan temel mekanizmaları:
- **Sunucu içi yerel OCR:** Hem Türk plaka/marka logosu tanıma hem de yakıt fişi tarama işlemleri harici üçüncü parti bulut OCR servislerine fotoğraf göndermeden sunucuda (Tesseract + OpenCV) yerel olarak çalışır.
- **Paylaşılan ama yalıtılmış tek araç kimliği (`araclar.id`):** Bir araç birden fazla serviste işlem görebilir veya el değiştirebilir; her servis yalnızca kendi yetki kapsamındaki kayıt ve finansalları görür, araç sahibi ise yalnızca kendisine açılan onaylı geçmişi görür.
- **Tek geçişli araç kabul → bakım akışı:** Fotoğrafla tanınan araç kalıcı araç fotoğrafı ve müşteri bilgileriyle doğrudan yeni bakım kaydına aktarılır.

## Operating Context

- **Mobil öncelikli atölye ve araç başı kullanım:** Uygulama ağırlıklı olarak telefon tarayıcısı (PWA) üzerinden doğrudan aracın başında; hızlı kamera çekimi (plaka, araç fotoğrafı, yakıt fişi), tek elle hızlı veri girişi ve yoğun atölye temposu içinde kullanılır.
- **Masaüstü / ofis destekli yönetim:** Servis sahipleri aylık finansal raporlar, 6 aylık ciro/maliyet trendleri, Excel dışa aktarma, yazdırma ve personel yetkilendirme işlemlerini masaüstünde de yürütür.
- **Gerçek dünya koşulları:** Düşük/değişken atölye ışığı, kirli veya eğik plakalar, istasyon fişlerindeki baskı sorunları nedeniyle her OCR adımında operatör doğrulaması ve manuel giriş her zaman hazır bulunur.

## Capabilities and Constraints

### Onaylı Yetenekler
- **Rol tabanlı kayıt, giriş ve bağlam yönlendirme:** `individual_owner`, `service_owner`, `service_staff`, `platform_admin` rolleri sunucu tarafında (JWT + backend RBAC) doğrulanır; çoklu bağlama sahip kullanıcılar yetkili oldukları bağlamlar arasında geçebilir.
- **Bireysel / Servis kesin ayrımı:** Bireysel kullanıcı paneli (`/aracim`, `/yakit`, `/harcamalar`, `/hatirlaticilar`) servis paneli (`/servis/...`) menülerini, müşteri listelerini veya servis finansallarını kesinlikle içermez ve erişemez.
- **Servis operasyon modülleri:** Genel Bakış (günlük/aylık özet ve 30 günlük hasılat), Fotoğrafla Araç Tanı (kamera/galeri + yerel OCR + marka/logo eşleştirme), Müşteri Araçları (filtreleme + Excel), Yeni Bakım Kaydı (çok satırlı parça/maliyet/işçilik + tahsilat), Servis Geçmişi & Aylık Raporlar (grafikler, alacak takibi, Excel, yazdırma), Personel Yönetimi (tek kullanımlık davet ve granüler izinler), Servis Ayarları.
- **Bireysel araç sahibi modülleri:** Eşleştirme koduyla araç bağlama veya kendi aracını ekleme, sahiplik devri/bırakma, onaylı bakım geçmişi, yerel OCR ile yakıt fişi tarama/kaydetme/silme, harcama takibi, km ve takvim tabanlı bakım hatırlatmaları.
- **Liste satırlarında marka logosu:** Araç listelerinde ve işlem satırlarında küçük araç fotoğrafı yerine araç markasının logosu gösterilir; tam araç fotoğrafı yalnızca araç detayı / yeni bakım kaydı gibi tekil araç bağlamlarında kullanılır.

### Teknik ve Operasyonel Kısıtlar
- Mevcut yığın: FastAPI + SQLAlchemy + MySQL/PostgreSQL (`/api/v1`) ve React 19 + Vite 7 + TanStack Query + Recharts + CSS Modules (Web + PWA).
- Mevcut kullanıcı hesapları, şifreleri, araç/bakım/yakıt verileri ve bireysel kullanıcı akışları korunmalıdır.
- Plaka tek başına sahiplik doğrulaması olarak kullanılamaz; özel bakım geçmişi yalnızca güvenli eşleştirme/yetki ile açılır.
- Tamamlanmış finansal kayıtlarda satış (ciro), alış maliyeti, işçilik, tahsilat, kalan alacak ve brüt kâr ayrı tutulur; eksik maliyet verisinde sahte kâr üretilmez.

### Henüz Karar Verilmemiş / İleri Aşama Konular
- Uzun vadede yalnızca Web + PWA ile devam edilip edilmeyeceği yoksa ayrı native iOS/Android uygulamaları yapılıp yapılmayacağı henüz kesinleşmedi.
- Marka adı ve dil kapsamının ileride uluslararasılaşıp uluslararasılaşmayacağı henüz belirlenmedi (mevcut kapsam %100 Türkçe ve "Kontrol Sende").
- Telematik / OBD-II otomatik kilometre beslemesi, web push / SMS / e-posta bildirimleri, resmi kurumsal veri saklama/itiraz akışları ve çevrimdışı (offline) senkronizasyon ileri aşama konularıdır.

## Brand Commitments

- **Mevcut ürün adı:** Kontrol Sende ("Araç Takip ve Servis Yönetimi")
- **Dil ve terminoloji:** Arayüz, kullanıcı akışları ve alan terminolojisi (plaka, iş emri, ciro, hasılat, tahsilat, kalan alacak, brüt kâr, eşleştirme kodu) tamamen Türkçe'dir.
- **Mevcut görsel varlıklar:**
  - Uygulama ikonu: `istemci/public/pwa-icon.png`
  - 24 araç marka logosu: `istemci/public/gorseller/*.png` (Audi, BMW, Citroen, Dacia, Fiat, Ford, Honda, Hyundai, Jeep, Kia, Mazda, Mitsubishi, Nissan, Opel, Peugeot, Renault, Seat, Skoda, Subaru, Suzuki, Tesla, Toyota, Volkswagen, Volvo)
  - Arka plan görselleri: `istemci/public/gorseller/mor-yol.webp`, `istemci/public/gorseller/aksam-yolu.webp`
- **Bağlayıcı ürün/gösterim kuralları:**
  - Bireysel kullanıcı paneli ile servis işletmesi paneli birbirine karıştırılamaz.
  - Araç ve işlem listelerindeki küçük satır görselleri olarak marka logoları kullanılır.

## Evidence on Hand

- Çalışan tam yığın uygulama (`sunucu/` ve `istemci/`), OpenAPI dokümantasyonu (`/docs`) ve veritabanı geçişleri (`migrations/`).
- Gerçekçi geliştirme/test örnek verisi: `Merkez Otomotiv` (`S-1024`) işletmesi, müşteri araçları, iş emirleri, tahsilatlar ve test hesapları (`migrations/servis_ornek_veri.py`).
- Otomatik backend test paketi (`tests/`): rol tabanlı yetkilendirme, tenant izolasyonu, finansal hesaplamalar, yakıt fişi OCR ve silme akışları.
- 24 adet araç marka logosu dosyası (`istemci/public/gorseller/`).
- **Mevcut olmayan / uydurulmaması gereken kanıtlar:** Gerçek müşteri referansları/yorumları, ticari fiyatlandırma paketleri, canlı saha OCR doğruluk oranları (pilot ölçüm yapılmadı) ve dış kurum/basın onayları bulunmamaktadır.

## Product Principles

1. **Servis odaklı büyüme, kodla genişleyen güven:** Ürün iş akışı oto servis işletmelerinin günlük verimliliği etrafında şekillenir; bireysel sürücüler servisin ürettiği doğrulanmış kayıt ve eşleştirme kodu aracılığıyla sisteme bağlanır.
2. **Araç başında mobil hız ve tek geçişli akış:** Birincil kullanım telefonla aracın yanındadır; kamera ile plaka/fiş okuma ve kayıt açma en az adımla, tekrar fotoğraf yükletmeden ve her zaman manuel doğrulama çıkışıyla çalışmalıdır.
3. **Kesin rol ve veri izolasyonu:** Bireysel araç sahibi deneyimi ile oto servis yönetim deneyimi hem yetki hem arayüz düzeyinde tamamen ayrıdır; hiçbir servis başka servisin verisini, hiçbir sürücü servisin iç maliyetini görmez.
4. **Finansal doğruluk ve kavram disiplini:** Hasılat (tahsilat), ciro (satış), parça maliyeti, işçilik, kalan alacak ve brüt kâr her ekranda tutarlı ve gerçek veriden hesaplanır; tahmini veya sahte kâr gösterilmez.
5. **Yerel gizlilik ve kalıcı araç kimliği:** Plaka ve yakıt fişi görüntüleri sunucu içinde yerel OCR ile işlenir; araç geçmişi kalıcı araç kimliğine bağlanır, servis değişiklikleri veya sahiplik devrinde veri bütünlüğü bozulmaz.

## Accessibility & Inclusion

- **Atölye ve mobil ergonomisi:** Telefonla tek elle kullanıma uygun dokunma hedefleri, parlak gün ışığı veya loş atölye ortamında yüksek okunabilirlik.
- **Hata toleransı ve manuel yedek:** Kamera erişimi olmayan cihazlarda galeri yükleme, düşük OCR güveninde veya okunamayan plaka/fişte zahmetsiz elle düzeltme ve giriş desteği.
