import { Link, useParams, useSearchParams } from 'react-router-dom'
import { useQuery } from '@tanstack/react-query'
import { ArrowLeft, Coins, Gauge, MoreVertical, Wrench } from 'lucide-react'
import { aracServisi } from '../servisler/api'
import { kayitTurleri, para, yerelTarih } from '../servisler/filo'
import FiloOzetKarti from '../bilesenler/FiloOzetKarti'
import KayitListesi from '../bilesenler/KayitListesi'
import Yukleyici from '../bilesenler/Yukleyici'
import styles from './AracDetay.module.css'

export default function AracDetay() {
    const { id } = useParams()
    const [params, setParams] = useSearchParams()
    const sekme = params.get('sekme') || 'bakim'
    const {
        data: arac,
        isPending,
        error,
    } = useQuery({ queryKey: ['arac', id], queryFn: () => aracServisi.detayGetir(id) })
    if (isPending) return <Yukleyici />
    if (error)
        return (
            <p role="alert">
                {error.message} <Link to="/araclar">Araçlara dön</Link>
            </p>
        )
    const bakim = arac.bakimlar.reduce((t, k) => t + Number(k.tutar || 0), 0)
    const harcama = arac.harcamalar.reduce((t, k) => t + Number(k.tutar), 0)
    const yakit = arac.yakitlar.reduce((t, k) => t + Number(k.toplam_tutar ?? k.litre * k.fiyat), 0)
    const tur = kayitTurleri[sekme]
    return (
        <div className={styles.detail}>
            <header className={styles.header}>
                <Link to="/araclar" aria-label="Araçlara dön" className={styles.back}>
                    <ArrowLeft size={20} />
                </Link>
                <div className={styles.title}>
                    <div>
                        <span>{arac.plaka}</span>
                        <h1>
                            {arac.marka} {arac.model}
                        </h1>
                    </div>
                    <p>
                        {[arac.yil && arac.yil + ' Model', arac.renk, arac.yakit_turu]
                            .filter(Boolean)
                            .join(' • ')}
                    </p>
                </div>
                <details
                    className={styles.menu}
                    onBlur={(e) => {
                        if (!e.currentTarget.contains(e.relatedTarget)) e.currentTarget.open = false
                    }}
                    onKeyDown={(e) => {
                        if (e.key === 'Escape') e.currentTarget.open = false
                    }}
                >
                    <summary aria-label="Araç işlemleri">
                        <MoreVertical size={19} />
                    </summary>
                    <div>
                        {Object.entries(kayitTurleri).map(([t, k]) => (
                            <Link key={t} to={k.yol + '?arac=' + id + '&ekle=' + t}>
                                {k.ekle}
                            </Link>
                        ))}
                    </div>
                </details>
            </header>
            <div className={styles.kpis}>
                <FiloOzetKarti
                    sade
                    ikon={Gauge}
                    baslik="Güncel KM"
                    deger={arac.km != null ? arac.km.toLocaleString('tr-TR') + ' km' : '—'}
                />
                <FiloOzetKarti
                    sade
                    ikon={Coins}
                    renk="pembe"
                    baslik="Toplam Masraf"
                    deger={para.format(bakim + harcama + yakit)}
                />
                <FiloOzetKarti
                    sade
                    ikon={Wrench}
                    renk="mint"
                    baslik="Son Bakım"
                    deger={yerelTarih(arac.bakimlar[0]?.tarih)}
                />
            </div>
            <section className={styles.panel}>
                <nav className={styles.tabs} aria-label="Araç detay bölümleri">
                    {['genel', ...Object.keys(kayitTurleri)].map((t) => (
                        <button
                            key={t}
                            aria-current={sekme === t ? 'page' : undefined}
                            onClick={() => setParams({ sekme: t })}
                        >
                            {t === 'genel'
                                ? 'Genel Bakış'
                                : kayitTurleri[t].baslik + ' (' + arac[kayitTurleri[t].alan].length + ')'}
                        </button>
                    ))}
                </nav>
                {tur ? (
                    <KayitListesi tur={sekme} kayitlar={arac[tur.alan]} />
                ) : (
                    <dl className={styles.summary}>
                        {[
                            ['Bakım', bakim],
                            ['Harcamalar', harcama],
                            ['Yakıt', yakit],
                        ].map(([ad, tutar]) => (
                            <div key={ad}>
                                <dt>{ad}</dt>
                                <dd>{para.format(tutar)}</dd>
                            </div>
                        ))}
                    </dl>
                )}
            </section>
        </div>
    )
}
