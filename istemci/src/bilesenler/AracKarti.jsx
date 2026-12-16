import { Link } from 'react-router-dom'
import { ArrowRight, CarFront, Gauge } from 'lucide-react'
import { useMutation, useQueryClient } from '@tanstack/react-query'
import { aracServisi } from '../servisler/api'
import styles from './AracKarti.module.css'

const logolar = new Set([
    'audi',
    'bmw',
    'citroen',
    'dacia',
    'fiat',
    'ford',
    'honda',
    'hyundai',
    'jeep',
    'kia',
    'mazda',
    'mitsubishi',
    'nissan',
    'opel',
    'peugeot',
    'renault',
    'seat',
    'skoda',
    'subaru',
    'suzuki',
    'tesla',
    'toyota',
    'volkswagen',
    'volvo',
])
export default function AracKarti({ arac }) {
    const cache = useQueryClient()
    const ad = arac.marka
        .normalize('NFKD')
        .replace(/[\u0300-\u036f]/g, '')
        .toLowerCase()
    const durum = useMutation({
        mutationFn: () => aracServisi.guncelle(arac.id, { aktif_mi: !arac.aktif_mi }),
        onSuccess: () => cache.invalidateQueries({ queryKey: ['araclar'] }),
    })
    return (
        <article className={styles.card}>
            <div className={styles.head}>
                <span className={styles.icon}>
                    {logolar.has(ad) ? <img src={'/gorseller/' + ad + '.png'} alt="" /> : <CarFront />}
                </span>
                <div className={styles.name}>
                    <h3>
                        {arac.marka} {arac.model}
                    </h3>
                    <span>{arac.plaka}</span>
                </div>
                <button
                    className={styles.badge}
                    data-active={!!arac.aktif_mi}
                    title={arac.aktif_mi ? 'Pasif yap' : 'Aktif yap'}
                    onClick={() => durum.mutate()}
                    disabled={durum.isPending}
                >
                    {arac.aktif_mi ? 'Aktif' : 'Pasif'}
                </button>
            </div>
            {durum.isError && <p role="alert">{durum.error.message}</p>}
            <div className={styles.mileage}>
                <span className={styles.icon}>
                    <Gauge />
                </span>
                <div>
                    <small>Kilometre</small>
                    <strong>{arac.km != null ? arac.km.toLocaleString('tr-TR') + ' km' : '—'}</strong>
                </div>
            </div>
            <Link className={styles.link} to={'/araclar/' + arac.id} aria-label={arac.plaka + ' detayları'}>
                Detayları Gör <ArrowRight size={16} />
            </Link>
        </article>
    )
}
