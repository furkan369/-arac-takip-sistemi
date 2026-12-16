import HarcamaDagilimGrafik from './grafikler/HarcamaDagilimGrafik'
import MaliyetEgilimGrafik from './grafikler/MaliyetEgilimGrafik'
import BakimTakipGrafik from './grafikler/BakimTakipGrafik'
import AracKarsilastirmaGrafik from './grafikler/AracKarsilastirmaGrafik'
import styles from '../sayfalar/GenelBakis.module.css'

export default function FiloRaporlari({ aracId }) {
    return (
        <div className={styles.raporlar}>
            <section>
                <h2>Harcama Dağılımı</h2>
                <HarcamaDagilimGrafik />
            </section>
            <section>
                <h2>Aylık Maliyet Eğilimi</h2>
                <MaliyetEgilimGrafik aySayisi={6} />
            </section>
            <section>
                <h2>Bakım Takip</h2>
                <BakimTakipGrafik aracId={aracId} />
            </section>
            <section>
                <h2>Araç Karşılaştırma</h2>
                <AracKarsilastirmaGrafik />
            </section>
        </div>
    )
}
