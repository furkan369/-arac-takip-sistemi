import { Link } from 'react-router-dom'
import { DosyaIndir } from '../../bilesenler/platform/PlatformBilesenleri'
import { DurumEtiketi, PlakaEtiketi, formatTl } from '../../bilesenler/servis/ServisUi'
import layoutStyles from '../../bilesenler/servis/ServisLayout.module.css'
import styles from './ServisSayfalari.module.css'
import ServisYanPanel from './ServisYanPanel'

export default function ServisIslemDetayi({ kayit, kok, kapat }) {
    return (
        <ServisYanPanel baslikId="servis-islem-baslik" kapatmaEtiketi="İşlem detayını kapat" kapat={kapat} baslik={
            <>
                    <h2 id="servis-islem-baslik">İş Emri #{kayit.id}</h2>
                    <p>{kayit.tarih_etiketi || kayit.tarih} · {kayit.kategori}</p>
            </>
        }>
            <div className={styles.islemPanelGovde}>
                <div className={styles.aracGrupKimlik}>
                    <PlakaEtiketi plaka={kayit.plaka} />
                    <strong>{kayit.marka} {kayit.model}</strong>
                    <span>{kayit.musteri_adi}</span>
                    <DurumEtiketi durum={kayit.durum} />
                </div>
                <dl className={styles.islemTutarlari}>
                    <div><dt>Satış tutarı</dt><dd>{formatTl(kayit.satis)}</dd></div>
                    <div><dt>İşlem maliyeti</dt><dd>{kayit.islem_maliyeti == null ? 'Belirtilmemiş' : formatTl(kayit.islem_maliyeti)}</dd></div>
                    <div><dt>Tahsilat</dt><dd>{formatTl(kayit.tahsilat)}</dd></div>
                    <div><dt>Kalan alacak</dt><dd>{formatTl(kayit.kalan_alacak)}</dd></div>
                </dl>
                <section>
                    <h3>Yapılan İşlemler</h3>
                    <p>{kayit.islemler?.join(', ') || 'İşlem belirtilmemiş.'}</p>
                    {kayit.aciklama && <p>{kayit.aciklama}</p>}
                    {!!kayit.kalemler?.length && (
                        <ul className={styles.islemKalemleri}>
                            {kayit.kalemler.map((kalem) => (
                                <li key={kalem.id}>
                                    <div>
                                        <strong>{kalem.ad}</strong>
                                        <small>{kalem.miktar} × {formatTl(kalem.birim_fiyat)}</small>
                                        {kalem.aciklama && <small>{kalem.aciklama}</small>}
                                    </div>
                                    <strong>{formatTl(kalem.toplam)}</strong>
                                </li>
                            ))}
                        </ul>
                    )}
                </section>
                <section>
                    <h3>Belgeler</h3>
                    {kayit.dosyalar?.length ? (
                        <div className={styles.aracGrupKimlik}>
                            {kayit.dosyalar.map((dosya) => (
                                <DosyaIndir key={dosya.id} yol={`${kok}/dosyalar/${dosya.id}`} tur={dosya.tur} />
                            ))}
                        </div>
                    ) : <p>Bu iş emrine belge eklenmemiş.</p>}
                </section>
                <Link to={`${kok}/araclar/${kayit.arac_id}`} className={layoutStyles.detayBtn}>Araç Dosyasını Aç</Link>
            </div>
        </ServisYanPanel>
    )
}
