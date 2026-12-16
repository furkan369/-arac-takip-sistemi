import { useState } from 'react'
import { Link, useLocation, useNavigate } from 'react-router-dom'
import { useMutation, useQueryClient } from '@tanstack/react-query'
import { ArrowRight, Eye, EyeOff, LockKeyhole, Mail, Store, User } from 'lucide-react'
import { authServisi } from '../servisler/api'
import { aracDavetiOku } from '../servisler/aracDaveti'
import GirisVitrini from '../bilesenler/GirisVitrini'
import styles from './Auth.module.css'

export default function Giris() {
    const navigate = useNavigate()
    const { hash } = useLocation()
    const davet = aracDavetiOku(hash)
    const cache = useQueryClient()
    const [goster, setGoster] = useState(false)
    const [yardim, setYardim] = useState(false)
    const [girisModu, setGirisModu] = useState(davet ? 'bireysel' : 'servis')

    const giris = useMutation({
        mutationFn: ({ email, sifre, hatirla }) => authServisi.giris(email.trim(), sifre, hatirla),
        onSuccess: () => {
            cache.clear()
            navigate(davet ? '/aracim' + hash : '/', { replace: true })
        },
    })

    function gonder(e) {
        e.preventDefault()
        const form = new FormData(e.currentTarget)
        giris.mutate({
            email: form.get('email'),
            sifre: form.get('sifre'),
            hatirla: form.has('hatirla'),
        })
    }

    const servisMi = girisModu === 'servis'

    return (
        <main className={styles.authContainer}>
            <svg
                className={styles.arcDeco}
                viewBox="0 0 1440 820"
                fill="none"
                preserveAspectRatio="none"
                aria-hidden="true"
            >
                <path
                    d="M 110 -40 C -40 240, 40 560, 620 840"
                    stroke="rgba(44,197,190,0.22)"
                    strokeWidth="1.5"
                />
                <path
                    d="M 16 -40 C -80 260, -10 560, 420 840"
                    stroke="rgba(44,197,190,0.10)"
                    strokeWidth="1"
                />
            </svg>

            <div className={styles.authInner}>
                <GirisVitrini />

                <section className={styles.authRight}>
                    <div className={styles.authCard}>
                        <div
                            className={styles.roleSwitch}
                            role="tablist"
                            aria-label="Hesap görünümü seçimi"
                        >
                            <div
                                className={styles.roleThumb}
                                style={{ transform: servisMi ? 'translateX(0%)' : 'translateX(100%)' }}
                                aria-hidden="true"
                            />
                            <button
                                type="button"
                                role="tab"
                                aria-selected={servisMi}
                                className={`${styles.roleBtn} ${servisMi ? styles.roleBtnAktif : ''}`}
                                onClick={() => setGirisModu('servis')}
                            >
                                <Store size={17} />
                                <span>Servis İşletmesi</span>
                            </button>
                            <button
                                type="button"
                                role="tab"
                                aria-selected={!servisMi}
                                className={`${styles.roleBtn} ${!servisMi ? styles.roleBtnAktif : ''}`}
                                onClick={() => setGirisModu('bireysel')}
                            >
                                <User size={17} />
                                <span>Bireysel Kullanıcı</span>
                            </button>
                        </div>

                        <header className={styles.authHeader}>
                            <h1>{servisMi ? 'Servis İşletmesi Girişi' : 'Bireysel Kullanıcı Girişi'}</h1>
                            <p>
                                {davet
                                    ? 'Aracı eşleştirmek için araç sahibi hesabınızla giriş yapın.'
                                    : servisMi
                                      ? 'İşletme hesabınızla servis yönetim paneline erişin.'
                                      : 'Araç bakım geçmişi, yakıt ve harcamalarınızı takip edin.'}
                            </p>
                        </header>

                        <form className={styles.authForm} onSubmit={gonder}>
                            <div className={styles.formGroup}>
                                <label htmlFor="email">E-posta Adresi</label>
                                <div className={styles.inputIcon}>
                                    <Mail />
                                    <input
                                        id="email"
                                        name="email"
                                        type="email"
                                        autoComplete="username"
                                        placeholder={servisMi ? 'usta@merkezotomotiv.com' : 'sahip@example.com'}
                                        required
                                    />
                                </div>
                            </div>

                            <div className={styles.formGroup}>
                                <label htmlFor="sifre">Şifre</label>
                                <div className={styles.inputIcon}>
                                    <LockKeyhole />
                                    <input
                                        id="sifre"
                                        name="sifre"
                                        type={goster ? 'text' : 'password'}
                                        autoComplete="current-password"
                                        placeholder="••••••••"
                                        required
                                    />
                                    <button
                                        type="button"
                                        onClick={() => setGoster(!goster)}
                                        aria-label={goster ? 'Şifreyi gizle' : 'Şifreyi göster'}
                                    >
                                        {goster ? <EyeOff /> : <Eye />}
                                    </button>
                                </div>
                            </div>

                            <div className={styles.options}>
                                <label>
                                    <input type="checkbox" name="hatirla" defaultChecked /> Beni hatırla
                                </label>
                                <button
                                    type="button"
                                    className={styles.link}
                                    aria-expanded={yardim}
                                    onClick={() => setYardim(!yardim)}
                                >
                                    Şifremi Unuttum?
                                </button>
                            </div>

                            {yardim && (
                                <p className={styles.help} role="status">
                                    Hesabınıza yeniden erişmek için sistem yöneticinizle iletişime geçin.
                                </p>
                            )}

                            {giris.isError && (
                                <p role="alert" className={styles.errorMessage}>
                                    {giris.error.response?.status === 401
                                        ? 'E-posta adresinizi ve şifrenizi kontrol edin.'
                                        : giris.error.message}
                                </p>
                            )}

                            <button className={styles.submitButton} disabled={giris.isPending}>
                                {giris.isPending ? 'Giriş yapılıyor…' : 'Giriş Yap'}{' '}
                                <ArrowRight size={18} />
                            </button>
                        </form>

                        <p className={styles.authFooter}>
                            Hesabınız yok mu?
                            <Link
                                className={styles.link}
                                to={{ pathname: '/kayit', hash: davet ? hash : '' }}
                            >
                                Hemen Kayıt Olun
                            </Link>
                        </p>
                    </div>
                </section>
            </div>
        </main>
    )
}
