"""
Authentication Router
Kullanıcı kaydı ve giriş endpoint'leri
"""
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from sunucu.veritabani import veritabani_baglantisi_al
from sunucu.semalar.kullanici_sema import (
    KullaniciOlustur, 
    KullaniciYanit, 
    TokenYanit, 
    GirisGirdi,
    KullaniciGuncelle,
    SifreDegistir
)
from sunucu.servisler import auth_servisi
from sunucu.bagimliliklar.auth import mevcut_kullanici_al
from sunucu.modeller.kullanici import Kullanicilar

router = APIRouter(prefix="/auth", tags=["Kimlik Doğrulama"])


@router.post("/kayit", response_model=KullaniciYanit, status_code=status.HTTP_201_CREATED, summary="Kullanıcı Kaydı")
def kayit_ol(
    kullanici: KullaniciOlustur, 
    db: Session = Depends(veritabani_baglantisi_al)
):
    """
    Yeni kullanıcı kaydı oluşturur.
    
    - **email**: Benzersiz email adresi
    - **ad_soyad**: Kullanıcının adı soyadı
    - **sifre**: Güvenli şifre (en az 8 karakter önerilir)
    """
    # Email kontrolü
    mevcut = db.query(Kullanicilar).filter(Kullanicilar.email == kullanici.email).first()
    if mevcut:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Bu e-posta adresi zaten kayıtlı"
        )
    
    # Kullanıcı oluştur
    yeni = auth_servisi.kullanici_kaydet(
        db, 
        kullanici.email, 
        kullanici.ad_soyad, 
        kullanici.sifre,
        telefon=kullanici.telefon,
        hesap_tipi=kullanici.hesap_tipi,
        isletme_adi=kullanici.isletme_adi,
        isletme_adresi=kullanici.isletme_adresi,
        vergi_no=kullanici.vergi_no,
        dogrulama_bilgisi=kullanici.dogrulama_bilgisi,
        dogrulama_beklemede=kullanici.dogrulama_beklemede,
    )
    return auth_servisi.kullanici_yaniti_hazirla(db, yeni)


@router.post("/giris", response_model=TokenYanit, summary="Kullanıcı Girişi")
def giris_yap(
    giris: GirisGirdi, 
    db: Session = Depends(veritabani_baglantisi_al)
):
    """
    Kullanıcı girişi yapar ve JWT access token ile yetkili hesap bağlamlarını döndürür.
    """
    kullanici = auth_servisi.kullanici_dogrula(db, giris.email, giris.sifre)
    
    if not kullanici:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="E-posta veya şifre hatalı",
            headers={"WWW-Authenticate": "Bearer"},
        )
    
    baglam_bilgisi = auth_servisi.kullanici_baglamlarini_hesapla(db, kullanici)
    access_token = auth_servisi.token_olustur({
        "sub": kullanici.email,
        "rol": kullanici.rol,
        "hesap_tipi": baglam_bilgisi["hesap_tipi"],
    })
    
    return {
        "access_token": access_token,
        "token_type": "bearer",
        "rol": kullanici.rol,
        **baglam_bilgisi,
    }


@router.get("/me", response_model=KullaniciYanit, summary="Mevcut Kullanıcı Bilgileri")
def mevcut_kullanici_getir(
    kullanici: Kullanicilar = Depends(mevcut_kullanici_al),
    db: Session = Depends(veritabani_baglantisi_al),
):
    """Giriş yapmış kullanıcının bilgilerini ve yetkili olduğu hesap bağlamlarını döndürür."""
    return auth_servisi.kullanici_yaniti_hazirla(db, kullanici)


@router.put("/me", response_model=KullaniciYanit, summary="Bilgileri Güncelle")
def bilgileri_guncelle(
    veri: KullaniciGuncelle,
    kullanici: Kullanicilar = Depends(mevcut_kullanici_al),
    db: Session = Depends(veritabani_baglantisi_al)
):
    """
    Kullanıcının profil bilgilerini (Ad Soyad) günceller.
    Email değişimi şimdilik desteklenmemektedir (güvenlik nedeniyle).
    """
    guncel = auth_servisi.kullanici_guncelle(db, kullanici, veri.ad_soyad)
    return auth_servisi.kullanici_yaniti_hazirla(db, guncel)


@router.put("/sifre-degistir", status_code=status.HTTP_204_NO_CONTENT, summary="Şifre Değiştir")
def sifre_degistir(
    veri: SifreDegistir,
    kullanici: Kullanicilar = Depends(mevcut_kullanici_al),
    db: Session = Depends(veritabani_baglantisi_al)
):
    """
    Kullanıcının şifresini değiştirir.
    Eski şifre doğrulanmalıdır.
    """
    if not auth_servisi.sifre_dogrula(veri.eski_sifre, kullanici.sifre_hash):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Eski şifre hatalı"
        )
        
    auth_servisi.sifre_degistir(db, kullanici, veri.yeni_sifre)
    return None
