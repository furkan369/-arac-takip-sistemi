import '@fontsource-variable/inter'
import { useRef, useState } from 'react'
import { Link, Navigate, Outlet, useLocation, useNavigate, useParams } from 'react-router-dom'
import { useQuery, useQueryClient } from '@tanstack/react-query'
import {
    ArrowLeftRight,
    BarChart3,
    Bell,
    Calendar,
    Camera,
    CarFront,
    ChevronDown,
    LayoutGrid,
    LogOut,
    Menu,
    Moon,
    Search,
    Settings,
    Sun,
    Users,
    Wrench,
} from 'lucide-react'
import { authServisi, profilServisi } from '../../servisler/api'
import { platformGetir } from '../../servisler/servisPlatformu'
import { useTema } from '../../context/tema'
import { Yukleniyor } from '../platform/PlatformBilesenleri'
import styles from './ServisLayout.module.css'

const SAYFA_BASLIKLARI = [
    ['/arac-tani', 'Fotoğrafla Araç Tanı'],
    ['/musteri-araclari', 'Müşteri Araçları'],
    ['/yeni-bakim', 'Yeni Bakım Kaydı'],
    ['/gecmis', 'Servis Geçmişi ve Raporlar'],
    ['/personel', 'Personel Yönetimi'],
    ['/ayarlar', 'Servis Ayarları'],
    ['/araclar/', 'Araç Detayı'],
]

function aktifSayfaAdi(pathname) {
    const eslesme = SAYFA_BASLIKLARI.find(([ek]) => pathname.includes(ek))
    return eslesme ? eslesme[1] : 'Genel Bakış'
}

export default function ServisLayout() {
    const { servisId } = useParams()
    const { pathname } = useLocation()
    const navigate = useNavigate()
    const cache = useQueryClient()
    const { tema, temaDegistir } = useTema()
    const [mobilAcik, setMobilAcik] = useState(false)
    const [arama, setArama] = useState('')
    const menuRef = useRef(null)

    const profil = useQuery({ queryKey: ['me'], queryFn: profilServisi.getir })
    const isletmeSorgu = useQuery({
        queryKey: ['platform', 'isletmeler'],
        queryFn: () => platformGetir('/servis/isletmeler'),
    })

    const isletmeler = isletmeSorgu.data || []
    const aktifIsletme =
        (servisId && isletmeler.find((i) => String(i.id) === String(servisId))) || isletmeler[0]

    const aramaSorgu = useQuery({
        queryKey: ['platform', 'ust-arama', aktifIsletme?.id, arama.trim()],
        queryFn: () =>
            platformGetir(`/servis/${aktifIsletme.id}/musteri-araclari`, {
                q: arama.trim(),
                limit: 6,
            }),
        enabled: !!aktifIsletme && arama.trim().length >= 2,
    })

    const panelOzet = useQuery({
        queryKey: ['platform', `/servis/${aktifIsletme?.id}`, 'panel'],
        queryFn: () => platformGetir(`/servis/${aktifIsletme.id}/panel`),
        enabled: !!aktifIsletme,
    })

    if (profil.isPending || isletmeSorgu.isPending) {
        return <Yukleniyor />
    }

    const kullanici = profil.data
    const adminMi = kullanici?.rol === 'admin' || kullanici?.roller?.includes('platform_admin')

    if (!aktifIsletme && !adminMi && kullanici?.hesap_tipi === 'individual_owner') {
        return <Navigate to="/aracim" replace />
    }

    if (aktifIsletme && (pathname === '/servis' || pathname === '/servis/')) {
        return <Navigate to={`/servis/${aktifIsletme.id}`} replace />
    }

    const kok = aktifIsletme ? `/servis/${aktifIsletme.id}` : '/servis'
    const kayitliSayi = panelOzet.data?.kayitli_arac
    const devamSayi = panelOzet.data?.devam

    const operasyonMenuleri = [
        ['Genel Bakış', kok, LayoutGrid, true, null],
        ['Fotoğrafla Araç Tanı', `${kok}/arac-tani`, Camera, false, null],
        ['Müşteri Araçları', `${kok}/musteri-araclari`, CarFront, false, kayitliSayi],
        ['Yeni Bakım Kaydı', `${kok}/yeni-bakim`, Wrench, false, devamSayi],
    ]

    const kurumsalMenuler = [
        ['Servis Geçmişi', `${kok}/gecmis`, BarChart3, false, null],
        ...(aktifIsletme?.rol === 'sahip' || adminMi
            ? [['Personel Yönetimi', `${kok}/personel`, Users, false, null]]
            : []),
        ['Ayarlar', `${kok}/ayarlar`, Settings, false, null],
    ]

    const mobilAltMenuler = [
        ['Genel', kok, LayoutGrid, true],
        ['Araç Tanı', `${kok}/arac-tani`, Camera, false],
        ['Araçlar', `${kok}/musteri-araclari`, CarFront, false],
        ['Geçmiş', `${kok}/gecmis`, BarChart3, false],
    ]

    const bildirimSayisi =
        (panelOzet.data?.bakimi_yaklasan || 0) + (panelOzet.data?.devam || 0)

    function cikisYap() {
        authServisi.cikis()
        cache.clear()
        navigate('/giris', { replace: true })
    }

    const adSoyad = kullanici?.ad_soyad || 'Deniz Usta'
    const basHarfler = adSoyad
        .trim()
        .split(/\s+/)
        .slice(0, 2)
        .map((p) => p[0])
        .join('')
        .toUpperCase() || 'DU'

    const rolEtiketi =
        aktifIsletme?.rol === 'sahip'
            ? 'Servis İşletmesi Sahibi'
            : aktifIsletme?.rol === 'usta'
              ? 'Servis Çalışanı'
              : adminMi
                ? 'Platform Yöneticisi'
                : 'Servis Yetkilisi'

    const tarihMetni =
        panelOzet.data?.tarih_etiketi ||
        new Intl.DateTimeFormat('tr-TR', {
            day: 'numeric',
            month: 'long',
            year: 'numeric',
            weekday: 'long',
        }).format(new Date())

    const renderMenuBag = ([etiket, yol, Ikon, tamEslesme, rozet]) => {
        const aktif = tamEslesme
            ? pathname === yol
            : pathname === yol || pathname.startsWith(yol + '/')
        return (
            <Link
                key={yol}
                to={yol}
                className={`${styles.menuBag} ${aktif ? styles.menuBagAktif : ''}`}
                aria-current={aktif ? 'page' : undefined}
                onClick={() => setMobilAcik(false)}
            >
                <span className={styles.menuIkonKutu}>
                    <Ikon size={16} />
                </span>
                <span>{etiket}</span>
                {rozet !== null && rozet !== undefined && (
                    <span className={styles.menuRozet}>{rozet}</span>
                )}
            </Link>
        )
    }

    return (
        <div className={styles.servisKabuk}>
            {mobilAcik && (
                <div className={styles.mobilPerde} onClick={() => setMobilAcik(false)} />
            )}

            <aside className={`${styles.sidebar} ${mobilAcik ? styles.sidebarAcik : ''}`}>
                <div className={styles.markaBaslikBlok}>
                    <Link
                        to={kok}
                        className={styles.markaAlani}
                        onClick={() => setMobilAcik(false)}
                    >
                        <span className={styles.markaIkonKutu}>
                            <img src="/pwa-icon.png" alt="Kontrol Sende" />
                        </span>
                        <span className={styles.markaMetin}>
                            <strong>Kontrol Sende</strong>
                            <small>Araç Takip ve Servis Yönetimi</small>
                        </span>
                    </Link>

                    {aktifIsletme && (
                        <div className={styles.isletmeKapsul}>
                            <div className={styles.isletmeKapsulSol}>
                                <strong>{aktifIsletme.ad}</strong>
                                <small>
                                    <i />
                                    {aktifIsletme.dogrulama_durumu === 'onaylandi'
                                        ? 'Doğrulanmış İşletme'
                                        : 'Doğrulama Beklemede'}
                                </small>
                            </div>
                            <span className={styles.isletmeKod}>
                                S-{1023 + Number(aktifIsletme.id)}
                            </span>
                        </div>
                    )}
                </div>

                <div className={styles.menuAlan}>
                    <div className={styles.menuGrup}>
                        <div className={styles.menuGrupBaslik}>Servis Operasyonu</div>
                        <nav className={styles.menuNav} aria-label="Servis operasyonu menüsü">
                            {operasyonMenuleri.map(renderMenuBag)}
                        </nav>
                    </div>

                    <div className={styles.menuGrup}>
                        <div className={styles.menuGrupBaslik}>Finans &amp; Kurumsal</div>
                        <nav className={styles.menuNav} aria-label="Finans ve yönetim menüsü">
                            {kurumsalMenuler.map(renderMenuBag)}
                        </nav>
                    </div>
                </div>

                <div className={styles.sidebarAlt}>
                    <span className={styles.ocrDurum}>
                        <i /> Yerel OCR Aktif
                    </span>
                    <span className={styles.surumEtiket}>ATÖLYE v2.4</span>
                </div>
            </aside>

            <div className={styles.anaGovde}>
                <header className={styles.ustBar}>
                    <div className={styles.ustSol}>
                        <button
                            type="button"
                            className={styles.mobilMenuBtn}
                            onClick={() => setMobilAcik(!mobilAcik)}
                            aria-label="Menüyü aç"
                        >
                            <Menu size={19} />
                        </button>

                        <div className={styles.sayfaYolu}>
                            <span>Servis Yönetimi /</span>
                            <strong>{aktifSayfaAdi(pathname)}</strong>
                        </div>
                        <span className={styles.ustAyirici} />

                        <form
                            className={styles.ustAramaForm}
                            role="search"
                            onSubmit={(e) => {
                                e.preventDefault()
                                if (aktifIsletme && arama.trim()) {
                                    navigate(
                                        `${kok}/musteri-araclari?q=${encodeURIComponent(arama.trim())}`,
                                    )
                                    setArama('')
                                }
                            }}
                        >
                            <Search size={15} />
                            <input
                                type="search"
                                placeholder="Plaka, müşteri adı veya işlem ara…"
                                aria-label="Plaka, müşteri adı veya işlem ara"
                                value={arama}
                                onChange={(e) => setArama(e.target.value)}
                            />
                            <kbd className={styles.aramaKbd}>Ctrl K</kbd>
                            {arama.trim().length >= 2 && aramaSorgu.data?.kayitlar?.length > 0 && (
                                <div className={styles.aramaSonuclari}>
                                    {aramaSorgu.data.kayitlar.map((a) => (
                                        <Link
                                            key={a.id}
                                            to={`${kok}/araclar/${a.id}`}
                                            onClick={() => setArama('')}
                                        >
                                            <span>
                                                <strong>{a.plaka}</strong> · {a.marka} {a.model}
                                            </span>
                                            <small>{a.musteri_adi}</small>
                                        </Link>
                                    ))}
                                </div>
                            )}
                        </form>
                    </div>

                    <div className={styles.ustSag}>
                        <span className={styles.ustTarihCip}>
                            <Calendar size={14} />
                            <span>{tarihMetni}</span>
                        </span>

                        <Link
                            to={`${kok}/musteri-araclari`}
                            className={styles.bildirimZili}
                            aria-label="Servis bildirimleri"
                        >
                            <Bell size={17} />
                            {bildirimSayisi > 0 && (
                                <span className={styles.bildirimRozet}>{bildirimSayisi}</span>
                            )}
                        </Link>

                        <span className={styles.ustAyirici} />

                        <details
                            ref={menuRef}
                            className={styles.kullaniciDetay}
                            onBlur={(e) => {
                                if (!e.currentTarget.contains(e.relatedTarget) && menuRef.current) {
                                    menuRef.current.open = false
                                }
                            }}
                        >
                            <summary>
                                <span className={styles.avatarDaire}>{basHarfler}</span>
                                <span className={styles.kullaniciMetin}>
                                    <strong>{adSoyad}</strong>
                                    <small>{rolEtiketi}</small>
                                </span>
                                <ChevronDown size={14} className={styles.kullaniciOk} />
                            </summary>
                            <div className={styles.kullaniciMenu}>
                                {kullanici?.baglamlar?.length > 1 &&
                                    kullanici.baglamlar.map((b) => (
                                        <Link
                                            key={b.hedef + b.tip}
                                            to={b.hedef}
                                            onClick={() => {
                                                sessionStorage.setItem('aktif_baglam', b.hedef)
                                                if (menuRef.current) menuRef.current.open = false
                                            }}
                                        >
                                            <ArrowLeftRight size={15} /> {b.etiket}
                                        </Link>
                                    ))}
                                <Link
                                    to={`${kok}/ayarlar`}
                                    onClick={() => {
                                        if (menuRef.current) menuRef.current.open = false
                                    }}
                                >
                                    <Settings size={15} /> İşletme ve Profil Ayarları
                                </Link>
                                <button type="button" onClick={temaDegistir}>
                                    {tema === 'acik' ? <Moon size={15} /> : <Sun size={15} />}
                                    {tema === 'acik' ? 'Koyu Mod' : 'Aydınlık Mod'}
                                </button>
                                <button type="button" onClick={cikisYap}>
                                    <LogOut size={15} /> Çıkış Yap
                                </button>
                            </div>
                        </details>
                    </div>
                </header>

                <main className={styles.sayfaIcerik}>
                    <Outlet
                        context={{ isletme: aktifIsletme, isletmeler, kok, kullanici, adminMi }}
                    />
                </main>

                <nav className={styles.mobilAltNav} aria-label="Hızlı alt menü">
                    {mobilAltMenuler.map(([etiket, yol, Ikon, tamEslesme]) => {
                        const aktif = tamEslesme
                            ? pathname === yol
                            : pathname === yol || pathname.startsWith(yol + '/')
                        return (
                            <Link
                                key={yol}
                                to={yol}
                                className={`${styles.mobilAltBag} ${aktif ? styles.mobilAltAktif : ''}`}
                                aria-current={aktif ? 'page' : undefined}
                            >
                                <Ikon size={18} />
                                <span>{etiket}</span>
                            </Link>
                        )
                    })}
                </nav>
            </div>
        </div>
    )
}
