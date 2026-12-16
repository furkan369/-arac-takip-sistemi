import { useOutletContext } from 'react-router-dom'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { Copy, KeyRound, ShieldCheck, UserMinus, Users } from 'lucide-react'
import { platformGetir, platformYaz } from '../../servisler/servisPlatformu'
import { Hata, Yukleniyor } from '../../bilesenler/platform/PlatformBilesenleri'
import layoutStyles from '../../bilesenler/servis/ServisLayout.module.css'
import styles from './ServisSayfalari.module.css'

const IZIN_TANIMLARI = [
    ['fotograf_yukleme', 'Fotoğrafla araç tanıma ve fotoğraf yükleme'],
    ['arac_kabul', 'Yeni müşteri aracı kabul etme'],
    ['bakim_kaydi', 'Yeni bakım / iş emri oluşturma'],
    ['is_emri_tamamlama', 'Servis işlemlerini tamamlama'],
]

export default function PersonelYonetimi() {
    const { isletme, kok } = useOutletContext()
    const cache = useQueryClient()

    const personelSorgu = useQuery({
        queryKey: ['platform', kok, 'personel'],
        queryFn: () => platformGetir(`${kok}/personel`),
        enabled: !!isletme && isletme.rol === 'sahip',
    })

    const davetOlustur = useMutation({
        mutationFn: () => platformYaz('post', `${kok}/personel-davet`),
    })

    const davetIptal = useMutation({
        mutationFn: (kod) => platformYaz('delete', `${kok}/personel-davet`, { kod }),
        onSuccess: () => davetOlustur.reset(),
    })

    const personelCikar = useMutation({
        mutationFn: (id) => platformYaz('delete', `${kok}/personel/${id}`),
        onSuccess: () => cache.invalidateQueries({ queryKey: ['platform', kok, 'personel'] }),
    })

    const izinGuncelle = useMutation({
        mutationFn: ({ id, izinler }) =>
            platformYaz('patch', `${kok}/personel/${id}/izinler`, izinler),
        onSuccess: () => cache.invalidateQueries({ queryKey: ['platform', kok, 'personel'] }),
    })

    if (!isletme || isletme.rol !== 'sahip') {
        return (
            <section className={styles.kart}>
                <h2>İşletme Sahibi Yetkisi Gerekiyor</h2>
                <p style={{ color: '#64748B' }}>
                    Personel davetlerini ve çalışan yetkilerini yalnızca işletme sahibi yönetebilir.
                </p>
            </section>
        )
    }

    if (personelSorgu.isPending) return <Yukleniyor />

    const personeller = personelSorgu.data || []

    return (
        <>
            <div className={layoutStyles.sayfaBaslikBar}>
                <div className={layoutStyles.sayfaBaslikSol}>
                    <h1>
                        <Users size={24} color="#086B72" /> Personel Yönetimi
                    </h1>
                    <p>
                        Servis çalışanlarınızı tek kullanımlık güvenli kodla davet edin ve işlem yetkilerini
                        yönetin.
                    </p>
                </div>
                <div className={layoutStyles.sayfaBaslikSag}>
                    {!davetOlustur.data && (
                        <button
                            type="button"
                            className={layoutStyles.morButon}
                            disabled={
                                davetOlustur.isPending ||
                                isletme.dogrulama_durumu !== 'onaylandi'
                            }
                            onClick={() => davetOlustur.mutate()}
                        >
                            <KeyRound size={16} /> Personel Davet Kodu Oluştur
                        </button>
                    )}
                </div>
            </div>

            <Hata
                hata={
                    personelSorgu.error ||
                    davetOlustur.error ||
                    davetIptal.error ||
                    personelCikar.error ||
                    izinGuncelle.error
                }
            />

            {davetOlustur.data && (
                <section className={styles.kart}>
                    <div className={styles.kartBaslikBar}>
                        <h2 className={styles.kartBaslik}>
                            <KeyRound size={19} /> Tek Kullanımlık Personel Davet Kodu
                        </h2>
                    </div>
                    <p style={{ color: '#64748B', fontSize: 13.5, margin: '0 0 10px' }}>
                        Bu kodu servis çalışanınıza iletin. Kod tek kullanımlıktır ve 24 saat geçerlidir.
                    </p>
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
                        }}
                    >
                        <code style={{ fontSize: 15, fontWeight: 800, color: '#3a1b8c' }}>
                            {davetOlustur.data.kod}
                        </code>
                        <div style={{ display: 'flex', gap: 8 }}>
                            <button
                                type="button"
                                className={layoutStyles.morButon}
                                onClick={() =>
                                    navigator.clipboard?.writeText(davetOlustur.data.kod)
                                }
                            >
                                <Copy size={15} /> Kodu Kopyala
                            </button>
                            <button
                                type="button"
                                className={layoutStyles.beyazButon}
                                onClick={() => davetIptal.mutate(davetOlustur.data.kod)}
                            >
                                Daveti İptal Et
                            </button>
                        </div>
                    </div>
                </section>
            )}

            <section className={styles.kart}>
                <div className={styles.kartBaslikBar}>
                    <h2 className={styles.kartBaslik}>
                        <ShieldCheck size={19} /> İşletme Çalışanları ve Yetki İzinleri
                    </h2>
                </div>

                <div style={{ display: 'grid', gap: 12 }}>
                    {personeller.map((kisi) => (
                        <div
                            key={kisi.id}
                            style={{
                                padding: 16,
                                borderRadius: 14,
                                border: '1px solid #DDE2E5',
                                background: '#FFFFFF',
                                display: 'grid',
                                gap: 12,
                            }}
                        >
                            <div
                                style={{
                                    display: 'flex',
                                    alignItems: 'center',
                                    justifyContent: 'space-between',
                                    flexWrap: 'wrap',
                                    gap: 10,
                                }}
                            >
                                <div>
                                    <strong style={{ fontSize: 15 }}>{kisi.ad}</strong>
                                    <small
                                        style={{
                                            display: 'block',
                                            color: '#64748B',
                                            fontSize: 12.5,
                                            marginTop: 2,
                                        }}
                                    >
                                        {kisi.email} ·{' '}
                                        {kisi.rol === 'sahip'
                                            ? 'İşletme Sahibi (Tam Yetki)'
                                            : kisi.aktif
                                              ? 'Servis Çalışanı (Usta)'
                                              : 'Erişim Kaldırıldı'}
                                    </small>
                                </div>

                                {kisi.rol === 'usta' && kisi.aktif && (
                                    <button
                                        type="button"
                                        className={layoutStyles.beyazButon}
                                        onClick={() => personelCikar.mutate(kisi.id)}
                                        disabled={personelCikar.isPending}
                                    >
                                        <UserMinus size={15} color="#dc2626" /> Erişimi Kaldır
                                    </button>
                                )}
                            </div>

                            {kisi.rol === 'usta' && kisi.aktif && kisi.izinler && (
                                <div
                                    style={{
                                        display: 'grid',
                                        gridTemplateColumns: 'repeat(auto-fit, minmax(240px, 1fr))',
                                        gap: 10,
                                        paddingTop: 10,
                                        borderTop: '1px solid #EEF1F3',
                                    }}
                                >
                                    {IZIN_TANIMLARI.map(([anahtar, etiket]) => (
                                        <label
                                            key={anahtar}
                                            style={{
                                                display: 'flex',
                                                alignItems: 'center',
                                                gap: 8,
                                                fontSize: 13,
                                                fontWeight: 600,
                                                cursor: 'pointer',
                                            }}
                                        >
                                            <input
                                                type="checkbox"
                                                checked={!!kisi.izinler[anahtar]}
                                                disabled={izinGuncelle.isPending}
                                                style={{
                                                    accentColor: '#086B72',
                                                    width: 16,
                                                    height: 16,
                                                }}
                                                onChange={(e) =>
                                                    izinGuncelle.mutate({
                                                        id: kisi.id,
                                                        izinler: {
                                                            ...kisi.izinler,
                                                            [anahtar]: e.target.checked,
                                                        },
                                                    })
                                                }
                                            />
                                            <span>{etiket}</span>
                                        </label>
                                    ))}
                                </div>
                            )}
                        </div>
                    ))}
                </div>
            </section>
        </>
    )
}
