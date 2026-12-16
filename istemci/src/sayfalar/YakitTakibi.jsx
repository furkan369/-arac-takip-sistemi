import { useEffect, useState } from 'react'
import { useQuery, useQueryClient } from '@tanstack/react-query'
import { useSearchParams } from 'react-router-dom'
import { Fuel } from 'lucide-react'
import { aracListesi } from '../servisler/filo'
import { Hata, Yukleniyor } from '../bilesenler/platform/PlatformBilesenleri'
import { platformGetir } from '../servisler/servisPlatformu'
import YakitAnalizi from '../bilesenler/yakit/YakitAnalizi'
import YakitFisFormu from '../bilesenler/yakit/YakitFisFormu'
import YakitGecmisi from '../bilesenler/yakit/YakitGecmisi'
import YakitEkleFormu from '../bilesenler/yakit/YakitEkleFormu'
import styles from '../bilesenler/yakit/Yakit.module.css'

const sekmeler = [
    ['ekle', 'Yakıt Ekle'],
    ['analiz', 'Yakıt Analizi'],
    ['gecmis', 'Yakıt Geçmişi'],
]

export default function YakitTakibi() {
    const [params, setParams] = useSearchParams()
    const [manuel, setManuel] = useState(null)
    const [mesaj, setMesaj] = useState('')
    const cache = useQueryClient()
    const sekme = sekmeler.some(([s]) => s === params.get('sekme')) ? params.get('sekme') : 'ekle'
    const araclar = useQuery(aracListesi)
    const sahipAraclari = useQuery({
        queryKey: ['platform', '/aracim', 'yakit-araclari'],
        enabled: sekme === 'ekle',
        queryFn: async () => {
            const sonuc = []
            for (let atlama = 0; ; atlama += 30) {
                const sayfa = await platformGetir('/aracim/araclar', { atlama })
                sonuc.push(...sayfa)
                if (sayfa.length < 30) return sonuc
            }
        },
    })
    const liste = araclar.data || []
    const secilen = liste.find((a) => String(a.id) === params.get('arac'))
    const aracId = secilen?.id || liste[0]?.id

    useEffect(() => {
        window.scrollTo(0, 0)
    }, [sekme])

    function gec(yeni, arac = aracId) {
        const girdi = new URLSearchParams({ sekme: yeni })
        if (arac) girdi.set('arac', arac)
        setParams(girdi)
    }
    function kaydedildi(kayit) {
        cache.invalidateQueries({ queryKey: ['yakit-ozeti'] })
        cache.invalidateQueries({ queryKey: ['yakit-gecmisi'] })
        cache.invalidateQueries({ queryKey: ['filo-ozeti'] })
        cache.invalidateQueries({ queryKey: ['araclar'] })
        cache.invalidateQueries({ queryKey: ['arac', String(kayit.arac_id)] })
        cache.invalidateQueries({ queryKey: ['platform', '/aracim'] })
        const duzenleme = !!manuel?.kayit
        setMesaj(
            duzenleme
                ? 'Yakıt kaydı güncellendi.'
                : kayit.tekrar
                  ? 'Fişin kayıtlı işlemi açıldı.'
                  : 'Yakıt kaydı eklendi.',
        )
        setManuel(null)
        gec(duzenleme ? 'gecmis' : 'analiz', kayit.arac_id)
    }

    return (
        <div className={styles.sayfa}>
            <header>
                <h1>
                    <Fuel size={27} /> Yakıt Takibi
                </h1>
            </header>
            <nav className={styles.sekmeler} aria-label="Yakıt takibi bölümleri">
                {sekmeler.map(([id, ad]) => (
                    <button
                        key={id}
                        type="button"
                        aria-current={sekme === id ? 'page' : undefined}
                        onClick={() => {
                            setMesaj('')
                            gec(id, id === 'ekle' ? secilen?.id : aracId)
                        }}
                    >
                        {ad}
                    </button>
                ))}
            </nav>
            {mesaj && (
                <p role="status" className={styles.bilgi}>
                    {mesaj}
                </p>
            )}
            <Hata hata={araclar.error || (sekme === 'ekle' && sahipAraclari.error)} />
            {sekme === 'ekle' ? (
                sahipAraclari.isPending ? (
                    <Yukleniyor />
                ) : (
                    <YakitFisFormu
                        araclar={sahipAraclari.data || []}
                        aracId={
                            sahipAraclari.data?.some((a) => a.id === secilen?.id) ? secilen.id : undefined
                        }
                        manuelAc={() => setManuel({})}
                        kaydedildi={kaydedildi}
                    />
                )
            ) : (
                <>
                    <label className={styles.aracSec}>
                        Araç
                        <select
                            value={aracId || ''}
                            onChange={(e) => {
                                setMesaj('')
                                gec(sekme, e.target.value)
                            }}
                        >
                            {!liste.length && <option value="">Araç bulunmuyor</option>}
                            {liste.map((a) => (
                                <option key={a.id} value={a.id}>
                                    {a.plaka} · {a.marka} {a.model}
                                </option>
                            ))}
                        </select>
                    </label>
                    {aracId ? (
                        sekme === 'analiz' ? (
                            <YakitAnalizi key={aracId} aracId={aracId} />
                        ) : (
                            <YakitGecmisi
                                key={aracId}
                                aracId={aracId}
                                vurgulu={params.get('kayit')}
                                duzenle={(kayit) => setManuel({ kayit })}
                            />
                        )
                    ) : araclar.isPending ? (
                        <Yukleniyor />
                    ) : (
                        <p className={styles.kart}>Yakıt işlemleri için önce bir araç ekleyin.</p>
                    )}
                </>
            )}
            {manuel && (
                <YakitEkleFormu
                    aracId={aracId}
                    duzenlenecek={manuel.kayit}
                    kapat={() => setManuel(null)}
                    onSuccess={kaydedildi}
                />
            )}
        </div>
    )
}
