"""
Araç Servisi
Araç ile ilgili iş mantığı fonksiyonlarını içerir.
"""
from sqlalchemy.orm import Session
from sqlalchemy import and_
from fastapi import HTTPException, status
from typing import List, Optional

from sunucu.modeller.arac import Araclar
# İlişkili modeller
from sunucu.modeller.bakim import Bakimlar
from sunucu.modeller.harcama import Harcamalar
from sunucu.modeller.yakit_takibi import Yakit_Takibi as YakitTakibi
from sunucu.semalar.arac_sema import AracOlustur, AracGuncelle, AracDetayliYanit
from sunucu.modeller.servis import ServisAraci, ServisIsEmri
from sunucu.servisler.servis_bakim import arac_kilitle, bildirimleri_degerlendir, kilometre_yaz
from sunucu.servisler.servis_platformu import denetle, kaydet

def arac_olustur(db: Session, arac_bilgileri: AracOlustur, kullanici_id: int) -> Araclar:
    """
    Yeni bir araç kaydı oluşturur.
    """
    # Plaka kontrolü - Aynı kullanıcının silinmemiş kayıtları arasında
    mevcut_arac = db.query(Araclar).filter(
        and_(
            Araclar.plaka == arac_bilgileri.plaka,
            Araclar.kullanici_id == kullanici_id,
            Araclar.silinmis_mi == False
        )
    ).first()
    
    if mevcut_arac:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"'{arac_bilgileri.plaka}' plakası zaten kayıtlı"
        )
    
    # Yeni araç oluştur (kullanici_id ile)
    veri = arac_bilgileri.model_dump(exclude={"yakit_turu"})
    veri["sase_no"] = (veri["sase_no"] or "").strip().upper() or None
    yeni_arac = Araclar(**veri, kullanici_id=kullanici_id)
    db.add(yeni_arac)
    kaydet(db, "Bu plaka veya şasi numarasıyla kayıt açılamadı.")
    db.refresh(yeni_arac)
    
    return yeni_arac

def arac_getir(db: Session, arac_id: int) -> Araclar:
    """
    ID ile araç getirir.
    """
    arac = db.query(Araclar).filter(
        and_(
            Araclar.id == arac_id,
            Araclar.silinmis_mi == False
        )
    ).first()
    
    if not arac:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"ID {arac_id} ile araç bulunamadı"
        )
    
    return arac


def tum_araclari_getir(
    db: Session,
    kullanici_id: int,
    atlama: int = 0, 
    limit: int = 100,
    sadece_aktifler: bool = True,
    kullanici_rol: str = "kullanici"
) -> List[Araclar]:
    """
    Kullanıcının tüm araçlarını listeler.
    Admin ise tüm araçları listeler.
    """
    sorgu = db.query(Araclar).filter(Araclar.silinmis_mi == False)
    
    # Admin değilse filtrele
    if kullanici_rol != 'admin':
        sorgu = sorgu.filter(Araclar.kullanici_id == kullanici_id)
    
    if sadece_aktifler:
        sorgu = sorgu.filter(Araclar.aktif_mi == True)
    
    return sorgu.order_by(Araclar.id).offset(atlama).limit(limit).all()

def arac_guncelle(db: Session, arac_id: int, arac_bilgileri: AracGuncelle, kullanici_id: int) -> Araclar:
    """
    Araç bilgilerini günceller.
    """
    # Aracı bul
    arac = arac_kilitle(db, arac_id)
    
    # Güncellenecek verileri al (sadece dolu olanlar)
    guncelleme_verisi = arac_bilgileri.model_dump(exclude_unset=True, exclude={"yakit_turu"})
    
    # Plaka değişikliği varsa, çakışma kontrolü yap
    if "plaka" in guncelleme_verisi and guncelleme_verisi["plaka"] != arac.plaka:
        if db.query(ServisAraci).filter_by(arac_id=arac.id).first():
            raise HTTPException(409, "Servis geçmişi olan araçlarda plaka değişikliğini yönetici doğrular.")
        mevcut_plaka = db.query(Araclar).filter(
            and_(
                Araclar.plaka == guncelleme_verisi["plaka"],
                Araclar.id != arac_id,
                Araclar.silinmis_mi == False
            )
        ).first()
        
        if mevcut_plaka:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"'{guncelleme_verisi['plaka']}' plakası zaten kayıtlı"
            )
        denetle(db, kullanici_id, "plaka_degistirildi", arac_id=arac.id,
                eski_plaka=arac.plaka, yeni_plaka=guncelleme_verisi["plaka"])
    if "km" in guncelleme_verisi:
        km = guncelleme_verisi.pop("km")
        if km is not None and km != arac.km:
            kilometre_yaz(db, arac, kullanici_id, km, "arac_sahibi")
            bildirimleri_degerlendir(db, arac)

    # Güncelle
    for alan, deger in guncelleme_verisi.items():
        setattr(arac, alan, deger)
    
    kaydet(db)
    db.refresh(arac)
    
    return arac

def arac_kilometre_guncelle(db: Session, arac_id: int, yeni_km: int, kullanici_id: int) -> Araclar:
    """
    Sadece araç kilometresini günceller.
    """
    arac = arac_kilitle(db, arac_id)
    kilometre_yaz(db, arac, kullanici_id, yeni_km, "arac_sahibi")
    bildirimleri_degerlendir(db, arac)
    kaydet(db)
    db.refresh(arac)
    
    return arac

def arac_sil(db: Session, arac_id: int) -> dict:
    """
    Aracı soft delete yapar (silinmis_mi=True).
    """
    arac = arac_kilitle(db, arac_id)
    if db.query(ServisAraci).filter_by(arac_id=arac.id).first():
        raise HTTPException(409, "Servis geçmişi olan araçlarda silme talebini yönetici değerlendirir.")
    
    arac.silinmis_mi = True
    arac.aktif_mi = False
    db.commit()
    
    return {"mesaj": f"'{arac.plaka}' plakalı araç başarıyla silindi"}


def arac_sayisi_getir(db: Session, kullanici_id: int, sadece_aktifler: bool = True, kullanici_rol: str = "kullanici") -> int:
    """
    Kullanıcının toplam araç sayısını döndürür.
    Admin ise tüm araçları sayar.
    """
    sorgu = db.query(Araclar).filter(Araclar.silinmis_mi == False)
    
    if kullanici_rol != 'admin':
        sorgu = sorgu.filter(Araclar.kullanici_id == kullanici_id)
    
    if sadece_aktifler:
        sorgu = sorgu.filter(Araclar.aktif_mi == True)
    
    return sorgu.count()

def arac_detay_getir(db: Session, arac_id: int):
    """
    Aracı ve ilişkili tüm kayıtları getirir.
    """
    arac = arac_getir(db, arac_id)
    
    # İlişkili verileri manuel çek
    bakimlar = db.query(Bakimlar).filter_by(arac_id=arac_id, silinmis_mi=False).order_by(Bakimlar.tarih.desc()).all()
    harcamalar = db.query(Harcamalar).filter_by(arac_id=arac_id, silinmis_mi=False).order_by(Harcamalar.tarih.desc()).all()
    yakitlar = db.query(YakitTakibi).filter_by(arac_id=arac_id, silinmis_mi=False).order_by(YakitTakibi.tarih.desc()).all()

    servis_bakimlari = db.query(ServisIsEmri).filter_by(arac_id=arac_id, durum="tamamlandi", kategori="Bakım").all()
    return AracDetayliYanit.model_validate({
        **{alan: getattr(arac, alan) for alan in AracDetayliYanit.model_fields if alan in Araclar.__table__.columns},
        "yakit_turu": yakitlar[0].yakit_turu if yakitlar else None,
        "bakimlar": bakimlar, "harcamalar": harcamalar, "yakitlar": yakitlar,
        "servis_bakimlari": [
            {"id": e.id, "bakim_turu": ", ".join(e.islemler) or e.kategori, "km": e.km,
             "tarih": e.tarih, "aciklama": e.aciklama, "tutar": e.tutar} for e in servis_bakimlari
        ],
    })
