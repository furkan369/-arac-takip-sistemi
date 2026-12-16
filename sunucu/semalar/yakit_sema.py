"""
Yakıt Takip Şemaları
Yakıt takip modeli için request ve response şemalarını içerir.
"""
from pydantic import BaseModel, Field, ConfigDict, field_validator, model_validator
from typing import Literal, Optional
from datetime import date, datetime, time
from decimal import Decimal
from sunucu.semalar.servis_sema import turkiye_plakasi


# Base şema
class YakitBase(BaseModel):
    """Yakıt kaydı için temel şema"""
    arac_id: int = Field(..., gt=0, description="Araç ID")
    tarih: date = Field(..., description="Yakıt alma tarihi")
    km: int = Field(..., ge=0, description="Yakıt alma sırasındaki kilometre")
    litre: Decimal = Field(..., gt=0, max_digits=9, decimal_places=3, description="Alınan yakıt miktarı")
    fiyat: Decimal = Field(..., gt=0, max_digits=10, decimal_places=4, description="Litre başına fiyat")
    toplam_tutar: Decimal = Field(..., gt=0, max_digits=10, decimal_places=2, description="Toplam maliyet")
    yakit_turu: str = Field(..., min_length=1, max_length=20, description="Yakıt türü")
    istasyon: Optional[str] = Field(None, max_length=100, description="Yakıt istasyonu")
    tam_depo: Optional[bool] = Field(False, description="Depo dolu mu?")
    notlar: Optional[str] = Field(None, description="Ekstra notlar")


# Yakıt kaydı oluşturma şeması
class YakitOlustur(YakitBase):
    """Yeni yakıt kaydı oluştururken kullanılan şema"""
    pass


class FisOnay(YakitBase):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    km: int = Field(ge=0, le=5_000_000)
    litre: Decimal = Field(gt=0, max_digits=9, decimal_places=3)
    fiyat: Decimal = Field(gt=0, max_digits=10, decimal_places=4)
    toplam_tutar: Decimal = Field(gt=0, max_digits=10, decimal_places=2)
    tam_depo: bool
    saat: time | None = None
    fis_no: str | None = Field(default=None, max_length=24)
    urun_adi: str | None = Field(default=None, max_length=80)
    fis_plakasi: str | None = Field(default=None, max_length=20)
    fotografi_sakla: bool = False
    benzer_kaydi_onayla: bool = False
    tutar_farkini_onayla: bool = False
    km_kaynagi: Literal["manuel", "arac_kaydi", "gosterge"] = "manuel"
    km_duzeltme_gerekcesi: str | None = Field(default=None, min_length=3, max_length=250)

    @field_validator("fis_plakasi")
    @classmethod
    def plakayi_duzelt(cls, deger):
        return turkiye_plakasi(deger) if deger else None

    @field_validator("saat")
    @classmethod
    def yerel_saat(cls, deger):
        if deger is not None and deger.tzinfo is not None:
            raise ValueError("Fişteki yerel saati girin.")
        return deger


# Yakıt kaydı güncelleme şeması
class YakitGuncelle(BaseModel):
    """Yakıt kaydı güncellerken kullanılan şema"""
    tarih: Optional[date] = None
    km: Optional[int] = Field(None, ge=0)
    litre: Optional[Decimal] = Field(None, gt=0, max_digits=9, decimal_places=3)
    fiyat: Optional[Decimal] = Field(None, gt=0, max_digits=10, decimal_places=4)
    toplam_tutar: Optional[Decimal] = Field(None, gt=0, max_digits=10, decimal_places=2)
    yakit_turu: Optional[str] = Field(None, min_length=1, max_length=20)
    istasyon: Optional[str] = Field(None, max_length=100)
    tam_depo: Optional[bool] = None
    notlar: Optional[str] = None

    @model_validator(mode="after")
    def zorunlu_sutunlar(self):
        for ad in {"tarih", "km", "litre", "fiyat", "toplam_tutar", "yakit_turu"} & self.model_fields_set:
            if getattr(self, ad) is None:
                raise ValueError(f"{ad} boş bırakılamaz.")
        return self


# Yakıt kaydı yanıt şeması
class YakitYanit(YakitBase):
    """API yanıtlarında döndürülen yakıt kaydı şeması"""
    id: int
    ortalama_tuketim: Optional[Decimal]
    silinmis_mi: bool
    olusturulma_tarihi: datetime
    guncellenme_tarihi: datetime
    
    model_config = ConfigDict(from_attributes=True)


# Yakıt tüketim analizi
class TuketimAnalizi(BaseModel):
    """Yakıt tüketim analizi sonucu"""
    ortalama_tuketim: Decimal = Field(..., description="Ortalama tüketim (L/100km)")
    toplam_yakit: Decimal = Field(..., description="Toplam alınan yakıt (L)")
    toplam_harcama: Decimal = Field(..., description="Toplam yakıt harcaması")
    toplam_mesafe: int = Field(..., description="Gidilen toplam mesafe (km)")
    kayit_sayisi: int = Field(..., description="Yakıt kaydı sayısı")


# İstasyon bazlı analiz
class IstasyonAnalizi(BaseModel):
    """İstasyon bazlı performans analizi"""
    istasyon: str
    ortalama_fiyat: Decimal
    toplam_litre: Decimal
    islem_sayisi: int
