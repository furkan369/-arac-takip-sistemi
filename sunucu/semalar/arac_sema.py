from pydantic import AliasChoices, BaseModel, Field, validator
from typing import Optional, List, Dict, Any
from datetime import date, datetime
from sunucu.semalar.servis_sema import Km, plaka_anahtari

# --- YARDIMCI MODELLER (Circular Import Önlemek İçin Buraya Taşıdık) ---

class BakimBasit(BaseModel):
    id: int
    bakim_turu: str
    tarih: Optional[date] = None
    km: int
    tutar: Optional[float] = 0.0
    aciklama: Optional[str] = None
    
    class Config:
        from_attributes = True

class HarcamaBasit(BaseModel):
    id: int
    kategori: str
    tarih: Optional[date] = None
    tutar: float
    aciklama: Optional[str] = None
    
    class Config:
        from_attributes = True

class YakitBasit(BaseModel):
    id: int
    tarih: Optional[date] = None
    km: int
    litre: float
    fiyat: float
    toplam_tutar: Optional[float] = None
    tam_depo: bool
    yakit_turu: str
    istasyon: Optional[str] = None
    
    class Config:
        from_attributes = True

class AracTemel(BaseModel):
    plaka: str = Field(..., min_length=7, max_length=20)
    marka: str = Field(..., min_length=2, max_length=50)
    model: str = Field(..., min_length=2, max_length=50)
    yil: int = Field(..., ge=1900)
    renk: Optional[str] = None
    km: Optional[Km] = 0
    sase_no: Optional[str] = None
    motor_no: Optional[str] = None
    notlar: Optional[str] = None
    yakit_turu: Optional[str] = "Benzin"
    aktif_mi: bool = True

    @validator('plaka')
    def plaka_buyuk_harf(cls, v):
        plaka = plaka_anahtari(v)
        if not plaka:
            raise ValueError("Plaka boş olamaz.")
        return plaka

class AracOlustur(AracTemel):
    pass

class AracGuncelle(BaseModel):
    plaka: Optional[str] = Field(None, min_length=7, max_length=20)
    marka: Optional[str] = Field(None, min_length=2, max_length=50)
    model: Optional[str] = Field(None, min_length=2, max_length=50)
    yil: Optional[int] = Field(None, ge=1900)
    renk: Optional[str] = None
    km: Optional[Km] = None
    aktif_mi: Optional[bool] = None
    notlar: Optional[str] = None
    yakit_turu: Optional[str] = None

    @validator('plaka')
    def plaka_buyuk_harf(cls, v):
        if not v or not plaka_anahtari(v):
            raise ValueError("Plaka boş olamaz.")
        return plaka_anahtari(v)

class AracYanit(AracTemel):
    id: int
    plaka: str
    marka: str
    model: str
    km: Optional[int] = None
    yil: Optional[int] = None
    yakit_turu: Optional[str] = None
    olusturulma_tarihi: Optional[datetime] = None

    class Config:
        from_attributes = True

class KilometreGuncelle(BaseModel):
    yeni_km: Km = Field(validation_alias=AliasChoices("yeni_km", "km"))

class AracOzet(BaseModel):
    id: int
    plaka: str
    marka: str
    model: str
    aktif_mi: bool
    km: Optional[int] = None
    
    class Config:
        from_attributes = True

# DÜZELTME: Pydantic modellerini kullanıyoruz.
# from_attributes=True sayesinde SQLAlchemy objeleri bu modellere otomatik map edilecek.
class AracDetayliYanit(AracYanit):
    bakimlar: List[BakimBasit] = []
    servis_bakimlari: List[BakimBasit] = []
    harcamalar: List[HarcamaBasit] = []
    yakitlar: List[YakitBasit] = []
