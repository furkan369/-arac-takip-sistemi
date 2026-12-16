import { useEffect, useRef } from 'react'
import { X } from 'lucide-react'
import layoutStyles from '../../bilesenler/servis/ServisLayout.module.css'
import styles from './ServisSayfalari.module.css'

export default function ServisYanPanel({ baslikId, baslik, kapatmaEtiketi, kapat, children }) {
    const panel = useRef(null)
    const hareket = useRef(null)
    const animasyon = useRef(null)
    const kapaniyor = useRef(false)

    useEffect(() => {
        const dialog = panel.current
        const oncekiOdak = document.activeElement
        dialog.showModal()
        if (!window.matchMedia('(prefers-reduced-motion: reduce)').matches) {
            animasyon.current = dialog.animate(
                { transform: ['translateX(100%)', 'translateX(0)'] },
                { duration: 230, easing: 'cubic-bezier(.2,.75,.25,1)' },
            )
        }
        return () => {
            animasyon.current?.cancel()
            dialog.close()
            oncekiOdak?.focus({ preventScroll: true })
        }
    }, [])

    function kaydir(hedef, bitince) {
        const dialog = panel.current
        const baslangic = window.getComputedStyle(dialog).transform
        animasyon.current?.cancel()
        dialog.style.transform = hedef
        if (window.matchMedia('(prefers-reduced-motion: reduce)').matches) {
            bitince?.()
            return
        }
        animasyon.current = dialog.animate(
            { transform: [baslangic, hedef] },
            { duration: 200, easing: 'cubic-bezier(.2,.75,.25,1)' },
        )
        if (bitince) animasyon.current.onfinish = bitince
    }

    function kapatmayiBaslat() {
        if (kapaniyor.current) return
        kapaniyor.current = true
        hareket.current = null
        kaydir('translateX(100%)', kapat)
    }

    function suruklemeyeBasla(olay) {
        if (!olay.isPrimary || olay.button !== 0 || kapaniyor.current || olay.target.closest('button, a')) return
        animasyon.current?.cancel()
        hareket.current = { id: olay.pointerId, sol: olay.clientX, mesafe: 0 }
        olay.currentTarget.setPointerCapture(olay.pointerId)
    }

    function surukle(olay) {
        const takip = hareket.current
        if (takip?.id !== olay.pointerId) return
        takip.mesafe = Math.max(0, olay.clientX - takip.sol)
        panel.current.style.transform = `translateX(${takip.mesafe}px)`
    }

    function suruklemeyiBirak(olay) {
        const takip = hareket.current
        if (takip?.id !== olay.pointerId) return
        hareket.current = null
        const esik = Math.min(120, panel.current.offsetWidth * .25)
        if (olay.type === 'pointerup' && takip.mesafe >= esik) kapatmayiBaslat()
        else kaydir('translateX(0)')
    }

    return (
        <dialog ref={panel} className={styles.islemPaneli} aria-labelledby={baslikId}
            onCancel={(olay) => { olay.preventDefault(); kapatmayiBaslat() }}>
            <header className={styles.islemPanelBaslik} onPointerDown={suruklemeyeBasla}
                onPointerMove={surukle} onPointerUp={suruklemeyiBirak}
                onPointerCancel={suruklemeyiBirak} onLostPointerCapture={suruklemeyiBirak}>
                <div>{baslik}</div>
                <button type="button" className={layoutStyles.beyazButon} onClick={kapatmayiBaslat} aria-label={kapatmaEtiketi}>
                    <X size={20} />
                </button>
            </header>
            {children}
        </dialog>
    )
}
