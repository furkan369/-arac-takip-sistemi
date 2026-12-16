"""
Yakıt Takip Servisi
Yakıt tüketim kayıtları ile ilgili iş mantığı fonksiyonlarını içerir.
"""
from sqlalchemy.orm import Session
from sqlalchemy import and_, func
from fastapi import HTTPException, status
from sunucu.modeller.yakit_takibi import Yakit_Takibi
from sunucu.servisler.servis_bakim import arac_kilitle
from sunucu.servisler.yakit_analizi import analiz_verisi
from sunucu.semalar.yakit_sema import YakitOlustur, YakitGuncelle, TuketimAnalizi, IstasyonAnalizi
from typing import List
from decimal import Decimal


def yakit_kaydi_ekle(db, yakit_bilgileri):
    kayit = Yakit_Takibi(**yakit_bilgileri.model_dump())
    db.add(kayit)
    db.flush()
    return kayit


def tuketimleri_yenile(db, arac_id):
    kayitlar, araliklar, _ = analiz_verisi(db, arac_id)
    tuketimler = {a["yakit_id"]: a["tuketim"] for a in araliklar}
    for kayit in kayitlar:
        deger = tuketimler.get(kayit.id)
        # Eski sütunun saklama aralığını koru. Ayrıntılı analiz ham değerleri hesaplar.
        kayit.ortalama_tuketim = round(deger, 2) if deger is not None and deger < Decimal("999.995") else None


def yakit_kaydi_olustur(db: Session, yakit_bilgileri: YakitOlustur) -> Yakit_Takibi:
    arac_kilitle(db, yakit_bilgileri.arac_id)
    kayit = yakit_kaydi_ekle(db, yakit_bilgileri)
    tuketimleri_yenile(db, kayit.arac_id)
    db.commit()
    db.refresh(kayit)
    return kayit


def yakit_kaydi_getir(db: Session, yakit_id: int) -> Yakit_Takibi:
    """
    ID ile yakıt kaydı getirir.
    
    Args:
        db: Veritabanı session'ı
        yakit_id: Yakıt kaydı ID
        
    Returns:
        Yakit_Takibi: Bulunan yakıt kaydı nesnesi
        
    Raises:
        HTTPException: Yakıt kaydı bulunamazsa
    """
    kayit = db.query(Yakit_Takibi).filter(
        and_(
            Yakit_Takibi.id == yakit_id,
            Yakit_Takibi.silinmis_mi == False
        )
    ).first()
    
    if not kayit:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"ID {yakit_id} ile yakıt kaydı bulunamadı"
        )
    
    return kayit


def arac_yakit_kayitlari_getir(
    db: Session,
    arac_id: int,
    atlama: int = 0,
    limit: int = 100
) -> List[Yakit_Takibi]:
    """
    Belirli bir aracın yakıt kayıtlarını getirir.
    
    Args:
        db: Veritabanı session'ı
        arac_id: Araç ID
        atlama: Kaç kayıt atlanacak
        limit: Maksimum kaç kayıt getirilecek
        
    Returns:
        List[Yakit_Takibi]: Yakıt kayıtları listesi
    """
    return db.query(Yakit_Takibi).filter(
        and_(
            Yakit_Takibi.arac_id == arac_id,
            Yakit_Takibi.silinmis_mi == False
        )
    ).order_by(Yakit_Takibi.tarih.desc(), Yakit_Takibi.km.desc(), Yakit_Takibi.id.desc()).offset(atlama).limit(limit).all()


def yakit_kaydi_guncelle(db: Session, yakit_id: int, yakit_bilgileri: YakitGuncelle) -> Yakit_Takibi:
    """
    Yakıt kaydını günceller.
    
    Args:
        db: Veritabanı session'ı
        yakit_id: Güncellenecek yakıt kaydı ID
        yakit_bilgileri: Yeni yakıt bilgileri
        
    Returns:
        Yakit_Takibi: Güncellenmiş yakıt kaydı nesnesi
    """
    kayit = yakit_kaydi_getir(db, yakit_id)
    
    arac_kilitle(db, kayit.arac_id)
    # Güncellenecek verileri al
    guncelleme_verisi = yakit_bilgileri.model_dump(exclude_unset=True)
    
    # Güncelle
    for alan, deger in guncelleme_verisi.items():
        setattr(kayit, alan, deger)
    
    db.flush()
    tuketimleri_yenile(db, kayit.arac_id)
    db.commit()
    db.refresh(kayit)
    
    return kayit


def yakit_kaydi_sil(db: Session, yakit_id: int) -> dict:
    """
    Yakıt kaydını soft delete yapar.
    
    Args:
        db: Veritabanı session'ı
        yakit_id: Silinecek yakıt kaydı ID
        
    Returns:
        dict: Başarı mesajı
    """
    kayit = yakit_kaydi_getir(db, yakit_id)
    
    arac_kilitle(db, kayit.arac_id)
    kayit.silinmis_mi = True
    db.flush()
    tuketimleri_yenile(db, kayit.arac_id)
    db.commit()
    
    return {"mesaj": "Yakıt kaydı başarıyla silindi"}


def ortalama_tuketim_hesapla(db: Session, arac_id: int) -> TuketimAnalizi:
    """
    Aracın genel yakıt tüketim analizini yapar.
    
    Args:
        db: Veritabanı session'ı
        arac_id: Araç ID
        
    Returns:
        TuketimAnalizi: Yakıt tüketim analizi sonucu
    """
    kayitlar, araliklar, _ = analiz_verisi(db, arac_id)
    mesafe = sum(a["mesafe"] for a in araliklar)
    tuketim = sum(a["litre"] for a in araliklar) * 100 / mesafe if mesafe else Decimal(0)
    return TuketimAnalizi(
        ortalama_tuketim=round(tuketim, 2),
        toplam_yakit=sum((k.litre for k in kayitlar), Decimal(0)),
        toplam_harcama=sum((k.toplam_tutar for k in kayitlar), Decimal(0)),
        toplam_mesafe=mesafe,
        kayit_sayisi=len(kayitlar),
    )


def istasyon_analizi(db: Session, arac_id: int) -> List[IstasyonAnalizi]:
    """
    İstasyon bazlı yakıt analizi yapar.
    
    Args:
        db: Veritabanı session'ı
        arac_id: Araç ID
        
    Returns:
        List[IstasyonAnalizi]: İstasyon bazlı analiz listesi
    """
    sonuclar = db.query(
        Yakit_Takibi.istasyon,
        func.avg(Yakit_Takibi.fiyat).label('ortalama_fiyat'),
        func.sum(Yakit_Takibi.litre).label('toplam_litre'),
        func.count(Yakit_Takibi.id).label('islem_sayisi')
    ).filter(
        and_(
            Yakit_Takibi.arac_id == arac_id,
            Yakit_Takibi.istasyon.isnot(None),
            Yakit_Takibi.silinmis_mi == False
        )
    ).group_by(Yakit_Takibi.istasyon).all()
    
    return [
        IstasyonAnalizi(
            istasyon=sonuc.istasyon,
            ortalama_fiyat=Decimal(str(sonuc.ortalama_fiyat)),
            toplam_litre=Decimal(str(sonuc.toplam_litre)),
            islem_sayisi=sonuc.islem_sayisi
        )
        for sonuc in sonuclar
    ]
