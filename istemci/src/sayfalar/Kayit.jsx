/**
 * Register Sayfası - Rol Tabanlı Kullanıcı Kaydı
 * 1) Bireysel Araç Sahibi (individual_owner)
 * 2) Oto Servis İşletmesi (service_owner)
 */
import { useState } from 'react';
import { useLocation, useNavigate, Link } from 'react-router-dom';
import { useMutation, useQueryClient } from '@tanstack/react-query';
import { authServisi } from '../servisler/api';
import { aracDavetiOku } from '../servisler/aracDaveti';
import GirisVitrini from '../bilesenler/GirisVitrini';
import { ArrowLeft, ArrowRight, CarFront, UserPlus, Wrench } from 'lucide-react';
import styles from './Auth.module.css';

const KAYIT_SECENEKLERI = [
    {
        id: 'individual_owner',
        baslik: 'Bireysel Araç Sahibiyim',
        aciklama: 'Kendi aracımı, bakım geçmişimi ve yakıt harcamalarımı takip etmek istiyorum.',
        Ikon: CarFront,
    },
    {
        id: 'service_owner',
        baslik: 'Oto Servis İşletmesiyim',
        aciklama: 'Müşterilerimin araçlarını, bakım ve onarım işlemlerini yönetmek istiyorum.',
        Ikon: Wrench,
    },
];

export default function Kayit() {
    const navigate = useNavigate();
    const { hash } = useLocation();
    const davet = aracDavetiOku(hash);
    const davetHash = davet ? hash : '';
    const cache = useQueryClient();

    // Eğer araç eşleştirme davet bağlantısıyla gelindiyse varsayılan olarak bireysel seçili açılabilir
    const [hesapTipi, setHesapTipi] = useState(davet ? 'individual_owner' : null);
    const [adSoyad, setAdSoyad] = useState('');
    const [email, setEmail] = useState('');
    const [telefon, setTelefon] = useState('');
    const [isletmeAdi, setIsletmeAdi] = useState('');
    const [isletmeAdresi, setIsletmeAdresi] = useState('');
    const [vergiNo, setVergiNo] = useState('');
    const [dogrulamaBilgisi, setDogrulamaBilgisi] = useState('');
    const [sifre, setSifre] = useState('');
    const [sifreTekrar, setSifreTekrar] = useState('');
    const [hata, setHata] = useState('');

    const kayitMutation = useMutation({
        mutationFn: (payload) => authServisi.kayit(payload),
        onSuccess: async (yanit) => {
            try {
                const girisYaniti = await authServisi.giris(email.trim(), sifre);
                cache.clear();
                if (davetHash && hesapTipi === 'individual_owner') {
                    navigate('/aracim' + davetHash, { replace: true });
                } else {
                    const hedef =
                        girisYaniti?.varsayilan_hedef ||
                        yanit?.varsayilan_hedef ||
                        (hesapTipi === 'service_owner' ? '/servis' : '/aracim');
                    navigate(hedef, { replace: true });
                }
            } catch {
                navigate('/giris' + davetHash);
            }
        },
        onError: (error) => {
            setHata(error.message || 'Kayıt başarısız. Lütfen bilgileri kontrol edip tekrar deneyin.');
        },
    });

    const handleSubmit = (e) => {
        e.preventDefault();
        setHata('');

        if (!hesapTipi) {
            setHata('Lütfen kullanım türünüzü seçin.');
            return;
        }
        if (!adSoyad.trim() || !email.trim() || !telefon.trim() || !sifre || !sifreTekrar) {
            setHata('Lütfen tüm zorunlu alanları doldurun.');
            return;
        }
        if (hesapTipi === 'service_owner') {
            if (!isletmeAdi.trim() || isletmeAdi.trim().length < 2) {
                setHata('Lütfen geçerli bir işletme adı girin.');
                return;
            }
            if (!isletmeAdresi.trim()) {
                setHata('Lütfen işletme adresini girin.');
                return;
            }
            if (!vergiNo.trim()) {
                setHata('Lütfen işletme doğrulama / vergi numarasını girin.');
                return;
            }
        }
        if (sifre.length < 8) {
            setHata('Şifre en az 8 karakter olmalıdır.');
            return;
        }
        if (sifre !== sifreTekrar) {
            setHata('Şifreler eşleşmiyor.');
            return;
        }
        if (!email.includes('@')) {
            setHata('Geçerli bir e-posta adresi girin.');
            return;
        }

        const payload = {
            email: email.trim(),
            ad_soyad: adSoyad.trim(),
            telefon: telefon.trim(),
            sifre,
            hesap_tipi: hesapTipi,
        };

        if (hesapTipi === 'service_owner') {
            payload.isletme_adi = isletmeAdi.trim();
            payload.isletme_adresi = isletmeAdresi.trim();
            payload.vergi_no = vergiNo.trim();
            payload.dogrulama_bilgisi = dogrulamaBilgisi.trim() || null;
        }

        kayitMutation.mutate(payload);
    };

    return (
        <div className={styles.authContainer}>
            <GirisVitrini />
            <div className={styles.authRight}>
                <div className={styles.authCard}>
                    {!hesapTipi ? (
                        <>
                            <div className={styles.authHeader}>
                                <h1>Kontrol Sende&apos;yi nasıl kullanmak istiyorsunuz?</h1>
                                <p>Size uygun çalışma panelini hazırlayabilmemiz için hesap türünüzü seçin.</p>
                            </div>

                            <div className={styles.secimGrid} role="group" aria-label="Hesap türü seçimi">
                                {KAYIT_SECENEKLERI.map(({ id, baslik, aciklama, Ikon }) => (
                                    <button
                                        key={id}
                                        type="button"
                                        className={styles.secimKarti}
                                        onClick={() => {
                                            setHata('');
                                            setHesapTipi(id);
                                        }}
                                    >
                                        <span className={styles.secimIkon}>
                                            <Ikon size={24} />
                                        </span>
                                        <span className={styles.secimIcerik}>
                                            <strong>{baslik}</strong>
                                            <span>{aciklama}</span>
                                        </span>
                                        <ArrowRight size={18} color="var(--renk-birincil)" />
                                    </button>
                                ))}
                            </div>

                            <div className={styles.authFooter}>
                                Zaten hesabınız var mı?
                                <Link to={{ pathname: '/giris', hash: davetHash }} className={styles.link}>
                                    Giriş Yapın
                                </Link>
                            </div>
                        </>
                    ) : (
                        <>
                            <div className={styles.authHeader}>
                                <button
                                    type="button"
                                    className={styles.geriButon}
                                    onClick={() => {
                                        setHata('');
                                        setHesapTipi(null);
                                    }}
                                >
                                    <ArrowLeft size={15} /> Hesap türünü değiştir
                                </button>
                                <h1>
                                    {hesapTipi === 'service_owner'
                                        ? 'Oto Servis İşletmesi Kaydı'
                                        : 'Bireysel Araç Sahibi Kaydı'}
                                </h1>
                                <p>
                                    {hesapTipi === 'service_owner'
                                        ? 'İşletme bilgilerinizi girerek servis yönetim panelinizi oluşturun.'
                                        : 'Kendi aracınızı, bakım geçmişinizi ve yakıt harcamalarınızı takip etmek için kayıt olun.'}
                                </p>
                            </div>

                            <form onSubmit={handleSubmit} className={styles.authForm}>
                                {hesapTipi === 'service_owner' && (
                                    <div className={styles.formGroup}>
                                        <label htmlFor="isletmeAdi">İşletme Adı</label>
                                        <input
                                            id="isletmeAdi"
                                            type="text"
                                            value={isletmeAdi}
                                            onChange={(e) => setIsletmeAdi(e.target.value)}
                                            placeholder="Örn: Merkez Otomotiv Servis"
                                            disabled={kayitMutation.isPending}
                                            required
                                            autoFocus
                                        />
                                    </div>
                                )}

                                <div className={styles.formGroup}>
                                    <label htmlFor="adSoyad">
                                        {hesapTipi === 'service_owner' ? 'Yetkili Kişinin Adı Soyadı' : 'Ad Soyad'}
                                    </label>
                                    <input
                                        id="adSoyad"
                                        type="text"
                                        value={adSoyad}
                                        onChange={(e) => setAdSoyad(e.target.value)}
                                        placeholder="Adınız Soyadınız"
                                        disabled={kayitMutation.isPending}
                                        required
                                        autoFocus={hesapTipi === 'individual_owner'}
                                    />
                                </div>

                                <div className={styles.ikiSutunForm}>
                                    <div className={styles.formGroup}>
                                        <label htmlFor="email">E-posta Adresi</label>
                                        <input
                                            id="email"
                                            type="email"
                                            value={email}
                                            onChange={(e) => setEmail(e.target.value)}
                                            placeholder="ornek@eposta.com"
                                            disabled={kayitMutation.isPending}
                                            required
                                        />
                                    </div>

                                    <div className={styles.formGroup}>
                                        <label htmlFor="telefon">Telefon</label>
                                        <input
                                            id="telefon"
                                            type="tel"
                                            value={telefon}
                                            onChange={(e) => setTelefon(e.target.value)}
                                            placeholder="05XX XXX XX XX"
                                            disabled={kayitMutation.isPending}
                                            required
                                        />
                                    </div>
                                </div>

                                {hesapTipi === 'service_owner' && (
                                    <>
                                        <div className={styles.formGroup}>
                                            <label htmlFor="isletmeAdresi">İşletme Adresi</label>
                                            <input
                                                id="isletmeAdresi"
                                                type="text"
                                                value={isletmeAdresi}
                                                onChange={(e) => setIsletmeAdresi(e.target.value)}
                                                placeholder="Sanayi Sitesi, Cadde / Sokak, İlçe / İl"
                                                disabled={kayitMutation.isPending}
                                                required
                                            />
                                        </div>

                                        <div className={styles.ikiSutunForm}>
                                            <div className={styles.formGroup}>
                                                <label htmlFor="vergiNo">Vergi / İşletme Sicil No</label>
                                                <input
                                                    id="vergiNo"
                                                    type="text"
                                                    value={vergiNo}
                                                    onChange={(e) => setVergiNo(e.target.value)}
                                                    placeholder="Vergi veya sicil no"
                                                    disabled={kayitMutation.isPending}
                                                    required
                                                />
                                            </div>

                                            <div className={styles.formGroup}>
                                                <label htmlFor="dogrulamaBilgisi">Vergi Dairesi / Oda Kaydı</label>
                                                <input
                                                    id="dogrulamaBilgisi"
                                                    type="text"
                                                    value={dogrulamaBilgisi}
                                                    onChange={(e) => setDogrulamaBilgisi(e.target.value)}
                                                    placeholder="Örn: Maslak VD"
                                                    disabled={kayitMutation.isPending}
                                                />
                                            </div>
                                        </div>
                                    </>
                                )}

                                <div className={styles.ikiSutunForm}>
                                    <div className={styles.formGroup}>
                                        <label htmlFor="sifre">Şifre</label>
                                        <input
                                            id="sifre"
                                            type="password"
                                            value={sifre}
                                            onChange={(e) => setSifre(e.target.value)}
                                            placeholder="En az 8 karakter"
                                            disabled={kayitMutation.isPending}
                                            required
                                        />
                                    </div>

                                    <div className={styles.formGroup}>
                                        <label htmlFor="sifreTekrar">Şifre Tekrarı</label>
                                        <input
                                            id="sifreTekrar"
                                            type="password"
                                            value={sifreTekrar}
                                            onChange={(e) => setSifreTekrar(e.target.value)}
                                            placeholder="Şifrenizi doğrulayın"
                                            disabled={kayitMutation.isPending}
                                            required
                                        />
                                    </div>
                                </div>

                                {hata && (
                                    <div className={styles.errorMessage} role="alert">
                                        {hata}
                                    </div>
                                )}

                                <button
                                    type="submit"
                                    className={styles.submitButton}
                                    disabled={kayitMutation.isPending}
                                >
                                    {kayitMutation.isPending
                                        ? 'Hesap Oluşturuluyor...'
                                        : hesapTipi === 'service_owner'
                                          ? 'Servis İşletmesi Hesabını Oluştur'
                                          : 'Bireysel Hesabımı Oluştur'}
                                    {!kayitMutation.isPending && <UserPlus size={20} />}
                                </button>

                                <div className={styles.authFooter}>
                                    Zaten hesabınız var mı?
                                    <Link to={{ pathname: '/giris', hash: davetHash }} className={styles.link}>
                                        Giriş Yapın
                                    </Link>
                                </div>
                            </form>
                        </>
                    )}
                </div>
            </div>
        </div>
    );
}
