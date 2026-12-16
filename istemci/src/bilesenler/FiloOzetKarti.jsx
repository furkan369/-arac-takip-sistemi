import styles from '../sayfalar/GenelBakis.module.css'
export default function FiloOzetKarti({ ikon, baslik, deger, renk = 'mor', sade = false }) {
    const Ikon = ikon
    return (
        <div className={styles.stat} data-renk={renk} data-sade={sade}>
            <span className={styles.statIcon}>
                <Ikon size={23} />
            </span>
            <div>
                <h3>{baslik}</h3>
                <strong>{deger}</strong>
            </div>
        </div>
    )
}
