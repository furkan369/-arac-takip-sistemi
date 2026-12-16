import api from './api'

export async function platformGetir(yol, parametreler) {
    const { data } = await api.get(yol, { params: parametreler })
    return data
}

export async function platformYaz(method, url, data) {
    const yanit = await api.request({ method, url, data })
    return yanit.data
}

export async function platformYukle(yol, dosya) {
    const { data } = await api.post(yol, dosya, {
        headers: { 'Content-Type': dosya.type },
        timeout: 35000,
    })
    return data
}

export async function platformDosya(yol, signal) {
    const { data } = await api.get(yol, { responseType: 'blob', signal })
    return data
}

export function hataMetni(hata) {
    const detay = hata?.response?.data?.detail
    if (Array.isArray(detay)) return detay.map(({ msg }) => msg.replace(/^Value error, /, '')).join(' ')
    return typeof detay === 'string' ? detay : hata?.message || 'İşlem tamamlanamadı.'
}
