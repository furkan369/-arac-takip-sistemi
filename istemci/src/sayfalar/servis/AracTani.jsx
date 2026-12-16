import { useState } from 'react'
import { useNavigate, useOutletContext } from 'react-router-dom'
import { useMutation, useQueryClient } from '@tanstack/react-query'
import {
    Camera,
    CarFront,
    Check,
    FileCheck,
    ImagePlus,
    RefreshCw,
    Search,
    User,
    Wrench,
} from 'lucide-react'
import { platformYaz, platformYukle } from '../../servisler/servisPlatformu'
import { GorselOnizleme, Hata, Yukleniyor } from '../../bilesenler/platform/PlatformBilesenleri'
import { MarkaLogosu, PlakaEtiketi } from '../../bilesenler/servis/ServisUi'
import layoutStyles from '../../bilesenler/servis/ServisLayout.module.css'
import styles from './ServisSayfalari.module.css'

const DOSYA_TIPLERI = 'image/jpeg,image/png,image/webp'
const BILINEN_MARKALAR = [
    'Renault', 'Hyundai', 'Volkswagen', 'Ford', 'Opel', 'Toyota', 'Fiat',
    'Peugeot', 'Citroen', 'Dacia', 'Honda', 'BMW', 'Audi', 'Kia', 'Nissan',
    'Seat', 'Skoda', 'Volvo', 'Tesla', 'Mazda', 'Mitsubishi', 'Suzuki', 'Subaru', 'Jeep',
]
const PLAKA_DURUM_METNI = {
    dogrula: 'Plaka ve marka yüksek güvenle okundu. Bilgileri doğrulayarak devam edin.',
    dusuk_guven: 'Plaka düşük güvenle okundu. Lütfen karakterleri kontrol edip doğrulayın.',
    okunamadi: 'Plaka otomatik okunamadı. Plakayı manuel girebilir veya daha net bir fotoğraf çekebilirsiniz.',
    birden_fazla_aday: 'Görselde birden fazla plaka adayı tespit edildi. Doğru plakayı onaylayın.',
    ocr_kullanilamiyor: 'Otomatik okuma şu an kullanılamıyor. Plakayı manuel girerek devam edin.',
}

export default function AracTani() {
    const { isletme, kok } = useOutletContext()
    const navigate = useNavigate()
    const cache = useQueryClient()

    const [foto, setFoto] = useState(null)
    const [analiz, setAnaliz] = useState(null)
    const [plaka, setPlaka] = useState('')
    const [marka, setMarka] = useState('')
    const [model, setModel] = useState('')
    const [yil, setYil] = useState(new Date().getFullYear() - 4)
    const [km, setKm] = useState('')
    const [musteriAdi, setMusteriAdi] = useState('')
    const [musteriTelefon, setMusteriTelefon] = useState('')
    const [bulunanArac, setBulunanArac] = useState(null)
    const [arandiYok, setArandiYok] = useState(false)

    const incele = useMutation({
        mutationFn: (dosya) => platformYukle(`${kok}/fotograf-analiz`, dosya),
        onSuccess: async (sonuc) => {
            setAnaliz(sonuc)
            const okunanPlaka = sonuc.plaka || ''
            setPlaka(okunanPlaka)
            setMarka(sonuc.marka || '')
            setBulunanArac(null)
            setArandiYok(false)
            if (okunanPlaka) {
                try {
                    const yanit = await platformYaz('post', `${kok}/plaka-ara`, { plaka: okunanPlaka })
                    if (yanit?.arac) {
                        if (sonuc.fotograf_id) {
                            await platformYaz('put', `${kok}/araclar/${yanit.arac.id}/fotograf`, {
                                fotograf_id: sonuc.fotograf_id,
                            })
                        }
                        setBulunanArac(yanit.arac)
                        if (yanit.arac.marka) setMarka(yanit.arac.marka)
                        if (yanit.arac.model) setModel(yanit.arac.model)
                    } else {
                        setArandiYok(true)
                    }
                } catch {
                    setArandiYok(true)
                }
            }
        },
    })

    const plakaAra = useMutation({
        mutationFn: async (arananPlaka) => {
            const { arac } = await platformYaz('post', `${kok}/plaka-ara`, { plaka: arananPlaka })
            if (arac && analiz?.fotograf_id) {
                await platformYaz('put', `${kok}/araclar/${arac.id}/fotograf`, {
                    fotograf_id: analiz.fotograf_id,
                })
            }
            return arac
        },
        onSuccess: (arac) => {
            if (arac) {
                setBulunanArac(arac)
                setArandiYok(false)
            } else {
                setBulunanArac(null)
                setArandiYok(true)
            }
        },
    })

    const yeniAracOlustur = useMutation({
        mutationFn: (veri) => platformYaz('post', `${kok}/araclar`, veri),
        onSuccess: (arac) => {
            cache.invalidateQueries({ queryKey: ['platform', kok] })
            navigate(`${kok}/yeni-bakim?arac=${arac.id}`)
        },
    })

    function dosyaSecildi(dosya) {
        if (!dosya) return
        setFoto(dosya)
        setAnaliz(null)
        setBulunanArac(null)
        setArandiYok(false)
        incele.mutate(dosya)
    }

    function yeniAracKaydetVeBakimaGec(e) {
        e.preventDefault()
        yeniAracOlustur.mutate({
            plaka,
            marka,
            model,
            yil: Number(yil),
            km: Number(km),
            fotograf_id: analiz?.fotograf_id || null,
            musteri_adi: musteriAdi.trim() || null,
            musteri_telefon: musteriTelefon.trim() || null,
        })
    }

    const mesgul = incele.isPending || plakaAra.isPending || yeniAracOlustur.isPending

    return (
        <>
            <div className={layoutStyles.sayfaBaslikBar}>
                <div className={layoutStyles.sayfaBaslikSol}>
                    <h1>
                        <Camera size={24} color="#086B72" /> Fotoğrafla Araç Tanı
                    </h1>
                    <p>
                        Araç fotoğrafından plakayı ve marka logosunu otomatik okuyun, doğruladıktan sonra tek
                        tıkla yeni bakım kaydına geçin.
                    </p>
                </div>
            </div>

            <div className={styles.raporGrafikGrid}>
                {/* SOL: FOTOĞRAF YÜKLEME VE ÖNİZLEME */}
                <section className={styles.kart}>
                    <div className={styles.kartBaslikBar}>
                        <h2 className={styles.kartBaslik}>
                            <Camera size={19} /> 1. Araç Fotoğrafını Çekin veya Yükleyin
                        </h2>
                    </div>

                    <div
                        style={{
                            border: '2px dashed #B5CDD0',
                            borderRadius: 16,
                            padding: 24,
                            background: 'linear-gradient(145deg, #F8F7F4, #ffffff)',
                            textAlign: 'center',
                            display: 'grid',
                            gap: 14,
                            justifyItems: 'center',
                        }}
                    >
                        {foto ? (
                            <div
                                style={{
                                    width: '100%',
                                    maxHeight: 280,
                                    borderRadius: 13,
                                    overflow: 'hidden',
                                    border: '1px solid #DDE2E5',
                                }}
                            >
                                <GorselOnizleme
                                    dosya={foto}
                                    aciklama="Analiz edilen araç fotoğrafı"
                                />
                            </div>
                        ) : (
                            <div
                                style={{
                                    width: 64,
                                    height: 64,
                                    borderRadius: 18,
                                    background: '#E6F3F3',
                                    color: '#086B72',
                                    display: 'grid',
                                    placeItems: 'center',
                                }}
                            >
                                <Camera size={30} />
                            </div>
                        )}

                        <div>
                            <strong style={{ fontSize: 15.5, display: 'block' }}>
                                Aracın ön veya arka cepheden plaka ve amblemi görünecek şekilde fotoğrafını yükleyin
                            </strong>
                            <small style={{ color: '#64748B', fontSize: 13 }}>
                                Yüklenen fotoğraf araç kaydına kalıcı olarak bağlanır; Yeni Bakım Kaydı ekranında tekrar yüklemeniz gerekmez.
                            </small>
                        </div>

                        <div style={{ display: 'flex', flexWrap: 'wrap', gap: 10 }}>
                            <label className={layoutStyles.morButon}>
                                <Camera size={17} /> Kamera ile Fotoğraf Çek
                                <input
                                    type="file"
                                    accept={DOSYA_TIPLERI}
                                    capture="environment"
                                    disabled={mesgul}
                                    style={{ display: 'none' }}
                                    onChange={(e) => {
                                        const d = e.target.files?.[0]
                                        e.target.value = ''
                                        dosyaSecildi(d)
                                    }}
                                />
                            </label>

                            <label className={layoutStyles.beyazButon}>
                                <ImagePlus size={17} color="#086B72" /> Galeriden Yükle
                                <input
                                    type="file"
                                    accept={DOSYA_TIPLERI}
                                    disabled={mesgul}
                                    style={{ display: 'none' }}
                                    onChange={(e) => {
                                        const d = e.target.files?.[0]
                                        e.target.value = ''
                                        dosyaSecildi(d)
                                    }}
                                />
                            </label>

                            {foto && (
                                <button
                                    type="button"
                                    className={layoutStyles.beyazButon}
                                    disabled={mesgul}
                                    onClick={() => incele.mutate(foto)}
                                >
                                    <RefreshCw size={15} /> Tekrar Oku
                                </button>
                            )}
                        </div>
                    </div>

                    {incele.isPending && <Yukleniyor />}
                    <Hata hata={incele.error} />
                </section>

                {/* SAĞ: OTOMATİK TANIMA SONUCU, ARAÇ EŞLEŞTİRME VE YENİ BAKIM KAYDINA GEÇİŞ */}
                <section className={styles.kart}>
                    <div className={styles.kartBaslikBar}>
                        <h2 className={styles.kartBaslik}>
                            <FileCheck size={19} /> 2. Tanıma Sonucu ve Araç Doğrulama
                        </h2>
                        {analiz?.plaka && (
                            <span className={layoutStyles.dogrulanmisPill}>
                                <Check size={14} strokeWidth={3} /> Otomatik Okundu
                            </span>
                        )}
                    </div>

                    {analiz && (
                        <div
                            style={{
                                padding: '12px 14px',
                                borderRadius: 12,
                                background: '#F8F7F4',
                                border: '1px solid #DDE2E5',
                                marginBottom: 14,
                                display: 'grid',
                                gap: 8,
                            }}
                        >
                            <div style={{ display: 'flex', alignItems: 'center', gap: 14, flexWrap: 'wrap' }}>
                                <MarkaLogosu marka={marka || analiz.marka} boyut={46} />
                                <div>
                                    <div style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
                                        {analiz.plaka ? (
                                            <PlakaEtiketi plaka={analiz.plaka} />
                                        ) : (
                                            <span style={{ color: '#b45309', fontWeight: 700 }}>
                                                Plaka Okunamadı
                                            </span>
                                        )}
                                        <strong>
                                            {analiz.marka || 'Marka Manuel Seçilecek'}
                                        </strong>
                                    </div>
                                    <small style={{ color: '#64748B', display: 'block', marginTop: 4 }}>
                                        {PLAKA_DURUM_METNI[analiz.plaka_durumu] ||
                                            'Tespit edilen bilgileri kontrol edin.'}
                                    </small>
                                </div>
                            </div>
                        </div>
                    )}

                    <form
                        onSubmit={(e) => {
                            e.preventDefault()
                            plakaAra.mutate(plaka)
                        }}
                        style={{ display: 'grid', gap: 12, marginBottom: 16 }}
                    >
                        <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 12 }}>
                            <label style={{ display: 'grid', gap: 5, fontSize: 13, fontWeight: 650 }}>
                                <span>Doğrulanmış Plaka *</span>
                                <input
                                    className={styles.kalemInput}
                                    style={{ height: 40, fontWeight: 800 }}
                                    value={plaka}
                                    onChange={(e) => {
                                        setPlaka(e.target.value.toUpperCase())
                                        setBulunanArac(null)
                                        setArandiYok(false)
                                    }}
                                    placeholder="34 CL 1500"
                                    maxLength={20}
                                    required
                                />
                            </label>

                            <label style={{ display: 'grid', gap: 5, fontSize: 13, fontWeight: 650 }}>
                                <span>Araç Markası</span>
                                <select
                                    className={styles.kalemInput}
                                    style={{ height: 40 }}
                                    value={marka}
                                    onChange={(e) => setMarka(e.target.value)}
                                >
                                    <option value="">Marka Seçin</option>
                                    {BILINEN_MARKALAR.map((m) => (
                                        <option key={m} value={m}>
                                            {m}
                                        </option>
                                    ))}
                                </select>
                            </label>
                        </div>

                        <button
                            type="submit"
                            className={layoutStyles.beyazButon}
                            disabled={mesgul || !plaka.trim()}
                        >
                            <Search size={16} color="#086B72" /> Plakayı Doğrula ve Servis Kayıtlarında Ara
                        </button>
                        <Hata hata={plakaAra.error} />
                    </form>

                    {/* EŞLEŞEN KAYITLI ARAÇ BULUNDUYSA -> TEK TIKLA YENİ BAKIM KAYDI OLUŞTUR */}
                    {bulunanArac && (
                        <div
                            style={{
                                padding: 16,
                                borderRadius: 14,
                                background: 'linear-gradient(135deg, #ecfdf5, #d1fae5)',
                                border: '1px solid #86efac',
                                display: 'grid',
                                gap: 12,
                            }}
                        >
                            <div style={{ display: 'flex', alignItems: 'center', gap: 12 }}>
                                <MarkaLogosu marka={bulunanArac.marka} boyut={48} />
                                <div>
                                    <div style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
                                        <PlakaEtiketi plaka={bulunanArac.plaka} />
                                        <strong style={{ fontSize: 15.5 }}>
                                            {bulunanArac.marka} {bulunanArac.model} ({bulunanArac.yil})
                                        </strong>
                                    </div>
                                    <small style={{ color: '#14532d', display: 'block', marginTop: 3 }}>
                                        ✓ Kayıtlı müşteri aracı bulundu ({bulunanArac.musteri_adi || 'Müşteri'}).
                                        Yüklediğiniz fotoğraf araca bağlandı.
                                    </small>
                                </div>
                            </div>

                            <div style={{ display: 'flex', flexWrap: 'wrap', gap: 10 }}>
                                <button
                                    type="button"
                                    className={layoutStyles.morButon}
                                    onClick={() =>
                                        navigate(`${kok}/yeni-bakim?arac=${bulunanArac.id}`)
                                    }
                                >
                                    <Wrench size={17} /> Yeni Bakım Kaydı Oluştur
                                </button>
                                <button
                                    type="button"
                                    className={layoutStyles.beyazButon}
                                    onClick={() =>
                                        navigate(`${kok}/araclar/${bulunanArac.id}`)
                                    }
                                >
                                    <CarFront size={16} /> Araç Servis Dosyasını Aç
                                </button>
                            </div>
                        </div>
                    )}

                    {/* ARAÇ KAYITLI DEĞİLSE -> YENİ ARAÇ KAYDI AÇ VE DOĞRUDAN YENİ BAKIM KAYDINA GEÇ */}
                    {arandiYok && !bulunanArac && (
                        <form
                            onSubmit={yeniAracKaydetVeBakimaGec}
                            style={{
                                padding: 16,
                                borderRadius: 14,
                                background: '#F8F7F4',
                                border: '1px solid #DDE2E5',
                                display: 'grid',
                                gap: 12,
                            }}
                        >
                            <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between' }}>
                                <strong style={{ fontSize: 14.5 }}>
                                    Yeni Müşteri Aracı Kaydı Oluştur
                                </strong>
                                <PlakaEtiketi plaka={plaka} />
                            </div>
                            <small style={{ color: '#64748B' }}>
                                Bu plaka servisinizde henüz kayıtlı değil. Bilgileri tamamlayarak aracı kaydedin ve
                                doğrudan Yeni Bakım Kaydı ekranına geçin.
                            </small>

                            <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 10 }}>
                                <label style={{ display: 'grid', gap: 4, fontSize: 12.5, fontWeight: 650 }}>
                                    <span>Marka *</span>
                                    <input
                                        className={styles.kalemInput}
                                        value={marka}
                                        onChange={(e) => setMarka(e.target.value)}
                                        placeholder="Örn: Renault"
                                        required
                                    />
                                </label>
                                <label style={{ display: 'grid', gap: 4, fontSize: 12.5, fontWeight: 650 }}>
                                    <span>Model *</span>
                                    <input
                                        className={styles.kalemInput}
                                        value={model}
                                        onChange={(e) => setModel(e.target.value)}
                                        placeholder="Örn: Clio"
                                        required
                                    />
                                </label>
                                <label style={{ display: 'grid', gap: 4, fontSize: 12.5, fontWeight: 650 }}>
                                    <span>Model Yılı *</span>
                                    <input
                                        type="number"
                                        className={styles.kalemInput}
                                        min={1950}
                                        max={new Date().getFullYear() + 1}
                                        value={yil}
                                        onChange={(e) => setYil(e.target.value)}
                                        required
                                    />
                                </label>
                                <label style={{ display: 'grid', gap: 4, fontSize: 12.5, fontWeight: 650 }}>
                                    <span>Güncel Kilometre *</span>
                                    <input
                                        type="number"
                                        className={styles.kalemInput}
                                        min={0}
                                        max={5000000}
                                        value={km}
                                        onChange={(e) => setKm(e.target.value)}
                                        placeholder="Örn: 124560"
                                        required
                                    />
                                </label>
                                <label style={{ display: 'grid', gap: 4, fontSize: 12.5, fontWeight: 650 }}>
                                    <span>
                                        <User size={13} /> Müşteri Adı Soyadı
                                    </span>
                                    <input
                                        className={styles.kalemInput}
                                        value={musteriAdi}
                                        onChange={(e) => setMusteriAdi(e.target.value)}
                                        placeholder="Örn: Ahmet Yılmaz"
                                    />
                                </label>
                                <label style={{ display: 'grid', gap: 4, fontSize: 12.5, fontWeight: 650 }}>
                                    <span>Müşteri Telefonu</span>
                                    <input
                                        className={styles.kalemInput}
                                        value={musteriTelefon}
                                        onChange={(e) => setMusteriTelefon(e.target.value)}
                                        placeholder="0532 345 67 89"
                                    />
                                </label>
                            </div>

                            <button
                                type="submit"
                                className={layoutStyles.morButon}
                                disabled={yeniAracOlustur.isPending}
                            >
                                <Wrench size={17} />
                                {yeniAracOlustur.isPending
                                    ? 'Kaydediliyor…'
                                    : 'Aracı Kaydet ve Yeni Bakım Kaydı Oluştur'}
                            </button>
                            <Hata hata={yeniAracOlustur.error} />
                        </form>
                    )}
                </section>
            </div>
        </>
    )
}
