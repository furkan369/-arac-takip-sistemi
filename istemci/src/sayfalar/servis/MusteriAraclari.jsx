import { useState } from 'react'
import { Link, useOutletContext, useSearchParams } from 'react-router-dom'
import { useQuery } from '@tanstack/react-query'
import {
    Calendar,
    CarFront,
    Download,
    Filter,
    PlusCircle,
    Search,
    Users,
    Wrench,
} from 'lucide-react'
import { platformDosya, platformGetir } from '../../servisler/servisPlatformu'
import { Hata, Yukleniyor } from '../../bilesenler/platform/PlatformBilesenleri'
import {
    DurumEtiketi,
    MarkaLogosu,
    PlakaEtiketi,
    SayfalamaBar,
    formatTl,
} from '../../bilesenler/servis/ServisUi'
import layoutStyles from '../../bilesenler/servis/ServisLayout.module.css'
import styles from './ServisSayfalari.module.css'
import ServisYanPanel from './ServisYanPanel'

export default function MusteriAraclari() {
    const { isletme, kok } = useOutletContext()
    const [searchParams] = useSearchParams()
    const [aramaGirdi, setAramaGirdi] = useState(searchParams.get('q') || '')
    const [markaGirdi, setMarkaGirdi] = useState('')
    const [durumGirdi, setDurumGirdi] = useState('')
    const [sonIslemGirdi, setSonIslemGirdi] = useState('')
    const [aktifFiltre, setAktifFiltre] = useState({
        q: searchParams.get('q') || '',
        marka: '',
        durum: '',
        son_islem_gun: '',
    })
    const [atlama, setAtlama] = useState(0)
    const [limit, setLimit] = useState(10)
    const [seciliArac, setSeciliArac] = useState(null)
    const [indiriliyor, setIndiriliyor] = useState(false)

    const sorgu = useQuery({
        queryKey: ['platform', kok, 'musteri-araclari', aktifFiltre, atlama, limit],
        queryFn: () =>
            platformGetir(`${kok}/musteri-araclari`, {
                q: aktifFiltre.q || undefined,
                marka: aktifFiltre.marka || undefined,
                durum: aktifFiltre.durum || undefined,
                son_islem_gun: aktifFiltre.son_islem_gun || undefined,
                atlama,
                limit,
            }),
        enabled: !!isletme,
    })

    function filtreUygula(e) {
        if (e) e.preventDefault()
        setAtlama(0)
        setAktifFiltre({
            q: aramaGirdi.trim(),
            marka: markaGirdi,
            durum: durumGirdi,
            son_islem_gun: sonIslemGirdi ? Number(sonIslemGirdi) : '',
        })
    }

    async function excelIndir() {
        if (!isletme) return
        setIndiriliyor(true)
        try {
            const params = new URLSearchParams()
            if (aktifFiltre.q) params.set('q', aktifFiltre.q)
            if (aktifFiltre.marka) params.set('marka', aktifFiltre.marka)
            if (aktifFiltre.durum) params.set('durum', aktifFiltre.durum)
            if (aktifFiltre.son_islem_gun) params.set('son_islem_gun', aktifFiltre.son_islem_gun)
            const qs = params.toString()
            const blob = await platformDosya(`${kok}/musteri-araclari/excel${qs ? '?' + qs : ''}`)
            const url = URL.createObjectURL(blob)
            const a = document.createElement('a')
            a.href = url
            a.download = 'musteri-araclari.xlsx'
            a.click()
            setTimeout(() => URL.revokeObjectURL(url), 1000)
        } finally {
            setIndiriliyor(false)
        }
    }

    if (sorgu.isPending) return <Yukleniyor />
    if (sorgu.isError) return <Hata hata={sorgu.error} />

    const veri = sorgu.data
    const ozet = veri.ozet || {}
    const kayitlar = veri.kayitlar || []
    const markalar = veri.markalar || []

    return (
        <>
            {/* ÜST BAŞLIK VE AKSİYON BUTONLARI */}
            <div className={layoutStyles.sayfaBaslikBar}>
                <div className={layoutStyles.sayfaBaslikSol}>
                    <h1>Müşteri Araçları</h1>
                    <p>Servisinizde kayıtlı tüm müşteri araçlarını görüntüleyin ve yönetin.</p>
                </div>
                <div className={layoutStyles.sayfaBaslikSag}>
                    <Link to={`${kok}/arac-tani`} className={layoutStyles.morButon}>
                        <PlusCircle size={17} /> Yeni Araç Kaydı
                    </Link>
                    <button
                        type="button"
                        className={layoutStyles.beyazButon}
                        disabled={indiriliyor}
                        onClick={excelIndir}
                    >
                        <Download size={16} /> {indiriliyor ? 'Hazırlanıyor…' : 'Dışa Aktar (Excel)'}
                    </button>
                </div>
            </div>

            {/* 4 ÜST ÖZET KARTI */}
            <div className={styles.istatistikGrid3}>
                <div className={styles.istatistikKarti}>
                    <span className={`${styles.ikonKutu} ${styles.ikonMor}`}>
                        <Users size={22} />
                    </span>
                    <div className={styles.istatistikIcerik}>
                        <span className={styles.istatistikEtiket}>Toplam Müşteri</span>
                        <div className={styles.istatistikDegerSatir}>
                            <strong className={styles.istatistikSayi}>{ozet.toplam_musteri ?? 0}</strong>
                            {ozet.yeni_musteri_bu_ay > 0 && (
                                <span className={styles.artisPill}>
                                    ↑ +{ozet.yeni_musteri_bu_ay} bu ay
                                </span>
                            )}
                        </div>
                    </div>
                </div>

                <div className={styles.istatistikKarti}>
                    <span className={`${styles.ikonKutu} ${styles.ikonMavi}`}>
                        <CarFront size={22} />
                    </span>
                    <div className={styles.istatistikIcerik}>
                        <span className={styles.istatistikEtiket}>Toplam Araç</span>
                        <div className={styles.istatistikDegerSatir}>
                            <strong className={styles.istatistikSayi}>{ozet.toplam_arac ?? 0}</strong>
                            {ozet.yeni_arac_bu_ay > 0 && (
                                <span className={styles.artisPill}>
                                    ↑ +{ozet.yeni_arac_bu_ay} bu ay
                                </span>
                            )}
                        </div>
                    </div>
                </div>

                <div className={styles.istatistikKarti}>
                    <span className={`${styles.ikonKutu} ${styles.ikonTuruncu}`}>
                        <Wrench size={22} />
                    </span>
                    <div className={styles.istatistikIcerik}>
                        <span className={styles.istatistikEtiket}>Bu Ay İşlem Gören</span>
                        <div className={styles.istatistikDegerSatir}>
                            <strong className={styles.istatistikSayi}>
                                {ozet.bu_ay_islem_goren ?? 0}
                            </strong>
                            <span className={styles.istatistikBirim}>Araç</span>
                        </div>
                    </div>
                </div>

            </div>

            {/* FİLTRE ÇUBUĞU */}
            <form className={styles.filtreBar} onSubmit={filtreUygula}>
                <div className={styles.filtreArama}>
                    <Search size={17} />
                    <input
                        type="search"
                        placeholder="Müşteri adı, plaka veya marka ara..."
                        aria-label="Müşteri adı, plaka veya marka ara"
                        value={aramaGirdi}
                        onChange={(e) => setAramaGirdi(e.target.value)}
                    />
                </div>

                <select
                    className={styles.filtreSelect}
                    aria-label="Marka filtresi"
                    value={markaGirdi}
                    onChange={(e) => setMarkaGirdi(e.target.value)}
                >
                    <option value="">Tüm Markalar</option>
                    {markalar.map((m) => (
                        <option key={m} value={m}>
                            {m}
                        </option>
                    ))}
                </select>

                <select
                    className={styles.filtreSelect}
                    aria-label="Araç durumu filtresi"
                    value={durumGirdi}
                    onChange={(e) => setDurumGirdi(e.target.value)}
                >
                    <option value="">Tüm Araçlar</option>
                    <option value="aktif">Aktif</option>
                    <option value="serviste">Serviste</option>
                    <option value="bekliyor">Bekliyor</option>
                </select>

                <select
                    className={styles.filtreSelect}
                    aria-label="Son işlem tarihi filtresi"
                    value={sonIslemGirdi}
                    onChange={(e) => setSonIslemGirdi(e.target.value)}
                >
                    <option value="">📅 Son İşlem Tarihi</option>
                    <option value="7">Son 7 Gün</option>
                    <option value="30">Son 30 Gün</option>
                    <option value="90">Son 90 Gün</option>
                    <option value="365">Son 1 Yıl</option>
                </select>

                <button type="submit" className={layoutStyles.beyazButon}>
                    <Filter size={16} color="#086B72" /> Filtrele
                </button>
            </form>

            {/* ANA MÜŞTERİ ARAÇLARI TABLOSU (Küçük araç fotoğrafları yerine MARKA LOGOSU) */}
            <section className={styles.kart}>
                <div className={styles.tabloSarmal}>
                    <table className={styles.tablo}>
                        <thead>
                            <tr>
                                <th style={{ width: 58 }}>Marka</th>
                                <th>Müşteri</th>
                                <th>Araç</th>
                                <th>Plaka</th>
                                <th>Son Tamamlanan Bakım</th>
                                <th>Durum</th>
                            </tr>
                        </thead>
                        <tbody>
                            {kayitlar.length === 0 ? (
                                <tr>
                                    <td colSpan={6} style={{ textAlign: 'center', padding: 32, color: '#6c6588' }}>
                                        Arama kriterlerinize uygun müşteri aracı bulunamadı.
                                    </td>
                                </tr>
                            ) : (
                                kayitlar.map((arac) => (
                                    <tr key={arac.id}>
                                        <td>
                                            <MarkaLogosu marka={arac.marka} boyut={44} />
                                        </td>
                                        <td className={styles.musteriHucre}>
                                            <strong>{arac.musteri_adi}</strong>
                                        </td>
                                        <td className={styles.aracHucre}>
                                            <strong>
                                                {arac.marka} {arac.model}
                                            </strong>
                                            <small>{arac.yil || '—'}</small>
                                        </td>
                                        <td>
                                            <button type="button" className={styles.satirBaglantisi}
                                                aria-label={`${arac.plaka} araç özeti`} onClick={() => setSeciliArac({ kok, arac })}>
                                                <PlakaEtiketi plaka={arac.plaka} />
                                            </button>
                                        </td>
                                        <td>
                                            <span className={styles.tarihHucre}>
                                                <Calendar size={14} />{' '}
                                                {arac.son_bakim_tarihi
                                                    ? arac.son_bakim_tarihi.split('-').reverse().join('.')
                                                    : 'Bakım kaydı yok'}
                                            </span>
                                        </td>
                                        <td><DurumEtiketi durum={arac.durum} /></td>
                                    </tr>
                                ))
                            )}
                        </tbody>
                    </table>
                </div>

                <SayfalamaBar
                    toplamMetni={
                        <>
                            Toplam <strong>{veri.toplam} araç</strong> ({veri.toplam_musteri} müşteri)
                        </>
                    }
                    toplam={veri.toplam}
                    atlama={atlama}
                    limit={limit}
                    setAtlama={setAtlama}
                    setLimit={setLimit}
                />
            </section>
            {seciliArac?.kok === kok && (
                <AracOzeti arac={seciliArac.arac} kok={kok} kapat={() => setSeciliArac(null)}
                    bakimYetkisi={isletme.izinler?.bakim_kaydi !== false} />
            )}
        </>
    )
}

function AracOzeti({ arac, kok, kapat, bakimYetkisi }) {
    return (
        <ServisYanPanel baslikId="arac-ozeti-baslik" kapatmaEtiketi="Araç özetini kapat" kapat={kapat} baslik={
            <>
                    <h2 id="arac-ozeti-baslik">{arac.marka} {arac.model}</h2>
                    <PlakaEtiketi plaka={arac.plaka} />
            </>
        }>
            <div className={styles.islemPanelGovde}>
                <dl className={styles.islemTutarlari}>
                    <div><dt>Müşteri</dt><dd>{arac.musteri_adi}</dd></div>
                    <div><dt>Telefon</dt><dd>{arac.musteri_telefon || 'Telefon kayıtlı değil'}</dd></div>
                    <div><dt>Son tamamlanan bakım</dt><dd>{arac.son_bakim_tarihi
                        ? arac.son_bakim_tarihi.split('-').reverse().join('.') : 'Bakım kaydı yok'}</dd></div>
                    <div><dt>Durum</dt><dd><DurumEtiketi durum={arac.durum} /></dd></div>
                    <div><dt>Tamamlanan işlemlerin toplamı</dt><dd>{formatTl(arac.toplam_servis_tutari)}</dd></div>
                </dl>
                <div className={styles.aracGrupKimlik}>
                    {bakimYetkisi && <Link to={`${kok}/yeni-bakim?arac=${arac.id}`} className={layoutStyles.morButon}>
                        <Wrench size={17} /> Yeni Bakım Kaydı
                    </Link>}
                    <Link to={`${kok}/araclar/${arac.id}`} className={layoutStyles.beyazButon}>
                        Araç Dosyasını Aç
                    </Link>
                </div>
            </div>
        </ServisYanPanel>
    )
}
