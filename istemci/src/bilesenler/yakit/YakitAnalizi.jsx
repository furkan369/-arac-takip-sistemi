import { useState } from 'react'
import { useQuery } from '@tanstack/react-query'
import { Coins, Gauge, Lightbulb, Route, TrendingUp } from 'lucide-react'
import { platformGetir } from '../../servisler/servisPlatformu'
import { para, yerelTarih } from '../../servisler/filo'
import { Hata, Yukleniyor } from '../platform/PlatformBilesenleri'
import FiloOzetKarti from '../FiloOzetKarti'
import styles from './Yakit.module.css'

const ondalik = new Intl.NumberFormat('tr-TR', { maximumFractionDigits: 2 })
const litre = new Intl.NumberFormat('tr-TR', { maximumFractionDigits: 3 })
const litreFiyati = new Intl.NumberFormat('tr-TR', { minimumFractionDigits: 2, maximumFractionDigits: 4 })

function SonIkiDolum({ karsilastirma }) {
    const { kayitlar, toplam_litre, toplam_tutar, km_farki } = karsilastirma
    return (
        <section className={styles.kart}>
            <h2>Son İki Dolum</h2>
            <p>
                Toplam <strong>{litre.format(toplam_litre)} L</strong> ·{' '}
                <strong>{para.format(toplam_tutar)}</strong>
                {km_farki != null && (
                    <> · Kilometre farkı <strong>{ondalik.format(km_farki)} km</strong></>
                )}
            </p>
            <div className={styles.alanlar}>
                {kayitlar.map((dolum) => (
                    <div className={styles.dolum} key={dolum.id}>
                        <strong>{yerelTarih(dolum.tarih)}</strong>
                        <small className={styles.silik}>
                            {dolum.tam_depo == null
                                ? 'Depo durumu belirtilmemiş'
                                : dolum.tam_depo ? 'Tam depo' : 'Kısmi dolum'}
                        </small>
                        <p>
                            {litre.format(dolum.litre)} L · {litreFiyati.format(dolum.fiyat)} ₺/L ·{' '}
                            {para.format(dolum.tutar)}
                        </p>
                    </div>
                ))}
            </div>
        </section>
    )
}

function degerlendir(data, tahmin) {
    const fark = data.tuketim_degisim
    const oneriler = []
    let verim = 'Tüketim hesabı için kilometresi artan iki tam depo dolumu gerekiyor.'
    if (data.km_tutarsiz)
        oneriler.push(
            'Bazı dolumların kilometre sırası uyumsuz. Yakıt Geçmişi’nde kilometreleri kontrol edin.',
        )
    if (fark == null) {
        if (data.son_aralik) {
            verim = 'İlk tüketim hesabı hazır.'
            oneriler.push('Tüketimdeki değişim, ikinci tam depo aralığı tamamlandığında görünür.')
        } else if (tahmin) {
            verim = 'Yaklaşık ' + ondalik.format(tahmin.tuketim) + ' L/100 km'
            oneriler.push('Depo seviyeleri sonucu etkiler. İki tam depo dolumuyla tüketiminizi ölçebilirsiniz.')
        } else {
            oneriler.push('Dolum sırasındaki kilometreyi ve deponun tam dolup dolmadığını kaydedin.')
        }
    } else if (fark > 2) {
        verim = 'Tüketim önceki aralığa göre %' + ondalik.format(fark) + ' arttı.'
        oneriler.push(
            'Lastik basıncını ve sürüş koşullarını kontrol edin. Aralıklar farklı güzergâhlardan etkilenebilir.',
        )
    } else if (fark < -2) {
        verim = 'Tüketim önceki aralığa göre %' + ondalik.format(Math.abs(fark)) + ' azaldı.'
        oneriler.push(
            'Daha düşük tüketim gördüğünüz aralıktaki güzergâh ve sürüş alışkanlıklarını karşılaştırın.',
        )
    } else {
        verim = 'Tüketim önceki aralıkla benzer seviyede.'
        oneriler.push('Dolum kayıtlarını düzenli girerek tüketim eğilimini takip edin.')
    }
    if (data.maliyet_degisim > 2)
        oneriler.push('KM başına maliyet yükseldi. Tüketimle birlikte litre fiyatındaki değişimi inceleyin.')
    return { verim, oneriler: oneriler.slice(0, 3) }
}

export default function YakitAnalizi({ aracId }) {
    const [mesafe, setMesafe] = useState('')
    const ozet = useQuery({
        queryKey: ['yakit-ozeti', aracId],
        queryFn: () => platformGetir('/yakit/arac/' + aracId + '/ozet'),
    })
    if (ozet.isPending) return <Yukleniyor />
    if (ozet.isError) return <Hata hata={ozet.error} />
    const data = ozet.data
    const son = data.son_aralik
    const tahmin = son ? null : data.son_iki_dolum?.tahmin
    const aralik = son ?? tahmin
    const fark = data.tuketim_degisim
    const { verim, oneriler } = degerlendir(data, tahmin)
    const km = Number(mesafe)
    const yolculuk =
        aralik && mesafe !== '' && km >= 0 && km <= 100000 ? para.format(km * aralik.km_maliyeti) : null
    return (
        <div className={styles.analiz}>
            {data.son_iki_dolum && <SonIkiDolum karsilastirma={data.son_iki_dolum} />}
            <div className={styles.metrikler}>
                <FiloOzetKarti
                    ikon={Gauge}
                    baslik={tahmin ? 'Tahmini KM Başına Maliyet' : 'KM Başına Maliyet'}
                    deger={aralik ? para.format(aralik.km_maliyeti) + '/km' : '—'}
                />
                <FiloOzetKarti
                    ikon={Route}
                    baslik={tahmin ? 'Tahmini 100 KM Yakıt Maliyeti' : '100 KM Yakıt Maliyeti'}
                    deger={aralik ? para.format(aralik.yuz_km_maliyeti) : '—'}
                />
                <FiloOzetKarti
                    ikon={Coins}
                    renk="seftali"
                    baslik="Bu Ay Yakıt Harcaması"
                    deger={para.format(data.aylik_harcama)}
                />
                <FiloOzetKarti
                    ikon={TrendingUp}
                    renk="mint"
                    baslik="Tüketim Değişimi"
                    deger={fark == null ? '—' : ondalik.format(fark) + '%'}
                />
            </div>
            <div className={styles.ikiSutun}>
                <section className={styles.verim}>
                    <h2>
                        <TrendingUp size={19} /> Yakıt Verimliliği
                    </h2>
                    <p>{verim}</p>
                    {son && <p>Son geçerli aralık {ondalik.format(son.tuketim)} L/100 km</p>}
                    {tahmin && (
                        <p>
                            Tahminde son dolumdaki {litre.format(tahmin.litre)} L ve aradaki{' '}
                            {ondalik.format(tahmin.mesafe)} km kullanıldı.
                        </p>
                    )}
                </section>
                <section className={styles.oneri}>
                    <h2>
                        <Lightbulb size={19} /> Sistem Önerisi
                    </h2>
                    <ul>
                        {oneriler.map((o) => (
                            <li key={o}>{o}</li>
                        ))}
                    </ul>
                </section>
            </div>
            <section className={styles.kart}>
                <h2>Yolculuk Yakıt Maliyeti Hesapla</h2>
                <label>
                    Mesafe (km)
                    <input
                        type="number"
                        min="0"
                        max="100000"
                        step="any"
                        inputMode="decimal"
                        value={mesafe}
                        onChange={(e) => setMesafe(e.target.value)}
                    />
                </label>
                <p role="status">
                    {yolculuk
                        ? 'Tahmini maliyet ' + yolculuk
                        : aralik
                          ? 'Tahmin için yolculuk mesafesini girin.'
                          : 'Tahmin için kilometresi artan iki dolum kaydı gerekiyor.'}
                </p>
                {yolculuk && (
                    <small className={styles.silik}>
                        Tahmin yol, trafik ve yakıt fiyatlarına göre değişebilir.
                    </small>
                )}
            </section>
            {son && (
                <details className={styles.kart}>
                    <summary>Detaylı analiz</summary>
                    <dl className={styles.alanlar}>
                        {[son, data.onceki_aralik].filter(Boolean).map((a, i) => (
                            <div key={a.yakit_id}>
                                <dt>{i === 0 ? 'Son geçerli aralık' : 'Önceki geçerli aralık'}</dt>
                                <dd>
                                    {yerelTarih(a.baslangic)} – {yerelTarih(a.bitis)} · {a.mesafe} km
                                </dd>
                                <dd>
                                    {ondalik.format(a.litre)} L · {para.format(a.tutar)} ·{' '}
                                    {ondalik.format(a.tuketim)} L/100 km
                                </dd>
                            </div>
                        ))}
                    </dl>
                </details>
            )}
        </div>
    )
}
