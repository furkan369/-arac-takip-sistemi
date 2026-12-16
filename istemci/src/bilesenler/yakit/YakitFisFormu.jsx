import { useState } from 'react'
import { useMutation, useQuery } from '@tanstack/react-query'
import { Camera, CheckCircle2, Fuel, Gauge, ImagePlus, ReceiptText, Trash2 } from 'lucide-react'
import { Link } from 'react-router-dom'
import { GorselOnizleme, Hata, Plaka } from '../platform/PlatformBilesenleri'
import { platformGetir, platformYaz, platformYukle } from '../../servisler/servisPlatformu'
import { para } from '../../servisler/filo'
import styles from './Yakit.module.css'

const dosyaTipleri = 'image/jpeg,image/png,image/webp'
const sayi = /^[0-9]+(?:[.,][0-9]+)?$/
const alanlar = [
    ['istasyon', 'İstasyon', 'text', 100],
    ['tarih', 'İşlem tarihi', 'date'],
    ['saat', 'İşlem saati', 'time'],
    ['litre', 'Alınan litre', 'decimal'],
    ['birim_fiyat', 'Birim fiyat (₺/L)', 'decimal'],
    ['toplam_tutar', 'Toplam yakıt tutarı (₺)', 'decimal'],
]
const yakitTurleri = ['Motorin', 'Benzin', 'LPG']
const sabitPlaka = (p) => p?.replace(/[^a-z0-9]/gi, '').toUpperCase()
const bugun = () => new Intl.DateTimeFormat('sv-SE', { timeZone: 'Europe/Istanbul' }).format(new Date())
const ondalik = (deger) => deger.replace(',', '.')

async function yuklenebilirFoto(dosya) {
    if (dosya.size <= 5 * 1024 * 1024) return dosya
    if (!dosyaTipleri.includes(dosya.type)) return dosya
    const bitmap = await createImageBitmap(dosya)
    try {
        const tuval = document.createElement('canvas')
        const olcek = Math.min(1, 2000 / Math.max(bitmap.width, bitmap.height))
        tuval.width = Math.round(bitmap.width * olcek)
        tuval.height = Math.round(bitmap.height * olcek)
        const cizim = tuval.getContext('2d')
        cizim.fillStyle = '#fff'
        cizim.fillRect(0, 0, tuval.width, tuval.height)
        cizim.drawImage(bitmap, 0, 0, tuval.width, tuval.height)
        return await new Promise((resolve) =>
            tuval.toBlob((blob) => resolve(blob || dosya), 'image/jpeg', 0.89),
        )
    } finally {
        bitmap.close()
    }
}

function FotoSecici({ ad, ikon, kamera, sec, mesgul, ikincil }) {
    const Ikon = ikon
    return (
        <label className={styles.yukleme}>
            <span className={'btn ' + (ikincil ? 'btn-outline' : 'btn-birincil')}>
                <Ikon size={19} /> {ad}
            </span>
            <input
                type="file"
                accept={dosyaTipleri}
                aria-label={ad}
                capture={kamera ? 'environment' : undefined}
                disabled={mesgul}
                onChange={(e) => {
                    const dosya = e.currentTarget.files?.[0]
                    e.currentTarget.value = ''
                    if (dosya) sec(dosya)
                }}
            />
        </label>
    )
}

function kayitBaglantisi(kayit) {
    return '/yakit?sekme=gecmis&arac=' + kayit.arac_id + '&kayit=' + kayit.yakit_id
}

export default function YakitFisFormu({ araclar, aracId, manuelAc, kaydedildi }) {
    const tara = useMutation({
        mutationFn: async (dosya) => {
            const sonuc = await platformYukle('/yakit/fisler/analiz', await yuklenebilirFoto(dosya))
            return { sonuc, dosya }
        },
        gcTime: 0,
    })
    const [taslak, setTaslak] = useState(null)
    const taslakSil = useMutation({
        mutationFn: async (fisId) => {
            if (fisId) {
                try {
                    await platformYaz('delete', '/yakit/fisler/' + fisId)
                } catch {
                    // Taslak zaten silinmişse sessizce temizle
                }
            }
        },
        onSettled: () => {
            tara.reset()
            setTaslak(null)
        },
    })
    function taraVeGoster(dosya) {
        tara.mutate(dosya, {
            onSuccess: (okuma) => setTaslak((onceki) => ({
                ...okuma,
                okumaSirasi: (onceki?.okumaSirasi ?? 0) + 1,
            })),
        })
    }
    const foto = tara.isPending ? tara.variables : taslak?.dosya
    const sonuc = taslak?.sonuc
    return (
        <section className={styles.kart}>
            <div className={styles.tarama}>
                <span className={styles.vurguIkon}>
                    <ReceiptText size={25} />
                </span>
                <h2>Yakıt Fişini Tara</h2>
                <p>Yakıt fişinizin fotoğrafını çekin, bilgileri sizin için otomatik dolduralım.</p>
                <div className={styles.butonlar}>
                    <FotoSecici
                        ad="Fiş Fotoğrafı Çek"
                        ikon={Camera}
                        kamera
                        sec={taraVeGoster}
                        mesgul={tara.isPending}
                    />
                    <FotoSecici
                        ad="Galeriden Yükle"
                        ikon={ImagePlus}
                        sec={taraVeGoster}
                        mesgul={tara.isPending}
                        ikincil
                    />
                </div>
                <button type="button" className={styles.metinButon} onClick={() => manuelAc()}>
                    Manuel yakıt girişi
                </button>
            </div>
            {foto && (
                <>
                    <GorselOnizleme dosya={foto} aciklama="Yüklenen yakıt fişi" />
                    {!tara.isPending && (
                        <div className={styles.butonlar}>
                            <button
                                type="button"
                                className="btn btn-outline"
                                disabled={taslakSil.isPending}
                                onClick={() => taslakSil.mutate(!sonuc?.mukerrer ? sonuc?.fis_id : null)}
                            >
                                <Trash2 size={16} /> {taslakSil.isPending ? 'Fiş siliniyor…' : 'Fişi Sil / Kaldır'}
                            </button>
                        </div>
                    )}
                </>
            )}
            {tara.isPending && (
                <p role="status" className={styles.bilgi}>
                    Yakıt fişiniz analiz ediliyor…
                </p>
            )}
            <Hata hata={tara.error} />
            {!tara.isPending && sonuc?.mukerrer && (
                <p className={styles.bilgi} role="status">
                    {sonuc.mukerrer.mesaj}{' '}
                    {sonuc.mukerrer.yakit_id && (
                        <Link to={kayitBaglantisi(sonuc.mukerrer)}>Mevcut kaydı görüntüle</Link>
                    )}
                </p>
            )}
            {sonuc && !sonuc.mukerrer && (
                <FisOnayFormu
                    key={taslak.okumaSirasi}
                    sonuc={sonuc}
                    araclar={araclar}
                    aracId={aracId}
                    kaydedildi={kaydedildi}
                    taraniyor={tara.isPending}
                />
            )}
        </section>
    )
}

function FisOnayFormu({ sonuc, araclar, aracId, kaydedildi, taraniyor }) {
    const okunan = sonuc.alanlar
    const [secilen, setSecilen] = useState(
        String(sonuc.onerilen_arac_id || aracId || (araclar.length === 1 ? araclar[0].id : '')),
    )
    const [tarih, setTarih] = useState(okunan.tarih || '')
    const [fisPlakasi, setFisPlakasi] = useState(okunan.plaka || '')
    const [km, setKm] = useState('')
    const [kmKaynagi, setKmKaynagi] = useState('manuel')
    const [yerelHata, setYerelHata] = useState('')
    const arac = araclar.find((a) => String(a.id) === secilen)
    const olcumSorgusu = useQuery({
        queryKey: ['platform', '/aracim', 'detay', secilen],
        queryFn: () => platformGetir('/aracim/araclar/' + secilen),
        enabled: !!arac,
    })
    const olcum = olcumSorgusu.data
    const eslesenOlcum = !!tarih && olcum?.olcum?.tarih === tarih && olcum.km != null
    const gosterge = useMutation({
        mutationFn: async (dosya) => platformYukle('/yakit/gosterge/analiz', await yuklenebilirFoto(dosya)),
        onSuccess: ({ km }) => {
            if (km != null) {
                setKm(String(km))
                setKmKaynagi('gosterge')
            }
        },
    })
    const kaydet = useMutation({
        mutationFn: (girdi) => platformYaz('post', '/yakit/fisler/' + sonuc.fis_id + '/onayla', girdi),
        onSuccess: kaydedildi,
    })
    const sorun = kaydet.error?.response?.data?.detail
    const benzer = sorun?.kod === 'benzer_fis'
    const kmSorunu = sorun?.kod === 'km_tutarsiz'
    const tutarSorunu = sorun?.kod === 'tutar_farki'

    function gonder(e) {
        e.preventDefault()
        setYerelHata('')
        const form = new FormData(e.currentTarget)
        const [litre, fiyat, tutar] = ['litre', 'birim_fiyat', 'toplam_tutar'].map((ad) =>
            form.get(ad).trim(),
        )
        if (![litre, fiyat, tutar].every((v) => sayi.test(v) && Number(ondalik(v)) > 0)) {
            setYerelHata('Litre, birim fiyat ve yakıt tutarına sıfırdan büyük sayılar girin.')
            return
        }
        kaydet.mutate({
            arac_id: Number(secilen),
            istasyon: form.get('istasyon') || null,
            tarih,
            saat: form.get('saat') || null,
            yakit_turu: form.get('yakit_turu'),
            litre: ondalik(litre),
            fiyat: ondalik(fiyat),
            toplam_tutar: ondalik(tutar),
            km: Number(km),
            km_kaynagi: kmKaynagi,
            tam_depo: form.get('tam_depo') === 'evet',
            fis_no: form.get('fis_no') || null,
            urun_adi: form.get('urun_adi') || null,
            fis_plakasi: fisPlakasi || null,
            fotografi_sakla: form.has('fotografi_sakla'),
            benzer_kaydi_onayla: form.has('benzer'),
            tutar_farkini_onayla: form.has('tutar_onay'),
            km_duzeltme_gerekcesi: form.get('km_gerekce')?.trim() || null,
        })
    }

    const ayrintiyiAc = sonuc.durum !== 'okundu' || !arac || tutarSorunu
    return (
        <form className={styles.onay} onSubmit={gonder}>
            <fieldset disabled={kaydet.isPending || taraniyor}>
                <div className={styles.fisBaslik}>
                    <h2>
                        <CheckCircle2 size={19} />{' '}
                        {sonuc.durum === 'okundu' ? 'Fiş başarıyla okundu' : 'Fişten Okunan Bilgiler'}
                    </h2>
                    <div className={styles.butonlar}>
                        {fisPlakasi && <Plaka deger={sabitPlaka(fisPlakasi)} />}
                        <p>
                            {[okunan.yakit_turu, okunan.toplam_tutar && para.format(okunan.toplam_tutar)]
                                .filter(Boolean)
                                .join(' · ')}
                        </p>
                    </div>
                    {sonuc.uyarilar.map((uyari) => (
                        <p className={styles.uyari} key={uyari}>
                            {uyari}
                        </p>
                    ))}
                    {sonuc.durum === 'yakit_bulunamadi' && (
                        <p className={styles.uyari}>
                            Bu belgede yeterli yakıt bilgisi bulunamadı. Yeniden çekebilir veya bilgileri elle
                            girebilirsiniz.
                        </p>
                    )}
                </div>
                <label>
                    Araç
                    <select
                        name="arac_id"
                        aria-label="Araç"
                        required
                        value={secilen}
                        onChange={(e) => {
                            setSecilen(e.target.value)
                            setKm('')
                            setKmKaynagi('manuel')
                        }}
                    >
                        <option value="">Araç seçin</option>
                        {araclar.map((a) => (
                            <option key={a.id} value={a.id}>
                                {a.plaka} · {a.marka} {a.model}
                            </option>
                        ))}
                    </select>
                </label>
                {!araclar.length && (
                    <p className={styles.uyari}>Fiş kaydı için öncelikle hesabınıza bir araç ekleyin.</p>
                )}
                {arac && fisPlakasi && sabitPlaka(arac.plaka) !== sabitPlaka(fisPlakasi) && (
                    <p className={styles.uyari}>
                        Fişte okunan plaka seçili araçtan farklı. Kaydetmeden önce aracı kontrol edin.
                    </p>
                )}
                <details open={ayrintiyiAc}>
                    <summary>Fiş bilgilerini kontrol et ve düzenle</summary>
                    <div className={styles.alanlar}>
                        {alanlar.map(([ad, etiket, tur, uzunluk]) => {
                            const deger = okunan[ad] == null ? '' : String(okunan[ad])
                            const zaman =
                                ad === 'tarih'
                                    ? {
                                          value: tarih,
                                          onChange: (e) => {
                                              setTarih(e.target.value)
                                              setKm('')
                                              setKmKaynagi('manuel')
                                          },
                                      }
                                    : { defaultValue: tur === 'decimal' ? deger.replace('.', ',') : deger }
                            return (
                                <label key={ad}>
                                    {etiket}
                                    <input
                                        name={ad}
                                        type={tur === 'decimal' ? 'text' : tur}
                                        {...zaman}
                                        maxLength={uzunluk || (tur === 'decimal' ? 14 : undefined)}
                                        max={ad === 'tarih' ? bugun() : undefined}
                                        step={ad === 'saat' ? 1 : undefined}
                                        inputMode={tur === 'decimal' ? 'decimal' : undefined}
                                        required={tur === 'decimal' || ad === 'tarih'}
                                    />
                                    {sonuc.dusuk_guven.includes(ad) && (
                                        <small className={styles.uyari}>Kontrol edin</small>
                                    )}
                                </label>
                            )
                        })}
                        <label>
                            Yakıt türü
                            <select name="yakit_turu" required defaultValue={okunan.yakit_turu || ''}>
                                <option value="">Yakıt türünü seçin</option>
                                {yakitTurleri.map((tur) => (
                                    <option key={tur}>{tur}</option>
                                ))}
                                <option>Diğer</option>
                            </select>
                            {sonuc.dusuk_guven.includes('yakit_turu') && (
                                <small className={styles.uyari}>Kontrol edin</small>
                            )}
                        </label>
                        <label>
                            Fiş plakası
                            <input
                                value={fisPlakasi}
                                onChange={(e) => setFisPlakasi(e.target.value.toUpperCase())}
                                maxLength={20}
                                autoComplete="off"
                            />
                            {sonuc.dusuk_guven.includes('plaka') && (
                                <small className={styles.uyari}>Plakayı fişle karşılaştırın.</small>
                            )}
                        </label>
                    </div>
                    <details>
                        <summary>Diğer fiş bilgileri</summary>
                        <div className={styles.alanlar}>
                            <label>
                                Fiş numarası
                                <input name="fis_no" maxLength={24} defaultValue={okunan.fis_no} />
                                {sonuc.dusuk_guven.includes('fis_no') && (
                                    <small className={styles.uyari}>Fiş numarasını kontrol edin.</small>
                                )}
                            </label>
                            <label>
                                Fişteki ürün adı
                                <input name="urun_adi" maxLength={80} defaultValue={okunan.urun_adi} />
                            </label>
                        </div>
                        <p>
                            {[
                                okunan.islem_no && 'İşlem no ' + okunan.islem_no,
                                okunan.pompa_no && 'Pompa ' + okunan.pompa_no,
                                okunan.kdv_tutari && 'KDV ' + para.format(okunan.kdv_tutari),
                                okunan.odeme_yontemi,
                            ]
                                .filter(Boolean)
                                .join(' · ')}
                        </p>
                    </details>
                </details>
                <div className={styles.tamamlama}>
                    <p>
                        {sonuc.durum === 'okundu'
                            ? 'Kilometreyi ve depo durumunu tamamlayın.'
                            : 'Güncel kilometre ve depo durumu'}
                    </p>
                    <label>
                        <span>
                            <Gauge size={17} /> Dolum sırasındaki kilometre
                        </span>
                        <input
                            type="number"
                            min="0"
                            max="5000000"
                            step="1"
                            inputMode="numeric"
                            value={km}
                            required
                            onChange={(e) => {
                                setKm(e.target.value)
                                setKmKaynagi('manuel')
                            }}
                        />
                    </label>
                    <div className={styles.butonlar}>
                        {eslesenOlcum && (
                            <button
                                type="button"
                                className="btn btn-outline"
                                onClick={() => {
                                    setKm(String(olcum.km))
                                    setKmKaynagi('arac_kaydi')
                                }}
                            >
                                Araç ölçümünü kullan ({olcum.km.toLocaleString('tr-TR')} km)
                            </button>
                        )}
                        <FotoSecici
                            ad="Gösterge Fotoğrafı Çek"
                            ikon={Camera}
                            kamera
                            sec={gosterge.mutate}
                            mesgul={gosterge.isPending}
                            ikincil
                        />
                        <FotoSecici
                            ad="Gösterge Görseli Seç"
                            ikon={ImagePlus}
                            sec={gosterge.mutate}
                            mesgul={gosterge.isPending}
                            ikincil
                        />
                    </div>
                    {gosterge.isPending && <p role="status">Gösterge okunuyor…</p>}
                    <Hata hata={gosterge.error} />
                    {gosterge.isSuccess && (
                        <p role="status">
                            {gosterge.data.km == null
                                ? 'Toplam kilometre okunamadı. Değeri elle girin.'
                                : 'Okunan toplam kilometre ' +
                                  gosterge.data.km.toLocaleString('tr-TR') +
                                  ' km. Değeri kontrol edin.'}
                        </p>
                    )}
                    {olcum?.km != null && tarih === bugun() && km !== '' && Number(km) < olcum.km && (
                        <p className={styles.uyari}>Girilen kilometre aracın son kaydından düşük.</p>
                    )}
                    <fieldset className={styles.depo}>
                        <legend>
                            <Fuel size={17} /> Depoyu tamamen doldurdunuz mu?
                        </legend>
                        <label>
                            <input type="radio" name="tam_depo" value="evet" required /> Evet, tam depo
                        </label>
                        <label>
                            <input type="radio" name="tam_depo" value="hayir" required /> Hayır, kısmi dolum
                        </label>
                    </fieldset>
                </div>
                {kmSorunu && (
                    <label>
                        Sayaç değişimi veya düzeltme gerekçesi
                        <textarea name="km_gerekce" minLength={3} maxLength={250} />
                    </label>
                )}
                {tutarSorunu && (
                    <label className={styles.secim}>
                        <input type="checkbox" name="tutar_onay" /> Fişteki gerçek yakıt tutarını doğruladım.
                    </label>
                )}
                {benzer && (
                    <>
                        <Link to={kayitBaglantisi(sorun)}>Benzer kaydı görüntüle</Link>
                        <label className={styles.secim}>
                            <input type="checkbox" name="benzer" /> Bu fiş farklı bir yakıt alımına ait.
                        </label>
                    </>
                )}
                <label className={styles.secim}>
                    <input type="checkbox" name="fotografi_sakla" defaultChecked /> Fiş fotoğrafını kendi geçmişimde sakla
                </label>
                <small className={styles.silik}>
                    Onaylanmamış fiş taslağı 24 saat erişilebilir. Saklanan fotoğrafı veya fiş kaydını
                    geçmişten istediğiniz zaman silebilirsiniz.
                </small>
            </fieldset>
            <Hata hata={kaydet.error} />
            {yerelHata && (
                <p role="alert" className={styles.uyari}>
                    {yerelHata}
                </p>
            )}
            <div className={styles.butonlar}>
                <button
                    className="btn btn-birincil"
                    disabled={kaydet.isPending || taraniyor || !arac || gosterge.isPending}
                >
                    {kaydet.isPending ? 'Kaydediliyor…' : 'Kaydet ve Analiz Et'}
                </button>
            </div>
        </form>
    )
}
