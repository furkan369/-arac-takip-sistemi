import { useEffect, useRef, useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { CalendarDays, CarFront, Check, ClipboardList, Pencil, ReceiptText, Tag, X } from 'lucide-react'
import { harcamaServisi } from '../../servisler/api'
import { aracListesi } from '../../servisler/filo'
import styles from './Harcama.module.css'

const kategoriler = [
    'Sigorta',
    'Kasko',
    'Vergi',
    'Muayene',
    'Lastik',
    'Aksesuar',
    'Yıkama',
    'Otopark',
    'Ceza',
    'HGS/OGS',
    'Diğer',
]
export default function HarcamaEkleFormu({ kapat, onSuccess, aracId }) {
    const dialog = useRef(null)
    const [aciklama, setAciklama] = useState('')
    const cache = useQueryClient()
    const araclar = useQuery(aracListesi)
    const kaydet = useMutation({
        mutationFn: harcamaServisi.olustur,
        onSuccess: () => {
            cache.invalidateQueries()
            kapat()
            onSuccess?.()
        },
    })
    useEffect(() => {
        const pencere = dialog.current
        const onceki = document.activeElement
        pencere.showModal()
        return () => {
            pencere.close()
            onceki?.focus()
        }
    }, [])
    function gonder(e) {
        e.preventDefault()
        if (kaydet.isPending) return
        const form = new FormData(e.currentTarget)
        const tutar = Number(form.get('tutar').replace(',', '.'))
        if (tutar <= 0) {
            const alan = e.currentTarget.elements.namedItem('tutar')
            alan.setCustomValidity('Tutar sıfırdan büyük olmalıdır.')
            alan.reportValidity()
            return
        }
        kaydet.mutate({
            arac_id: Number(form.get('arac_id')),
            kategori: form.get('kategori'),
            tarih: form.get('tarih'),
            tutar,
            aciklama: aciklama.trim(),
        })
    }
    const bugun = new Date().toLocaleDateString('sv-SE')
    return (
        <dialog
            ref={dialog}
            className={styles.dialog}
            aria-labelledby="harcama-baslik"
            onCancel={(e) => {
                e.preventDefault()
                if (!kaydet.isPending) kapat()
            }}
            onClick={(e) => {
                if (e.target === dialog.current && !kaydet.isPending) {
                    const r = dialog.current.getBoundingClientRect()
                    if (
                        e.clientX < r.left ||
                        e.clientX > r.right ||
                        e.clientY < r.top ||
                        e.clientY > r.bottom
                    )
                        kapat()
                }
            }}
        >
            <header>
                <span className={styles.icon}>
                    <ReceiptText />
                </span>
                <div>
                    <h2 id="harcama-baslik">Yeni Harcama Ekle</h2>
                    <p>Aracınıza ait bir harcama kaydı oluşturun.</p>
                </div>
                <button
                    type="button"
                    onClick={kapat}
                    disabled={kaydet.isPending}
                    aria-label="Pencereyi kapat"
                >
                    <X size={20} />
                </button>
            </header>
            <form onSubmit={gonder}>
                <fieldset disabled={kaydet.isPending}>
                    <legend>
                        <ClipboardList size={17} /> İşlem Bilgileri
                    </legend>
                    <label>
                        Araç *
                        <span className={styles.input}>
                            <CarFront />
                            <select name="arac_id" required defaultValue={aracId || ''}>
                                <option value="">Araç Seçiniz</option>
                                {araclar.data?.map((a) => (
                                    <option key={a.id} value={a.id}>
                                        {a.plaka} · {a.marka} {a.model}
                                    </option>
                                ))}
                            </select>
                        </span>
                    </label>
                    {araclar.isError && <p role="alert">{araclar.error.message}</p>}
                    <div className={styles.row}>
                        <label>
                            Kategori *
                            <span className={styles.input}>
                                <Tag />
                                <select name="kategori" required defaultValue="">
                                    <option value="">Seçiniz</option>
                                    {kategoriler.map((k) => (
                                        <option key={k}>{k}</option>
                                    ))}
                                </select>
                            </span>
                        </label>
                        <label>
                            Tarih *
                            <span className={styles.input}>
                                <CalendarDays />
                                <input name="tarih" type="date" required defaultValue={bugun} />
                            </span>
                        </label>
                    </div>
                </fieldset>
                <fieldset disabled={kaydet.isPending}>
                    <legend>
                        <ReceiptText size={17} /> Harcama Detayı
                    </legend>
                    <div className={styles.detailRow}>
                        <label>
                            Tutar *
                            <span className={styles.input}>
                                <b aria-hidden="true">₺</b>
                                <input
                                    name="tutar"
                                    onInput={(e) => e.target.setCustomValidity('')}
                                    inputMode="decimal"
                                    pattern="[0-9]{1,8}([.,][0-9]{1,2})?"
                                    title="Tutarı en fazla iki ondalık basamakla girin."
                                    placeholder="0,00"
                                    required
                                />
                            </span>
                        </label>
                        <label>
                            Açıklama
                            <span className={styles.input}>
                                <Pencil />
                                <textarea
                                    name="aciklama"
                                    rows={3}
                                    maxLength={250}
                                    placeholder="Harcama ile ilgili not ekleyin (opsiyonel)..."
                                    value={aciklama}
                                    onChange={(e) => setAciklama(e.target.value)}
                                />
                            </span>
                            <small>{aciklama.length} / 250</small>
                        </label>
                    </div>
                </fieldset>
                {kaydet.isError && (
                    <p role="alert" className={styles.error}>
                        {kaydet.error.message}
                    </p>
                )}
                <footer>
                    <button
                        type="button"
                        className="btn btn-ikincil"
                        disabled={kaydet.isPending}
                        onClick={kapat}
                    >
                        İptal
                    </button>
                    <button className="btn btn-birincil" disabled={kaydet.isPending}>
                        <Check size={17} />
                        {kaydet.isPending ? 'Kaydediliyor…' : 'Kaydet'}
                    </button>
                </footer>
            </form>
        </dialog>
    )
}
