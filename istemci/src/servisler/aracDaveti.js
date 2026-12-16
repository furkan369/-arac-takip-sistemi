export function aracDavetiOku(hash) {
    const parametreler = new URLSearchParams(hash.slice(1))
    const kod = parametreler.get('esleme')
    const plaka = parametreler.get('plaka')

    return /^[A-Za-z0-9_-]{43}$/.test(kod || '') && /^[A-Z0-9]{7,20}$/.test(plaka || '')
        ? { kod, plaka }
        : null
}

export function aracDavetiBaglantisi(plaka, kod) {
    const hash = new URLSearchParams({ plaka, esleme: kod })
    return new URL('/aracim#' + hash, window.location.origin).href
}
