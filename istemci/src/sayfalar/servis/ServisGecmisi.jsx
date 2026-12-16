import { useState } from 'react'
import { useOutletContext } from 'react-router-dom'
import { useQuery } from '@tanstack/react-query'
import {
    BarChart3,
    Calendar,
    CarFront,
    Check,
    ChevronLeft,
    ChevronDown,
    ChevronRight,
    Coins,
    CreditCard,
    Download,
    Info,
    Layers,
    Printer,
    Search,
    TrendingUp,
} from 'lucide-react'
import {
    Area,
    AreaChart,
    CartesianGrid,
    Cell,
    Pie,
    PieChart,
    ResponsiveContainer,
    Tooltip,
    XAxis,
    YAxis,
} from 'recharts'
import { platformDosya, platformGetir } from '../../servisler/servisPlatformu'
import { Hata, Yukleniyor } from '../../bilesenler/platform/PlatformBilesenleri'
import {
    MarkaLogosu,
    PlakaEtiketi,
    SayfalamaBar,
    formatTl,
} from '../../bilesenler/servis/ServisUi'
import layoutStyles from '../../bilesenler/servis/ServisLayout.module.css'
import styles from './ServisSayfalari.module.css'
import ServisIslemDetayi from './ServisIslemDetayi'

const PASTA_RENKLERI = ['#086B72', '#102332', '#21834A', '#B77928', '#0D8589']
const CIRO_RENGI = 'var(--s-grafik-ciro)'
const MALIYET_RENGI = 'var(--s-grafik-maliyet)'

function simdikiAyKodu() {
    const d = new Date()
    return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}`
}

function ayKaydir(yilAy, delta) {
    const [y, m] = yilAy.split('-').map(Number)
    const yeni = new Date(y, m - 1 + delta, 1)
    return `${yeni.getFullYear()}-${String(yeni.getMonth() + 1).padStart(2, '0')}`
}

function son12AySecenekleri() {
    const bas = new Date()
    const aylar = [
        'Ocak', 'Şubat', 'Mart', 'Nisan', 'Mayıs', 'Haziran',
        'Temmuz', 'Ağustos', 'Eylül', 'Ekim', 'Kasım', 'Aralık',
    ]
    const liste = []
    for (let i = 0; i < 12; i += 1) {
        const d = new Date(bas.getFullYear(), bas.getMonth() - i, 1)
        const kod = `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}`
        liste.push({ kod, etiket: `${aylar[d.getMonth()]} ${d.getFullYear()}` })
    }
    return liste
}

function IslemAc({ kayit, ac }) {
    const baslik = kayit.islemler?.join(', ') || kayit.kategori || 'Servis işlemi'
    return (
        <button type="button" className={styles.satirBaglantisi} onClick={() => ac(kayit)}
            aria-label={`${baslik} · ${kayit.plaka} · iş emri #${kayit.id}`}>
            {baslik}
        </button>
    )
}

function AracGruplari({ gruplar, acikAraclar, grupDegistir, islemAc }) {
    if (!gruplar.length) return <p className={styles.gecmisBos}>Seçili dönem ve filtrelere uygun servis işlemi bulunamadı.</p>
    return (
        <div className={styles.aracGruplari}>
            {gruplar.map((grup) => {
                const acik = acikAraclar.has(grup.arac_id)
                const icerikId = `servis-arac-grubu-${grup.arac_id}`
                return (
                    <section key={grup.arac_id} className={styles.aracGrup}>
                        <button type="button" className={styles.aracGrupBaslik} aria-expanded={acik}
                            aria-controls={icerikId} onClick={() => grupDegistir(grup.arac_id)}>
                            <span className={styles.aracGrupKimlik}>
                                <MarkaLogosu marka={grup.marka} boyut={32} />
                                <span>
                                    <strong>{grup.musteri_adi}</strong>
                                    <small>{grup.marka} {grup.model}</small>
                                </span>
                                <PlakaEtiketi plaka={grup.plaka} />
                            </span>
                            <span className={styles.aracGrupOzet}>
                                <span>{grup.islem_sayisi} işlem</span>
                                <span><small>Toplam satış</small><strong>{formatTl(grup.toplam_satis)}</strong></span>
                                {acik ? <ChevronDown size={18} /> : <ChevronRight size={18} />}
                            </span>
                        </button>
                        <div id={icerikId} className={styles.tabloSarmal} hidden={!acik}>
                            {acik && (
                                <table className={styles.tablo}>
                                    <thead><tr>
                                        <th scope="col">Tarih</th>
                                        <th scope="col">Yapılan İşlemler</th>
                                        <th scope="col" className={styles.paraHucre}>Satış Tutarı</th>
                                        <th scope="col" className={styles.paraHucre}>Tahsilat</th>
                                    </tr></thead>
                                    <tbody>
                                        {grup.kayitlar.map((kayit) => (
                                            <tr key={kayit.id}>
                                                <td>{kayit.tarih_etiketi || kayit.tarih}</td>
                                                <td><IslemAc kayit={kayit} ac={islemAc} /></td>
                                                <td className={styles.paraHucre + " " + styles.tutarKalin}>{formatTl(kayit.satis)}</td>
                                                <td className={styles.paraHucre + " " + styles.tutarYesil}>{formatTl(kayit.tahsilat)}</td>
                                            </tr>
                                        ))}
                                    </tbody>
                                </table>
                            )}
                        </div>
                    </section>
                )
            })}
        </div>
    )
}

export default function ServisGecmisi() {
    const { isletme, kok } = useOutletContext()
    const [ay, setAy] = useState(simdikiAyKodu)
    const [arama, setArama] = useState('')
    const [durum, setDurum] = useState('')
    const [kategori, setKategori] = useState('')
    const [sadeceTamamlanan, setSadeceTamamlanan] = useState(false)
    const [atlama, setAtlama] = useState(0)
    const [limit, setLimit] = useState(10)
    const [indiriliyor, setIndiriliyor] = useState(false)
    const [gorunum, setGorunum] = useState('tarih')
    const [acikAraclar, setAcikAraclar] = useState(() => new Set())
    const [seciliIslem, setSeciliIslem] = useState(null)
    const gruplanmis = gorunum === 'arac'

    function grupDegistir(aracId) {
        setAcikAraclar((onceki) => {
            const yeni = new Set(onceki)
            if (yeni.has(aracId)) yeni.delete(aracId)
            else yeni.add(aracId)
            return yeni
        })
    }

    function islemAc(kayit) {
        setSeciliIslem({ kok, kayit })
    }

    const raporSorgu = useQuery({
        queryKey: ['platform', kok, 'rapor', ay],
        queryFn: () => platformGetir(`${kok}/rapor`, { ay }),
        enabled: !!isletme,
    })

    const gecmisSorgu = useQuery({
        queryKey: [
            'platform',
            kok,
            'is-emirleri-rapor',
            ay,
            arama.trim(),
            durum,
            kategori,
            sadeceTamamlanan,
            gorunum,
            atlama,
            limit,
        ],
        queryFn: () =>
            platformGetir(`${kok}/is-emirleri`, {
                ay,
                q: arama.trim() || undefined,
                durum: durum || undefined,
                kategori: kategori || undefined,
                sadece_tamamlanan: sadeceTamamlanan || undefined,
                gorunum,
                atlama,
                limit,
            }),
        enabled: !!isletme,
    })

    async function excelIndir() {
        if (!isletme) return
        setIndiriliyor(true)
        try {
            const params = new URLSearchParams({ ay })
            if (arama.trim()) params.set('q', arama.trim())
            if (durum) params.set('durum', durum)
            if (kategori) params.set('kategori', kategori)
            if (sadeceTamamlanan) params.set('sadece_tamamlanan', 'true')
            const blob = await platformDosya(`${kok}/rapor/excel?${params.toString()}`)
            const url = URL.createObjectURL(blob)
            const a = document.createElement('a')
            a.href = url
            a.download = `servis-raporu-${ay}.xlsx`
            a.click()
            setTimeout(() => URL.revokeObjectURL(url), 1000)
        } finally {
            setIndiriliyor(false)
        }
    }

    if (raporSorgu.isPending) return <Yukleniyor />
    if (raporSorgu.isError) return <Hata hata={raporSorgu.error} />

    const rapor = raporSorgu.data
    const ozet = rapor.ozet || {}
    const degisim = rapor.degisim || {}
    const trend = rapor.trend || []
    const dagilim = rapor.dagilim || []
    const sayfaKayitlari = gecmisSorgu.data?.kayitlar || []
    const toplamIslem = gecmisSorgu.data?.toplam_islem || 0
    const toplamGrup = gecmisSorgu.data?.toplam_grup || 0
    const aySecenekleri = son12AySecenekleri()

    return (
        <>
            {/* ÜST BAŞLIK, AY SEÇİCİ VE RAPOR BUTONLARI */}
            <div className={layoutStyles.sayfaBaslikBar}>
                <div className={layoutStyles.sayfaBaslikSol}>
                    <h1>Servis Geçmişi ve Aylık Raporlar</h1>
                    <p>Tamamlanan servis işlemlerini, aylık cironuzu ve maliyetlerinizi takip edin.</p>
                </div>
                <div className={layoutStyles.sayfaBaslikSag}>
                    <button
                        type="button"
                        className={layoutStyles.beyazButon}
                        style={{ padding: '0 10px' }}
                        onClick={() => {
                            setAtlama(0)
                            setAy(ayKaydir(ay, -1))
                        }}
                        aria-label="Önceki ay"
                    >
                        <ChevronLeft size={17} />
                    </button>

                    <label className={layoutStyles.tarihPill} style={{ padding: '4px 12px' }}>
                        <Calendar size={15} color="#086B72" />
                        <select
                            value={ay}
                            onChange={(e) => {
                                setAtlama(0)
                                setAy(e.target.value)
                            }}
                            style={{
                                border: 0,
                                background: 'transparent',
                                font: 'inherit',
                                fontWeight: 700,
                                color: '#17243A',
                                outline: 'none',
                                cursor: 'pointer',
                            }}
                            aria-label="Rapor ayı seçin"
                        >
                            {!aySecenekleri.some((s) => s.kod === ay) && (
                                <option value={ay}>{rapor.ay_etiketi}</option>
                            )}
                            {aySecenekleri.map((s) => (
                                <option key={s.kod} value={s.kod}>
                                    {s.etiket}
                                </option>
                            ))}
                        </select>
                    </label>

                    <button
                        type="button"
                        className={layoutStyles.beyazButon}
                        style={{ padding: '0 10px' }}
                        onClick={() => {
                            setAtlama(0)
                            setAy(ayKaydir(ay, 1))
                        }}
                        aria-label="Sonraki ay"
                    >
                        <ChevronRight size={17} />
                    </button>

                    <button
                        type="button"
                        className={layoutStyles.beyazButon}
                        disabled={indiriliyor}
                        onClick={excelIndir}
                    >
                        <Download size={16} color="#086B72" />{' '}
                        {indiriliyor ? 'İndiriliyor…' : 'Raporu İndir (Excel)'}
                    </button>

                    <button
                        type="button"
                        className={layoutStyles.beyazButon}
                        onClick={() => window.print()}
                    >
                        <Printer size={16} color="#086B72" /> Yazdır
                    </button>
                </div>
            </div>

            {/* 6 ÜST FİNANSAL ÖZET KARTI */}
            <div className={styles.istatistikGrid6}>
                <div className={styles.istatistikKarti}>
                    <span className={`${styles.ikonKutu} ${styles.ikonMor}`}>
                        <CarFront size={21} />
                    </span>
                    <div className={styles.istatistikIcerik}>
                        <span className={styles.istatistikEtiket}>İşlem Gören Araç</span>
                        <div className={styles.istatistikDegerSatir}>
                            <strong className={styles.istatistikSayi}>
                                {ozet.islem_goren_arac ?? 0}
                            </strong>
                            <span className={styles.istatistikBirim}>Araç</span>
                            {degisim.arac != null && (
                                <span className={styles.artisPill} data-negatif={degisim.arac < 0}>
                                    {degisim.arac >= 0 ? `↑ +${degisim.arac}%` : `↓ ${degisim.arac}%`}
                                </span>
                            )}
                        </div>
                    </div>
                </div>

                <div className={styles.istatistikKarti}>
                    <span className={`${styles.ikonKutu} ${styles.ikonYesil}`}>
                        <Check size={21} strokeWidth={3} />
                    </span>
                    <div className={styles.istatistikIcerik}>
                        <span className={styles.istatistikEtiket}>Tamamlanan İşlem</span>
                        <div className={styles.istatistikDegerSatir}>
                            <strong className={styles.istatistikSayi}>
                                {ozet.tamamlanan_islem ?? 0}
                            </strong>
                            <span className={styles.istatistikBirim}>İşlem</span>
                            {degisim.tamamlanan != null && (
                                <span className={styles.artisPill} data-negatif={degisim.tamamlanan < 0}>
                                    {degisim.tamamlanan >= 0
                                        ? `↑ +${degisim.tamamlanan}%`
                                        : `↓ ${degisim.tamamlanan}%`}
                                </span>
                            )}
                        </div>
                    </div>
                </div>

                <div className={styles.istatistikKarti}>
                    <span className={`${styles.ikonKutu} ${styles.ikonAltin}`}>
                        <Coins size={21} />
                    </span>
                    <div className={styles.istatistikIcerik}>
                        <span className={styles.istatistikEtiket}>Toplam Ciro</span>
                        <div className={styles.istatistikDegerSatir}>
                            <strong className={styles.istatistikSayi}>
                                {formatTl(ozet.toplam_ciro)}
                            </strong>
                        </div>
                    </div>
                </div>

                <div className={styles.istatistikKarti}>
                    <span className={`${styles.ikonKutu} ${styles.ikonMor}`}>
                        <Layers size={21} />
                    </span>
                    <div className={styles.istatistikIcerik}>
                        <span className={styles.istatistikEtiket}>Toplam İşlem Maliyeti</span>
                        <div className={styles.istatistikDegerSatir}>
                            <strong className={styles.istatistikSayi}>
                                {formatTl(ozet.toplam_islem_maliyeti)}
                            </strong>
                        </div>
                    </div>
                </div>

                <div className={styles.istatistikKarti}>
                    <span className={`${styles.ikonKutu} ${styles.ikonMavi}`}>
                        <CreditCard size={21} />
                    </span>
                    <div className={styles.istatistikIcerik}>
                        <span className={styles.istatistikEtiket}>Tahsil Edilen Tutar</span>
                        <div className={styles.istatistikDegerSatir}>
                            <strong className={styles.istatistikSayi}>
                                {formatTl(ozet.tahsil_edilen_tutar)}
                            </strong>
                        </div>
                    </div>
                </div>

                <div className={`${styles.istatistikKarti} ${styles.istatistikKartiYesil}`}>
                    <span className={`${styles.ikonKutu} ${styles.ikonYesil}`}>
                        <TrendingUp size={21} />
                    </span>
                    <div className={styles.istatistikIcerik}>
                        <span className={styles.istatistikEtiket} style={{ color: '#14532d' }}>
                            Brüt Kâr <Info size={13} />
                        </span>
                        <div className={styles.istatistikDegerSatir}>
                            <strong className={styles.istatistikSayi} style={{ color: '#15803d' }}>
                                {formatTl(ozet.brut_kar)}
                            </strong>
                        </div>
                    </div>
                </div>
            </div>

            {/* ORTA 2 GRAFİK ALANI: AYLIK CİRO/MALİYET TRENDİ | İŞLEM DAĞILIMI DONUT */}
            <div className={styles.raporGrafikGrid}>
                {/* SOL GRAFİK */}
                <section className={styles.kart}>
                    <div className={styles.kartBaslikBar}>
                        <h2 className={styles.kartBaslik}>
                            <BarChart3 size={19} /> Aylık Ciro ve Maliyet Trendi (Son 6 Ay)
                        </h2>
                    </div>
                    <div className={styles.trendCizim}>
                        <ResponsiveContainer width="100%" height="100%">
                            <AreaChart data={trend} margin={{ top: 10, right: 27, left: 3, bottom: 0 }}>
                                <defs>
                                    <linearGradient id="ciroMorAlan" x1="0" y1="0" x2="0" y2="1">
                                        <stop offset="5%" stopColor={CIRO_RENGI} stopOpacity={0.26} />
                                        <stop offset="95%" stopColor={CIRO_RENGI} stopOpacity={0.02} />
                                    </linearGradient>
                                    <linearGradient id="maliyetTuruncuAlan" x1="0" y1="0" x2="0" y2="1">
                                        <stop offset="5%" stopColor={MALIYET_RENGI} stopOpacity={0.22} />
                                        <stop offset="95%" stopColor={MALIYET_RENGI} stopOpacity={0.02} />
                                    </linearGradient>
                                </defs>
                                <CartesianGrid strokeDasharray="3 3" stroke="var(--s-grafik-izgara)" />
                                <XAxis
                                    dataKey="etiket"
                                    tick={{ fontSize: 12, fontWeight: 550, fill: 'var(--s-metin-2)' }}
                                    axisLine={{ stroke: 'var(--s-kenar)' }}
                                    tickLine={false}
                                />
                                <YAxis
                                    tick={{ fontSize: 12, fontWeight: 550, fill: 'var(--s-metin-2)' }}
                                    axisLine={false}
                                    tickLine={false}
                                    tickFormatter={(v) => `${Number(v).toLocaleString('tr-TR')} ₺`}
                                />
                                <Tooltip
                                    contentStyle={{ borderRadius: 12, borderColor: 'var(--s-kenar)', boxShadow: 'var(--s-kontrol-golgesi)' }}
                                    formatter={(deger, ad) => [
                                        formatTl(deger),
                                        ad === 'ciro' ? 'Ciro (Satış Tutarı)' : 'Maliyet',
                                    ]}
                                />
                                <Area
                                    type="monotone"
                                    dataKey="ciro"
                                    stroke={CIRO_RENGI}
                                    strokeWidth={3}
                                    isAnimationActive={false}
                                    fill="url(#ciroMorAlan)"
                                    dot={{ r: 4, fill: '#ffffff', stroke: CIRO_RENGI, strokeWidth: 2 }}
                                />
                                <Area
                                    type="monotone"
                                    dataKey="maliyet"
                                    stroke={MALIYET_RENGI}
                                    strokeWidth={3}
                                    isAnimationActive={false}
                                    fill="url(#maliyetTuruncuAlan)"
                                    dot={{ r: 4, fill: '#ffffff', stroke: MALIYET_RENGI, strokeWidth: 2 }}
                                />
                            </AreaChart>
                        </ResponsiveContainer>
                    </div>
                    <div className={styles.trendLegend}>
                        <span>
                            <i className={styles.donutNokta} style={{ background: CIRO_RENGI }} />
                            Ciro (Satış Tutarı)
                        </span>
                        <span>
                            <i className={styles.donutNokta} style={{ background: MALIYET_RENGI }} />
                            Maliyet
                        </span>
                    </div>
                </section>

                {/* SAĞ GRAFİK: İŞLEM DAĞILIMI */}
                <section className={styles.kart}>
                    <div className={styles.kartBaslikBar}>
                        <h2 className={styles.kartBaslik}>
                            <Layers size={19} /> İşlem Dağılımı ({rapor.ay_etiketi})
                        </h2>
                    </div>
                    <div className={styles.donutGovde}>
                        <div className={styles.donutMerkezKutu} data-bos={!dagilim.some((d) => d.adet > 0)}>
                            <ResponsiveContainer width="100%" height="100%">
                                <PieChart>
                                    <Pie
                                        data={dagilim}
                                        dataKey="adet"
                                        nameKey="grup"
                                        innerRadius="67%"
                                        outerRadius="95%"
                                        isAnimationActive={false}
                                        paddingAngle={2}
                                    >
                                        {dagilim.map((d, idx) => (
                                            <Cell
                                                key={d.grup}
                                                fill={PASTA_RENKLERI[idx % PASTA_RENKLERI.length]}
                                            />
                                        ))}
                                    </Pie>
                                    <Tooltip contentStyle={{ borderRadius: 12, borderColor: 'var(--s-kenar)', boxShadow: 'var(--s-kontrol-golgesi)' }} />
                                </PieChart>
                            </ResponsiveContainer>
                            <div className={styles.donutMerkezMetin}>
                                <strong>{ozet.tamamlanan_islem ?? 0}</strong>
                                <small>İşlem</small>
                            </div>
                        </div>

                        <div className={styles.donutLegend}>
                            {dagilim.map((d, idx) => (
                                <div key={d.grup} className={styles.donutLegendSatir}>
                                    <span>
                                        <i
                                            className={styles.donutNokta}
                                            style={{
                                                background: PASTA_RENKLERI[idx % PASTA_RENKLERI.length],
                                            }}
                                        />
                                        {d.grup}
                                    </span>
                                    <span style={{ color: '#64748B', fontWeight: 600 }}>
                                        ({d.adet}) &nbsp;
                                        <strong style={{ color: '#17243A' }}>
                                            %{String(d.oran).replace('.', ',')}
                                        </strong>
                                    </span>
                                </div>
                            ))}
                        </div>
                    </div>
                </section>
            </div>

            {/* ALT FİLTRE ÇUBUĞU */}
            <div className={styles.filtreBar}>
                <div className={styles.filtreArama}>
                    <Search size={17} />
                    <input
                        type="search"
                        placeholder="Plaka, müşteri adı veya işlem ara..."
                        aria-label="Plaka, müşteri adı veya işlem ara"
                        value={arama}
                        onChange={(e) => {
                            setAtlama(0)
                            setArama(e.target.value)
                        }}
                    />
                </div>

                <label style={{ display: 'flex', alignItems: 'center', gap: 8, fontSize: 13 }}>
                    <span style={{ color: '#64748B', fontWeight: 600 }}>İşlem Durumu</span>
                    <select
                        className={styles.filtreSelect}
                        value={durum}
                        onChange={(e) => {
                            setAtlama(0)
                            setDurum(e.target.value)
                        }}
                    >
                        <option value="">Tümü</option>
                        <option value="tamamlandi">Tamamlandı</option>
                        <option value="devam">Devam Ediyor</option>
                        <option value="bekliyor">Bekliyor</option>
                    </select>
                </label>

                <label style={{ display: 'flex', alignItems: 'center', gap: 8, fontSize: 13 }}>
                    <span style={{ color: '#64748B', fontWeight: 600 }}>İşlem Türü</span>
                    <select
                        className={styles.filtreSelect}
                        value={kategori}
                        onChange={(e) => {
                            setAtlama(0)
                            setKategori(e.target.value)
                        }}
                    >
                        <option value="">Tümü</option>
                        <option value="Bakım">Bakım</option>
                        <option value="Onarım">Onarım</option>
                        <option value="Kontrol">Kontrol</option>
                    </select>
                </label>

                <label className={styles.filtreToggleLabel}>
                    <span>Sadece Tamamlananları Göster</span>
                    <input
                        type="checkbox"
                        checked={sadeceTamamlanan}
                        onChange={(e) => {
                            setAtlama(0)
                            setSadeceTamamlanan(e.target.checked)
                        }}
                    />
                </label>
            </div>

            <label className={styles.gecmisGorunumleri}>
                Görünüm
                <select className={styles.filtreSelect} aria-label="Görünüm" value={gorunum} onChange={(olay) => {
                    setGorunum(olay.target.value)
                    setAtlama(0)
                }}>
                    <option value="tarih">Tarihe Göre Listele</option>
                    <option value="arac">Araca Göre Grupla</option>
                </select>
            </label>

            <section className={styles.kart}>
                {gecmisSorgu.isPending ? <Yukleniyor /> : gecmisSorgu.isError ? <Hata hata={gecmisSorgu.error} />
                    : gruplanmis ? (
                        <AracGruplari gruplar={gecmisSorgu.data.gruplar} acikAraclar={acikAraclar}
                            grupDegistir={grupDegistir} islemAc={islemAc} />
                    ) : (
                <div className={styles.tabloSarmal}>
                    <table className={styles.tablo}>
                        <thead>
                            <tr>
                                <th>İşlem Tarihi</th>
                                <th>Plaka</th>
                                <th>Yapılan İşlemler</th>
                                <th className={styles.paraHucre}>İşlem Tutarı (Satış)</th>
                                <th className={styles.paraHucre}>Tahsilat</th>
                                <th className={styles.paraHucre}>Kalan Alacak</th>
                            </tr>
                        </thead>
                        <tbody>
                            {sayfaKayitlari.length === 0 ? (
                                <tr>
                                    <td
                                        colSpan={6}
                                        style={{ textAlign: 'center', padding: 32, color: '#6c6588' }}
                                    >
                                        Seçili dönem ve filtrelere uygun servis işlemi bulunamadı.
                                    </td>
                                </tr>
                            ) : (
                                sayfaKayitlari.map((k) => (
                                    <tr key={k.id}>
                                        <td>
                                            <span className={styles.tarihHucre}>
                                                <Calendar size={14} /> {k.tarih_etiketi || k.tarih}
                                            </span>
                                        </td>
                                        <td>
                                            <PlakaEtiketi plaka={k.plaka} />
                                        </td>
                                        <td style={{ maxWidth: 300 }}><IslemAc kayit={k} ac={islemAc} /></td>
                                        <td className={styles.paraHucre + " " + styles.tutarKalin}>{formatTl(k.satis)}</td>
                                        <td className={styles.paraHucre + " " + styles.tutarYesil}>{formatTl(k.tahsilat)}</td>
                                        <td
                                            className={
                                                styles.paraHucre + ' ' + (k.kalan_alacak > 0 ? styles.tutarKirmizi : styles.tutarKalin)
                                            }
                                            style={
                                                k.kalan_alacak === 0
                                                    ? { color: '#64748B', fontWeight: 600 }
                                                    : undefined
                                            }
                                        >
                                            {formatTl(k.kalan_alacak)}
                                        </td>
                                    </tr>
                                ))
                            )}
                        </tbody>
                    </table>
                </div>)}

                {gecmisSorgu.isSuccess && <SayfalamaBar
                    toplamMetni={
                        <>
                            {gruplanmis && <><strong>{toplamGrup} araç</strong> · </>}
                            <strong>{toplamIslem} işlem</strong> ({rapor.ay_etiketi})
                        </>
                    }
                    toplam={gruplanmis ? toplamGrup : toplamIslem}
                    atlama={atlama}
                    limit={limit}
                    setAtlama={setAtlama}
                    setLimit={setLimit}
                />}
            </section>
            {seciliIslem?.kok === kok && (
                <ServisIslemDetayi kayit={seciliIslem.kayit} kok={kok} kapat={() => setSeciliIslem(null)} />
            )}
        </>
    )
}
