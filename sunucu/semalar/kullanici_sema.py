"""
Kullanıcı Şemaları (Pydantic)
API request/response validation için
"""
from pydantic import AfterValidator, BaseModel, ConfigDict, EmailStr, StringConstraints, model_validator
from typing import Annotated, Literal, Optional
from datetime import datetime


def yeni_sifre_dogrula(sifre):
    if len(sifre.encode("utf-8")) > 72:
        raise ValueError("Şifre UTF-8 biçiminde en fazla 72 bayt olabilir.")
    return sifre


YeniSifre = Annotated[str, StringConstraints(min_length=8, max_length=72), AfterValidator(yeni_sifre_dogrula)]
AdSoyad = Annotated[str, StringConstraints(strip_whitespace=True, min_length=2, max_length=255)]
TelefonStr = Annotated[str, StringConstraints(strip_whitespace=True, min_length=7, max_length=30)]


class HesapBaglami(BaseModel):
    """Kullanıcının geçiş yapabileceği yetkili hesap bağlamı"""
    tip: Literal["individual_owner", "service_owner", "service_staff", "platform_admin"]
    etiket: str
    hedef: str
    servis_id: Optional[int] = None
    servis_adi: Optional[str] = None
    dogrulama_durumu: Optional[str] = None
    izinler: Optional[dict] = None


class KullaniciOlustur(BaseModel):
    """Kullanıcı kayıt şeması (Bireysel veya Oto Servis İşletmesi)"""
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    email: EmailStr
    ad_soyad: AdSoyad
    sifre: YeniSifre
    telefon: Optional[TelefonStr] = None
    hesap_tipi: Literal["individual_owner", "service_owner"] = "individual_owner"
    isletme_adi: Optional[str] = None
    isletme_adresi: Optional[str] = None
    vergi_no: Optional[str] = None
    dogrulama_bilgisi: Optional[str] = None
    dogrulama_beklemede: bool = False

    @model_validator(mode="after")
    def servis_bilgilerini_dogrula(self):
        if self.hesap_tipi == "service_owner":
            if not self.isletme_adi or len(self.isletme_adi.strip()) < 2:
                raise ValueError("Servis işletmesi kaydı için işletme adı en az 2 karakter olmalıdır.")
            if len(self.isletme_adi.strip()) > 100:
                raise ValueError("İşletme adı en fazla 100 karakter olabilir.")
        return self


class AdminKullaniciOlustur(BaseModel):
    """Admin tarafından kullanıcı oluşturma"""
    email: EmailStr
    ad_soyad: AdSoyad
    sifre: YeniSifre
    telefon: Optional[TelefonStr] = None
    rol: Literal["admin", "kullanici"] = "kullanici"


class KullaniciYanit(BaseModel):
    """Kullanıcı yanıt şeması (şifre olmadan)"""
    id: int
    email: str
    ad_soyad: str
    telefon: Optional[str] = None
    rol: str
    hesap_tipi: str = "individual_owner"
    roller: list[str] = []
    baglamlar: list[HesapBaglami] = []
    varsayilan_hedef: str = "/aracim"
    email_dogrulandi: bool = True
    aktif_mi: bool
    olusturulma_tarihi: datetime
    
    class Config:
        from_attributes = True


class TokenYanit(BaseModel):
    """JWT token yanıt şeması"""
    access_token: str
    token_type: str = "bearer"
    rol: str
    hesap_tipi: str = "individual_owner"
    roller: list[str] = []
    baglamlar: list[HesapBaglami] = []
    varsayilan_hedef: str = "/aracim"


class GirisGirdi(BaseModel):
    """Giriş request şeması"""
    email: EmailStr
    sifre: str
    
    class Config:
        json_schema_extra = {
            "example": {
                "email": "kullanici@example.com",
                "sifre": "GuvenlıSıfre123!"
            }
        }

class KullaniciGuncelle(BaseModel):
    """Kullanıcı bilgi güncelleme şeması"""
    ad_soyad: AdSoyad
    email: Optional[EmailStr] = None


class SifreDegistir(BaseModel):
    """Şifre değiştirme şeması"""
    eski_sifre: str
    yeni_sifre: YeniSifre
    
    class Config:
        json_schema_extra = {
            "example": {
                "eski_sifre": "EskiSifre123",
                "yeni_sifre": "YeniGuvenliSifre!"
            }
        }
