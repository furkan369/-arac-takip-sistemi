import { useRef, useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import {
    AlertTriangle, ArrowLeft, ArrowRight, CarFront, CheckCircle2, ClipboardList,
    Copy, ShieldCheck, Users, Wrench,
} from 'lucide-react'
import { Link, useNavigate, useParams } from 'react-router-dom'
import {
    BakimPlanlari, DosyaGorseli, Durum, Hata, IslemListesi, Plaka, Sayfala, Yukleniyor,
} from '../bilesenler/platform/PlatformBilesenleri'
import ServisKabul from '../bilesenler/platform/ServisKabul'
import { aracDavetiBaglantisi } from '../servisler/aracDaveti'
import { platformGetir, platformYaz, platformYukle } from '../servisler/servisPlatformu'
import { profilServisi } from '../servisler/api'
import styles from '../bilesenler/platform/Platform.module.css'

const isletmeAnahtari = ['platform', 'isletmeler']
const metrikler = [
    ['toplam', 'Kayıtlı araç'], ['bugun', 'Bugün işlem gören'], ['devam', 'Devam eden işlem'],
    ['tamamlandi', 'Tamamlanan işlem'], ['bakimi_yaklasan', 'Bakımı yaklaşan'],
]
const IZIN_ETIKETLERI = [
    ['fotograf_yukleme', 'Fotoğrafla araç tanıma ve yükleme'],
    ['arac_kabul', 'Yeni müşteri aracı kabul etme'],
    ['bakim_kaydi', 'Yeni bakım / iş emri oluşturma'],
    ['is_emri_tamamlama', 'Servis işlemlerini tamamlama'],
]

export default function ServisPaneli() {
    const { servisId, aracId } = useParams()
    const navigate = useNavigate()
    const profil = useQuery({ queryKey: ['me'], queryFn: profilServisi.getir })
    const sorgu = useQuery({
        queryKey: isletmeAnahtari,
        queryFn: () => platformGetir('/servis/isletmeler'),
    })
    const isletmeler = sorgu.data || []
    const isletme = servisId ? isletmeler.find((i) => String(i.id) === servisId) : isletmeler[0]
    const adminMi = profil.data?.rol === 'admin' || profil.data?.roller?.includes('platform_admin')

    return <div className={`${styles.sayfa} ${styles.servisDosyasi}`}>
        <header className={styles.baslik}>
            <div>
                <h1>{aracId ? 'Müşteri Aracı Servis Dosyası' : 'Oto Servis Yönetim Paneli'}</h1>
                {isletme && (
                    <p className={styles.silik}>
                        {isletme.ad} · {isletme.rol === 'sahip' ? 'İşletme Sahibi' : 'Servis Çalışanı (Usta)'}
                        {isletme.dogrulama_durumu === 'onaylandi' ? ' · Doğrulanmış İşletme' : ' · Doğrulama Beklemede'}
                    </p>
                )}
            </div>
            {isletmeler.length > 1 && <label className={styles.form}>İşletme
                <select value={isletme?.id || ''} onChange={(e) => navigate(`/servis/${e.target.value}`)} aria-label="İşletme seç">
                    {!isletme && <option value="">İşletme seçin</option>}
                    {isletmeler.map((i) => <option value={i.id} key={i.id}>{i.ad}</option>)}
                </select>
            </label>}
        </header>
        <Hata hata={sorgu.error} />
        {sorgu.isPending && <Yukleniyor />}
        {sorgu.isSuccess && (isletme
            ? aracId
                ? <ServisDosyasi key={`${isletme.id}/${aracId}`} isletme={isletme} aracId={aracId} />
                : <ServisOzet key={isletme.id} isletme={isletme} />
            : <section className={styles.kart}>
                <h2>Servis İşletmesi Yetkisi Gerekiyor</h2>
                <p className={styles.silik}>
                    {servisId
                        ? 'Bu servis işletmesine erişim yetkiniz bulunmuyor.'
                        : 'Hesabınıza bağlı bir oto servis işletmesi bulunamadı. Bireysel araç sahibiyseniz kendi araç panelinize dönebilir, bir servis işletmesinde çalışıyorsanız işletme sahibinin verdiği personel davet kodunu aşağıdan kullanabilirsiniz.'}
                </p>
                <div className={styles.butonlar}>
                    <Link to="/aracim" className={styles.birincil}><CarFront size={18} /> Bireysel Panelime (Aracım) Dön</Link>
                </div>
            </section>)}
        {sorgu.isSuccess && !aracId && <IsletmeyeKatil adminMi={adminMi} aktifIsletmeVar={!!isletme} />}
        {adminMi && !aracId && <AdminIsletmeDogrulama />}
    </div>
}

function IsletmeyeKatil({ adminMi, aktifIsletmeVar }) {
    const istemci = useQueryClient()
    const navigate = useNavigate()
    const katil = useMutation({
        mutationFn: (kod) => platformYaz('post', '/servis/personel-katil', { kod }),
        onSuccess: async ({ servis_id }) => {
            await istemci.invalidateQueries({ queryKey: isletmeAnahtari })
            await istemci.invalidateQueries({ queryKey: ['me'] })
            navigate(`/servis/${servis_id}`)
        },
    })
    return <div className={styles.ikiSutun}>
        <section className={styles.kart}>
            <details open={!aktifIsletmeVar}>
                <summary>Başka bir işletmeye personel davet koduyla katıl</summary>
                <p className={styles.silik}>Servis çalışanları için. Araç sahibi kodunuz varsa <Link to="/aracim#arac-eslestir">Araç eşleştir</Link> bölümünü açın.</p>
                <form className={styles.form} onSubmit={(e) => {
                    e.preventDefault()
                    katil.mutate(new FormData(e.currentTarget).get('kod').trim())
                }}>
                    <label>Personel davet kodu<input name="kod" minLength={43} maxLength={43} autoComplete="off" required /></label>
                    <button className={styles.ikincil} disabled={katil.isPending}>İşletmeye katıl</button>
                </form>
                {katil.error?.response?.status === 404
                    ? <p className={styles.hata} role="alert">Geçerli personel daveti bulunamadı. Araç sahibi kodunu <Link to="/aracim#arac-eslestir">Araç eşleştir</Link> bölümünde kullanın.</p>
                    : <Hata hata={katil.error} />}
            </details>
        </section>
        {adminMi && <IsletmeKur />}
    </div>
}

function AdminIsletmeDogrulama() {
    const istemci = useQueryClient()
    const sorgu = useQuery({
        queryKey: ['platform', 'tum-isletmeler'],
        queryFn: () => platformGetir('/servis/tum-isletmeler'),
    })
    const guncelle = useMutation({
        mutationFn: ({ id, dogrulama_durumu }) =>
            platformYaz('patch', `/servis/isletmeler/${id}/dogrulama`, { dogrulama_durumu }),
        onSuccess: () => {
            istemci.invalidateQueries({ queryKey: ['platform', 'tum-isletmeler'] })
            istemci.invalidateQueries({ queryKey: isletmeAnahtari })
        },
    })
    if (!sorgu.data?.length) return null
    return <section className={styles.kart}>
        <h2 className={styles.butonlar}><ShieldCheck size={19} /> İşletme Doğrulama Yönetimi (Platform Yöneticisi)</h2>
        <ul className={styles.liste}>
            {sorgu.data.map((isl) => (
                <li key={isl.id}>
                    <div>
                        <strong>{isl.ad}</strong>{' '}
                        <small className={styles.silik}>
                            ({isl.dogrulama_durumu}) {isl.vergi_no ? `· Vergi No: ${isl.vergi_no}` : ''}
                        </small>
                    </div>
                    <div className={styles.butonlar}>
                        {isl.dogrulama_durumu !== 'onaylandi' && (
                            <button
                                type="button"
                                className={styles.birincil}
                                disabled={guncelle.isPending}
                                onClick={() => guncelle.mutate({ id: isl.id, dogrulama_durumu: 'onaylandi' })}
                            >
                                Doğrula ve Onayla
                            </button>
                        )}
                        {isl.dogrulama_durumu === 'onaylandi' && (
                            <button
                                type="button"
                                className={styles.ikincil}
                                disabled={guncelle.isPending}
                                onClick={() => guncelle.mutate({ id: isl.id, dogrulama_durumu: 'beklemede' })}
                            >
                                Doğrulamayı Kısıtla
                            </button>
                        )}
                    </div>
                </li>
            ))}
        </ul>
    </section>
}

function IsletmeKur() {
    const istemci = useQueryClient()
    const [acik, setAcik] = useState(false)
    const kullanicilar = useQuery({
        queryKey: ['platform', 'isletme-sahibi-adaylari'],
        queryFn: () => platformGetir('/kullanicilar/'),
        enabled: acik,
    })
    const kur = useMutation({
        mutationFn: (girdi) => platformYaz('post', '/servis/isletmeler', girdi),
        onSuccess: () => istemci.invalidateQueries({ queryKey: isletmeAnahtari }),
    })
    return <section className={styles.kart}>
        <details onToggle={(e) => setAcik(e.currentTarget.open)}>
            <summary>İşletme oluştur</summary>
            <form className={styles.form} onSubmit={(e) => {
                e.preventDefault()
                const form = new FormData(e.currentTarget)
                kur.mutate({ ad: form.get('ad'), sahip_id: Number(form.get('sahip')) })
            }}>
                <label>İşletme adı<input name="ad" minLength={2} maxLength={100} required /></label>
                <label>İşletme sahibi<select name="sahip" required defaultValue="">
                    <option value="" disabled>Kullanıcı seçin</option>
                    {kullanicilar.data?.filter((k) => k.aktif_mi).map((k) => <option key={k.id} value={k.id}>{k.ad_soyad} ({k.email})</option>)}
                </select></label>
                <button className={styles.birincil} disabled={kur.isPending || kullanicilar.isPending}>İşletmeyi oluştur</button>
                <Hata hata={kullanicilar.error || kur.error} />
                {kur.isSuccess && <p className={styles.bildirim} role="status">{kur.data.ad} kuruldu.</p>}
            </form>
        </details>
    </section>
}

function IsletmeDogrulamaUyarisi({ isletme }) {
    const istemci = useQueryClient()
    const tamamla = useMutation({
        mutationFn: (girdi) => platformYaz('patch', `/servis/${isletme.id}/dogrulama-bilgileri`, girdi),
        onSuccess: () => {
            istemci.invalidateQueries({ queryKey: isletmeAnahtari })
            istemci.invalidateQueries({ queryKey: ['me'] })
        },
    })
    if (isletme.dogrulama_durumu === 'onaylandi') return null
    return <section className={styles.kart} role="region" aria-label="İşletme doğrulama durumu">
        <h2 className={styles.butonlar}><AlertTriangle size={19} /> İşletme Doğrulaması Tamamlanmadı (Sınırlı Mod)</h2>
        <p className={styles.silik}>
            İşletme doğrulaması tamamlanana kadar <strong>Müşteri Araç Eşleştirme Daveti</strong> ve <strong>Personel Davet Kodu Oluşturma</strong> özellikleri güvenlik amacıyla sınırlandırılmıştır.
            Servis içi araç kabul ve bakım testi işlemlerini kullanabilirsiniz.
        </p>
        {isletme.rol === 'sahip' && (
            <form className={styles.form} onSubmit={(e) => {
                e.preventDefault()
                const form = new FormData(e.currentTarget)
                tamamla.mutate({
                    vergi_no: form.get('vergi_no'),
                    dogrulama_bilgisi: form.get('dogrulama_bilgisi') || null,
                    telefon: form.get('telefon') || null,
                    adres: form.get('adres') || null,
                })
            }}>
                <div className={styles.alanlar}>
                    <label>Vergi / Esnaf Sicil No<input name="vergi_no" defaultValue={isletme.vergi_no || ''} minLength={5} maxLength={50} required /></label>
                    <label>Vergi Dairesi / Oda Bilgisi<input name="dogrulama_bilgisi" defaultValue={isletme.dogrulama_bilgisi || ''} maxLength={255} /></label>
                    <label>İşletme Telefonu<input name="telefon" defaultValue={isletme.telefon || ''} maxLength={30} /></label>
                    <label>İşletme Adresi<input name="adres" defaultValue={isletme.adres || ''} maxLength={500} /></label>
                </div>
                <button className={styles.birincil} disabled={tamamla.isPending}>
                    {tamamla.isPending ? 'Doğrulanıyor…' : 'Doğrulama Bilgilerini Kaydet ve Etkinleştir'}
                </button>
                <Hata hata={tamamla.error} />
            </form>
        )}
    </section>
}

function ServisOzet({ isletme }) {
    const kok = `/servis/${isletme.id}`
    const navigate = useNavigate()
    const [filtre, setFiltre] = useState('')
    const [atlama, setAtlama] = useState(0)
    const [gecmisAtlama, setGecmisAtlama] = useState(0)
    const izinler = isletme.izinler || { fotograf_yukleme: true, arac_kabul: true, bakim_kaydi: true, is_emri_tamamlama: true }
    const panel = useQuery({
        queryKey: ['platform', kok, 'panel'],
        queryFn: () => platformGetir(`${kok}/panel`),
    })
    const liste = useQuery({
        queryKey: ['platform', kok, 'araclar', filtre, atlama],
        queryFn: () => platformGetir(`${kok}/araclar`, { q: filtre, atlama }),
    })
    const servisGecmisi = useQuery({
        queryKey: ['platform', kok, 'genel-is-emirleri', gecmisAtlama],
        queryFn: () => platformGetir(`${kok}/is-emirleri`, { atlama: gecmisAtlama }),
    })
    const araclar = liste.data || []
    return <>
        <IsletmeDogrulamaUyarisi isletme={isletme} />
        <Hata hata={panel.error} />
        {panel.isPending && <Yukleniyor />}
        {panel.data && <div className={styles.metrikler} aria-label="Servis özeti">{metrikler.map(([alan, ad]) => (
            <div className={styles.metrik} key={alan}><strong>{panel.data[alan]}</strong><span>{ad}</span></div>
        ))}</div>}
        <div id="arac-tani" className={styles.ikiSutun}>
            {izinler.fotograf_yukleme || izinler.arac_kabul ? (
                <ServisKabul kok={kok} ac={(id) => navigate(`${kok}/araclar/${id}`)} />
            ) : (
                <section className={styles.kart}>
                    <h2>Fotoğrafla Araç Tanı ve Araç Kabul</h2>
                    <p className={styles.silik}>İşletme sahibi tarafından fotoğraf yükleme ve araç kabul yetkiniz sınırlandırılmıştır.</p>
                </section>
            )}
            <section className={`${styles.kart} ${styles.yigin}`}>
                <h2 id="servis-araclari">Müşteri Araçları</h2>
                <div className={styles.form}><label>Plakaya göre filtrele
                    <input type="search" value={filtre} onChange={(e) => { setFiltre(e.target.value); setAtlama(0) }}
                        placeholder="Plaka yazın" maxLength={20} autoComplete="off" />
                </label></div>
                <Hata hata={liste.error} />
                {liste.isPending && <Yukleniyor />}
                {liste.isSuccess && (!araclar.length ? <p className={styles.silik}>Bu aramaya uygun araç bulunamadı.</p>
                    : <AracListesi araclar={araclar} kok={kok} />)}
                <Sayfala baslangic={atlama} uzunluk={araclar.length} degistir={setAtlama} />
                {panel.data?.son_araclar.length > 0 && !filtre && <>
                    <h3>Son işlem gören / eklenen araçlar</h3><AracListesi araclar={panel.data.son_araclar} kok={kok} />
                </>}
            </section>
        </div>

        <section id="servis-gecmisi" className={styles.kart}>
            <h2 className={styles.butonlar}><ClipboardList size={20} /> Servis Geçmişi (İşletme İşlemleri)</h2>
            <p className={styles.silik}>İşletmenizde müşteri araçlarına uygulanan bakım, onarım ve kontrol kayıtları.</p>
            <Hata hata={servisGecmisi.error} />
            {servisGecmisi.isPending && <Yukleniyor />}
            {servisGecmisi.data && (
                servisGecmisi.data.length === 0 ? (
                    <p className={styles.silik}>Henüz kayıtlı servis işlemi bulunmuyor. Müşteri aracını seçerek yeni bakım kaydı ekleyebilirsiniz.</p>
                ) : (
                    <>
                        <ul className={styles.liste}>
                            {servisGecmisi.data.map((emir) => (
                                <li key={emir.id}>
                                    <div className={styles.yigin}>
                                        <span className={styles.butonlar}>
                                            <Plaka deger={emir.plaka} />
                                            <strong>{emir.marka} {emir.model}</strong>
                                            <Durum deger={emir.durum} />
                                        </span>
                                        <small className={styles.silik}>
                                            {emir.tarih} · {emir.km?.toLocaleString('tr-TR')} km · {emir.kategori} · {emir.islemler?.join(', ')} (Usta: {emir.usta})
                                        </small>
                                    </div>
                                    <Link className={styles.baglanti} to={`${kok}/araclar/${emir.arac_id}`}>
                                        Araç dosyası <ArrowRight size={16} />
                                    </Link>
                                </li>
                            ))}
                        </ul>
                        <Sayfala baslangic={gecmisAtlama} uzunluk={servisGecmisi.data.length} degistir={setGecmisAtlama} />
                    </>
                )
            )}
        </section>

        <div id="personel-yonetimi" className={styles.ikiSutun}>
            <section className={styles.kart}>
                <h2>İşletmenin servis erişim kodu</h2>
                <p className={styles.silik}>Aracı hesabında kayıtlı olan müşteri bu kodu Aracım → Servis erişimi bölümünde kullanarak işletmenize izin verebilir.</p>
                <p className={styles.kod}>{isletme.erisim_kodu}</p>
            </section>
            {isletme.rol === 'sahip' && <Personel kok={kok} dogrulamaDurumu={isletme.dogrulama_durumu} />}
        </div>
    </>
}

function AracListesi({ araclar, kok }) {
    return <ul className={styles.liste}>{araclar.map((arac) => <li key={arac.id}>
        <span className={styles.butonlar}><Plaka deger={arac.plaka} /> <span>{arac.marka} {arac.model}</span></span>
        <Link className={styles.baglanti} to={`${kok}/araclar/${arac.id}`}>Yeni Bakım &amp; Servis Dosyası <ArrowRight size={16} /></Link>
    </li>)}</ul>
}

function Personel({ kok, dogrulamaDurumu }) {
    const istemci = useQueryClient()
    const sorgu = useQuery({
        queryKey: ['platform', kok, 'personel'],
        queryFn: () => platformGetir(`${kok}/personel`),
    })
    const davet = useMutation({ mutationFn: () => platformYaz('post', `${kok}/personel-davet`) })
    const iptal = useMutation({
        mutationFn: (kod) => platformYaz('delete', `${kok}/personel-davet`, { kod }),
        onSuccess: davet.reset,
    })
    const cikar = useMutation({
        mutationFn: (id) => platformYaz('delete', `${kok}/personel/${id}`),
        onSuccess: () => istemci.invalidateQueries({ queryKey: ['platform', kok, 'personel'] }),
    })
    const izinGuncelle = useMutation({
        mutationFn: ({ id, izinler }) => platformYaz('patch', `${kok}/personel/${id}/izinler`, izinler),
        onSuccess: () => istemci.invalidateQueries({ queryKey: ['platform', kok, 'personel'] }),
    })
    return <section className={`${styles.kart} ${styles.yigin}`}>
        <h2>Personel Yönetimi</h2>
        <Hata hata={sorgu.error || davet.error || iptal.error || cikar.error || izinGuncelle.error} />
        {sorgu.isPending && <Yukleniyor />}
        <ul className={styles.liste}>{sorgu.data?.map((kisi) => <li key={kisi.id} className={styles.yigin}>
            <div className={styles.satir}>
                <span>
                    <strong>{kisi.ad}</strong>{' '}
                    <small className={styles.silik}>
                        {kisi.rol === 'sahip' ? 'İşletme sahibi' : kisi.aktif ? 'Servis Çalışanı (Usta)' : 'Erişim kapalı'}
                    </small>
                </span>
                {kisi.aktif && kisi.rol === 'usta' && (
                    <button className={styles.ikincil} disabled={cikar.isPending} onClick={() => cikar.mutate(kisi.id)}>
                        Erişimi kaldır
                    </button>
                )}
            </div>
            {kisi.aktif && kisi.rol === 'usta' && kisi.izinler && (
                <details>
                    <summary>Çalışan yetkilerini düzenle</summary>
                    <div className={styles.yigin}>
                        {IZIN_ETIKETLERI.map(([anahtar, etiket]) => (
                            <label key={anahtar} className={styles.butonlar}>
                                <input
                                    type="checkbox"
                                    checked={!!kisi.izinler[anahtar]}
                                    disabled={izinGuncelle.isPending}
                                    onChange={(e) =>
                                        izinGuncelle.mutate({
                                            id: kisi.id,
                                            izinler: { ...kisi.izinler, [anahtar]: e.target.checked },
                                        })
                                    }
                                />
                                <span>{etiket}</span>
                            </label>
                        ))}
                    </div>
                </details>
            )}
        </li>)}</ul>
        {dogrulamaDurumu && dogrulamaDurumu !== 'onaylandi' ? (
            <p className={styles.silik}>Personel daveti oluşturmak için önce işletme doğrulamasını tamamlayın.</p>
        ) : (
            <>
                {!davet.data && <button className={styles.ikincil} disabled={davet.isPending} onClick={() => davet.mutate()}><Users size={17} /> Personel daveti oluştur</button>}
                {davet.data && <DavetKodu davet={davet.data} iptal={iptal} />}
            </>
        )}
    </section>
}

function DavetKodu({ davet, iptal, plaka }) {
    const [kopya, setKopya] = useState(null)
    const baglanti = plaka ? aracDavetiBaglantisi(plaka, davet.kod) : null

    async function baglantiyiKopyala() {
        try {
            await navigator.clipboard.writeText(baglanti)
            setKopya('kopyalandi')
        } catch {
            setKopya('elle')
        }
    }

    return <div className={styles.yigin}>
        <p className={styles.silik}>{plaka ? 'Araç sahibi eşleştirme kodu' : 'Personel davet kodu'}. Tek kullanım. Bitiş {new Date(davet.son_gecerlilik).toLocaleString('tr-TR', { timeZone: 'Europe/Istanbul' })}.</p>
        <p className={styles.kod}>{davet.kod}</p>
        {baglanti && <p className={styles.silik}>Bağlantıyı araç sahibine verin. Araç sahibi, kendi hesabıyla giriş yapıp eşleştirmeyi onaylar.</p>}
        {kopya === 'kopyalandi' && <p role="status">Araç sahibi bağlantısı kopyalandı.</p>}
        {kopya === 'elle' && <label className={styles.form}>Araç sahibi bağlantısı<input value={baglanti} readOnly onFocus={(e) => e.target.select()} /></label>}
        <div className={styles.butonlar}>
            {baglanti && <button className={styles.birincil} onClick={baglantiyiKopyala}><Copy size={17} /> Araç sahibi bağlantısını kopyala</button>}
            <button className={styles.ikincil} disabled={iptal.isPending} onClick={() => iptal.mutate(davet.kod)}>Daveti iptal et</button>
        </div>
    </div>
}

function ServisDosyasi({ isletme, aracId }) {
    const [atlama, setAtlama] = useState(0)
    const istemci = useQueryClient()
    const kok = `/servis/${isletme.id}`
    const yol = `${kok}/araclar/${aracId}`
    const yenile = () => istemci.invalidateQueries({ queryKey: ['platform', kok] })
    const arac = useQuery({ queryKey: ['platform', kok, aracId], queryFn: () => platformGetir(yol) })
    const gecmis = useQuery({
        queryKey: ['platform', kok, aracId, 'is-emirleri', atlama],
        queryFn: () => platformGetir(`${yol}/is-emirleri`, { atlama }),
        enabled: arac.isSuccess,
    })
    const davet = useMutation({ mutationFn: () => platformYaz('post', `${yol}/esleme-daveti`) })
    const iptal = useMutation({
        mutationFn: (kod) => platformYaz('delete', `${yol}/esleme-daveti`, { kod }),
        onSuccess: davet.reset,
    })
    return <>
        <Link to={kok} className={styles.baglanti}><ArrowLeft size={18} /> Servis paneli</Link>
        <Hata hata={arac.error} />
        {arac.isPending && <Yukleniyor />}
        {arac.data && <>
            <div className={styles.ikiSutun}>
                <section className={`${styles.kart} ${styles.aracBilgisi}`}>
                    {arac.data.fotograf_id ? <DosyaGorseli yol={`${kok}/dosyalar/${arac.data.fotograf_id}`} aciklama="Araç fotoğrafı" />
                        : <div className={styles.fotoYeri} role="img" aria-label="Araç fotoğrafı yok"><CarFront size={40} /></div>}
                    <Plaka deger={arac.data.plaka} />
                    <strong>{arac.data.marka} {arac.data.model}</strong>
                    <p className={styles.silik}>{arac.data.yil} · {arac.data.km == null ? 'Kilometre kaydı yok' : `${arac.data.km.toLocaleString('tr-TR')} km`}</p>
                    {arac.data.son_bakim && <p className={styles.silik}>Son bakım {arac.data.son_bakim.tarih} · {arac.data.son_bakim.km.toLocaleString('tr-TR')} km</p>}
                    {isletme.izinler?.bakim_kaydi !== false && (
                        <Link to={`${kok}/yeni-bakim?arac=${aracId}`} className={styles.birincil}>
                            <Wrench size={18} /> Yeni Bakım Kaydı
                        </Link>
                    )}
                    {isletme.rol === 'sahip' && !arac.data.sahip_eslendi && <>
                        {davet.data ? <DavetKodu key={davet.data.kod} davet={davet.data} iptal={iptal} plaka={arac.data.plaka} /> : <>
                            <p className={styles.silik}>Aracı doğruladığınız sahibine eşleştirme kodu verin.</p>
                            <button className={styles.ikincil} disabled={davet.isPending} onClick={() => davet.mutate()}>Araç sahibi eşleştirme kodu oluştur</button>
                        </>}
                        <Hata hata={davet.error || iptal.error} />
                    </>}
                </section>
                <BakimPlanlari planlar={arac.data.planlar} />
            </div>
            <section className={styles.kart}>
                <h2>Bu Aracın Servis Geçmişi</h2>
                <Hata hata={gecmis.error} />
                {gecmis.isPending && <Yukleniyor />}
                {gecmis.data && <>
                    <IslemListesi kayitlar={gecmis.data} dosyaKoku={`${kok}/dosyalar`}
                        islemler={(kayit) => <IsEmriIslemleri kayit={kayit} yol={`${yol}/is-emirleri/${kayit.id}`} sahip={isletme.rol === 'sahip'} baslatabilir={isletme.izinler?.bakim_kaydi !== false} tamamlayabilir={isletme.izinler?.is_emri_tamamlama !== false} yenile={yenile} />} />
                    <Sayfala baslangic={atlama} uzunluk={gecmis.data.length} degistir={setAtlama} />
                </>}
            </section>
        </>}
    </>
}

function IsEmriIslemleri({ kayit, yol, sahip, baslatabilir, tamamlayabilir, yenile }) {
    const aciklama = useRef(null)
    const guncelle = useMutation({
        mutationFn: ({ islem, veri }) => platformYaz('post', `${yol}/${islem}`, veri),
        onSuccess: () => { if (aciklama.current) aciklama.current.open = false; yenile() },
    })
    const yukle = useMutation({
        mutationFn: (dosya) => platformYukle(`${yol}/dosyalar`, dosya),
        onSuccess: yenile,
    })
    if (kayit.durum === 'iptal') return null
    return <div className={styles.yigin}>
        <div className={styles.butonlar}>
            {kayit.durum === 'bekliyor' && kayit.duzenleyebilir && baslatabilir && <button type="button" className={styles.birincil} disabled={guncelle.isPending}
                onClick={() => guncelle.mutate({ islem: 'baslat' })}>İşi Başlat</button>}
            {kayit.durum === 'devam' && kayit.duzenleyebilir && tamamlayabilir && <button className={styles.birincil} disabled={guncelle.isPending}
                onClick={() => guncelle.mutate({ islem: 'tamamla' })}>Tamamla</button>}
            {kayit.duzenleyebilir && <label className={styles.yukleme}>
                <span className={styles.ikincil}>{yukle.isPending ? 'Yükleniyor…' : 'Fotoğraf veya belge ekle'}</span>
                <input type="file" aria-label="İşleme fotoğraf veya belge ekle" accept="image/jpeg,image/png,image/webp,application/pdf"
                    disabled={yukle.isPending} onChange={(e) => {
                        const dosya = e.target.files?.[0]
                        e.target.value = ''
                        if (dosya) yukle.mutate(dosya)
                    }} />
            </label>}
        </div>
        {sahip && <details ref={aciklama}>
            <summary>Kaydı gerekçeyle iptal et</summary>
            <form className={styles.form} onSubmit={(e) => {
                e.preventDefault()
                guncelle.mutate({ islem: 'iptal', veri: { gerekce: new FormData(e.currentTarget).get('gerekce') } })
            }}>
                <label>İptal gerekçesi<input name="gerekce" minLength={5} maxLength={500} required /></label>
                <button className={styles.ikincil} disabled={guncelle.isPending}>Kaydı iptal et</button>
            </form>
        </details>}
        <Hata hata={guncelle.error || yukle.error} />
    </div>
}
