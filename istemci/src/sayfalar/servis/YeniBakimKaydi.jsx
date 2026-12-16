import { useEffect, useRef, useState } from 'react'
import { Link, useNavigate, useOutletContext, useSearchParams } from 'react-router-dom'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import {
    Activity,
    Calendar,
    Camera,
    CarFront,
    Check,
    Clock,
    Coins,
    CreditCard,
    FileText,
    Gauge,
    Info,
    Layers,
    Pencil,
    Plus,
    Search,
    Trash2,
    TrendingUp,
    User,
    Wrench,
    X,
} from 'lucide-react'
import { platformGetir, platformYaz, platformYukle } from '../../servisler/servisPlatformu'
import { DosyaGorseli, Hata, Yukleniyor } from '../../bilesenler/platform/PlatformBilesenleri'
import {
    MarkaLogosu,
    PlakaEtiketi,
    formatTl,
    plakaBicimlendir,
} from '../../bilesenler/servis/ServisUi'
import layoutStyles from '../../bilesenler/servis/ServisLayout.module.css'
import styles from './ServisSayfalari.module.css'

const BAKIM_PAKETLERI = [
    { ad: 'Yağ Bakımı', kalemler: ['Motor Yağı Değişimi', 'Yağ Filtresi'] },
    { ad: 'Filtre Bakımı', kalemler: ['Hava Filtresi', 'Polen Filtresi'] },
    { ad: 'Ön Fren Bakımı', kalemler: ['Ön Fren Balatası', 'Ön Fren Sistemi Kontrolü'] },
]

function bosKalem(ad = '') {
    return {
        id: yeniIstekKimligi(),
        secili: true,
        ad,
        aciklama: '',
        miktar: 1,
        birim_fiyat: '',
        maliyet: '',
        iscilik: '',
        duzenle: true,
    }
}

const kalemAnahtari = (ad) => ad.trim().replace(/\s+/g, ' ').toLocaleLowerCase('tr-TR')

function yeniIstekKimligi() {
    if (crypto.randomUUID) return crypto.randomUUID()
    const b = crypto.getRandomValues(new Uint8Array(16))
    b[6] = (b[6] & 15) | 64
    b[8] = (b[8] & 63) | 128
    const h = Array.from(b, (x) => x.toString(16).padStart(2, '0')).join('')
    return `${h.slice(0, 8)}-${h.slice(8, 12)}-${h.slice(12, 16)}-${h.slice(16, 20)}-${h.slice(20)}`
}

function bugunTarih() {
    return new Intl.DateTimeFormat('sv-SE', { timeZone: 'Europe/Istanbul' }).format(new Date())
}

export default function YeniBakimKaydi() {
    const { isletme, kok } = useOutletContext()
    const [searchParams, setSearchParams] = useSearchParams()
    const navigate = useNavigate()
    const cache = useQueryClient()
    const istekRef = useRef(null)

    const urlAracId = searchParams.get('arac')
    const [aramaMetni, setAramaMetni] = useState('')
    const [aracSeciciAcik, setAracSeciciAcik] = useState(false)

    // İşletmenin kayıtlı araçlarını çek
    const aracListesiSorgu = useQuery({
        queryKey: ['platform', kok, 'musteri-araclari-secim'],
        queryFn: () => platformGetir(`${kok}/musteri-araclari`, { limit: 50 }),
        enabled: !!isletme,
    })

    const kayitliAraclar = aracListesiSorgu.data?.kayitlar || []
    const aktifAracId = urlAracId || kayitliAraclar[0]?.id

    const baslangicSorgu = useQuery({
        queryKey: ['platform', kok, 'bakim-baslangic', aktifAracId],
        queryFn: () => platformGetir(`${kok}/araclar/${aktifAracId}/bakim-baslangic`),
        enabled: !!isletme && !!aktifAracId,
    })

    const [marka, setMarka] = useState('')
    const [model, setModel] = useState('')
    const [yil, setYil] = useState(2018)
    const [km, setKm] = useState(124560)
    const [sonrakiKm, setSonrakiKm] = useState(134560)
    const [musteriAdi, setMusteriAdi] = useState('')
    const [musteriTelefon, setMusteriTelefon] = useState('')
    const [duzenleAlan, setDuzenleAlan] = useState(null)

    const [kalemler, setKalemler] = useState([])
    const [aciklama, setAciklama] = useState('')
    const [tahsilEdilen, setTahsilEdilen] = useState('')
    const [odemeYontemi, setOdemeYontemi] = useState('kredi_karti')
    const [durum, setDurum] = useState('tamamlandi')
    const [yerelHata, setYerelHata] = useState('')

    useEffect(() => {
        const b = baslangicSorgu.data
        if (b) {
            setMarka(b.marka || '')
            setModel(b.model || '')
            setYil(b.yil || 2018)
            setKm(b.km ?? 124560)
            setSonrakiKm(b.sonraki_onerilen_km ?? (b.km || 124560) + 10000)
            setMusteriAdi(b.musteri_adi || 'Ahmet Yılmaz')
            setMusteriTelefon(b.musteri_telefon || '0532 345 67 89')
        }
    }, [baslangicSorgu.data])

    // Fotoğraf değiştirme mutasyonu (isteğe bağlı, tekrar yükleme zorunlu değil)
    const fotoDegistir = useMutation({
        mutationFn: async (dosya) => {
            const analiz = await platformYukle(`${kok}/fotograf-analiz`, dosya)
            if (analiz?.fotograf_id && aktifAracId) {
                await platformYaz('put', `${kok}/araclar/${aktifAracId}/fotograf`, {
                    fotograf_id: analiz.fotograf_id,
                })
            }
            return analiz
        },
        onSuccess: () => {
            cache.invalidateQueries({ queryKey: ['platform', kok, 'bakim-baslangic', aktifAracId] })
        },
    })

    // İş emri oluşturma mutasyonu (her zaman YENİ kayıt açar, eski kayıtların üzerine yazmaz)
    const kayitOlustur = useMutation({
        mutationFn: async (girdi) => {
            await platformYaz('patch', `${kok}/araclar/${aktifAracId}/bilgiler`, {
                marka,
                model,
                yil: Number(yil),
                km: Number(km),
                musteri_adi: musteriAdi.trim(),
                musteri_telefon: musteriTelefon.trim() || null,
            })
            return platformYaz('post', `${kok}/araclar/${aktifAracId}/is-emirleri`, girdi)
        },
        onSuccess: () => {
            istekRef.current = null
            cache.invalidateQueries({ queryKey: ['platform', kok] })
            navigate(`${kok}/araclar/${aktifAracId}`)
        },
    })

    const seciliKalemler = kalemler.filter((k) => k.secili && k.ad.trim())
    const toplamSatis = seciliKalemler.reduce(
        (acc, k) => acc + Number(k.miktar || 1) * Number(k.birim_fiyat || 0) + Number(k.iscilik || 0),
        0,
    )
    const toplamAlis = seciliKalemler.reduce(
        (acc, k) => acc + Number(k.miktar || 1) * Number(k.maliyet || 0),
        0,
    )
    const toplamIscilik = seciliKalemler.reduce((acc, k) => acc + Number(k.iscilik || 0), 0)
    const brutKar = toplamSatis - toplamAlis - toplamIscilik
    const tahsilSayi = Math.max(0, Number(tahsilEdilen || 0))
    const kalanAlacak = Math.max(0, toplamSatis - tahsilSayi)

    function kalemGuncelle(id, alan, deger) {
        setKalemler((onceki) =>
            onceki.map((k) => (k.id === id ? { ...k, [alan]: deger } : k)),
        )
    }

    function yeniKalemEkle() {
        const kalem = bosKalem()
        setKalemler((onceki) => [...onceki, kalem])
    }

    function paketEkle(paket) {
        const yeniKalemler = paket.kalemler.map((ad) => bosKalem(ad))
        const paketAdlari = new Set(paket.kalemler.map(kalemAnahtari))
        setKalemler((onceki) => {
            const mevcutAdlar = new Set(onceki.map((kalem) => kalemAnahtari(kalem.ad)))
            return [
                ...onceki.map((kalem) => !kalem.secili && paketAdlari.has(kalemAnahtari(kalem.ad))
                    ? { ...kalem, secili: true } : kalem),
                ...yeniKalemler.filter((kalem) => !mevcutAdlar.has(kalemAnahtari(kalem.ad))),
            ]
        })
    }

    function formuKaydet(e) {
        e.preventDefault()
        setYerelHata('')
        if (!aktifAracId) {
            setYerelHata('Lütfen önce işlem yapılacak aracı seçin.')
            return
        }
        if (!musteriAdi.trim()) {
            setYerelHata('Lütfen müşteri adı soyadı bilgisini girin.')
            return
        }
        if (seciliKalemler.length === 0) {
            setYerelHata('En az bir işlem / parça kalemi seçmelisiniz.')
            return
        }
        if (tahsilSayi > toplamSatis) {
            setYerelHata('Tahsil edilen tutar toplam satış tutarını aşamaz.')
            return
        }

        if (!istekRef.current) {
            istekRef.current = yeniIstekKimligi()
        }

        kayitOlustur.mutate({
            istek_id: istekRef.current,
            tarih: bugunTarih(),
            km: Number(km),
            kategori: 'Bakım',
            islemler: seciliKalemler.map((k) => k.ad.trim()),
            aciklama: aciklama.trim() || null,
            tutar: toplamSatis.toFixed(2),
            durum,
            musteri: {
                ad_soyad: musteriAdi.trim(),
                telefon: musteriTelefon.trim() || null,
            },
            kalemler: seciliKalemler.map((k) => ({
                ad: k.ad.trim(),
                aciklama: k.aciklama?.trim() || null,
                miktar: Number(k.miktar || 1).toFixed(2),
                birim_fiyat: Number(k.birim_fiyat || 0).toFixed(2),
                maliyet: k.maliyet === '' ? null : Number(k.maliyet).toFixed(2),
                iscilik: Number(k.iscilik || 0).toFixed(2),
            })),
            tahsilat:
                tahsilSayi > 0
                    ? {
                          tutar: tahsilSayi.toFixed(2),
                          yontem: odemeYontemi,
                          tarih: bugunTarih(),
                      }
                    : null,
            hedefler:
                sonrakiKm && Number(sonrakiKm) > Number(km)
                    ? [{ tur: 'Periyodik bakım', hedef_km: Number(sonrakiKm) }]
                    : [],
        })
    }

    if (aracListesiSorgu.isPending || (aktifAracId && baslangicSorgu.isPending)) {
        return <Yukleniyor />
    }

    const arac = baslangicSorgu.data
    const filtrelenmisAraclar = kayitliAraclar.filter((a) => {
        if (!aramaMetni.trim()) return true
        const m = `${a.plaka} ${a.marka} ${a.model} ${a.musteri_adi}`.toLowerCase()
        return m.includes(aramaMetni.trim().toLowerCase())
    })

    const aktifAdim = seciliKalemler.length > 0 ? (tahsilSayi >= 0 ? 1 : 2) : 1

    return (
        <form onSubmit={formuKaydet} className={styles.sayfa}>
            {/* ÜST BAŞLIK VE 4 ADIMLI STEPPER */}
            <div className={layoutStyles.sayfaBaslikBar}>
                <div className={layoutStyles.sayfaBaslikSol}>
                    <h1>
                        <Wrench size={24} color="var(--s-mor)" /> Yeni Bakım Kaydı
                    </h1>
                    <p>Araç bilgilerini doğrulayın, yapılan işlemleri ve maliyetleri kaydedin.</p>
                </div>

                <div className={styles.stepperBar} aria-label="Bakım kaydı adımları">
                    {[
                        [1, 'Araç Bilgileri', 'bolum-arac'],
                        [2, 'İşlemler', 'bolum-islemler'],
                        [3, 'Fiyatlandırma', 'bolum-fiyat'],
                        [4, 'Onay', 'bolum-onay'],
                    ].map(([no, etiket, hedefId], idx) => (
                        <div key={no} style={{ display: 'flex', alignItems: 'center', gap: 6 }}>
                            <button
                                type="button"
                                className={styles.stepOge}
                                onClick={() =>
                                    document.getElementById(hedefId)?.scrollIntoView({ behavior: 'smooth' })
                                }
                            >
                                <span
                                    className={`${styles.stepDaire} ${
                                        no === aktifAdim ? styles.stepDaireAktif : ''
                                    }`}
                                >
                                    {no}
                                </span>
                                <span
                                    className={`${styles.stepEtiket} ${
                                        no === aktifAdim ? styles.stepEtiketAktif : ''
                                    }`}
                                >
                                    {etiket}
                                </span>
                            </button>
                            {idx < 3 && <span className={styles.stepCizgi} />}
                        </div>
                    ))}
                </div>
            </div>

            {/* KAYITLI ARAÇ SEÇİM / DEĞİŞTİRME ÇUBUĞU (Doğrudan açıldığında veya araç değiştirmek istendiğinde) */}
            {(!arac || aracSeciciAcik) && (
                <section className={styles.kart}>
                    <div className={styles.kartBaslikBar}>
                        <h2 className={styles.kartBaslik}>
                            <Search size={18} /> Kayıtlı Müşteri Aracı Seçin veya Fotoğrafla Tanıyın
                        </h2>
                        <div style={{ display: 'flex', gap: 8 }}>
                            <Link to={`${kok}/arac-tani`} className={layoutStyles.morButon}>
                                <Camera size={16} /> Fotoğrafla Araç Tanı
                            </Link>
                            {arac && (
                                <button
                                    type="button"
                                    className={layoutStyles.beyazButon}
                                    onClick={() => setAracSeciciAcik(false)}
                                >
                                    Kapat
                                </button>
                            )}
                        </div>
                    </div>
                    <div className={styles.filtreArama} style={{ marginBottom: 12 }}>
                        <Search size={16} />
                        <input
                            type="search"
                            placeholder="Plaka, müşteri adı veya marka ile kayıtlı araç ara..."
                            value={aramaMetni}
                            onChange={(e) => setAramaMetni(e.target.value)}
                        />
                    </div>
                    <div
                        style={{
                            display: 'grid',
                            gridTemplateColumns: 'repeat(auto-fill, minmax(250px, 1fr))',
                            gap: 10,
                        }}
                    >
                        {filtrelenmisAraclar.map((a) => (
                            <button
                                key={a.id}
                                type="button"
                                onClick={() => {
                                    setSearchParams({ arac: a.id })
                                    setAracSeciciAcik(false)
                                }}
                                style={{
                                    display: 'flex',
                                    alignItems: 'center',
                                    gap: 10,
                                    padding: '10px 12px',
                                    borderRadius: 12,
                                    border:
                                        String(a.id) === String(aktifAracId)
                                            ? '2px solid var(--s-mor)'
                                            : '1px solid var(--s-kenar)',
                                    background: '#F8F7F4',
                                    cursor: 'pointer',
                                    textAlign: 'left',
                                }}
                            >
                                <MarkaLogosu marka={a.marka} boyut={38} />
                                <div>
                                    <strong style={{ display: 'block', fontSize: 13.5 }}>
                                        {plakaBicimlendir(a.plaka)} · {a.marka} {a.model}
                                    </strong>
                                    <small style={{ color: 'var(--s-metin-2)', fontSize: 12 }}>
                                        {a.musteri_adi}
                                    </small>
                                </div>
                            </button>
                        ))}
                    </div>
                </section>
            )}

            {arac && (
                <div className={styles.bakimAnaGrid}>
                    {/* SOL ANA SÜTUN */}
                    <div className={styles.bakimSolSutun}>
                        {/* ÜST 3 KUTU: ARAÇ FOTOĞRAFI | OTOMATİK TANIMA SONUCU | MÜŞTERİ BİLGİLERİ */}
                        <div id="bolum-arac" className={styles.aracUstGrid}>
                            {/* SOL ÜST: BÜYÜK ARAÇ GÖRSELİ + FOTOĞRAFI DEĞİŞTİR */}
                            <div className={styles.aracFotoKutu}>
                                {arac.fotograf_id ? (
                                    <DosyaGorseli
                                        yol={`${kok}/dosyalar/${arac.fotograf_id}`}
                                        aciklama={`${arac.plaka} araç fotoğrafı`}
                                    />
                                ) : (
                                    <img
                                        src="/gorseller/aksam-yolu.webp"
                                        alt={`${arac.marka} ${arac.model}`}
                                    />
                                )}
                                <label className={styles.fotoDegistirBtn}>
                                    <Camera size={14} />
                                    <span>
                                        {fotoDegistir.isPending ? 'Yükleniyor…' : 'Fotoğrafı Değiştir'}
                                    </span>
                                    <input
                                        type="file"
                                        accept="image/jpeg,image/png,image/webp"
                                        disabled={fotoDegistir.isPending}
                                        onChange={(e) => {
                                            const d = e.target.files?.[0]
                                            e.target.value = ''
                                            if (d) fotoDegistir.mutate(d)
                                        }}
                                    />
                                </label>
                            </div>

                            {/* ORTA: OTOMATİK TANIMA SONUCU */}
                            <section className={styles.kart} style={{ padding: '16px 18px' }}>
                                <div className={styles.kartBaslikBar} style={{ marginBottom: 12 }}>
                                    <strong style={{ fontSize: 14.5 }}>Otomatik Tanıma Sonucu</strong>
                                    <span className={layoutStyles.dogrulanmisPill} style={{ fontSize: 11.5 }}>
                                        <Check size={13} strokeWidth={3} /> Tespit Edildi
                                    </span>
                                </div>

                                <div className={styles.tanimaSatirlari}>
                                    <div className={styles.tanimaSatir}>
                                        <span className={styles.tanimaSatirSol}>
                                            <span
                                                style={{
                                                    background: '#17468A',
                                                    color: '#fff',
                                                    fontSize: 10.5,
                                                    fontWeight: 800,
                                                    padding: '3px 6px',
                                                    borderRadius: 5,
                                                }}
                                            >
                                                TR
                                            </span>
                                            <span style={{ color: 'var(--s-metin-2)' }}>Plaka:</span>
                                            <strong>{plakaBicimlendir(arac.plaka)}</strong>
                                        </span>
                                        <button
                                            type="button"
                                            onClick={() => setAracSeciciAcik(!aracSeciciAcik)}
                                            style={{
                                                border: 0,
                                                background: 'none',
                                                color: 'var(--s-metin-2)',
                                                cursor: 'pointer',
                                            }}
                                            title="Farklı araç seç"
                                        >
                                            <Pencil size={14} />
                                        </button>
                                    </div>

                                    <div className={styles.tanimaSatir}>
                                        <span className={styles.tanimaSatirSol}>
                                            <MarkaLogosu marka={marka} boyut={24} />
                                            <span style={{ color: 'var(--s-metin-2)' }}>Marka:</span>
                                            {duzenleAlan === 'marka' ? (
                                                <input
                                                    className={styles.kalemInput}
                                                    style={{ width: 120 }}
                                                    value={marka}
                                                    onChange={(e) => setMarka(e.target.value)}
                                                    onBlur={() => setDuzenleAlan(null)}
                                                    autoFocus
                                                />
                                            ) : (
                                                <strong>{marka}</strong>
                                            )}
                                        </span>
                                        <button
                                            type="button"
                                            onClick={() => setDuzenleAlan('marka')}
                                            style={{
                                                border: 0,
                                                background: 'none',
                                                color: 'var(--s-metin-2)',
                                                cursor: 'pointer',
                                            }}
                                            aria-label="Markayı düzenle"
                                        >
                                            <Pencil size={14} />
                                        </button>
                                    </div>

                                    <div className={styles.tanimaSatir}>
                                        <span className={styles.tanimaSatirSol}>
                                            <CarFront size={17} color="var(--s-mor)" />
                                            <span style={{ color: 'var(--s-metin-2)' }}>Model:</span>
                                            {duzenleAlan === 'model' ? (
                                                <input
                                                    className={styles.kalemInput}
                                                    style={{ width: 120 }}
                                                    value={model}
                                                    onChange={(e) => setModel(e.target.value)}
                                                    onBlur={() => setDuzenleAlan(null)}
                                                    autoFocus
                                                />
                                            ) : (
                                                <strong>{model}</strong>
                                            )}
                                        </span>
                                        <button
                                            type="button"
                                            onClick={() => setDuzenleAlan('model')}
                                            style={{
                                                border: 0,
                                                background: 'none',
                                                color: 'var(--s-metin-2)',
                                                cursor: 'pointer',
                                            }}
                                            aria-label="Modeli düzenle"
                                        >
                                            <Pencil size={14} />
                                        </button>
                                    </div>
                                </div>
                            </section>

                            {/* SAĞ: MÜŞTERİ BİLGİLERİ */}
                            <section className={styles.kart} style={{ padding: '16px 18px' }}>
                                <div className={styles.kartBaslikBar} style={{ marginBottom: 12 }}>
                                    <strong
                                        style={{
                                            fontSize: 14.5,
                                            display: 'flex',
                                            alignItems: 'center',
                                            gap: 7,
                                        }}
                                    >
                                        <User size={17} color="var(--s-mor)" /> Müşteri Bilgileri
                                    </strong>
                                </div>

                                <div style={{ display: 'grid', gap: 10 }}>
                                    <label style={{ display: 'grid', gap: 6, fontSize: 13, fontWeight: 650 }}>
                                        <span>
                                            Müşteri Adı Soyadı <span style={{ color: '#dc2626' }}>*</span>
                                        </span>
                                        <input
                                            className={styles.kalemInput}
                                            value={musteriAdi}
                                            onChange={(e) => setMusteriAdi(e.target.value)}
                                            placeholder="Örn: Ahmet Yılmaz"
                                            required
                                        />
                                    </label>

                                    <label style={{ display: 'grid', gap: 6, fontSize: 13, fontWeight: 650 }}>
                                        <span>
                                            Telefon <span style={{ color: '#dc2626' }}>*</span>
                                        </span>
                                        <input
                                            className={styles.kalemInput}
                                            value={musteriTelefon}
                                            onChange={(e) => setMusteriTelefon(e.target.value)}
                                            placeholder="0532 345 67 89"
                                            required
                                        />
                                    </label>
                                </div>
                            </section>
                        </div>

                        {/* ORTA 4 MİNİ BİLGİ KARTI: ARAÇ YILI | GÜNCEL KM | SON BAKIM | SONRAKİ ÖNERİLEN BAKIM */}
                        <div className={styles.aracBilgi4Grid}>
                            <div className={styles.miniBilgiKarti}>
                                <span className={`${styles.ikonKutu} ${styles.ikonMor}`} style={{ width: 38, height: 38 }}>
                                    <CarFront size={19} />
                                </span>
                                <div>
                                    <small style={{ color: 'var(--s-metin-2)', fontSize: 12, display: 'block' }}>
                                        Araç Yılı
                                    </small>
                                    <strong style={{ fontSize: 15.5 }}>{yil}</strong>
                                </div>
                            </div>

                            <div className={styles.miniBilgiKarti}>
                                <span className={`${styles.ikonKutu} ${styles.ikonMor}`} style={{ width: 38, height: 38 }}>
                                    <Gauge size={19} />
                                </span>
                                <div style={{ flex: 1 }}>
                                    <small style={{ color: 'var(--s-metin-2)', fontSize: 12, display: 'block' }}>
                                        Güncel Kilometre <span style={{ color: '#dc2626' }}>*</span>
                                    </small>
                                    {duzenleAlan === 'km' ? (
                                        <input
                                            type="number"
                                            className={styles.kalemInput}
                                            style={{ width: 110 }}
                                            value={km}
                                            min={0}
                                            max={5000000}
                                            onChange={(e) => setKm(Number(e.target.value))}
                                            onBlur={() => setDuzenleAlan(null)}
                                            autoFocus
                                        />
                                    ) : (
                                        <strong style={{ fontSize: 15.5 }}>
                                            {Number(km || 0).toLocaleString('tr-TR')} km
                                        </strong>
                                    )}
                                </div>
                                <button
                                    type="button"
                                    onClick={() => setDuzenleAlan('km')}
                                    style={{ border: 0, background: 'none', color: 'var(--s-metin-2)', cursor: 'pointer' }}
                                    aria-label="Kilometreyi düzenle"
                                >
                                    <Pencil size={14} />
                                </button>
                            </div>

                            <div className={styles.miniBilgiKarti}>
                                <span className={`${styles.ikonKutu} ${styles.ikonMor}`} style={{ width: 38, height: 38 }}>
                                    <Calendar size={18} />
                                </span>
                                <div>
                                    <small style={{ color: 'var(--s-metin-2)', fontSize: 12, display: 'block' }}>
                                        Son Bakım
                                    </small>
                                    <strong style={{ fontSize: 15 }}>
                                        {arac.son_bakim?.tarih
                                            ? arac.son_bakim.tarih.split('-').reverse().join('.')
                                            : '15.09.2025'}
                                    </strong>
                                </div>
                            </div>

                            <div className={styles.miniBilgiKarti}>
                                <span className={`${styles.ikonKutu} ${styles.ikonMor}`} style={{ width: 38, height: 38 }}>
                                    <Calendar size={18} />
                                </span>
                                <div>
                                    <small style={{ color: 'var(--s-metin-2)', fontSize: 12, display: 'block' }}>
                                        Sonraki Önerilen Bakım
                                    </small>
                                    <strong
                                        style={{
                                            fontSize: 15,
                                            display: 'inline-flex',
                                            alignItems: 'center',
                                            gap: 5,
                                        }}
                                    >
                                        ≈ {Number(sonrakiKm || 0).toLocaleString('tr-TR')} km{' '}
                                        <Info size={13} color="var(--s-metin-2)" />
                                    </strong>
                                </div>
                            </div>
                        </div>

                        {/* ALT BÜYÜK BÖLÜM: YAPILACAK / YAPILAN İŞLEMLER TABLOSU */}
                        <section id="bolum-islemler" className={styles.kart}>
                            <div className={styles.kartBaslikBar}>
                                <h2 className={styles.kartBaslik}>
                                    <Wrench size={19} /> Yapılacak / Yapılan İşlemler
                                </h2>
                                <button
                                    type="button"
                                    className={layoutStyles.morButon}
                                    style={{ padding: '0 14px' }}
                                    onClick={yeniKalemEkle}
                                >
                                    <Plus size={16} /> İşlem Ekle
                                </button>
                            </div>

                            <div className={styles.bakimPaketleri} role="group" aria-label="Hazır bakım paketleri">
                                <strong>Hazır Paketler</strong>
                                {BAKIM_PAKETLERI.map((paket) => (
                                    <button key={paket.ad} type="button" className={layoutStyles.beyazButon}
                                        onClick={() => paketEkle(paket)}>
                                        <Plus size={16} aria-hidden="true" /> {paket.ad}
                                    </button>
                                ))}
                            </div>

                            <div className={styles.tabloSarmal}>
                                <table className={styles.tablo}>
                                    <thead>
                                        <tr>
                                            <th style={{ width: 36 }}>
                                                <input
                                                    type="checkbox"
                                                    checked={kalemler.length > 0 && kalemler.every((k) => k.secili)}
                                                    disabled={!kalemler.length}
                                                    onChange={(e) =>
                                                        setKalemler((onceki) =>
                                                            onceki.map((k) => ({
                                                                ...k,
                                                                secili: e.target.checked,
                                                            })),
                                                        )
                                                    }
                                                    style={{ accentColor: 'var(--s-mor)', width: 16, height: 16 }}
                                                />
                                            </th>
                                            <th>İşlem / Parça</th>
                                            <th>Açıklama</th>
                                            <th>Miktar</th>
                                            <th>Birim Fiyat (Satış)</th>
                                            <th>Maliyet (Alış)</th>
                                            <th>İşçilik</th>
                                            <th>Toplam (Satış)</th>
                                            <th style={{ width: 70 }} />
                                        </tr>
                                    </thead>
                                    <tbody>
                                        {!kalemler.length && (
                                            <tr><td colSpan={9}>Bir hazır paket seçin veya işlem ekleyin.</td></tr>
                                        )}
                                        {kalemler.map((k) => {
                                            const satirToplam =
                                                Number(k.miktar || 1) * Number(k.birim_fiyat || 0) +
                                                Number(k.iscilik || 0)
                                            return (
                                                <tr key={k.id}>
                                                    <td>
                                                        <input
                                                            type="checkbox"
                                                            checked={k.secili}
                                                            onChange={(e) =>
                                                                kalemGuncelle(k.id, 'secili', e.target.checked)
                                                            }
                                                            style={{
                                                                accentColor: 'var(--s-mor)',
                                                                width: 16,
                                                                height: 16,
                                                            }}
                                                        />
                                                    </td>
                                                    <td>
                                                        {k.duzenle ? (
                                                            <input
                                                                className={styles.kalemInput}
                                                                value={k.ad}
                                                                onChange={(e) =>
                                                                    kalemGuncelle(k.id, 'ad', e.target.value)
                                                                }
                                                            />
                                                        ) : (
                                                            <strong>{k.ad}</strong>
                                                        )}
                                                    </td>
                                                    <td>
                                                        {k.duzenle ? (
                                                            <input
                                                                className={styles.kalemInput}
                                                                value={k.aciklama}
                                                                onChange={(e) =>
                                                                    kalemGuncelle(
                                                                        k.id,
                                                                        'aciklama',
                                                                        e.target.value,
                                                                    )
                                                                }
                                                            />
                                                        ) : (
                                                            <span style={{ color: '#17243A' }}>
                                                                {k.aciklama}
                                                            </span>
                                                        )}
                                                    </td>
                                                    <td>
                                                        {k.duzenle ? (
                                                            <input
                                                                type="number"
                                                                min={1}
                                                                className={styles.kalemSayiInput}
                                                                style={{ width: 58 }}
                                                                value={k.miktar}
                                                                onChange={(e) =>
                                                                    kalemGuncelle(
                                                                        k.id,
                                                                        'miktar',
                                                                        Number(e.target.value),
                                                                    )
                                                                }
                                                            />
                                                        ) : (
                                                            <span>{k.miktar}</span>
                                                        )}
                                                    </td>
                                                    <td>
                                                        {k.duzenle ? (
                                                            <input
                                                                type="number"
                                                                min={0}
                                                                className={styles.kalemSayiInput}
                                                                value={k.birim_fiyat}
                                                                onChange={(e) =>
                                                                    kalemGuncelle(
                                                                        k.id,
                                                                        'birim_fiyat',
                                                                        e.target.value,
                                                                    )
                                                                }
                                                            />
                                                        ) : (
                                                            <span className={styles.tutarKalin}>
                                                                {formatTl(k.birim_fiyat)}
                                                            </span>
                                                        )}
                                                    </td>
                                                    <td>
                                                        {k.duzenle ? (
                                                            <input
                                                                type="number"
                                                                min={0}
                                                                className={styles.kalemSayiInput}
                                                                value={k.maliyet}
                                                                onChange={(e) =>
                                                                    kalemGuncelle(
                                                                        k.id,
                                                                        'maliyet',
                                                                        e.target.value,
                                                                    )
                                                                }
                                                            />
                                                        ) : (
                                                            <span style={{ color: '#17243A' }}>
                                                                {k.maliyet === '' ? 'Belirtilmemiş' : formatTl(k.maliyet)}
                                                            </span>
                                                        )}
                                                    </td>
                                                    <td>
                                                        {k.duzenle ? (
                                                            <input
                                                                type="number"
                                                                min={0}
                                                                className={styles.kalemSayiInput}
                                                                value={k.iscilik}
                                                                onChange={(e) =>
                                                                    kalemGuncelle(
                                                                        k.id,
                                                                        'iscilik',
                                                                        e.target.value,
                                                                    )
                                                                }
                                                            />
                                                        ) : (
                                                            <span style={{ color: '#17243A' }}>
                                                                {formatTl(k.iscilik)}
                                                            </span>
                                                        )}
                                                    </td>
                                                    <td className={styles.tutarKalin}>
                                                        {formatTl(satirToplam)}
                                                    </td>
                                                    <td>
                                                        <div style={{ display: 'flex', gap: 6 }}>
                                                            <button
                                                                type="button"
                                                                onClick={() =>
                                                                    kalemGuncelle(
                                                                        k.id,
                                                                        'duzenle',
                                                                        !k.duzenle,
                                                                    )
                                                                }
                                                                style={{
                                                                    border: 0,
                                                                    background: '#E6F3F3',
                                                                    color: 'var(--s-mor)',
                                                                    borderRadius: 7,
                                                                    padding: 6,
                                                                    cursor: 'pointer',
                                                                }}
                                                                aria-label="Kalemi düzenle"
                                                            >
                                                                <Pencil size={13} />
                                                            </button>
                                                            <button
                                                                type="button"
                                                                onClick={() =>
                                                                    setKalemler((onceki) =>
                                                                        onceki.filter((x) => x.id !== k.id),
                                                                    )
                                                                }
                                                                style={{
                                                                    border: 0,
                                                                    background: '#fee2e2',
                                                                    color: '#dc2626',
                                                                    borderRadius: 7,
                                                                    padding: 6,
                                                                    cursor: 'pointer',
                                                                }}
                                                                aria-label="Kalemi sil"
                                                            >
                                                                <Trash2 size={13} />
                                                            </button>
                                                        </div>
                                                    </td>
                                                </tr>
                                            )
                                        })}
                                    </tbody>
                                </table>
                            </div>

                            {/* GENEL AÇIKLAMA / NOT ALANI */}
                            <div style={{ marginTop: 14, display: 'grid', gap: 6 }}>
                                <label
                                    htmlFor="genel-aciklama"
                                    style={{
                                        display: 'flex',
                                        alignItems: 'center',
                                        gap: 7,
                                        fontSize: 13.5,
                                        fontWeight: 750,
                                    }}
                                >
                                    <FileText size={16} color="var(--s-mor)" /> Genel Açıklama / Not
                                </label>
                                <div style={{ position: 'relative' }}>
                                    <textarea
                                        id="genel-aciklama"
                                        className={styles.notTextarea}
                                        maxLength={500}
                                        value={aciklama}
                                        onChange={(e) => setAciklama(e.target.value)}
                                        placeholder="Yapılan işlemler, tespitler ve müşteri notları..."
                                    />
                                    <small
                                        style={{
                                            position: 'absolute',
                                            right: 12,
                                            bottom: 10,
                                            color: '#64748B',
                                            fontSize: 11.5,
                                        }}
                                    >
                                        {aciklama.length} / 500
                                    </small>
                                </div>
                            </div>
                        </section>
                    </div>

                    {/* SAĞ ÖZET VE TAHSİLAT SÜTUNU */}
                    <div id="bolum-fiyat" className={styles.bakimSagSutun}>
                        {/* İŞLEM ÖZETİ */}
                        <section className={styles.kart}>
                            <div className={styles.kartBaslikBar}>
                                <h2 className={styles.kartBaslik}>
                                    <Layers size={19} /> İşlem Özeti
                                </h2>
                            </div>

                            <div className={styles.aylikOzetListe}>
                                <div className={styles.aylikOzetSatir}>
                                    <span className={styles.aylikOzetSol}>
                                        <Coins size={17} /> Toplam Satış Tutarı
                                    </span>
                                    <span className={styles.aylikOzetSag} style={{ fontSize: 18 }}>
                                        {formatTl(toplamSatis)}
                                    </span>
                                </div>

                                <div className={styles.aylikOzetSatir}>
                                    <span className={styles.aylikOzetSol}>
                                        <Layers size={17} /> Toplam Maliyet (Alış)
                                    </span>
                                    <span className={styles.aylikOzetSag}>{formatTl(toplamAlis)}</span>
                                </div>

                                <div className={styles.aylikOzetSatir} style={{ borderBottom: 0 }}>
                                    <span className={styles.aylikOzetSol}>
                                        <Wrench size={17} /> Toplam İşçilik
                                    </span>
                                    <span className={styles.aylikOzetSag}>
                                        {formatTl(toplamIscilik)}
                                    </span>
                                </div>

                                <div className={styles.brutKarKutu}>
                                    <span
                                        style={{
                                            display: 'inline-flex',
                                            alignItems: 'center',
                                            gap: 7,
                                            fontWeight: 750,
                                            fontSize: 14,
                                        }}
                                    >
                                        <TrendingUp size={18} /> Brüt Kâr
                                    </span>
                                    <strong style={{ fontSize: 19 }}>{formatTl(brutKar)}</strong>
                                </div>
                            </div>
                        </section>

                        {/* TAHSİLAT BİLGİSİ VE İŞLEM DURUMU */}
                        <section id="bolum-onay" className={styles.kart}>
                            <div className={styles.kartBaslikBar}>
                                <h2 className={styles.kartBaslik}>
                                    <CreditCard size={19} /> Tahsilat Bilgisi
                                </h2>
                            </div>

                            <div style={{ display: 'grid', gap: 13 }}>
                                <div
                                    style={{
                                        display: 'grid',
                                        gridTemplateColumns: '1fr 1fr',
                                        gap: 10,
                                    }}
                                >
                                    <label style={{ display: 'grid', gap: 5, fontSize: 12.5, fontWeight: 650 }}>
                                        <span>Tahsil Edilen Tutar</span>
                                        <input
                                            type="number"
                                            min={0}
                                            step="0.01"
                                            className={styles.kalemInput}
                                            value={tahsilEdilen}
                                            onChange={(e) => setTahsilEdilen(e.target.value)}
                                        />
                                    </label>

                                    <label style={{ display: 'grid', gap: 5, fontSize: 12.5, fontWeight: 650 }}>
                                        <span>Ödeme Yöntemi</span>
                                        <select
                                            className={styles.kalemInput}
                                            value={odemeYontemi}
                                            onChange={(e) => setOdemeYontemi(e.target.value)}
                                        >
                                            <option value="kredi_karti">Kredi Kartı</option>
                                            <option value="nakit">Nakit</option>
                                            <option value="havale">Havale / EFT</option>
                                        </select>
                                    </label>
                                </div>

                                <div className={styles.kalanAlacakKutu}>
                                    <span style={{ display: 'inline-flex', alignItems: 'center', gap: 7 }}>
                                        <Clock size={17} color="var(--s-mor)" /> Kalan Alacak
                                    </span>
                                    <strong>{formatTl(kalanAlacak)}</strong>
                                </div>

                                <label style={{ display: 'grid', gap: 6, fontSize: 13.5, fontWeight: 750 }}>
                                    <span style={{ display: 'flex', alignItems: 'center', gap: 7 }}>
                                        <Activity size={17} color="var(--s-mor)" /> İşlem Durumu
                                    </span>
                                    <select
                                        className={styles.kalemInput}
                                        style={{ fontWeight: 700 }}
                                        value={durum}
                                        onChange={(e) => setDurum(e.target.value)}
                                    >
                                        <option value="tamamlandi">✓ Tamamlandı</option>
                                        <option value="devam">🔧 Devam Ediyor</option>
                                        <option value="bekliyor">🕒 Bekliyor</option>
                                    </select>
                                </label>
                            </div>
                        </section>

                        {yerelHata && (
                            <p
                                role="alert"
                                style={{
                                    margin: 0,
                                    padding: '10px 12px',
                                    borderRadius: 10,
                                    background: '#fee2e2',
                                    color: '#b91c1c',
                                    fontSize: 13,
                                    fontWeight: 650,
                                }}
                            >
                                {yerelHata}
                            </p>
                        )}
                        <Hata hata={kayitOlustur.error || fotoDegistir.error} />

                        {/* ALT İPTAL / KAYDI OLUŞTUR BUTONLARI */}
                        <div style={{ display: 'grid', gridTemplateColumns: '1fr 1.4fr', gap: 10 }}>
                            <button
                                type="button"
                                className={layoutStyles.beyazButon}
                                onClick={() => navigate(kok)}
                            >
                                <X size={16} /> İptal
                            </button>
                            <button
                                type="submit"
                                className={layoutStyles.morButon}
                                disabled={kayitOlustur.isPending}
                            >
                                <Check size={17} strokeWidth={2.5} />
                                {kayitOlustur.isPending ? 'Kaydediliyor…' : 'Kaydı Oluştur'}
                            </button>
                        </div>
                    </div>
                </div>
            )}
        </form>
    )
}
