/**
 * Ana Uygulama Bileşeni
 * Router ve Layout yönetimi
 */
import { BrowserRouter, Routes, Route, Navigate } from 'react-router-dom'
import { lazy, Suspense } from 'react'
import { useQuery } from '@tanstack/react-query'
import Layout from './bilesenler/Layout'
import ProtectedRoute from './bilesenler/ProtectedRoute'
import Giris from './sayfalar/Giris'

import Kayit from './sayfalar/Kayit'
import Kullanicilar from './sayfalar/Kullanicilar'
import Ayarlar from './sayfalar/Ayarlar'
import Aracim from './sayfalar/Aracim'
import ServisPaneli from './sayfalar/ServisPaneli'
import ServisLayout from './bilesenler/servis/ServisLayout'
import ServisGenelBakis from './sayfalar/servis/ServisGenelBakis'
import MusteriAraclari from './sayfalar/servis/MusteriAraclari'
import ServisGecmisi from './sayfalar/servis/ServisGecmisi'
import YeniBakimKaydi from './sayfalar/servis/YeniBakimKaydi'
import AracTani from './sayfalar/servis/AracTani'
import PersonelYonetimi from './sayfalar/servis/PersonelYonetimi'
import ServisAyarlari from './sayfalar/servis/ServisAyarlari'
import { Yukleniyor } from './bilesenler/platform/PlatformBilesenleri'
import { platformGetir } from './servisler/servisPlatformu'
import { profilServisi } from './servisler/api'

import { TemaSaglayici } from './context/TemaContext'

const GenelBakis = lazy(() => import('./sayfalar/GenelBakis'))
const AracDetay = lazy(() => import('./sayfalar/AracDetay'))
const YakitTakibi = lazy(() => import('./sayfalar/YakitTakibi'))

function GirisSonrasi() {
  const profil = useQuery({
    queryKey: ['me'],
    queryFn: profilServisi.getir,
    retry: false,
  })
  const isletmeler = useQuery({
    queryKey: ['platform', 'isletmeler'],
    queryFn: () => platformGetir('/servis/isletmeler'),
    retry: false,
  })
  if (profil.isPending || isletmeler.isPending) return <Yukleniyor />

  const kullanici = profil.data
  const seciliBaglam = sessionStorage.getItem('aktif_baglam')
  const gecerliBaglam = kullanici?.baglamlar?.find((b) => b.hedef === seciliBaglam)
  if (gecerliBaglam) {
    return <Navigate to={gecerliBaglam.hedef} replace />
  }
  const hedef =
    kullanici?.varsayilan_hedef ||
    (isletmeler.data?.length
      ? '/servis'
      : kullanici?.rol === 'admin'
        ? '/genel-bakis'
        : '/aracim')
  return <Navigate to={hedef} replace />
}

function App() {
  return (
    <TemaSaglayici>
      <BrowserRouter>
        <Routes>
          {/* Public Routes - Auth */}
          <Route path="/giris" element={<Giris />} />
          <Route path="/kayit" element={<Kayit />} />

          {/* Protected Routes - Dashboard */}
          <Route path="/" element={<ProtectedRoute><Layout /></ProtectedRoute>}>
            <Route index element={<GirisSonrasi />} />
            <Route path="genel-bakis" element={<Suspense fallback={<Yukleniyor />}><GenelBakis /></Suspense>} />
            {Object.entries({araclar:'araclar', bakimlar:'bakim', harcamalar:'harcama', raporlar:'raporlar'}).map(([yol,sayfa]) => (
              <Route key={yol} path={yol} element={<Suspense fallback={<Yukleniyor />}><GenelBakis key={sayfa} sayfa={sayfa}/></Suspense>} />
            ))}
            <Route path="yakit" element={<Suspense fallback={<Yukleniyor />}><YakitTakibi /></Suspense>} />
            <Route path="araclar/:id" element={<Suspense fallback={<Yukleniyor />}><AracDetay /></Suspense>} />
            <Route path="aracim" element={<Aracim />} />
            <Route path="aracim/:aracId" element={<Aracim />} />
            <Route path="hatirlaticilar" element={<Aracim sadeceBildirim />} />

            <Route path="kullanicilar" element={<Kullanicilar />} />
            <Route path="ayarlar" element={<Ayarlar />} />
          </Route>

          {/* Oto Servis İşletmesi Özel Layout ve Rotaları */}
          <Route path="/servis" element={<ProtectedRoute><ServisLayout /></ProtectedRoute>}>
            <Route index element={<ServisGenelBakis />} />
            <Route path=":servisId" element={<ServisGenelBakis />} />
            <Route path=":servisId/arac-tani" element={<AracTani />} />
            <Route path=":servisId/musteri-araclari" element={<MusteriAraclari />} />
            <Route path=":servisId/yeni-bakim" element={<YeniBakimKaydi />} />
            <Route path=":servisId/gecmis" element={<ServisGecmisi />} />
            <Route path=":servisId/personel" element={<PersonelYonetimi />} />
            <Route path=":servisId/ayarlar" element={<ServisAyarlari />} />
            <Route path=":servisId/araclar/:aracId" element={<ServisPaneli />} />
          </Route>
        </Routes>
      </BrowserRouter>
    </TemaSaglayici>
  )
}

export default App
