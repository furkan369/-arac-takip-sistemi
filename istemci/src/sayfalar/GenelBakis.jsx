import { lazy, Suspense, useState } from 'react'
import { useQuery } from '@tanstack/react-query'
import { Link, useSearchParams } from 'react-router-dom'
import { CarFront, Coins, Fuel, Plus, Receipt, TrendingUp, Wrench } from 'lucide-react'
import api, { aracServisi } from '../servisler/api'
import { aracListesi, kayitTurleri, para } from '../servisler/filo'
import AracKarti from '../bilesenler/AracKarti'
import FiloOzetKarti from '../bilesenler/FiloOzetKarti'
import KayitListesi from '../bilesenler/KayitListesi'
import AracEkleFormu from '../bilesenler/araclar/AracEkleFormu'
import BakimEkleFormu from '../bilesenler/bakimlar/BakimEkleFormu'
import HarcamaEkleFormu from '../bilesenler/harcamalar/HarcamaEkleFormu'
import Skeleton from '../bilesenler/Skeleton'
import styles from './GenelBakis.module.css'

const FiloRaporlari = lazy(() => import('../bilesenler/FiloRaporlari'))

const ikonlar = { yakit: Fuel, harcama: Receipt, bakim: Wrench }
export default function GenelBakis({ sayfa = 'genel' }) {
    const [params, setParams] = useSearchParams()
    const [mesaj, setMesaj] = useState('')
    const araclar = useQuery(aracListesi)
    const liste = araclar.data || []
    const ozet = useQuery({
        queryKey: ['filo-ozeti'],
        queryFn: async () => (await api.get('/istatistikler/filo-ozeti')).data,
        enabled: sayfa === 'genel',
    })
    const kayit = kayitTurleri[sayfa]
    const aracId = liste.find((a) => String(a.id) === params.get('arac'))?.id || liste[0]?.id
    const detay = useQuery({
        queryKey: ['arac', String(aracId)],
        queryFn: () => aracServisi.detayGetir(aracId),
        enabled: !!kayit && !!aracId,
    })
    const modal = params.get('ekle')
    function param(ad, deger) {
        const yeni = new URLSearchParams(params)
        if (deger) yeni.set(ad, deger)
        else yeni.delete(ad)
        setParams(yeni, { replace: true })
    }
    const kapat = () => param('ekle', null)
    function kaydedildi() {
        setMesaj('Kayıt eklendi.')
    }
    function hizli(tur) {
        const Ikon = ikonlar[tur]
        if (tur === 'yakit') return <Link key={tur} className="btn btn-outline" to="/yakit"><Fuel size={17} /> Yakıt Ekle</Link>
        return (
            <button
                key={tur}
                className="btn btn-outline"
                onClick={() => {
                    setMesaj('')
                    param('ekle', tur)
                }}
            >
                <Ikon size={17} />
                {kayitTurleri[tur].ekle}
            </button>
        )
    }
    const baslik = kayit?.baslik || { genel: 'Genel Bakış', araclar: 'Araçlar', raporlar: 'Raporlar' }[sayfa]
    return (
        <div className={styles.dashboard}>
            <header className={styles.header}>
                <div>
                    <h1>{baslik}</h1>
                    {sayfa === 'genel' && <p>Araç takip sisteminize hoş geldiniz.</p>}
                </div>
                <div className={styles.actions}>
                    {sayfa === 'genel' ? ['yakit', 'harcama', 'bakim'].map(hizli) : kayit && hizli(sayfa)}
                </div>
            </header>
            {mesaj && (
                <p className={styles.success} role="status">
                    {mesaj}
                </p>
            )}
            {araclar.isError && <p role="alert">{araclar.error.message}</p>}
            {sayfa === 'genel' && (
                <>
                    <div className={styles.statsGrid}>
                        <FiloOzetKarti
                            ikon={CarFront}
                            baslik="Toplam Araç"
                            deger={araclar.data ? liste.length : '—'}
                        />
                        <FiloOzetKarti
                            ikon={TrendingUp}
                            renk="mint"
                            baslik="Aktif Araç"
                            deger={araclar.data ? liste.filter((a) => a.aktif_mi).length : '—'}
                        />
                        <FiloOzetKarti
                            ikon={Wrench}
                            baslik="Toplam Bakım"
                            deger={ozet.data?.bakim_sayisi ?? '—'}
                        />
                        <FiloOzetKarti
                            ikon={Coins}
                            renk="seftali"
                            baslik="Toplam Harcama"
                            deger={ozet.data ? para.format(ozet.data.toplam_harcama) : '—'}
                        />
                    </div>
                    {ozet.isError && <p role="alert">{ozet.error.message}</p>}
                </>
            )}
            {['genel', 'araclar'].includes(sayfa) && (
                <section>
                    <div className={styles.sectionHeader}>
                        <h2>Araçlarınız</h2>
                        <button className="btn btn-birincil" onClick={() => param('ekle', 'arac')}>
                            <Plus size={17} /> Yeni Araç Ekle
                        </button>
                    </div>
                    {araclar.isPending ? (
                        <Skeleton height="160px" />
                    ) : liste.length ? (
                        <div className={styles.aracGrid}>
                            {liste.map((a) => (
                                <AracKarti key={a.id} arac={a} />
                            ))}
                        </div>
                    ) : (
                        !araclar.isError && (
                            <p className={styles.empty}>
                                <CarFront />
                                Henüz araç eklenmemiş.
                            </p>
                        )
                    )}
                </section>
            )}
            {kayit && (
                <section className={styles.panel}>
                    <label className={styles.selector}>
                        Araç
                        <select value={aracId || ''} onChange={(e) => param('arac', e.target.value)}>
                            {!liste.length && <option value="">Araç bulunmuyor</option>}
                            {liste.map((a) => (
                                <option key={a.id} value={a.id}>
                                    {a.plaka} · {a.marka} {a.model}
                                </option>
                            ))}
                        </select>
                    </label>
                    {detay.isFetching && !detay.data ? (
                        <Skeleton height="95px" />
                    ) : detay.isError ? (
                        <p role="alert">{detay.error.message}</p>
                    ) : (
                        <KayitListesi tur={sayfa} kayitlar={detay.data?.[kayit.alan]} />
                    )}
                </section>
            )}
            {sayfa === 'raporlar' &&
                (liste.length ? (
                    <Suspense fallback={<Skeleton height="180px" />}>
                        <FiloRaporlari aracId={aracId} />
                    </Suspense>
                ) : (
                    !araclar.isPending && <p className={styles.empty}>Raporlar için araç kaydı gerekiyor.</p>
                ))}
            {modal === 'arac' && <AracEkleFormu acik kapat={kapat} onSuccess={kaydedildi} />}
            {modal === 'bakim' && (
                <BakimEkleFormu
                    acik
                    kapat={kapat}
                    onSuccess={kaydedildi}
                    aracId={kayit ? aracId : undefined}
                />
            )}
            {modal === 'harcama' && (
                <HarcamaEkleFormu
                    kapat={kapat}
                    onSuccess={kaydedildi}
                    aracId={kayit ? aracId : undefined}
                />
            )}
        </div>
    )
}
