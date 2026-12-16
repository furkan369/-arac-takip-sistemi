import { useEffect, useRef, useState } from 'react'
import { useMutation, useQuery } from '@tanstack/react-query'
import { X } from 'lucide-react'
import { aracListesi, para } from '../../servisler/filo'
import { yakitServisi } from '../../servisler/api'
import { Hata } from '../platform/PlatformBilesenleri'
import styles from '../harcamalar/Harcama.module.css'

const yakitTurleri = ['Benzin', 'Motorin', 'Dizel', 'LPG', 'Elektrik', 'Diğer']

export default function YakitEkleFormu({ kapat, onSuccess, aracId, duzenlenecek }) {
    const dialog = useRef(null)
    const [litre, setLitre] = useState(duzenlenecek?.litre || '')
    const [fiyat, setFiyat] = useState(duzenlenecek?.fiyat || '')
    const { data: araclar } = useQuery(aracListesi)
    const mutation = useMutation({
        mutationFn: (veri) =>
            duzenlenecek ? yakitServisi.guncelle(duzenlenecek.id, veri) : yakitServisi.olustur(veri),
        onSuccess,
    })
    useEffect(() => {
        const eleman = dialog.current
        const onceki = document.activeElement
        eleman.showModal()
        return () => {
            eleman.close()
            onceki?.focus()
        }
    }, [])
    const bugun = new Date().toLocaleDateString('sv-SE', { timeZone: 'Europe/Istanbul' })
    const hesaplanan = (Number(litre) * Number(fiyat)).toFixed(2)
    function kaydet(e) {
        e.preventDefault()
        if (mutation.isPending) return
        const form = new FormData(e.currentTarget)
        const yakit = {
            tarih: form.get('tarih'),
            km: Number(form.get('km')),
            litre,
            fiyat,
            toplam_tutar: form.get('tutar') || hesaplanan,
            yakit_turu: form.get('yakit_turu'),
            istasyon: form.get('istasyon').trim() || null,
            tam_depo: form.get('tam_depo') === 'tam',
        }
        mutation.mutate(duzenlenecek ? yakit : { ...yakit, arac_id: Number(form.get('arac_id')) })
    }
    return (
        <dialog
            ref={dialog}
            className={styles.dialog}
            aria-labelledby="yakit-kaydi-baslik"
            onCancel={(e) => {
                e.preventDefault()
                if (!mutation.isPending) kapat()
            }}
        >
            <header>
                <div>
                    <h2 id="yakit-kaydi-baslik">
                        {duzenlenecek ? 'Yakıt Kaydını Düzenle' : 'Manuel Yakıt Girişi'}
                    </h2>
                </div>
                <button
                    type="button"
                    aria-label="Pencereyi kapat"
                    disabled={mutation.isPending}
                    onClick={kapat}
                >
                    <X size={20} />
                </button>
            </header>
            <form onSubmit={kaydet}>
                <fieldset disabled={mutation.isPending}>
                    {!duzenlenecek && (
                        <label>
                            Araç
                            <select name="arac_id" required defaultValue={aracId || ''}>
                                <option value="">Araç seçin</option>
                                {araclar?.map((a) => (
                                    <option key={a.id} value={a.id}>
                                        {a.plaka} · {a.marka} {a.model}
                                    </option>
                                ))}
                            </select>
                        </label>
                    )}
                    <div className={styles.row}>
                        <label>
                            Tarih
                            <input
                                type="date"
                                name="tarih"
                                required
                                defaultValue={duzenlenecek?.tarih || bugun}
                                max={bugun}
                            />
                        </label>
                        <label>
                            Dolum sırasındaki kilometre
                            <input
                                type="number"
                                name="km"
                                min="0"
                                max="5000000"
                                required
                                defaultValue={duzenlenecek?.km}
                            />
                        </label>
                    </div>
                    <div className={styles.row}>
                        <label>
                            Yakıt türü
                            <select name="yakit_turu" required defaultValue={duzenlenecek?.yakit_turu || ''}>
                                <option value="">Yakıt türünü seçin</option>
                                {[
                                    ...new Set([...yakitTurleri, duzenlenecek?.yakit_turu].filter(Boolean)),
                                ].map((t) => (
                                    <option key={t}>{t}</option>
                                ))}
                            </select>
                        </label>
                        <label>
                            İstasyon
                            <input
                                name="istasyon"
                                maxLength={100}
                                defaultValue={duzenlenecek?.istasyon || ''}
                            />
                        </label>
                    </div>
                    <div className={styles.row}>
                        <label>
                            Alınan litre
                            <input
                                type="number"
                                name="litre"
                                step=".001"
                                min=".001"
                                max="999999.999"
                                required
                                value={litre}
                                onChange={(e) => setLitre(e.target.value)}
                            />
                        </label>
                        <label>
                            Birim fiyat (₺/L)
                            <input
                                type="number"
                                name="fiyat"
                                step=".0001"
                                min=".0001"
                                max="999999.9999"
                                required
                                value={fiyat}
                                onChange={(e) => setFiyat(e.target.value)}
                            />
                        </label>
                    </div>
                    <div className={styles.row}>
                        <label>
                            Ödenen toplam (₺)
                            <input
                                type="number"
                                name="tutar"
                                step=".01"
                                min=".01"
                                max="99999999.99"
                                defaultValue={duzenlenecek?.toplam_tutar}
                                placeholder={hesaplanan}
                            />
                            <small>Boş bırakılırsa {para.format(hesaplanan)} kullanılır.</small>
                        </label>
                        <label>
                            Depo durumu
                            <select
                                name="tam_depo"
                                required
                                defaultValue={
                                    duzenlenecek?.tam_depo == null
                                        ? ''
                                        : duzenlenecek.tam_depo
                                          ? 'tam'
                                          : 'kismi'
                                }
                            >
                                <option value="">Depo durumunu seçin</option>
                                <option value="tam">Tam depo</option>
                                <option value="kismi">Kısmi dolum</option>
                            </select>
                        </label>
                    </div>
                </fieldset>
                <Hata hata={mutation.error} />
                <footer>
                    <button
                        className="btn btn-ikincil"
                        type="button"
                        disabled={mutation.isPending}
                        onClick={kapat}
                    >
                        İptal
                    </button>
                    <button className="btn btn-birincil" disabled={mutation.isPending}>
                        {mutation.isPending ? 'Kaydediliyor…' : 'Kaydet'}
                    </button>
                </footer>
            </form>
        </dialog>
    )
}
