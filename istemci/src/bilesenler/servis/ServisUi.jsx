import MarkaLogosu from '../MarkaLogosu'
import styles from './ServisLayout.module.css'

export const tlBicim = new Intl.NumberFormat('tr-TR', {
    minimumFractionDigits: 2,
    maximumFractionDigits: 2,
})

export function formatTl(deger) {
    const sayi = Number(deger || 0)
    return `₺${tlBicim.format(sayi)}`
}

export function plakaBicimlendir(plaka) {
    if (!plaka) return ''
    const temiz = String(plaka).replace(/\s+/g, '').toUpperCase()
    const eslesme = temiz.match(/^(\d{2})([A-Z]{1,3})(\d{2,5})$/)
    return eslesme ? `${eslesme[1]} ${eslesme[2]} ${eslesme[3]}` : plaka
}

export function PlakaEtiketi({ plaka, sade = false }) {
    const metin = plakaBicimlendir(plaka)
    if (sade) {
        return <span className={styles.plakaSade}>{metin}</span>
    }
    return (
        <span className={styles.plakaRozet}>
            <span className={styles.plakaTr}>TR</span>
            <span className={styles.plakaMetin}>{metin}</span>
        </span>
    )
}

const DURUM_HARITASI = {
    tamamlandi: { etiket: 'Tamamlandı', sinif: 'durumYesil' },
    devam: { etiket: 'Devam Ediyor', sinif: 'durumMavi' },
    bekliyor: { etiket: 'Bekliyor', sinif: 'durumTuruncu' },
    aktif: { etiket: 'Aktif', sinif: 'durumYesil' },
    serviste: { etiket: 'Serviste', sinif: 'durumMavi' },
}

export function DurumEtiketi({ durum }) {
    const bilgi = DURUM_HARITASI[durum] || { etiket: durum || 'Belirsiz', sinif: 'durumGri' }
    return (
        <span className={`${styles.durumPill} ${styles[bilgi.sinif]}`}>
            <i className={styles.durumNokta} aria-hidden="true" />
            <span>{bilgi.etiket}</span>
        </span>
    )
}

export function SayfalamaBar({ toplamMetni, toplam, atlama, limit, setAtlama, setLimit }) {
    const toplamSayfa = Math.max(1, Math.ceil((toplam || 0) / limit))
    const aktifSayfa = Math.floor(atlama / limit) + 1
    const sayfalar = []
    for (let i = 1; i <= Math.min(6, toplamSayfa); i += 1) {
        sayfalar.push(i)
    }

    return (
        <div className={styles.sayfalamaBar}>
            <div className={styles.sayfalamaBilgi}>{toplamMetni}</div>
            <div className={styles.sayfalamaSag}>
                {setLimit && (
                    <label className={styles.sayfaBasina}>
                        <span>Sayfa başına</span>
                        <select
                            value={limit}
                            onChange={(e) => {
                                setLimit(Number(e.target.value))
                                setAtlama(0)
                            }}
                        >
                            <option value={10}>10</option>
                            <option value={20}>20</option>
                            <option value={50}>50</option>
                        </select>
                    </label>
                )}
                <div className={styles.sayfaButonlari}>
                    <button
                        type="button"
                        disabled={aktifSayfa <= 1}
                        onClick={() => setAtlama(Math.max(0, (aktifSayfa - 2) * limit))}
                        aria-label="Önceki sayfa"
                    >
                        ‹
                    </button>
                    {sayfalar.map((s) => (
                        <button
                            key={s}
                            type="button"
                            className={s === aktifSayfa ? styles.aktifSayfaBtn : ''}
                            onClick={() => setAtlama((s - 1) * limit)}
                        >
                            {s}
                        </button>
                    ))}
                    <button
                        type="button"
                        disabled={aktifSayfa >= toplamSayfa}
                        onClick={() => setAtlama(aktifSayfa * limit)}
                        aria-label="Sonraki sayfa"
                    >
                        ›
                    </button>
                </div>
            </div>
        </div>
    )
}

export { MarkaLogosu }
