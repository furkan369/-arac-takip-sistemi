import { useRef, useState } from 'react'
import { ArrowLeftRight, Bell, ChevronDown, LogOut, Menu, Moon, Search, Settings, Sun } from 'lucide-react'
import { useQuery, useQueryClient } from '@tanstack/react-query'
import { Link, useNavigate } from 'react-router-dom'
import { platformGetir } from '../servisler/servisPlatformu'
import { authServisi, profilServisi } from '../servisler/api'
import { aracListesi, kayitTurleri } from '../servisler/filo'
import { useTema } from '../context/tema'
import styles from './Header.module.css'

const ROL_ETIKETLERI = {
    platform_admin: 'Platform Yöneticisi',
    service_owner: 'Servis İşletmesi Sahibi',
    service_staff: 'Servis Çalışanı',
    individual_owner: 'Bireysel Araç Sahibi',
}

function anahtar(s) {
    return s
        .toLocaleLowerCase('tr-TR')
        .normalize('NFD')
        .replace(/\p{M}/gu, '')
        .replaceAll('ı', 'i')
        .replaceAll(' ', '')
}

export default function Header({ mobilMenuAcik, setMobilMenuAcik }) {
    const bildirim = useQuery({
        queryKey: ['platform', '/aracim', 'bildirimler', 'okunmamis'],
        queryFn: () => platformGetir('/aracim/bildirimler/okunmamis'),
        refetchInterval: 60000,
        retry: false,
    })
    const profil = useQuery({ queryKey: ['me'], queryFn: profilServisi.getir })
    const [metin, setMetin] = useState('')
    const sorgu = anahtar(metin.trim())
    const araclar = useQuery({ ...aracListesi, enabled: !!sorgu })
    const { tema, temaDegistir } = useTema()
    const menu = useRef(null)
    const cache = useQueryClient()
    const navigate = useNavigate()
    const secenekler = [
        ...(araclar.data || []).map((a) => ({
            ad: a.marka + ' ' + a.model + ' · ' + a.plaka,
            yol: '/araclar/' + a.id,
        })),
        ...Object.entries(kayitTurleri).flatMap(([tur, k]) => [
            { ad: k.ekle, yol: k.yol + '?ekle=' + tur },
            { ad: k.baslik, yol: k.yol },
        ]),
    ]
        .filter((s) => sorgu && anahtar(s.ad).includes(sorgu))
        .slice(0, 8)
    function cikis() {
        authServisi.cikis()
        cache.clear()
        navigate('/giris', { replace: true })
    }
    const ad = profil.data?.ad_soyad || 'Kullanıcı'
    return (
        <header className={styles.header}>
            <button
                className={styles.mobile}
                aria-label="Menü"
                aria-expanded={mobilMenuAcik}
                onClick={() => setMobilMenuAcik(!mobilMenuAcik)}
            >
                <Menu />
            </button>
            <form
                className={styles.search}
                role="search"
                onBlur={(e) => {
                    if (!e.currentTarget.contains(e.relatedTarget)) setMetin('')
                }}
                onKeyDown={(e) => {
                    if (e.key === 'Escape') setMetin('')
                }}
                onSubmit={(e) => {
                    e.preventDefault()
                    if (secenekler[0]) {
                        navigate(secenekler[0].yol)
                        setMetin('')
                    }
                }}
            >
                <Search size={18} />
                <input
                    aria-label="Araç, plaka veya işlem ara"
                    placeholder="Araç, plaka veya işlem ara..."
                    value={metin}
                    onChange={(e) => setMetin(e.target.value)}
                />
                {sorgu && (
                    <div className={styles.results}>
                        {secenekler.map((s) => (
                            <Link key={s.yol} to={s.yol} onClick={() => setMetin('')}>
                                {s.ad}
                            </Link>
                        ))}
                        {!secenekler.length && (
                            <span>
                                {araclar.isFetching
                                    ? 'Aranıyor…'
                                    : araclar.isError
                                      ? 'Araçlar yüklenemedi.'
                                      : 'Sonuç bulunamadı.'}
                            </span>
                        )}
                    </div>
                )}
            </form>
            <Link
                className={styles.bell}
                to="/hatirlaticilar"
                aria-label={'Bildirimler' + (bildirim.data?.sayi ? ', okunmamış bildirim var' : '')}
            >
                <Bell size={21} />
                {bildirim.data?.sayi > 0 && <i />}
            </Link>
            <details
                className={styles.account}
                ref={menu}
                onBlur={(e) => {
                    if (!e.currentTarget.contains(e.relatedTarget)) menu.current.open = false
                }}
                onKeyDown={(e) => {
                    if (e.key === 'Escape') {
                        menu.current.open = false
                        menu.current.querySelector('summary').focus()
                    }
                }}
            >
                <summary>
                    <span className={styles.avatar}>{ad.trim()[0]}</span>
                    <span className={styles.user}>
                        <strong>{ad}</strong>
                        <small>
                            {ROL_ETIKETLERI[profil.data?.hesap_tipi] ||
                                (profil.data?.rol === 'admin' ? 'Platform Yöneticisi' : 'Bireysel Araç Sahibi')}
                        </small>
                    </span>
                    <ChevronDown size={15} />
                </summary>
                <div className={styles.dropdown}>
                    {profil.data?.baglamlar?.length > 1 &&
                        profil.data.baglamlar.map((b) => (
                            <Link
                                key={b.hedef + b.tip}
                                to={b.hedef}
                                onClick={() => {
                                    sessionStorage.setItem('aktif_baglam', b.hedef)
                                    menu.current.open = false
                                }}
                            >
                                <ArrowLeftRight /> {b.etiket}
                            </Link>
                        ))}
                    <Link
                        to="/ayarlar"
                        onClick={() => {
                            menu.current.open = false
                        }}
                    >
                        <Settings /> Profil ayarları
                    </Link>
                    <button onClick={temaDegistir}>
                        {tema === 'acik' ? <Moon /> : <Sun />}
                        {tema === 'acik' ? 'Koyu mod' : 'Aydınlık mod'}
                    </button>
                    <button onClick={cikis}>
                        <LogOut /> Çıkış yap
                    </button>
                </div>
            </details>
        </header>
    )
}
