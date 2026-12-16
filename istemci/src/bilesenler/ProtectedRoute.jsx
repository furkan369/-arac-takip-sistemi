/**
 * Protected Route Bileşeni
 * Token olmadan erişimi engeller
 */
import { Navigate, useLocation } from 'react-router-dom';
import { authServisi } from '../servisler/api';
import { aracDavetiOku } from '../servisler/aracDaveti';

export default function ProtectedRoute({ children }) {
    const { pathname, hash } = useLocation();
    // Token var mı kontrol et
    if (!authServisi.tokenVarMi()) {
        // Token yoksa login sayfasına yönlendir
        const davet = pathname === '/aracim' && aracDavetiOku(hash);
        return <Navigate to={{ pathname: '/giris', hash: davet ? hash : '' }} replace />;
    }

    // Token varsa children'ı render et
    return children;
}
