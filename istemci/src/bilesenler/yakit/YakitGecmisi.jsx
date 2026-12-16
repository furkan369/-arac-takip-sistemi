import { useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { Fuel, Pencil, ReceiptText, Trash2 } from 'lucide-react'
import { Link } from 'react-router-dom'
import { platformGetir, platformYaz } from '../../servisler/servisPlatformu'
import { DosyaGorseli, Hata, Sayfala, Yukleniyor } from '../platform/PlatformBilesenleri'
import { para, yerelTarih } from '../../servisler/filo'
import styles from './Yakit.module.css'

export default function YakitGecmisi({ aracId, vurgulu, duzenle }) {
    const [atlama, setAtlama] = useState(0)
    const gecmis = useQuery({
        queryKey: ['yakit-gecmisi', aracId, vurgulu, atlama],
        queryFn: () =>
            platformGetir('/yakit/arac/' + aracId + '/gecmis', { atlama, kayit_id: vurgulu || undefined }),
    })
    if (gecmis.isPending) return <Yukleniyor />
    if (gecmis.isError) return <Hata hata={gecmis.error} />
    return (
        <section className={styles.kart}>
            {vurgulu && <Link to={'/yakit?sekme=gecmis&arac=' + aracId}>Tüm yakıt kayıtlarını göster</Link>}
            {!gecmis.data.length ? (
                <p>Yakıt kaydı bulunamadı.</p>
            ) : (
                <ol className={styles.gecmis}>
                    {gecmis.data.map((g) => (
                        <li key={g.kayit.id}>
                            <GecmisKaydi veri={g} duzenle={duzenle} />
                        </li>
                    ))}
                </ol>
            )}
            {!vurgulu && <Sayfala baslangic={atlama} uzunluk={gecmis.data.length} degistir={setAtlama} />}
        </section>
    )
}

function GecmisKaydi({ veri, duzenle }) {
    const { kayit, fis, fotograf_var } = veri
    const [acik, setAcik] = useState(false)
    const [silmeyiOnayla, setSilmeyiOnayla] = useState(false)
    const [kayitSilOnayla, setKayitSilOnayla] = useState(false)
    const cache = useQueryClient()
    const yol = '/yakit/' + kayit.id + '/fis-fotografi'
    const sil = useMutation({
        mutationFn: () => platformYaz('delete', yol),
        onSuccess: () => {
            setAcik(false)
            setSilmeyiOnayla(false)
            cache.invalidateQueries({ queryKey: ['yakit-gecmisi'] })
            cache.removeQueries({ queryKey: ['platform', 'dosya', yol] })
        },
    })
    const kaydiSil = useMutation({
        mutationFn: () => platformYaz('delete', '/yakit/' + kayit.id),
        onSuccess: () => {
            setKayitSilOnayla(false)
            cache.invalidateQueries({ queryKey: ['yakit-gecmisi'] })
            cache.invalidateQueries({ queryKey: ['yakit-ozeti'] })
            cache.invalidateQueries({ queryKey: ['filo-ozeti'] })
            cache.invalidateQueries({ queryKey: ['araclar'] })
            cache.invalidateQueries({ queryKey: ['arac', String(kayit.arac_id)] })
            cache.invalidateQueries({ queryKey: ['platform', '/aracim'] })
            cache.removeQueries({ queryKey: ['platform', 'dosya', yol] })
        },
    })
    const litre = Number(kayit.litre).toLocaleString('tr-TR', { maximumFractionDigits: 3 })
    const fiyat = Number(kayit.fiyat).toLocaleString('tr-TR', {
        minimumFractionDigits: 2,
        maximumFractionDigits: 4,
    })
    return (
        <>
            <div className={styles.gecmisBaslik}>
                <span className={styles.vurguIkon}>
                    <Fuel size={19} />
                </span>
                <div>
                    <strong>
                        {kayit.yakit_turu} · {litre} L
                    </strong>
                    <p>
                        {[kayit.istasyon, fis?.urun_adi, kayit.tam_depo ? 'Tam depo' : 'Kısmi dolum']
                            .filter(Boolean)
                            .join(' · ')}
                    </p>
                    <small>
                        {Number(kayit.km).toLocaleString('tr-TR')} km · {fiyat} ₺/L
                    </small>
                </div>
                <div className={styles.tutar}>
                    <strong>{para.format(kayit.toplam_tutar)}</strong>
                    <small>
                        {yerelTarih(kayit.tarih)} {fis?.saat?.slice(0, 5)}
                    </small>
                </div>
            </div>
            <div className={styles.butonlar}>
                <button className="btn btn-outline" onClick={() => duzenle(kayit)}>
                    <Pencil size={15} /> Düzenle
                </button>
                {fotograf_var && (
                    <button
                        className="btn btn-outline"
                        aria-expanded={acik}
                        onClick={() => {
                            setAcik(!acik)
                            setSilmeyiOnayla(false)
                        }}
                    >
                        <ReceiptText size={15} /> {acik ? 'Fişi gizle' : 'Fişi görüntüle'}
                    </button>
                )}
                <button
                    type="button"
                    className="btn btn-outline"
                    onClick={() => setKayitSilOnayla(!kayitSilOnayla)}
                >
                    <Trash2 size={15} /> {fis || fotograf_var ? 'Fişi / Kaydı Sil' : 'Kaydı Sil'}
                </button>
            </div>
            {kayitSilOnayla && (
                <div className={styles.butonlar}>
                    <span>Bu yakıt kaydı ve fiş bilgileri kalıcı olarak silinsin mi?</span>
                    <button
                        type="button"
                        className="btn btn-outline"
                        onClick={() => kaydiSil.mutate()}
                        disabled={kaydiSil.isPending}
                    >
                        {kaydiSil.isPending ? 'Siliniyor…' : 'Evet, Kaydı Sil'}
                    </button>
                    <button
                        type="button"
                        className="btn btn-ikincil"
                        onClick={() => setKayitSilOnayla(false)}
                        disabled={kaydiSil.isPending}
                    >
                        Vazgeç
                    </button>
                    <Hata hata={kaydiSil.error} />
                </div>
            )}
            {acik && fotograf_var && (
                <>
                    <DosyaGorseli yol={yol} aciklama="Saklanan yakıt fişi" />
                    {silmeyiOnayla ? (
                        <div className={styles.butonlar}>
                            <span>Sadece fiş fotoğrafı silinsin mi? (Yakıt kaydı korunur)</span>
                            <button
                                className="btn btn-outline"
                                onClick={() => sil.mutate()}
                                disabled={sil.isPending}
                            >
                                Fotoğrafı sil
                            </button>
                            <button
                                className="btn btn-ikincil"
                                onClick={() => setSilmeyiOnayla(false)}
                                disabled={sil.isPending}
                            >
                                Vazgeç
                            </button>
                        </div>
                    ) : (
                        <button className={styles.metinButon} onClick={() => setSilmeyiOnayla(true)}>
                            Sadece fiş fotoğrafını sil
                        </button>
                    )}
                    <Hata hata={sil.error} />
                </>
            )}
        </>
    )
}
