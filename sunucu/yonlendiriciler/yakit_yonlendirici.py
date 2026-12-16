"""
Yakıt Yönlendirici
Yakıt takip kayıtları ile ilgili API endpoint'lerini içerir.
"""
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, Request, Response
from sqlalchemy import delete, select, update
from sqlalchemy.orm import Session
from starlette.concurrency import run_in_threadpool
from typing import List
from sunucu.veritabani import veritabani_baglantisi_al
from sunucu.semalar.yakit_sema import FisOnay, YakitOlustur, YakitGuncelle, YakitYanit, TuketimAnalizi, IstasyonAnalizi
from sunucu.servisler import arac_gorseli, yakit_analizi, yakit_fisi_ocr, yakit_fisi_servisi, yakit_servisi
from sunucu.bagimliliklar.auth import mevcut_kullanici_al
from sunucu.bagimliliklar.sahiplik import arac_sahipligini_dogrula, yakit_sahipligini_dogrula
from sunucu.bagimliliklar.servis_erisim import Kullanici, Oturum
from sunucu.modeller.kullanici import Kullanicilar
from sunucu.modeller.yakit_takibi import YakitFisi, Yakit_Takibi as YakitKayitlari
from sunucu.modeller.arac import Araclar


# Router oluştur
router = APIRouter()

@router.post("/fisler/analiz")
async def fis_analiz(istek: Request, db: Oturum, kullanici: Kullanici):
    veri, tur = await arac_gorseli.dosya_oku(istek)
    return await yakit_fisi_servisi.fis_tara(db, kullanici.id, veri, tur)


@router.post("/gosterge/analiz")
async def gosterge_analiz(istek: Request, _kullanici: Kullanici):
    veri, tur = await arac_gorseli.dosya_oku(istek)
    gorsel, _ = await run_in_threadpool(arac_gorseli.fotografi_dogrula, veri, tur)
    return await run_in_threadpool(yakit_fisi_ocr.belgeyi_oku, gorsel, gosterge=True)


@router.post("/fisler/{fis_id}/onayla", status_code=201)
def fis_onay(fis_id: UUID, girdi: FisOnay, db: Oturum, kullanici: Kullanici):
    return yakit_fisi_servisi.fis_onayla(db, kullanici.id, fis_id, girdi)


@router.delete("/fisler/{fis_id}")
def fis_taslagi_sil(fis_id: UUID, db: Oturum, kullanici: Kullanici):
    fis = db.scalar(
        select(YakitFisi).where(
            YakitFisi.id == str(fis_id), YakitFisi.kullanici_id == kullanici.id
        ).with_for_update()
    )
    if not fis:
        raise HTTPException(404, "Yakıt fişi bulunamadı.")
    if fis.yakit_id is not None:
        kayit = db.get(YakitKayitlari, fis.yakit_id)
        if kayit and not kayit.silinmis_mi:
            yakit_servisi.yakit_kaydi_sil(db, kayit.id)
    db.delete(fis)
    db.commit()
    return {"silindi": True}


@router.get("/arac/{arac_id}/ozet")
def yakit_ozeti(db: Oturum, arac: Araclar = Depends(arac_sahipligini_dogrula)):
    return yakit_analizi.yakit_ozeti(db, arac.id)


@router.get("/arac/{arac_id}/gecmis")
def yakit_gecmisi(db: Oturum, kullanici: Kullanici, arac: Araclar = Depends(arac_sahipligini_dogrula),
                  atlama: int = Query(0, ge=0), kayit_id: int | None = Query(None, ge=1)):
    if kayit_id:
        kayitlar = db.scalars(select(YakitKayitlari).where(
            YakitKayitlari.id == kayit_id, YakitKayitlari.arac_id == arac.id, YakitKayitlari.silinmis_mi.is_(False),
        )).all()
    else:
        kayitlar = yakit_servisi.arac_yakit_kayitlari_getir(db, arac.id, atlama, 30)
    fisler = {}
    if arac.kullanici_id == kullanici.id and kayitlar:
        fisler = {yakit_id: (alanlar, fotograf_var) for yakit_id, alanlar, fotograf_var in db.execute(
            select(YakitFisi.yakit_id, YakitFisi.alanlar, YakitFisi.fotograf.is_not(None)).where(
                YakitFisi.kullanici_id == kullanici.id, YakitFisi.yakit_id.in_(k.id for k in kayitlar),
            )
        )}
    return [{"kayit": YakitYanit.model_validate(k), "fis": fisler[k.id][0] if k.id in fisler else None,
             "fotograf_var": fisler[k.id][1] if k.id in fisler else False} for k in kayitlar]


def fis_fotografi_getir(db, kullanici_id, yakit_id, *, kilitle=False):
    sorgu = (select(YakitFisi).join(YakitKayitlari, YakitKayitlari.id == YakitFisi.yakit_id)
             .join(Araclar, Araclar.id == YakitKayitlari.arac_id)
             .where(YakitFisi.yakit_id == yakit_id, YakitFisi.kullanici_id == kullanici_id,
                    Araclar.kullanici_id == kullanici_id, Araclar.silinmis_mi.is_(False),
                    YakitKayitlari.silinmis_mi.is_(False), YakitFisi.fotograf.is_not(None)))
    fis = db.scalar(sorgu.with_for_update() if kilitle else sorgu)
    if not fis:
        raise HTTPException(404, "Fiş fotoğrafı bulunamadı.")
    return fis


@router.get("/{yakit_id}/fis-fotografi")
def fis_fotografi(yakit_id: int, db: Oturum, kullanici: Kullanici):
    fis = fis_fotografi_getir(db, kullanici.id, yakit_id)
    return Response(fis.fotograf, media_type="image/jpeg", headers={
        "Cache-Control": "private, no-store", "X-Content-Type-Options": "nosniff", "Content-Security-Policy": "sandbox",
    })


@router.delete("/{yakit_id}/fis-fotografi")
def fis_fotografi_sil(yakit_id: int, db: Oturum, kullanici: Kullanici):
    fis = fis_fotografi_getir(db, kullanici.id, yakit_id, kilitle=True)
    fis.fotograf = None
    db.commit()
    return {"silindi": True}


@router.post("/", response_model=YakitYanit, status_code=201, summary="Yeni Yakıt Kaydı Ekle")
def yakit_kaydi_olustur(
    yakit: YakitOlustur,
    db: Session = Depends(veritabani_baglantisi_al),
    kullanici: Kullanicilar = Depends(mevcut_kullanici_al)
):
    """
    Yeni bir yakıt kaydı oluşturur.
    Sadece yetkili olunan araçlar için kayıt eklenebilir.
    
    - **arac_id**: Araç ID (zorunlu)
    - **tarih**: Yakıt alma tarihi (zorunlu)
    - **km**: Kilometredeki değer (zorunlu)
    - **litre**: Alınan yakıt miktarı (zorunlu)
    - **fiyat**: Litre başına fiyat (zorunlu)
    - **toplam_tutar**: Toplam maliyet (zorunlu)
    - **yakit_turu**: Yakıt türü (zorunlu)
    - **istasyon**: Yakıt istasyonu (opsiyonel)
    - **tam_depo**: Depo tamamen dolduruldu mu? (opsiyonel)
    """
    # Araç sahipliğini doğrula
    arac_sahipligini_dogrula(yakit.arac_id, db, kullanici)
    
    return yakit_servisi.yakit_kaydi_olustur(db, yakit)


@router.get("/{yakit_id}", response_model=YakitYanit, summary="Yakıt Kaydı Detaylarını Getir")
def yakit_detayi_getir(
    yakit: YakitKayitlari = Depends(yakit_sahipligini_dogrula)
):
    """
    Belirtilen ID'ye sahip yakıt kaydının detaylarını getirir.
    
    - **yakit_id**: Yakıt kaydı ID
    """
    return yakit


@router.get("/arac/{arac_id}", response_model=List[YakitYanit], summary="Araç Yakıt Kayıtlarını Listele")
def arac_yakit_kayitlari(
    arac_id: int,
    atlama: int = Query(0, ge=0),
    limit: int = Query(100, ge=1, le=500),
    db: Session = Depends(veritabani_baglantisi_al),
    sahiplik_arac: Araclar = Depends(arac_sahipligini_dogrula)
):
    """
    Belirli bir aracın tüm yakıt kayıtlarını listeler.
    Sadece yetkili olunan araçlar için.
    
    - **arac_id**: Araç ID
    - **atlama**: Pagination için atlanacak kayıt sayısı
    - **limit**: Maksimum kayıt sayısı
    """
    return yakit_servisi.arac_yakit_kayitlari_getir(db, sahiplik_arac.id, atlama, limit)


@router.put("/{yakit_id}", response_model=YakitYanit, summary="Yakıt Kaydını Güncelle")
def yakit_guncelle(
    yakit_guncelleme: YakitGuncelle,
    sahiplik_yakit: YakitKayitlari = Depends(yakit_sahipligini_dogrula),
    db: Session = Depends(veritabani_baglantisi_al)
):
    """
    Mevcut bir yakıt kaydını günceller.
    
    - **yakit_id**: Güncellenecek yakıt kaydı ID
    - Tüm alanlar opsiyoneldir
    """
    return yakit_servisi.yakit_kaydi_guncelle(db, sahiplik_yakit.id, yakit_guncelleme)


@router.delete("/{yakit_id}", summary="Yakıt Kaydını Sil")
def yakit_sil(
    sahiplik_yakit: YakitKayitlari = Depends(yakit_sahipligini_dogrula),
    db: Session = Depends(veritabani_baglantisi_al)
):
    """
    Belirtilen yakıt kaydını ve bağlı fiş kaydını siler.
    
    - **yakit_id**: Silinecek yakıt kaydı ID
    """
    db.execute(delete(YakitFisi).where(YakitFisi.yakit_id == sahiplik_yakit.id))
    return yakit_servisi.yakit_kaydi_sil(db, sahiplik_yakit.id)


@router.get("/arac/{arac_id}/tuketim-analizi", response_model=TuketimAnalizi, summary="Yakıt Tüketim Analizi")
def tuketim_analizi(
    sahiplik_arac: Araclar = Depends(arac_sahipligini_dogrula),
    db: Session = Depends(veritabani_baglantisi_al)
):
    """
    Aracın yakıt tüketim analizini yapar.
    
    - **arac_id**: Araç ID
    
    Returns: Ortalama tüketim, toplam yakıt, toplam harcama vb.
    """
    return yakit_servisi.ortalama_tuketim_hesapla(db, sahiplik_arac.id)


@router.get("/arac/{arac_id}/istasyon-analizi", response_model=List[IstasyonAnalizi], summary="İstasyon Bazlı Analiz")
def istasyon_analiz(
    sahiplik_arac: Araclar = Depends(arac_sahipligini_dogrula),
    db: Session = Depends(veritabani_baglantisi_al)
):
    """
    İstasyon bazlı yakıt fiyat ve tüketim analizini yapar.
    
    - **arac_id**: Araç ID
    
    Returns: Her istasyonun ortalama fiyat ve toplam litre bilgisi
    """
    return yakit_servisi.istasyon_analizi(db, sahiplik_arac.id)
