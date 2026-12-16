import { Link, useLocation } from 'react-router-dom'
import { useQuery } from '@tanstack/react-query'
import {
    ArrowLeftRight,
    Bell,
    Camera,
    CarFront,
    ChartNoAxesColumnIncreasing,
    ChevronLeft,
    ChevronRight,
    ClipboardList,
    Fuel,
    LayoutGrid,
    Receipt,
    Settings,
    Users,
    Warehouse,
    Wrench,
    X,
} from 'lucide-react'
import { profilServisi } from '../servisler/api'
import Marka from './Marka'
import styles from './Sidebar.module.css'

const bireyselMenuler = [
    ['Aracım', '/aracim', CarFront],
    ['Bakım Geçmişim', '/aracim#bakim-gecmisi', Wrench],
    ['Yakıt Takibim', '/yakit', Fuel],
    ['Harcamalarım', '/harcamalar', Receipt],
    ['Bakım Hatırlatmalarım', '/aracim#bakim-planlari', ClipboardList],
    ['Bildirimlerim', '/hatirlaticilar', Bell],
    ['Ayarlar', '/ayarlar', Settings],
]

const servisMenuleri = (sahipMi) => [
    ['Genel Bakış', '/servis', LayoutGrid],
    ['Fotoğrafla Araç Tanı', '/servis#arac-tani', Camera],
    ['Müşteri Araçları', '/servis#servis-araclari', CarFront],
    ['Yeni Bakım Kaydı', '/servis#yeni-bakim', Wrench],
    ['Servis Geçmişi', '/servis#servis-gecmisi', ClipboardList],
    ...(sahipMi ? [['Personel Yönetimi', '/servis#personel-yonetimi', Users]] : []),
    ['Ayarlar', '/ayarlar', Settings],
]

const adminMenuleri = [
    ['Genel Bakış', '/genel-bakis', LayoutGrid],
    ['Servis İşletmeleri', '/servis', Warehouse],
    ['Kullanıcı Yönetimi', '/kullanicilar', Users],
    ['Araçlar', '/araclar', CarFront],
    ['Bakımlar', '/bakimlar', Wrench],
    ['Harcamalar', '/harcamalar', Receipt],
    ['Yakıt', '/yakit', Fuel],
    ['Raporlar', '/raporlar', ChartNoAxesColumnIncreasing],
    ['Ayarlar', '/ayarlar', Settings],
]

export default function Sidebar({ acik, setAcik, mobilMenu = false }) {
    const { pathname, hash } = useLocation()
    const profil = useQuery({ queryKey: ['me'], queryFn: profilServisi.getir })
    const kullanici = profil.data
    const roller = kullanici?.roller || []
    const adminMi = kullanici?.rol === 'admin' || roller.includes('platform_admin')
    const servisSahibiMi = roller.includes('service_owner') || adminMi
    const servisYetkilisiMi = servisSahibiMi || roller.includes('service_staff')
    const bireyselYetkiliMi = roller.includes('individual_owner') || !servisYetkilisiMi

    // Aktif panel modu: URL ve backend yetkisine göre belirlenir (localStorage'a güvenilmez)
    const servisModu =
        servisYetkilisiMi &&
        (pathname.startsWith('/servis') ||
            (!adminMi &&
                (kullanici?.hesap_tipi === 'service_owner' || kullanici?.hesap_tipi === 'service_staff') &&
                !pathname.startsWith('/aracim') &&
                !pathname.startsWith('/yakit') &&
                !pathname.startsWith('/harcamalar') &&
                !pathname.startsWith('/hatirlaticilar')))

    const anaMenuler =
        adminMi && !pathname.startsWith('/aracim') && !pathname.startsWith('/servis')
            ? adminMenuleri
            : servisModu
              ? servisMenuleri(servisSahibiMi)
              : bireyselMenuler

    const gecisBaglantilari = []
    if (servisModu && bireyselYetkiliMi) {
        gecisBaglantilari.push(['Bireysel Panel (Aracım)', '/aracim', ArrowLeftRight])
    } else if (!servisModu && servisYetkilisiMi) {
        gecisBaglantilari.push(['Servis Yönetim Paneli', '/servis', Warehouse])
    }
    if (adminMi && (pathname.startsWith('/aracim') || pathname.startsWith('/servis'))) {
        gecisBaglantilari.push(['Yönetici Paneli', '/genel-bakis', LayoutGrid])
    }

    const anaHehef = adminMi ? '/genel-bakis' : servisModu ? '/servis' : '/aracim'

    function bag(menu) {
        const [isim, yol, Ikon] = menu
        const [temizYol, hedefHash] = yol.split('#')
        const tamEslesme = hedefHash
            ? pathname.startsWith(temizYol) && hash === '#' + hedefHash
            : !hash && (pathname === temizYol || pathname.startsWith(temizYol + '/'))
        return (
            <Link
                key={yol}
                to={yol}
                aria-current={tamEslesme ? 'page' : undefined}
                title={isim}
                aria-label={isim}
                onClick={() => {
                    if (yol === '/servis' || yol === '/aracim' || yol === '/genel-bakis') {
                        sessionStorage.setItem('aktif_baglam', yol)
                    }
                    if (mobilMenu) setAcik(false)
                }}
            >
                <Ikon size={20} />
                {acik && <span>{isim}</span>}
            </Link>
        )
    }

    return (
        <div className={styles.sidebar}>
            <div className={styles.brandRow}>
                {acik && (
                    <Link to={anaHehef} onClick={mobilMenu ? () => setAcik(false) : undefined}>
                        <Marka />
                    </Link>
                )}
                <button
                    type="button"
                    className={styles.toggle}
                    aria-label={mobilMenu ? 'Menüyü kapat' : acik ? 'Menüyü daralt' : 'Menüyü genişlet'}
                    onClick={() => setAcik(!acik)}
                >
                    {mobilMenu ? (
                        <X size={16} />
                    ) : acik ? (
                        <ChevronLeft size={15} />
                    ) : (
                        <ChevronRight size={20} />
                    )}
                </button>
            </div>
            <nav className={styles.menu} aria-label="Ana gezinme">
                {anaMenuler.map(bag)}
                {gecisBaglantilari.length > 0 && (
                    <>
                        <div className={styles.divider} />
                        {gecisBaglantilari.map(bag)}
                    </>
                )}
            </nav>
        </div>
    )
}
