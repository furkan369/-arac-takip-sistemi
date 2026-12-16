import { useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { Bell, CarFront, Fuel, Gauge, Link2, PlusCircle, Receipt, ShieldAlert, Wrench } from 'lucide-react'
import { Link, useLocation, useNavigate, useParams } from 'react-router-dom'
import {
    BakimPlanlari, DosyaGorseli, Durum, Hata, IslemListesi, Plaka, Sayfala, Yukleniyor,
} from '../bilesenler/platform/PlatformBilesenleri'
import { platformGetir, platformYaz } from '../servisler/servisPlatformu'
import { profilServisi } from '../servisler/api'
import { aracDavetiOku } from '../servisler/aracDaveti'
import styles from '../bilesenler/platform/Platform.module.css'

const kok = '/aracim'
const kaynaklar = { servis: 'Servis ölçümü', arac_sahibi: 'Araç sahibi girişi', eski_kayit: 'Önceki araç kaydı' }

export default function Aracim({ sadeceBildirim = false }) {
    const { aracId } = useParams()
    const { hash, state } = useLocation()
    const davet = aracDavetiOku(hash)
    const eslestirmeAcik = !!davet || hash === '#arac-eslestir'
    const [atlama, setAtlama] = useState(0)
    const [yeniAracAcik, setYeniAracAcik] = useState(false)
    const liste = useQuery({
        queryKey: ['platform', kok, 'araclar', atlama],
        queryFn: () => platformGetir(`${kok}/araclar`, { atlama }),
        enabled: !sadeceBildirim,
    })
    const araclar = liste.data || []
    const seciliId = aracId || araclar[0]?.id
    return <div className={`${styles.sayfa} ${styles.sahip}`}>
        <header className={styles.baslik}>
            <div>
                <h1>{sadeceBildirim ? 'Bildirimlerim ve Bakım Hatırlatmalarım' : 'Aracım – Bireysel Araç Takip Paneli'}</h1>
                <p className={styles.silik}>
                    {sadeceBildirim
                        ? 'Yaklaşan bakım kilometresi ve araç bildirimleriniz'
                        : 'Aracınızı, bakım geçmişinizi, yakıt fişlerinizi ve harcamalarınızı tek ekrandan yönetin.'}
                </p>
            </div>
            <div className={styles.butonlar}>
                <Link to="/yakit" className={styles.ikincil}>
                    <Fuel size={18} /> Yakıt Takibim
                </Link>
                <Link to="/harcamalar" className={styles.ikincil}>
                    <Receipt size={18} /> Harcamalarım
                </Link>
                <Link to={sadeceBildirim ? kok : '/hatirlaticilar'} className={styles.ikincil}>
                    {sadeceBildirim ? <><CarFront size={18} /> Aracıma dön</> : <><Bell size={18} /> Bildirimlerim</>}
                </Link>
            </div>
        </header>
        {sadeceBildirim ? <Bildirimler /> : <>
            {state?.eslendi && <p role="status" className={styles.bildirim}>Araç hesabınıza eklendi.</p>}
            {eslestirmeAcik && <AracEsle key={hash} davet={davet} />}
            <Hata hata={liste.error} />
            {liste.isPending && <Yukleniyor />}
            {liste.isSuccess && (araclar.length > 1 || atlama > 0 || araclar.length === 30) && <section className={styles.kart}>
                <div className={styles.satir}>
                    <h2>Araçlarım</h2>
                    <button type="button" className={styles.ikincil} onClick={() => setYeniAracAcik(!yeniAracAcik)}>
                        <PlusCircle size={17} /> {yeniAracAcik ? 'Formu kapat' : 'Yeni araç ekle'}
                    </button>
                </div>
                <div className={styles.butonlar}>{araclar.map((arac) => <Link key={arac.id} to={`${kok}/${arac.id}`}
                    className={String(seciliId) === String(arac.id) ? styles.birincil : styles.ikincil}>
                    {arac.marka} <Plaka deger={arac.plaka} />
                </Link>)}</div>
                <Sayfala baslangic={atlama} uzunluk={araclar.length} degistir={setAtlama} />
            </section>}
            {yeniAracAcik && <BireyselAracEkle kapat={() => setYeniAracAcik(false)} />}
            {seciliId ? <AracimDetay key={seciliId} aracId={seciliId} yeniAracAc={() => setYeniAracAcik(true)} /> : liste.isSuccess && <section className={styles.kart}>
                <h2>Henüz kayıtlı aracınız bulunmuyor</h2>
                <p className={styles.silik}>
                    Aracınız daha önce bir serviste işlem gördüyse servisin verdiği tek kullanımlık eşleştirme kodunu kullanabilir,
                    henüz sistemde kayıtlı değilse kendi araç kaydınızı doğrudan oluşturabilirsiniz.
                </p>
                {!yeniAracAcik && (
                    <div className={styles.butonlar}>
                        <button type="button" className={styles.birincil} onClick={() => setYeniAracAcik(true)}>
                            <PlusCircle size={18} /> Kendi Aracımı Ekle
                        </button>
                    </div>
                )}
            </section>}
            <div className={styles.ikiSutun}>
                {!eslestirmeAcik && <AracEsle />}
                {!yeniAracAcik && seciliId && <BireyselAracEkle />}
            </div>
        </>}
    </div>
}

function BireyselAracEkle({ kapat }) {
    const istemci = useQueryClient()
    const navigate = useNavigate()
    const simdikiYil = new Date().getFullYear()
    const ekle = useMutation({
        mutationFn: (girdi) => platformYaz('post', `${kok}/araclar`, girdi),
        onSuccess: ({ id }) => {
            istemci.invalidateQueries({ queryKey: ['platform', kok] })
            istemci.invalidateQueries({ queryKey: ['araclar'] })
            istemci.invalidateQueries({ queryKey: ['filo-ozeti'] })
            if (kapat) kapat()
            navigate(`${kok}/${id}`, { state: { eslendi: true } })
        },
    })
    return <section className={styles.kart}>
        <h2 className={styles.butonlar}><PlusCircle size={19} /> Yeni Araç Kaydı Oluştur</h2>
        <p className={styles.silik}>
            Aracınız henüz herhangi bir serviste kayıtlı değilse plaka, marka, model ve kilometre bilgileriyle hesabınıza ekleyin.
        </p>
        <form className={styles.form} onSubmit={(e) => {
            e.preventDefault()
            const form = new FormData(e.currentTarget)
            const eleman = e.currentTarget
            ekle.mutate({
                plaka: form.get('plaka'),
                marka: form.get('marka'),
                model: form.get('model'),
                yil: Number(form.get('yil')),
                km: Number(form.get('km')),
            }, { onSuccess: () => eleman.reset() })
        }}>
            <div className={styles.alanlar}>
                <label>Plaka<input name="plaka" maxLength={20} placeholder="34 ABC 123" required /></label>
                <label>Marka<input name="marka" maxLength={50} placeholder="Örn: Renault" required /></label>
                <label>Model<input name="model" maxLength={50} placeholder="Örn: Clio" required /></label>
                <label>Model Yılı<input name="yil" type="number" min={1950} max={simdikiYil + 1} defaultValue={simdikiYil} required /></label>
                <label>Güncel Kilometre<input name="km" type="number" min={0} max={5000000} placeholder="Örn: 45000" required /></label>
            </div>
            <div className={styles.butonlar}>
                <button className={styles.birincil} disabled={ekle.isPending}>
                    {ekle.isPending ? 'Kaydediliyor…' : 'Aracımı Oluştur'}
                </button>
                {kapat && <button type="button" className={styles.ikincil} onClick={kapat}>Vazgeç</button>}
            </div>
            <Hata hata={ekle.error} />
        </form>
    </section>
}

function AracEsle({ davet }) {
    const istemci = useQueryClient()
    const navigate = useNavigate()
    const { hash } = useLocation()
    const profilSorgusu = useQuery({ queryKey: ['me'], queryFn: profilServisi.getir, enabled: !!davet })
    const profil = profilSorgusu.data
    const esle = useMutation({
        mutationFn: (girdi) => platformYaz('post', `${kok}/esle`, girdi),
        onSuccess: ({ id }) => {
            istemci.invalidateQueries({ queryKey: ['platform', kok] })
            istemci.invalidateQueries({ queryKey: ['araclar'] })
            istemci.invalidateQueries({ queryKey: ['filo-ozeti'] })
            navigate(`${kok}/${id}`, { replace: !!davet, state: { eslendi: true } })
        },
    })
    return <section id="arac-eslestir" className={styles.kart}>
        <h2 className={styles.butonlar}><Link2 size={19} /> Araç eşleştir</h2>
        <p className={styles.silik}>{davet && profil
            ? `Bu araç ${profil.email} hesabına eklenecek. Devam etmeden önce hesabınızı ve plakayı kontrol edin.`
            : 'Servisin aracınız için oluşturduğu tek kullanımlık eşleştirme kodunu kullanın.'}</p>
        {davet && <Link className={styles.baglanti} to={{ pathname: '/giris', hash }}>Başka hesapla giriş yap</Link>}
        <form className={styles.form} onSubmit={(e) => {
            e.preventDefault()
            const form = new FormData(e.currentTarget)
            const eleman = e.currentTarget
            esle.mutate({ plaka: form.get('plaka'), kod: form.get('kod').trim() }, { onSuccess: () => eleman.reset() })
        }}>
            <div className={styles.alanlar}>
                <label>Plaka<input name="plaka" defaultValue={davet?.plaka} maxLength={20} placeholder="42 ABC 123" required /></label>
                <label>Araç sahibi eşleştirme kodu<input name="kod" defaultValue={davet?.kod} minLength={43} maxLength={43} autoComplete="off" required /></label>
            </div>
            <button className={styles.birincil} disabled={esle.isPending || (!!davet && !profil)}>{esle.isPending ? 'Eşleştiriliyor…' : 'Aracı hesabıma ekle'}</button>
            {davet && profilSorgusu.isError && <Hata hata={profilSorgusu.error} />}
            {esle.error?.response?.status === 404
                ? <p className={styles.hata} role="alert">Plaka ve araç sahibi kodunu kontrol edin. Kod kullanılmışsa veya süresi dolmuşsa servisten yeni bir kod isteyin.</p>
                : <Hata hata={esle.error} />}
        </form>
    </section>
}

function AracimDetay({ aracId }) {
    const yol = `${kok}/araclar/${aracId}`
    const [atlama, setAtlama] = useState(0)
    const sorgu = useQuery({ queryKey: ['platform', kok, 'detay', aracId], queryFn: () => platformGetir(yol) })
    const gecmis = useQuery({
        queryKey: ['platform', kok, 'gecmis', aracId, atlama],
        queryFn: () => platformGetir(`${yol}/gecmis`, { atlama }),
        enabled: sorgu.isSuccess,
    })
    const arac = sorgu.data
    if (!arac) return sorgu.isPending ? <Yukleniyor /> : <Hata hata={sorgu.error} />
    return <>
        <div className={styles.ikiSutun}>
            <section className={`${styles.kart} ${styles.aracBilgisi}`}>
                {arac.fotograf_id ? <DosyaGorseli yol={`${kok}/dosyalar/${arac.fotograf_id}`} aciklama="Aracınızın fotoğrafı" />
                    : <div className={styles.fotoYeri} role="img" aria-label="Araç fotoğrafı yok"><CarFront size={40} /></div>}
                <Plaka deger={arac.plaka} />
                <strong>{arac.marka} {arac.model} {arac.yil}</strong>
                <p>{arac.km == null ? 'Kilometre kaydı yok' : <b>{arac.km.toLocaleString('tr-TR')} km</b>}</p>
                <p className={styles.silik}>{kaynaklar[arac.olcum.kaynak]}
                    {arac.olcum.tarih ? ` · ${arac.olcum.tarih}` : ' · Ölçüm tarihi bilinmiyor'}</p>
                {arac.olcum.duzeltildi && <p className={styles.silik}>Son kilometre kaydı düzeltildi.</p>}
                {arac.son_bakim && <p className={styles.silik}>Son bakım {arac.son_bakim.tarih} · {arac.son_bakim.km.toLocaleString('tr-TR')} km</p>}
                <div className={styles.butonlar}>
                    <Link to={`/yakit?arac=${arac.id}`} className={styles.ikincil}>
                        <Fuel size={16} /> Yakıt Fişi &amp; Takip
                    </Link>
                    <Link to="/harcamalar" className={styles.ikincil}>
                        <Receipt size={16} /> Harcamalarım
                    </Link>
                    <Link to="/bakimlar" className={styles.ikincil}>
                        <Wrench size={16} /> Bireysel Bakım Ekle
                    </Link>
                </div>
                <KmFormu key={arac.km} yol={yol} km={arac.km} />
            </section>
            <div id="bakim-planlari">
                <BakimPlanlari planlar={arac.planlar} />
            </div>
        </div>
        <section id="bakim-gecmisi" className={styles.kart}>
            <h2>Bakım geçmişim</h2>
            <p className={styles.silik}>Yetkili servislerin tamamladığı işlemler ve bireysel bakım kayıtlarınız burada listelenir.</p>
            <Hata hata={gecmis.error} />
            {gecmis.isPending && <Yukleniyor />}
            {gecmis.data && <>
                <IslemListesi kayitlar={gecmis.data} dosyaKoku={`${kok}/dosyalar`} />
                <Sayfala baslangic={atlama} uzunluk={gecmis.data.length} degistir={setAtlama} />
            </>}
        </section>
        <div className={styles.ikiSutun}>
            <ServisIzinleri yol={yol} izinler={arac.servis_izinleri} />
            <SahiplikYonetimi yol={yol} plaka={arac.plaka} />
        </div>
    </>
}

function SahiplikYonetimi({ yol, plaka }) {
    const istemci = useQueryClient()
    const navigate = useNavigate()
    const [onayAcik, setOnayAcik] = useState(false)
    const devret = useMutation({
        mutationFn: (girdi) => platformYaz('post', `${yol}/sahiplik-birak`, girdi),
        onSuccess: () => {
            istemci.invalidateQueries({ queryKey: ['platform', kok] })
            istemci.invalidateQueries({ queryKey: ['araclar'] })
            navigate(kok, { replace: true })
        },
    })
    return <section className={styles.kart}>
        <h2 className={styles.butonlar}><ShieldAlert size={19} /> Araç Satışı ve Sahiplik Değişimi</h2>
        <p className={styles.silik}>
            Aracınızı sattıysanız veya devrettiyseniz hesabınızla olan sahiplik bağlantısını sonlandırabilirsiniz.
            Bu işlem sonrası yeni araç sahibi kendi eşleştirme koduyla aracı hesabına tanımlayabilir.
        </p>
        {!onayAcik ? (
            <button type="button" className={styles.ikincil} onClick={() => setOnayAcik(true)}>
                Araç Sahipliğini Sonlandır / Devret
            </button>
        ) : (
            <form className={styles.form} onSubmit={(e) => {
                e.preventDefault()
                const form = new FormData(e.currentTarget)
                devret.mutate({
                    neden: form.get('neden') || 'satis',
                    aciklama: form.get('aciklama') || null,
                })
            }}>
                <label>İşlem nedeni
                    <select name="neden" defaultValue="satis">
                        <option value="satis">Araç satışı</option>
                        <option value="devir">Kullanıcı / aile içi devir</option>
                        <option value="diger">Diğer</option>
                    </select>
                </label>
                <label>Açıklama (opsiyonel)
                    <input name="aciklama" maxLength={500} placeholder={`${plaka} plakalı aracın satış/devir notu`} />
                </label>
                <div className={styles.butonlar}>
                    <button className={styles.birincil} disabled={devret.isPending}>
                        {devret.isPending ? 'İşleniyor…' : 'Sahipliği Sonlandırmayı Onayla'}
                    </button>
                    <button type="button" className={styles.ikincil} onClick={() => setOnayAcik(false)}>
                        Vazgeç
                    </button>
                </div>
                <Hata hata={devret.error} />
            </form>
        )}
    </section>
}

function KmFormu({ yol, km }) {
    const istemci = useQueryClient()
    const [yeniKm, setYeniKm] = useState(km ?? '')
    const kaydet = useMutation({
        mutationFn: (girdi) => platformYaz('patch', `${yol}/kilometre`, girdi),
        onSuccess: () => istemci.invalidateQueries({ queryKey: ['platform'] }),
    })
    const duzeltme = yeniKm !== '' && km != null && Number(yeniKm) < km
    return <details>
        <summary><Gauge size={16} /> Kilometreyi güncelle</summary>
        <form className={styles.form} onSubmit={(e) => {
            e.preventDefault()
            const form = new FormData(e.currentTarget)
            kaydet.mutate({ km: Number(yeniKm), duzeltme_gerekcesi: form.get('gerekce') || null })
        }}>
            <label>Gösterge kilometresi<input type="number" value={yeniKm} min={0} max={5000000} required onChange={(e) => setYeniKm(e.target.value)} /></label>
            {duzeltme && <label>Düzeltme gerekçesi<input name="gerekce" minLength={5} maxLength={500} required /></label>}
            <button className={styles.birincil} disabled={kaydet.isPending}>Kilometreyi kaydet</button>
            <Hata hata={kaydet.error} />
            {kaydet.isSuccess && <p className={styles.bildirim} role="status">Kilometre kaydedildi.</p>}
        </form>
    </details>
}

function ServisIzinleri({ yol, izinler }) {
    const istemci = useQueryClient()
    const izinYolu = `${yol}/servis-izinleri`
    const kaydet = useMutation({
        mutationFn: ({ method, url, data }) => platformYaz(method, url, data),
        onSuccess: () => istemci.invalidateQueries({ queryKey: ['platform'] }),
    })
    return <section className={styles.kart}>
        <h2>Servis erişimi</h2>
        <p className={styles.silik}>İzin verdiğiniz işletme araç bilgilerinizi ve güncel kilometreyi görür. Kendi servis kayıtlarını ekleyebilir.</p>
        <ul className={styles.liste}>{izinler.map((izin) => <li key={izin.id}>
            {izin.ad}
            <button className={styles.ikincil} disabled={kaydet.isPending}
                onClick={() => kaydet.mutate({ method: 'delete', url: `${izinYolu}/${izin.id}` })}>İzni kaldır</button>
        </li>)}</ul>
        <form className={styles.form} onSubmit={(e) => {
            e.preventDefault()
            const form = e.currentTarget
            const veri = { erisim_kodu: new FormData(form).get('erisim_kodu').trim() }
            kaydet.mutate({ method: 'post', url: izinYolu, data: veri }, { onSuccess: () => form.reset() })
        }}>
            <label>İşletmenin erişim kodu<input name="erisim_kodu" minLength={36} maxLength={36} required autoComplete="off" /></label>
            <button className={styles.ikincil} disabled={kaydet.isPending}>Servise izin ver</button>
            <Hata hata={kaydet.error} />
        </form>
    </section>
}

function Bildirimler() {
    const [atlama, setAtlama] = useState(0)
    const istemci = useQueryClient()
    const sorgu = useQuery({
        queryKey: ['platform', kok, 'bildirimler', atlama],
        queryFn: () => platformGetir(`${kok}/bildirimler`, { atlama }),
        refetchInterval: 60_000,
    })
    const oku = useMutation({
        mutationFn: (id) => platformYaz('patch', `${kok}/bildirimler/${id}/okundu`),
        onSuccess: () => istemci.invalidateQueries({ queryKey: ['platform', kok, 'bildirimler'] }),
    })
    return <section className={styles.kart}>
        {sorgu.isPending && <Yukleniyor />}
        <Hata hata={sorgu.error || oku.error} />
        {sorgu.isSuccess && <>
            {sorgu.data.length ? <ol className={styles.gecmis}>{sorgu.data.map((bildirim) => <li key={bildirim.id}>
                <div className={styles.satir}><Durum deger={bildirim.seviye} />
                    <time className={styles.silik} dateTime={bildirim.tarih}>{new Date(bildirim.tarih).toLocaleDateString('tr-TR', { timeZone: 'Europe/Istanbul' })}</time>
                </div>
                <p>{bildirim.mesaj}</p>
                {!bildirim.okundu && <button className={styles.ikincil} disabled={oku.isPending} onClick={() => oku.mutate(bildirim.id)}>Okundu işaretle</button>}
            </li>)}</ol> : <p className={styles.silik}>Bu bakım döngüleri için bildirim yok.</p>}
            <Sayfala baslangic={atlama} uzunluk={sorgu.data.length} degistir={setAtlama} />
        </>}
    </section>
}
