import { useRef, useState } from 'react'
import { useMutation } from '@tanstack/react-query'
import { platformYaz } from '../../servisler/servisPlatformu'
import { Hata } from './PlatformBilesenleri'
import styles from './Platform.module.css'

const islemler = [
    'Motor yağı değişimi', 'Yağ filtresi değişimi', 'Hava filtresi değişimi', 'Polen filtresi değişimi',
    'Yakıt filtresi değişimi', 'Fren balatası değişimi', 'Fren hidroliği kontrolü/değişimi', 'Lastik değişimi',
    'Akü değişimi', 'Triger bakımı', 'Periyodik bakım', 'Arıza tespiti', 'Genel kontrol', 'Diğer işlem',
]
const hedefTurleri = ['Periyodik bakım', 'Triger bakımı', 'Motor yağı değişimi', 'Fren bakımı', 'Lastik bakımı']
const tarihTr = () => new Intl.DateTimeFormat('sv-SE', { timeZone: 'Europe/Istanbul' }).format(new Date())
const sayi = (deger) => deger === '' ? null : Number(deger)

function istekKimligi() {
    if (crypto.randomUUID) return crypto.randomUUID()
    const baytlar = crypto.getRandomValues(new Uint8Array(16))
    baytlar[6] = (baytlar[6] & 15) | 64
    baytlar[8] = (baytlar[8] & 63) | 128
    const hex = Array.from(baytlar, (bayt) => bayt.toString(16).padStart(2, '0')).join('')
    return [hex.slice(0, 8), hex.slice(8, 12), hex.slice(12, 16), hex.slice(16, 20), hex.slice(20)].join('-')
}

export default function IsEmriFormu({ yol, km, kaydedildi }) {
    const [hedefler, setHedefler] = useState([])
    const [mesaj, setMesaj] = useState('')
    const istek = useRef(null)
    const kaydet = useMutation({
        mutationFn: (girdi) => platformYaz('post', yol, girdi),
        onSuccess: () => {
            istek.current = null
            setHedefler([])
            setMesaj('Servis kaydı kaydedildi.')
            kaydedildi()
        },
    })

    function gonder(olay) {
        olay.preventDefault()
        const formElemani = olay.currentTarget
        const form = new FormData(formElemani)
        setMesaj('')
        const secilen = form.getAll('islemler')
        if (!secilen.length) {
            setMesaj('En az bir işlem seçin.')
            return
        }
        const veri = {
            tarih: form.get('tarih'), km: Number(form.get('km')), kategori: form.get('kategori'), islemler: secilen,
            aciklama: form.get('aciklama') || null, parcalar: form.get('parcalar') || null, malzemeler: form.get('malzemeler') || null,
            iscilik: form.get('iscilik') || null, tutar: form.get('tutar') || null, durum: form.get('durum'),
            hedefler: hedefler.map((tur) => ({
                tur, aralik_km: sayi(form.get(`${tur}-aralik`)), hedef_km: sayi(form.get(`${tur}-km`)),
                hedef_tarih: form.get(`${tur}-tarih`) || null,
            })),
        }
        const ozet = JSON.stringify(veri)
        if (istek.current?.ozet !== ozet) istek.current = { ozet, id: istekKimligi() }
        kaydet.mutate({ istek_id: istek.current.id, ...veri }, { onSuccess: () => formElemani.reset() })
    }

    return <form className={styles.form} onSubmit={gonder}>
        <div className={styles.alanlar}>
            <label>İşlem tarihi<input type="date" name="tarih" defaultValue={tarihTr()} max={tarihTr()} required /></label>
            <label>İşlem kilometresi<input type="number" name="km" min={0} max={5000000} defaultValue={km ?? ''} required /></label>
            <label>Kategori<select name="kategori"><option>Bakım</option><option>Onarım</option><option>Kontrol</option></select></label>
            <label>Durum<select name="durum"><option value="tamamlandi">Tamamlandı</option><option value="devam">Devam ediyor</option></select></label>
        </div>
        <fieldset className={styles.secenekler}>
            <legend>Yapılan işlemler</legend>
            <div className={styles.alanlar}>{islemler.map((islem) => <label key={islem} className={styles.onayKutusu}>
                <input type="checkbox" name="islemler" value={islem} />{islem}
            </label>)}</div>
        </fieldset>
        <label>Açıklama<textarea name="aciklama" maxLength={3000} /></label>
        <div className={styles.alanlar}>
            <label>Değiştirilen parçalar<input name="parcalar" maxLength={1500} /></label>
            <label>Kullanılan malzemeler<input name="malzemeler" maxLength={1500} /></label>
            <label>İşçilik<input name="iscilik" maxLength={1500} /></label>
            <label>Maliyet (₺)<input name="tutar" type="number" min={0} max={99999999.99} step="0.01" /></label>
        </div>
        <details>
            <summary>Sonraki bakım hedefleri</summary>
            <div className={styles.yigin}>
                <p className={styles.silik}>Periyodik bakım için özel hedef seçilmezse sonraki bakım 10.000 km sonrasına planlanır.</p>
                <label>Bakım türü ekle
                    <select value="" onChange={(e) => setHedefler([...hedefler, e.target.value])}>
                        <option value="" disabled>Bakım türü seçin</option>
                        {hedefTurleri.filter((tur) => !hedefler.includes(tur)).map((tur) => <option key={tur}>{tur}</option>)}
                    </select>
                </label>
                {hedefler.map((tur) => <fieldset key={tur} className={styles.secenekler}>
                    <legend>{tur}</legend>
                    <div className={styles.alanlar}>
                        <label>Bakım aralığı (km)<input name={`${tur}-aralik`} type="number" min={1} max={500000} /></label>
                        <label>veya hedef kilometre<input name={`${tur}-km`} type="number" min={1} max={5000000} /></label>
                        <label>Hedef tarih<input name={`${tur}-tarih`} type="date" /></label>
                        <button type="button" className={styles.baglanti} onClick={() => setHedefler(hedefler.filter((diger) => diger !== tur))}>Hedefi kaldır</button>
                    </div>
                </fieldset>)}
            </div>
        </details>
        <button className={styles.birincil} disabled={kaydet.isPending}>{kaydet.isPending ? 'Kaydediliyor…' : 'Servis kaydını kaydet'}</button>
        <Hata hata={kaydet.error} />
        {mesaj && <p className={styles.bildirim} role="status">{mesaj}</p>}
    </form>
}
