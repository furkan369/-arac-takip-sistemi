import { Fuel, Receipt, Wrench } from 'lucide-react'
import { para, yerelTarih } from '../servisler/filo'
import styles from '../sayfalar/AracDetay.module.css'

const ikonlar = { bakim: Wrench, harcama: Receipt, yakit: Fuel }
export default function KayitListesi({ tur, kayitlar }) {
    const Ikon = ikonlar[tur]
    if (!kayitlar?.length) return <p className={styles.empty}>Henüz kayıt bulunmuyor.</p>
    return (
        <ol className={styles.list}>
            {kayitlar.map((k) => (
                <li key={(k.kaynak || 'bireysel') + k.id}>
                    <span className={styles.rowIcon}>
                        <Ikon size={20} />
                    </span>
                    <div className={styles.description}>
                        <strong>{k.bakim_turu || k.kategori || k.yakit_turu}</strong>
                        <small>
                            {tur === 'yakit'
                                ? [k.litre + ' L', k.istasyon].filter(Boolean).join(' · ')
                                : k.aciklama}
                        </small>
                    </div>
                    <div className={styles.amount}>
                        <strong>
                            {tur === 'yakit'
                                ? para.format(k.toplam_tutar ?? k.litre * k.fiyat)
                                : k.tutar != null
                                  ? para.format(k.tutar)
                                  : '—'}
                        </strong>
                        <small>{yerelTarih(k.tarih)}</small>
                    </div>
                </li>
            ))}
        </ol>
    )
}
