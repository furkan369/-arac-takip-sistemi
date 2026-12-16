import { useOutletContext } from 'react-router-dom'
import { useMutation, useQueryClient } from '@tanstack/react-query'
import { Building2, Check, Copy, ShieldCheck } from 'lucide-react'
import { platformYaz } from '../../servisler/servisPlatformu'
import { Hata } from '../../bilesenler/platform/PlatformBilesenleri'
import Ayarlar from '../Ayarlar'
import layoutStyles from '../../bilesenler/servis/ServisLayout.module.css'
import styles from './ServisSayfalari.module.css'

export default function ServisAyarlari() {
    const { isletme } = useOutletContext()
    const cache = useQueryClient()

    const guncelle = useMutation({
        mutationFn: (girdi) =>
            platformYaz('patch', `/servis/${isletme.id}/dogrulama-bilgileri`, girdi),
        onSuccess: () => {
            cache.invalidateQueries({ queryKey: ['platform', 'isletmeler'] })
            cache.invalidateQueries({ queryKey: ['me'] })
        },
    })

    return (
        <>
            {isletme && (
                <section className={styles.kart}>
                    <div className={styles.kartBaslikBar}>
                        <h2 className={styles.kartBaslik}>
                            <Building2 size={19} /> Servis İşletmesi Bilgileri ve Erişim Kodu
                        </h2>
                        <span className={layoutStyles.dogrulanmisPill}>
                            <Check size={14} strokeWidth={3} />
                            {isletme.dogrulama_durumu === 'onaylandi'
                                ? 'Doğrulanmış İşletme'
                                : 'Doğrulama Beklemede'}
                        </span>
                    </div>

                    <div
                        style={{
                            display: 'flex',
                            alignItems: 'center',
                            justifyContent: 'space-between',
                            flexWrap: 'wrap',
                            gap: 12,
                            padding: '12px 16px',
                            borderRadius: 12,
                            background: '#F8F7F4',
                            border: '1px solid #DDE2E5',
                            marginBottom: 16,
                        }}
                    >
                        <div>
                            <small style={{ color: '#64748B', display: 'block', fontSize: 12 }}>
                                Müşteri Servis Erişim Kodu (Müşterileriniz Aracım panelinden bu kodla işletmenize
                                yetki verebilir)
                            </small>
                            <code style={{ fontSize: 14.5, fontWeight: 800, color: '#3a1b8c' }}>
                                {isletme.erisim_kodu}
                            </code>
                        </div>
                        <button
                            type="button"
                            className={layoutStyles.beyazButon}
                            onClick={() => navigator.clipboard?.writeText(isletme.erisim_kodu)}
                        >
                            <Copy size={15} /> Kodu Kopyala
                        </button>
                    </div>

                    {isletme.rol === 'sahip' && (
                        <form
                            onSubmit={(e) => {
                                e.preventDefault()
                                const form = new FormData(e.currentTarget)
                                guncelle.mutate({
                                    vergi_no: form.get('vergi_no'),
                                    dogrulama_bilgisi: form.get('dogrulama_bilgisi') || null,
                                    telefon: form.get('telefon') || null,
                                    adres: form.get('adres') || null,
                                })
                            }}
                            style={{ display: 'grid', gap: 12 }}
                        >
                            <div
                                style={{
                                    display: 'grid',
                                    gridTemplateColumns: 'repeat(auto-fit, minmax(220px, 1fr))',
                                    gap: 12,
                                }}
                            >
                                <label style={{ display: 'grid', gap: 4, fontSize: 13, fontWeight: 650 }}>
                                    <span>Vergi / Esnaf Sicil No *</span>
                                    <input
                                        name="vergi_no"
                                        className={styles.kalemInput}
                                        defaultValue={isletme.vergi_no || '1234567890'}
                                        minLength={5}
                                        required
                                    />
                                </label>
                                <label style={{ display: 'grid', gap: 4, fontSize: 13, fontWeight: 650 }}>
                                    <span>Vergi Dairesi / Oda Bilgisi</span>
                                    <input
                                        name="dogrulama_bilgisi"
                                        className={styles.kalemInput}
                                        defaultValue={isletme.dogrulama_bilgisi || 'Maslak VD'}
                                    />
                                </label>
                                <label style={{ display: 'grid', gap: 4, fontSize: 13, fontWeight: 650 }}>
                                    <span>İşletme Telefonu</span>
                                    <input
                                        name="telefon"
                                        className={styles.kalemInput}
                                        defaultValue={isletme.telefon || '0212 345 67 89'}
                                    />
                                </label>
                                <label style={{ display: 'grid', gap: 4, fontSize: 13, fontWeight: 650 }}>
                                    <span>İşletme Adresi</span>
                                    <input
                                        name="adres"
                                        className={styles.kalemInput}
                                        defaultValue={
                                            isletme.adres || 'Atatürk Oto Sanayi Sitesi 2. Kısım No: 24'
                                        }
                                    />
                                </label>
                            </div>
                            <div>
                                <button
                                    type="submit"
                                    className={layoutStyles.morButon}
                                    disabled={guncelle.isPending}
                                >
                                    <ShieldCheck size={16} />
                                    {guncelle.isPending
                                        ? 'Kaydediliyor…'
                                        : 'İşletme Bilgilerini Güncelle'}
                                </button>
                            </div>
                            <Hata hata={guncelle.error} />
                        </form>
                    )}
                </section>
            )}
            <Ayarlar />
        </>
    )
}
