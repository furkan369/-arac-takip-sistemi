import { CarFront } from 'lucide-react'

const LOGOLAR = new Set([
    'audi', 'bmw', 'citroen', 'dacia', 'fiat', 'ford', 'honda', 'hyundai',
    'jeep', 'kia', 'mazda', 'mitsubishi', 'nissan', 'opel', 'peugeot',
    'renault', 'seat', 'skoda', 'subaru', 'suzuki', 'tesla', 'toyota',
    'volkswagen', 'volvo',
])

const KOYU_ZEMIN_LOGOLAR = new Set(['opel'])

const MARKA_ESMA = {
    vw: 'volkswagen',
    'mercedes-benz': 'mercedes',
    tofas: 'fiat',
}

function markaAnahtari(marka) {
    if (!marka) return ''
    const temiz = String(marka)
        .normalize('NFKD')
        .replace(/[\u0300-\u036f]/g, '')
        .toLowerCase()
        .replace(/[^a-z0-9-]/g, '')
    return MARKA_ESMA[temiz] || temiz
}

export function markaLogoYolu(marka) {
    const anahtar = markaAnahtari(marka)
    return LOGOLAR.has(anahtar) ? `/gorseller/${anahtar}.png` : null
}

export default function MarkaLogosu({ marka, boyut = 38, className = '' }) {
    const anahtar = markaAnahtari(marka)
    const yol = LOGOLAR.has(anahtar) ? `/gorseller/${anahtar}.png` : null
    const koyuZemin = KOYU_ZEMIN_LOGOLAR.has(anahtar)

    return (
        <span
            className={className}
            title={marka || 'Araç Markası'}
            style={{
                display: 'inline-flex',
                alignItems: 'center',
                justifyContent: 'center',
                width: boyut,
                height: boyut,
                minWidth: boyut,
                minHeight: boyut,
                borderRadius: Math.max(6, Math.round(boyut * 0.21)),
                background: koyuZemin ? '#183847' : '#FFFFFF',
                border: koyuZemin ? '1px solid #183847' : '1px solid #D3DCE0',
                boxShadow: '0 1px 2px rgba(16, 35, 50, 0.05)',
                padding: Math.max(4, Math.round(boyut * 0.13)),
                overflow: 'hidden',
                flexShrink: 0,
            }}
        >
            {yol ? (
                <img
                    src={yol}
                    alt={`${marka} logosu`}
                    style={{
                        width: '100%',
                        height: '100%',
                        objectFit: 'contain',
                        filter: koyuZemin ? 'none' : 'contrast(1.06)',
                    }}
                />
            ) : marka ? (
                <strong
                    style={{
                        fontFamily: "'Barlow', sans-serif",
                        fontSize: Math.round(boyut * 0.36),
                        color: '#086B72',
                        fontWeight: 700,
                    }}
                >
                    {String(marka).slice(0, 2).toUpperCase()}
                </strong>
            ) : (
                <CarFront size={Math.round(boyut * 0.48)} color="#086B72" />
            )}
        </span>
    )
}
