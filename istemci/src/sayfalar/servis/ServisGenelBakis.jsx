import { useMemo, useState } from 'react'
import { Link, useOutletContext } from 'react-router-dom'
import { useQuery } from '@tanstack/react-query'
import {
    BarChart3,
    Calendar,
    Camera,
    CarFront,
    ChevronRight,
    CreditCard,
    ShieldCheck,
    Wrench,
} from 'lucide-react'
import {
    Bar,
    BarChart,
    CartesianGrid,
    Cell,
    ReferenceLine,
    ResponsiveContainer,
    Tooltip,
    XAxis,
    YAxis,
} from 'recharts'
import { platformGetir } from '../../servisler/servisPlatformu'
import { Hata, Yukleniyor } from '../../bilesenler/platform/PlatformBilesenleri'
import {
    DurumEtiketi,
    MarkaLogosu,
    PlakaEtiketi,
    formatTl,
} from '../../bilesenler/servis/ServisUi'
import layoutStyles from '../../bilesenler/servis/ServisLayout.module.css'
import styles from './ServisSayfalari.module.css'

export default function ServisGenelBakis() {
    const { isletme, kok } = useOutletContext()
    const [durumFiltre, setDurumFiltre] = useState('tumu')

    const panelSorgu = useQuery({
        queryKey: ['platform', kok, 'panel'],
        queryFn: () => platformGetir(`${kok}/panel`),
        enabled: !!isletme,
    })

    const veri = panelSorgu.data
    const aylik = veri?.aylik_ozet || {}
    const gunlukSeri = useMemo(() => veri?.gunluk_hasilat || [], [veri])
    const bugunkuListe = useMemo(() => veri?.bugunku_islemler || [], [veri])

    const filtreliIslemler = useMemo(() => {
        if (durumFiltre === 'tumu') return bugunkuListe
        return bugunkuListe.filter((x) => x.durum === durumFiltre)
    }, [bugunkuListe, durumFiltre])

    const seriOzet = useMemo(() => {
        if (!gunlukSeri.length) return { toplam: 0, ortalama: 0, enYuksek: 0, enYuksekGun: '' }
        let toplam = 0
        let enYuksek = 0
        let enYuksekGun = ''
        for (const item of gunlukSeri) {
            const t = Number(item.tutar || 0)
            toplam += t
            if (t >= enYuksek) {
                enYuksek = t
                enYuksekGun = item.etiket || ''
            }
        }
        return {
            toplam,
            ortalama: Math.round(toplam / gunlukSeri.length),
            enYuksek,
            enYuksekGun,
        }
    }, [gunlukSeri])

    if (!isletme) {
        return (
            <section className={styles.kart}>
                <h2>Servis İşletmesi Bulunamadı</h2>
                <p>Hesabınıza tanımlı bir servis işletmesi bulunmuyor.</p>
            </section>
        )
    }

    if (panelSorgu.isPending) return <Yukleniyor />
    if (panelSorgu.isError) return <Hata hata={panelSorgu.error} />

    const ciro = Number(aylik.toplam_ciro || 0)
    const maliyet = Number(aylik.toplam_islem_maliyeti || 0)
    const tahsilat = Number(aylik.tahsil_edilen_tutar || 0)
    const brutKar = Number(aylik.brut_kar || 0)
    const kalanAlacak = Math.max(0, ciro - tahsilat)
    const brutMarj = ciro > 0 ? ((brutKar / ciro) * 100).toFixed(1).replace('.', ',') : '0,0'
    const maliyetOran = ciro > 0 ? Math.min(100, Math.max(0, (maliyet / ciro) * 100)) : 0
    const karOran = ciro > 0 ? Math.min(100 - maliyetOran, Math.max(0, (brutKar / ciro) * 100)) : 0
    const tahsilatOran = ciro > 0 ? Math.min(100, Math.max(0, (tahsilat / ciro) * 100)) : 0
    const tahsilatYuzde = ciro > 0 ? ((tahsilat / ciro) * 100).toFixed(1).replace('.', ',') : '0,0'

    return (
        <>
            {/* ÜST SAYFA BAŞLIĞI + HIZLI AKSİYONLAR */}
            <div className={layoutStyles.sayfaBaslikBar}>
                <div className={layoutStyles.sayfaBaslikSol}>
                    <h1>Oto Servis Yönetim Paneli</h1>
                    <p>İşletmenizin günlük araç kabul, aktif servis işlemleri ve finansal durum özeti.</p>
                </div>
                <div className={layoutStyles.sayfaBaslikSag}>
                    <Link to={`${kok}/yeni-bakim`} className={layoutStyles.beyazButon}>
                        <Wrench size={15} />
                        <span>Yeni Bakım Kaydı</span>
                    </Link>
                    <Link to={`${kok}/arac-tani`} className={layoutStyles.morButon}>
                        <Camera size={16} />
                        <span>Fotoğrafla Araç Tanı</span>
                    </Link>
                </div>
            </div>

            {/* ZENGİN 5 İSTATİSTİK KARTI (Koyu Lacivert Hasılat Odak Kartı + 4 İkonlu Operasyon Kartı) */}
            <section className={styles.istatistikGrid5} aria-label="Günlük servis istatistikleri">
                <article className={`${styles.istatistikKarti} ${styles.istatistikOdak}`}>
                    <div className={styles.kpiUst}>
                        <span className={styles.istatistikEtiket}>Bugünkü Hasılat</span>
                        <span className={`${styles.ikonKutu} ${styles.ikonOdak}`}>
                            <CreditCard size={18} />
                        </span>
                    </div>
                    <div className={styles.istatistikDegerSatir}>
                        <strong className={styles.istatistikSayi}>
                            {formatTl(veri.bugun_hasilat)}
                        </strong>
                    </div>
                    <div className={styles.kpiAlt}>
                        <span>Bugün alınan tahsilat</span>
                        <span className={styles.kpiTrendYesil}>Gerçek ödeme</span>
                    </div>
                </article>

                <article className={styles.istatistikKarti}>
                    <div className={styles.kpiUst}>
                        <span className={styles.istatistikEtiket}>Bugün İşlem Gören</span>
                        <span className={`${styles.ikonKutu} ${styles.ikonLacivert}`}>
                            <Calendar size={18} />
                        </span>
                    </div>
                    <div className={styles.istatistikDegerSatir}>
                        <strong className={styles.istatistikSayi}>{veri.bugun_islem_goren}</strong>
                        <span className={styles.istatistikBirim}>Araç</span>
                    </div>
                    <div className={styles.kpiAlt}>
                        <span>Bugün giriş yapan</span>
                        <span>Aktif gün</span>
                    </div>
                </article>

                <article className={styles.istatistikKarti}>
                    <div className={styles.kpiUst}>
                        <span className={styles.istatistikEtiket}>Devam Eden İşlem</span>
                        <span className={`${styles.ikonKutu} ${styles.ikonTuruncu}`}>
                            <Wrench size={18} />
                        </span>
                    </div>
                    <div className={styles.istatistikDegerSatir}>
                        <strong className={styles.istatistikSayi}>{veri.devam}</strong>
                        <span className={styles.istatistikBirim}>İşlem</span>
                    </div>
                    <div className={styles.kpiAlt}>
                        <span>Atölyede işlemde</span>
                        <span className={styles.kpiCanli}>Canlı</span>
                    </div>
                </article>

                <article className={styles.istatistikKarti}>
                    <div className={styles.kpiUst}>
                        <span className={styles.istatistikEtiket}>Bugün Tamamlanan</span>
                        <span className={`${styles.ikonKutu} ${styles.ikonYesil}`}>
                            <ShieldCheck size={18} />
                        </span>
                    </div>
                    <div className={styles.istatistikDegerSatir}>
                        <strong className={styles.istatistikSayi}>{veri.bugun_tamamlanan}</strong>
                        <span className={styles.istatistikBirim}>İşlem</span>
                    </div>
                    <div className={styles.kpiAlt}>
                        <span>Teslime hazır</span>
                        <span className={styles.kpiYesilMetin}>Onaylı</span>
                    </div>
                </article>

                <article className={styles.istatistikKarti}>
                    <div className={styles.kpiUst}>
                        <span className={styles.istatistikEtiket}>Kayıtlı Araç</span>
                        <span className={`${styles.ikonKutu} ${styles.ikonPetrol}`}>
                            <CarFront size={18} />
                        </span>
                    </div>
                    <div className={styles.istatistikDegerSatir}>
                        <strong className={styles.istatistikSayi}>{veri.kayitli_arac}</strong>
                        <span className={styles.istatistikBirim}>Araç</span>
                    </div>
                    <div className={styles.kpiAlt}>
                        <span>Servis portföyü</span>
                        <span className={styles.kpiCanli}>Aktif filo</span>
                    </div>
                </article>
            </section>

            {/* ANA ASİMETRİK ÇALIŞMA ALANI: SOL (TABLO + 30 GÜNLÜK GRAFİK) | SAĞ (AYLIK BİLANÇO + HIZLI ERİŞİM) */}
            <div className={styles.autoAnaGrid}>
                <div className={styles.autoSolKolon}>
                    {/* BUGÜNKÜ İŞLEMLER — OPTİMİZE KOMPAKT TABLO (TEK SATIR PLAKA + MARKA LOGOSU) */}
                    <section className={styles.kart}>
                        <div className={styles.kartBaslikBar}>
                            <div className={styles.kartBaslikGrup}>
                                <h2 className={styles.kartBaslik}>Bugünkü İşlemler</h2>
                                <span className={styles.kartSayac}>{bugunkuListe.length} kayıt</span>
                            </div>
                            <div className={styles.durumSekmeBar} role="tablist" aria-label="Durum filtresi">
                                {[
                                    ['tumu', 'Tümü'],
                                    ['devam', 'Devam Ediyor'],
                                    ['bekliyor', 'Bekliyor'],
                                    ['tamamlandi', 'Tamamlandı'],
                                ].map(([deger, etiket]) => (
                                    <button
                                        key={deger}
                                        type="button"
                                        role="tab"
                                        aria-selected={durumFiltre === deger}
                                        className={`${styles.durumSekmeBtn} ${durumFiltre === deger ? styles.durumSekmeAktif : ''}`}
                                        onClick={() => setDurumFiltre(deger)}
                                    >
                                        {etiket}
                                    </button>
                                ))}
                            </div>
                        </div>

                        {filtreliIslemler.length ? (
                            <div className={styles.tabloSarmal}>
                                <table className={styles.kompaktTablo}>
                                    <thead>
                                        <tr>
                                            <th>Araç &amp; İşlem</th>
                                            <th>Plaka</th>
                                            <th>Müşteri</th>
                                            <th>Durum</th>
                                            <th className={styles.sagHucre}>Tutar</th>
                                        </tr>
                                    </thead>
                                    <tbody>
                                        {filtreliIslemler.map((islem) => (
                                            <tr key={islem.id}>
                                                <td>
                                                    <Link
                                                        to={`${kok}/araclar/${islem.arac_id}`}
                                                        className={styles.aracHucreLink}
                                                    >
                                                        <MarkaLogosu marka={islem.marka} boyut={34} />
                                                        <span className={styles.aracHucreMetin}>
                                                            <strong>
                                                                {islem.marka} {islem.model}
                                                            </strong>
                                                            <small>
                                                                {islem.aciklama ||
                                                                    islem.kategori ||
                                                                    'Servis işlemi'}
                                                            </small>
                                                        </span>
                                                    </Link>
                                                </td>
                                                <td>
                                                    <PlakaEtiketi plaka={islem.plaka} />
                                                </td>
                                                <td>
                                                    <span className={styles.tekSatirMusteri}>
                                                        <strong>{islem.musteri_adi || '—'}</strong>
                                                        {islem.musteri_telefon && (
                                                            <small>{islem.musteri_telefon}</small>
                                                        )}
                                                    </span>
                                                </td>
                                                <td>
                                                    <DurumEtiketi durum={islem.durum} />
                                                </td>
                                                <td className={styles.sagHucre}>
                                                    <Link
                                                        to={`${kok}/araclar/${islem.arac_id}`}
                                                        className={styles.tutarLink}
                                                    >
                                                        <strong>{formatTl(islem.tutar)}</strong>
                                                        <ChevronRight size={15} />
                                                    </Link>
                                                </td>
                                            </tr>
                                        ))}
                                    </tbody>
                                </table>
                            </div>
                        ) : (
                            <p className={styles.bosDurumMetin}>
                                Seçili filtre için bugün kayıtlı servis işlemi bulunmuyor.
                            </p>
                        )}
                    </section>

                    {/* SON 30 GÜN — GÜNLÜK HASILAT ANALİZİ */}
                    <section className={styles.kart}>
                        <div className={styles.kartBaslikBar}>
                            <h2 className={styles.kartBaslik}>Son 30 Gün — Günlük Hasılat Analizi</h2>
                            <Link to={`${kok}/gecmis`} className={styles.tumunuGor}>
                                Aylık Raporlar <ChevronRight size={15} />
                            </Link>
                        </div>

                        <div className={styles.grafikOzetSerit}>
                            <div>
                                <span>30 Günlük Tahsilat</span>
                                <strong>{formatTl(seriOzet.toplam)}</strong>
                            </div>
                            <div>
                                <span>Günlük Ortalama</span>
                                <strong>{formatTl(seriOzet.ortalama)}</strong>
                            </div>
                            <div>
                                <span>
                                    En Yüksek Gün
                                    {seriOzet.enYuksekGun ? ` (${seriOzet.enYuksekGun})` : ''}
                                </span>
                                <strong style={{ color: 'var(--s-mor)' }}>
                                    {formatTl(seriOzet.enYuksek)}
                                </strong>
                            </div>
                        </div>

                        <div style={{ width: '100%', height: 215 }}>
                            <ResponsiveContainer width="100%" height="100%">
                                <BarChart
                                    data={gunlukSeri}
                                    margin={{ top: 10, right: 12, left: 0, bottom: 0 }}
                                >
                                    <CartesianGrid
                                        strokeDasharray="3 3"
                                        vertical={false}
                                        stroke="#E6EAED"
                                    />
                                    <XAxis
                                        dataKey="etiket"
                                        tick={{ fontSize: 11, fill: '#64748B' }}
                                        axisLine={{ stroke: '#DDE2E5' }}
                                        tickLine={false}
                                        interval="preserveStartEnd"
                                    />
                                    <YAxis
                                        tick={{ fontSize: 11, fill: '#64748B' }}
                                        axisLine={false}
                                        tickLine={false}
                                        tickFormatter={(v) =>
                                            v >= 1000
                                                ? `${Math.round(Number(v) / 1000)}B ₺`
                                                : `${Number(v)} ₺`
                                        }
                                    />
                                    <Tooltip
                                        formatter={(deger) => [formatTl(deger), 'Günlük Hasılat']}
                                        contentStyle={{
                                            borderRadius: 8,
                                            border: '1px solid #DDE2E5',
                                            boxShadow: '0 8px 22px rgba(16, 35, 50, 0.12)',
                                            fontSize: 12.5,
                                        }}
                                    />
                                    {seriOzet.ortalama > 0 && (
                                        <ReferenceLine
                                            y={seriOzet.ortalama}
                                            stroke="#0D8589"
                                            strokeDasharray="4 3"
                                            strokeWidth={1.3}
                                        />
                                    )}
                                    <Bar dataKey="tutar" radius={[4, 4, 0, 0]} maxBarSize={22}>
                                        {gunlukSeri.map((entry, idx) => {
                                            const sonMu = idx === gunlukSeri.length - 1
                                            const ustundeMi =
                                                Number(entry.tutar || 0) >= seriOzet.ortalama
                                            return (
                                                <Cell
                                                    key={entry.etiket || idx}
                                                    fill={
                                                        sonMu
                                                            ? '#102332'
                                                            : ustundeMi
                                                              ? '#086B72'
                                                              : '#B8CBD2'
                                                    }
                                                />
                                            )
                                        })}
                                    </Bar>
                                </BarChart>
                            </ResponsiveContainer>
                        </div>
                    </section>
                </div>

                {/* SAĞ KOLON: AYLIK ÖZET (BRÜT KÂR ODAKLI) + HIZLI SERVİS ERİŞİMİ */}
                <aside className={styles.autoSagKolon}>
                    <section className={styles.kart}>
                        <div className={styles.kartBaslikBar}>
                            <h2 className={styles.kartBaslik}>Aylık Özet ({veri.ay_etiketi})</h2>
                            <span className={styles.altMetaBilgi}>
                                {aylik.islem_goren_arac ?? 0} Araç · {aylik.tamamlanan_islem ?? 0}{' '}
                                İşlem
                            </span>
                        </div>

                        <div className={styles.brutKarOdak}>
                            <div>
                                <span className={styles.brutKarEtiket}>Brüt Kâr</span>
                                <strong className={styles.brutKarTutar}>{formatTl(brutKar)}</strong>
                            </div>
                            <div className={styles.brutMarjKutu}>
                                <strong>%{brutMarj}</strong>
                                <small>Brüt Marj</small>
                            </div>
                        </div>

                        <div className={styles.finansGostergeBlok}>
                            <div>
                                <div className={styles.gostergeBaslik}>
                                    <span>Ciro Dağılımı (Maliyet / Brüt Kâr)</span>
                                    <span>{formatTl(ciro)}</span>
                                </div>
                                <div className={styles.gostergeIz}>
                                    <span
                                        style={{
                                            width: `${maliyetOran}%`,
                                            background: '#183847',
                                        }}
                                    />
                                    <span
                                        style={{
                                            width: `${karOran}%`,
                                            background: '#21834A',
                                        }}
                                    />
                                </div>
                            </div>

                            <div className={styles.gostergeAyirici}>
                                <div className={styles.gostergeBaslik}>
                                    <span>Tahsilat Performansı</span>
                                    <span>%{tahsilatYuzde} Tahsil</span>
                                </div>
                                <div className={styles.gostergeIz}>
                                    <span
                                        style={{
                                            width: `${tahsilatOran}%`,
                                            background: '#086B72',
                                        }}
                                    />
                                    <span
                                        style={{
                                            width: `${Math.max(0, 100 - tahsilatOran)}%`,
                                            background: '#B77928',
                                        }}
                                    />
                                </div>
                            </div>
                        </div>

                        <div className={styles.aylikOzetListe}>
                            <div className={styles.aylikOzetSatir}>
                                <span className={styles.aylikOzetSol}>
                                    <i className={styles.satirNokta} style={{ background: '#102332' }} />
                                    Toplam Ciro (Satış Tutarı)
                                </span>
                                <span className={styles.aylikOzetSag}>{formatTl(ciro)}</span>
                            </div>

                            <div className={styles.aylikOzetSatir}>
                                <span className={styles.aylikOzetSol}>
                                    <i className={styles.satirNokta} style={{ background: '#183847' }} />
                                    Toplam İşlem Maliyeti
                                </span>
                                <span className={styles.aylikOzetSag}>{formatTl(maliyet)}</span>
                            </div>

                            <div className={styles.aylikOzetSatir}>
                                <span className={styles.aylikOzetSol}>
                                    <i className={styles.satirNokta} style={{ background: '#086B72' }} />
                                    Tahsil Edilen Tutar
                                </span>
                                <span className={styles.aylikOzetSag}>{formatTl(tahsilat)}</span>
                            </div>

                            <div className={styles.aylikOzetSatir} style={{ borderBottom: 0 }}>
                                <span className={styles.aylikOzetSol}>
                                    <i className={styles.satirNokta} style={{ background: '#B77928' }} />
                                    Kalan Alacak
                                </span>
                                <span className={styles.aylikOzetSag} style={{ color: '#B77928' }}>
                                    {formatTl(kalanAlacak)}
                                </span>
                            </div>
                        </div>
                    </section>

                    <section className={styles.kart}>
                        <div className={styles.kartBaslikBar}>
                            <h2 className={styles.kartBaslik}>Hızlı Servis Erişimi</h2>
                        </div>
                        <div className={styles.hizliErisimGrid}>
                            <Link to={`${kok}/arac-tani`} className={styles.hizliErisimBtn}>
                                <Camera size={16} />
                                <span>Araç Tanı</span>
                            </Link>
                            <Link to={`${kok}/yeni-bakim`} className={styles.hizliErisimBtn}>
                                <Wrench size={16} />
                                <span>Yeni Bakım</span>
                            </Link>
                            <Link to={`${kok}/musteri-araclari`} className={styles.hizliErisimBtn}>
                                <CarFront size={16} />
                                <span>Müşteri Araçları</span>
                            </Link>
                            <Link to={`${kok}/gecmis`} className={styles.hizliErisimBtn}>
                                <BarChart3 size={16} />
                                <span>Aylık Raporlar</span>
                            </Link>
                        </div>
                    </section>
                </aside>
            </div>
        </>
    )
}
