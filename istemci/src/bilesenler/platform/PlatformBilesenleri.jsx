import { useEffect, useRef, useState } from 'react'
import { useQuery } from '@tanstack/react-query'
import { AlertCircle, CarFront, Download, LoaderCircle } from 'lucide-react'
import { hataMetni, platformDosya } from '../../servisler/servisPlatformu'
import styles from './Platform.module.css'

const durumAdlari = {
    yaklasiyor: 'Bakım yaklaşıyor', geldi: 'Bakım zamanı geldi', gecikti: 'Bakım gecikti',
    planlandi: 'Planlandı', km_bekleniyor: 'Kilometre bekleniyor',
    devam: 'Devam ediyor', tamamlandi: 'Tamamlandı', iptal: 'İptal edildi',
}

export function Plaka({ deger }) {
    const parcalar = deger?.match(/^(\d{2})([A-Z]+)(\d+)$/)
    return <span className={styles.plaka}><span aria-hidden="true">TR</span>{parcalar ? parcalar.slice(1).join(' ') : deger}</span>
}

export function Hata({ hata }) {
    return hata && <p className={styles.hata} role="alert"><AlertCircle size={18} />{hataMetni(hata)}</p>
}

export function Yukleniyor() {
    return <p className={styles.yukleniyor} role="status"><LoaderCircle size={18} /> Yükleniyor…</p>
}

export function DosyaGorseli({ yol, aciklama }) {
    const { data, isError } = useQuery({
        queryKey: ['platform', 'dosya', yol],
        queryFn: ({ signal }) => platformDosya(yol, signal),
        retry: false,
        gcTime: 0,
    })
    return data ? <GorselOnizleme dosya={data} aciklama={aciklama} /> : (
        <div className={styles.fotoYeri} role="img" aria-label={isError ? 'Fotoğraf açılamadı' : 'Fotoğraf yükleniyor'}>
            <CarFront size={40} />
        </div>
    )
}

export function GorselOnizleme({ dosya, aciklama }) {
    const resim = useRef(null)
    useEffect(() => {
        const nesneUrl = URL.createObjectURL(dosya)
        resim.current.src = nesneUrl
        return () => URL.revokeObjectURL(nesneUrl)
    }, [dosya])
    return <img ref={resim} alt={aciklama} className={styles.fotograf} />
}

export function Durum({ deger }) {
    return <span className={styles.durum} data-durum={deger}>{durumAdlari[deger] || deger}</span>
}

export function BakimPlanlari({ planlar }) {
    return <section className={styles.kart}>
        <h2>Yaklaşan bakımlar</h2>
        {planlar.length ? <ul className={styles.planlar}>{planlar.map((plan) => (
            <li key={plan.id}>
                <div><strong>{plan.tur}</strong><p>{[
                    plan.hedef_km != null && `${plan.hedef_km.toLocaleString('tr-TR')} km`,
                    plan.hedef_tarih,
                    plan.kalan_km > 0 && `${plan.kalan_km.toLocaleString('tr-TR')} km kaldı`,
                    plan.kalan_gun > 0 && `${plan.kalan_gun} gün kaldı`,
                ].filter(Boolean).join(' · ')}</p></div>
                <Durum deger={plan.durum} />
            </li>
        ))}</ul> : <p className={styles.silik}>Henüz planlanmış bakım yok.</p>}
    </section>
}

export function DosyaIndir({ yol, tur }) {
    const [hata, setHata] = useState(null)
    const [yukleniyor, setYukleniyor] = useState(false)
    async function indir() {
        setYukleniyor(true)
        setHata(null)
        try {
            const dosya = await platformDosya(yol)
            const url = URL.createObjectURL(dosya)
            const bag = document.createElement('a')
            bag.href = url
            bag.download = tur === 'belge' ? 'servis-belgesi.pdf' : 'servis-fotografi.jpg'
            bag.click()
            setTimeout(() => URL.revokeObjectURL(url), 1000)
        } catch (hata) {
            setHata(hata)
        } finally {
            setYukleniyor(false)
        }
    }
    return <div>
        <button type="button" className={styles.ikincil} disabled={yukleniyor} onClick={indir}>
            <Download size={16} /> {tur === 'belge' ? 'Belgeyi indir' : 'Fotoğrafı indir'}
        </button>
        <Hata hata={hata} />
    </div>
}

export function IslemListesi({ kayitlar, dosyaKoku, islemler }) {
    if (!kayitlar.length) return <p className={styles.silik}>Henüz bakım kaydı yok.</p>
    return <ol className={styles.gecmis}>
        {kayitlar.map((kayit) => <li key={`${kayit.kaynak || 'servis'}-${kayit.id}`}>
            <div className={styles.satir}>
                <strong>{kayit.kategori}</strong>
                {kayit.durum && <Durum deger={kayit.durum} />}
            </div>
            <p className={styles.silik}>{kayit.tarih} · {kayit.km?.toLocaleString('tr-TR')} km
                {kayit.servis && ` · ${kayit.servis}`} {kayit.usta && ` · ${kayit.usta}`}</p>
            <p>{kayit.islemler.join(', ')}</p>
            {kayit.aciklama && <p>{kayit.aciklama}</p>}
            {(kayit.parcalar || kayit.malzemeler || kayit.iscilik || kayit.tutar != null) && <dl className={styles.ayrinti}>
                {kayit.parcalar && <div><dt>Parçalar</dt><dd>{kayit.parcalar}</dd></div>}
                {kayit.malzemeler && <div><dt>Malzemeler</dt><dd>{kayit.malzemeler}</dd></div>}
                {kayit.iscilik && <div><dt>İşçilik</dt><dd>{kayit.iscilik}</dd></div>}
                {kayit.tutar != null && <div><dt>Maliyet</dt><dd>{Number(kayit.tutar).toLocaleString('tr-TR', { style: 'currency', currency: 'TRY' })}</dd></div>}
            </dl>}
            {kayit.sonraki_bakim_km != null && <p>Sonraki bakım {kayit.sonraki_bakim_km.toLocaleString('tr-TR')} km</p>}
            {kayit.sonraki_bakim_tarih && <p>Önerilen tarih {kayit.sonraki_bakim_tarih}</p>}
            {kayit.dosyalar.length > 0 && <div className={styles.butonlar}>
                {kayit.dosyalar.map((dosya) => <DosyaIndir key={dosya.id} yol={`${dosyaKoku}/${dosya.id}`} tur={dosya.tur} />)}
            </div>}
            {islemler?.(kayit)}
        </li>)}
    </ol>
}

export function Sayfala({ baslangic, uzunluk, degistir, limit = 30 }) {
    if (baslangic === 0 && uzunluk < limit) return null
    return <nav className={styles.butonlar} aria-label="Sayfalama">
        <button type="button" className={styles.ikincil} disabled={baslangic === 0} onClick={() => degistir(baslangic - limit)}>Önceki</button>
        <span>Sayfa {baslangic / limit + 1}</span>
        <button type="button" className={styles.ikincil} disabled={uzunluk < limit} onClick={() => degistir(baslangic + limit)}>Sonraki</button>
    </nav>
}
