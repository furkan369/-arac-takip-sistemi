import { aracServisi } from './api'

export const aracListesi = {
    queryKey: ['araclar', 'filo'],
    queryFn: async () => {
        const sonuc = []
        const limit = 500
        for (let atlama = 0; ; atlama += limit) {
            const sayfa = await aracServisi.tumunuGetir({ sadece_aktifler: false, limit, atlama })
            sonuc.push(...sayfa)
            if (sayfa.length < limit) return sonuc
        }
    },
}
export const para = new Intl.NumberFormat('tr-TR', { style: 'currency', currency: 'TRY' })
export function yerelTarih(tarih) {
    if (!tarih) return '—'
    return new Date(tarih.slice(0, 10) + 'T12:00:00').toLocaleDateString('tr-TR')
}
export const kayitTurleri = {
    bakim: { baslik: 'Bakımlar', ekle: 'Bakım Ekle', alan: 'bakimlar', yol: '/bakimlar' },
    harcama: { baslik: 'Harcamalar', ekle: 'Harcama Ekle', alan: 'harcamalar', yol: '/harcamalar' },
    yakit: { baslik: 'Yakıt', ekle: 'Yakıt Ekle', alan: 'yakitlar', yol: '/yakit' },
}
