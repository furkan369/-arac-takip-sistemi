import { useState } from 'react'
import { useMutation, useQuery } from '@tanstack/react-query'
import { Camera, ImagePlus, Search } from 'lucide-react'
import { platformYaz, platformYukle } from '../../servisler/servisPlatformu'
import { GorselOnizleme, Hata, Plaka, Yukleniyor } from './PlatformBilesenleri'
import styles from './Platform.module.css'

const dosyaTipleri = 'image/jpeg,image/png,image/webp'
const plakaMetni = {
    dogrula: 'Okunan plakayı kontrol edin.',
    dusuk_guven: 'Plaka düşük güvenle okundu. Kontrol edin ve gerekiyorsa düzeltin.',
    okunamadi: 'Plaka okunamadı. Manuel girebilir veya yeniden çekebilirsiniz.',
    birden_fazla_aday: 'Birden fazla plaka bulundu. Kullanacağınız plakayı girin.',
    ocr_kullanilamiyor: 'Otomatik okuma şu anda kullanılamıyor. Plakayı manuel girin.',
}

export default function ServisKabul({ kok, ac }) {
    const [foto, setFoto] = useState(null)
    const [analiz, setAnaliz] = useState(null)
    const [plaka, setPlaka] = useState('')
    const [marka, setMarka] = useState('')
    const [yeniPlaka, setYeniPlaka] = useState(null)

    const okunanPlaka = analiz?.plaka === plaka ? analiz?.plaka : null
    const eslesme = useQuery({
        queryKey: ['platform', kok, 'plaka-ara', okunanPlaka],
        queryFn: () => platformYaz('post', `${kok}/plaka-ara`, { plaka: okunanPlaka }),
        enabled: !!okunanPlaka,
    })

    const incele = useMutation({
        mutationFn: (dosya) => platformYukle(`${kok}/fotograf-analiz`, dosya),
        onSuccess: (sonuc) => {
            setAnaliz(sonuc)
            if (sonuc.plaka) setPlaka(sonuc.plaka)
            setMarka(sonuc.marka || '')
        },
    })
    const ara = useMutation({
        mutationFn: async ({ plaka, fotografId }) => {
            const { arac } = await platformYaz('post', `${kok}/plaka-ara`, { plaka })
            if (arac && fotografId) {
                await platformYaz('put', `${kok}/araclar/${arac.id}/fotograf`, { fotograf_id: fotografId })
            }
            return arac
        },
        onSuccess: (arac, { plaka }) => {
            if (arac) ac(arac.id)
            else setYeniPlaka(plaka)
        },
    })
    const ekle = useMutation({
        mutationFn: (veri) => platformYaz('post', `${kok}/araclar`, veri),
        onSuccess: (arac) => ac(arac.id),
    })
    const mesgul = incele.isPending || ara.isPending || ekle.isPending

    function fotografiIncele(dosya) {
        setFoto(dosya.type.startsWith('image/') && dosya.size <= 5 * 1024 * 1024 ? dosya : null)
        setAnaliz(null)
        setYeniPlaka(null)
        setPlaka('')
        setMarka('')
        ara.reset()
        ekle.reset()
        incele.mutate(dosya)
    }

    function fotografSec(olay) {
        const dosya = olay.target.files?.[0]
        olay.target.value = ''
        if (dosya) fotografiIncele(dosya)
    }

    function aracKaydet(olay) {
        olay.preventDefault()
        const form = new FormData(olay.currentTarget)
        ekle.mutate({
            plaka: yeniPlaka, marka: form.get('marka'), model: form.get('model'),
            yil: Number(form.get('yil')), km: Number(form.get('km')),
            sase_no: form.get('sase_no').trim().toUpperCase() || null,
            fotograf_id: analiz?.fotograf_id || null,
        })
    }

    return <section className={styles.kart}>
        <h2>Araç kabulü</h2>
        <div className={styles.yigin}>
            <div className={styles.butonlar}>
                <label className={styles.yukleme}>
                    <span className={styles.kamera}><Camera size={24} /> Fotoğraf çek</span>
                    <input type="file" aria-label="Fotoğraf çek" accept={dosyaTipleri} capture="environment" disabled={mesgul} onChange={fotografSec} />
                </label>
                <label className={styles.yukleme}>
                    <span className={styles.ikincil}><ImagePlus size={18} /> Galeriden seç</span>
                    <input type="file" aria-label="Galeriden fotoğraf seç" accept={dosyaTipleri} disabled={mesgul} onChange={fotografSec} />
                </label>
            </div>
            {foto && <GorselOnizleme dosya={foto} aciklama="Analiz için seçilen araç fotoğrafı" />}
            {incele.isPending && <Yukleniyor />}
            <Hata hata={incele.error} />
            {analiz && <div className={styles.analizSonucu} role="status">
                <dl className={styles.analizAlanlari}>
                    <div><dt>Plaka</dt><dd>{analiz.plaka ? <Plaka deger={analiz.plaka} /> : 'Okunamadı'}</dd></div>
                    <div><dt>Marka</dt><dd>{analiz.marka || 'Belirlenemedi'}</dd></div>
                </dl>
                <p className={styles.silik}>{plakaMetni[analiz.plaka_durumu]}</p>
                {analiz.kalite === 'dusuk' && <p className={styles.silik}>Görüntü kalitesi düşük. Daha net bir fotoğraf kullanabilirsiniz.</p>}
            </div>}
            {foto && (incele.isError || (analiz && (!analiz.plaka || !analiz.marka))) &&
                <button type="button" className={styles.ikincil} disabled={mesgul} onClick={() => fotografiIncele(foto)}>
                    Aynı fotoğrafı tekrar oku
                </button>}
            {okunanPlaka && !yeniPlaka && <div role="status">
                {eslesme.isFetching && <p className={styles.silik}>Servis kayıtları aranıyor…</p>}
                {eslesme.data?.arac && <div className={styles.analizSonucu}>
                    <div className={styles.butonlar}><Plaka deger={eslesme.data.arac.plaka} />
                        <strong>{eslesme.data.arac.marka} {eslesme.data.arac.model}</strong></div>
                    <p className={styles.silik}>Servis kaydı bulundu. Plakayı doğrulayarak araç dosyasını açın.</p>
                </div>}
                {eslesme.isSuccess && !eslesme.data.arac &&
                    <p className={styles.silik}>Bu plaka servis listenizde bulunamadı. Plakayı doğrulayıp yeni kayda geçebilirsiniz.</p>}
            </div>}
            <form className={styles.form} onSubmit={(e) => {
                e.preventDefault()
                setYeniPlaka(null)
                ara.mutate({ plaka, fotografId: analiz?.fotograf_id })
            }}>
                <label>Doğrulanmış plaka
                    <input value={plaka} readOnly={ara.isPending || ekle.isPending}
                        onChange={(e) => { setPlaka(e.target.value.toUpperCase()); setYeniPlaka(null) }}
                        placeholder="42 ABC 123" maxLength={20} autoComplete="off" spellCheck={false} required />
                </label>
                <button className={styles.birincil} disabled={mesgul}><Search size={17} />
                    {okunanPlaka && eslesme.isSuccess
                        ? eslesme.data.arac ? 'Plakayı doğrula ve aracı aç' : 'Plakayı doğrula ve devam et'
                        : 'Plakayı doğrula ve ara'}
                </button>
                <Hata hata={ara.error} />
            </form>
            {yeniPlaka && <form className={styles.form} onSubmit={aracKaydet}>
                <div className={styles.satir}><h3>Yeni araç</h3><Plaka deger={yeniPlaka} /></div>
                <p className={styles.silik}>Bu araç servis listenizde bulunamadı. Kayıtlı bir araç için sahibinden servis erişimi isteyin.</p>
                <div className={styles.alanlar}>
                    <label>Marka<input name="marka" defaultValue={marka} maxLength={50} required /></label>
                    <label>Model<input name="model" maxLength={50} required /></label>
                    <label>Model yılı<input name="yil" type="number" min={1900} max={new Date().getFullYear() + 1} required /></label>
                    <label>Güncel kilometre<input name="km" type="number" min={0} max={5000000} required /></label>
                </div>
                <label>Şasi numarası (isteğe bağlı)<input name="sase_no" autoComplete="off" minLength={17} maxLength={17} /></label>
                <button className={styles.birincil} disabled={mesgul}>{ekle.isPending ? 'Kaydediliyor…' : 'Aracı kaydet ve iş emri aç'}</button>
                <Hata hata={ekle.error} />
            </form>}
        </div>
    </section>
}
