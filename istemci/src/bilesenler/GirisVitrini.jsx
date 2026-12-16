import { BarChart3, Camera, ShieldCheck } from 'lucide-react'
import Marka from './Marka'
import styles from '../sayfalar/Auth.module.css'

export default function GirisVitrini() {
    return (
        <aside className={styles.authLeft}>
            <div className={styles.brandLockup}>
                <Marka altBaslik="Araç Takip ve Oto Servis Yönetimi" />
            </div>

            <div className={styles.brandArea}>
                <h2 className={styles.heroTitle}>
                    Oto Servis Yönetiminde
                    <br />
                    Hız, <span className={styles.heroAccent}>Kontrol</span> ve{' '}
                    <span className={styles.heroAccent}>Güven</span>
                </h2>
                <p className={styles.heroDescription}>
                    Servis operasyonlarını dijitalleştirin, finansal takibinizi doğru verilerle
                    yönetin, araç geçmişini güvenle kaydedin.
                </p>

                <ul className={styles.features} aria-label="Temel yetenekler">
                    <li>
                        <Camera size={28} strokeWidth={1.7} />
                        <span>
                            Fotoğrafla
                            <br />
                            Araç Tanı
                        </span>
                    </li>
                    <li>
                        <BarChart3 size={28} strokeWidth={1.7} />
                        <span>
                            Ciro &amp; Kârlılık
                            <br />
                            Takibi
                        </span>
                    </li>
                    <li>
                        <ShieldCheck size={28} strokeWidth={1.7} />
                        <span>
                            Doğrulanmış
                            <br />
                            Araç Geçmişi
                        </span>
                    </li>
                </ul>
            </div>
        </aside>
    )
}
