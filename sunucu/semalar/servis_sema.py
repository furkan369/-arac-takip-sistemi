from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
import re
from typing import Annotated, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, field_validator, model_validator


def bugun():
    return datetime.now(timezone(timedelta(hours=3))).date()


def plaka_anahtari(deger: str) -> str:
    return re.sub(r"[\s-]+", "", deger).upper()


def turkiye_plakasi(deger: str) -> str:
    plaka = plaka_anahtari(deger)
    if not re.fullmatch(r"(?:0[1-9]|[1-7][0-9]|8[01])(?:[A-Z][0-9]{4,5}|[A-Z]{2}[0-9]{3,4}|[A-Z]{3}[0-9]{2,3})", plaka):
        raise ValueError("Türkiye plakasını il kodu, harfler ve rakamlarla girin.")
    return plaka


ISLEMLER = (
    "Motor yağı değişimi", "Yağ filtresi değişimi", "Hava filtresi değişimi",
    "Polen filtresi değişimi", "Yakıt filtresi değişimi", "Fren balatası değişimi",
    "Fren hidroliği kontrolü/değişimi", "Lastik değişimi", "Akü değişimi",
    "Triger bakımı", "Periyodik bakım", "Arıza tespiti", "Genel kontrol", "Diğer işlem",
)
BakimTuru = Literal["Periyodik bakım", "Triger bakımı", "Motor yağı değişimi", "Fren bakımı", "Lastik bakımı"]
Km = Annotated[int, Field(ge=0, le=5_000_000)]
Tutar = Annotated[Decimal, Field(ge=0, max_digits=10, decimal_places=2)]
KisaMetin = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=50)]
Gerekce = Annotated[str, StringConstraints(strip_whitespace=True, min_length=5, max_length=500)]
Token = Annotated[str, StringConstraints(pattern=r"^[A-Za-z0-9_-]{43}$")]


class Girdi(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class PlakaGirdi(Girdi):
    plaka: str = Field(max_length=20)

    @field_validator("plaka")
    @classmethod
    def plaka_dogrula(cls, deger):
        return turkiye_plakasi(deger)


class YeniArac(PlakaGirdi):
    marka: KisaMetin
    model: KisaMetin
    yil: int = Field(ge=1900)
    km: Km
    sase_no: str | None = Field(default=None, pattern=r"^[A-HJ-NPR-Z0-9]{17}$")
    fotograf_id: UUID | None = None
    musteri_adi: str | None = Field(default=None, max_length=120)
    musteri_telefon: str | None = Field(default=None, max_length=30)

    @field_validator("yil")
    @classmethod
    def yil_dogrula(cls, yil):
        if yil > bugun().year + 1:
            raise ValueError("Model yılı geçersiz.")
        return yil


class EslemeGirdi(PlakaGirdi):
    kod: Token


class KodGirdi(Girdi):
    kod: Token


class IsletmeGirdi(Girdi):
    ad: str = Field(min_length=2, max_length=100)
    sahip_id: int = Field(gt=0)


class ServisIzniGirdi(Girdi):
    erisim_kodu: UUID


class FotografBagla(Girdi):
    fotograf_id: UUID


class KmGirdi(Girdi):
    km: Km
    duzeltme_gerekcesi: Gerekce | None = None


class PlakaDegisikligi(PlakaGirdi):
    gerekce: Gerekce


class GerekceGirdi(Girdi):
    gerekce: Gerekce


class PersonelIzinGirdi(Girdi):
    fotograf_yukleme: bool = True
    arac_kabul: bool = True
    bakim_kaydi: bool = True
    is_emri_tamamlama: bool = True


class IsletmeDogrulamaGirdi(Girdi):
    dogrulama_durumu: Literal["onaylandi", "beklemede", "kisitli"]
    notlar: str | None = Field(default=None, max_length=500)


class IsletmeDogrulamaBilgisiGirdi(Girdi):
    telefon: str | None = Field(default=None, max_length=30)
    adres: str | None = Field(default=None, max_length=500)
    vergi_no: str = Field(min_length=5, max_length=50)
    dogrulama_bilgisi: str | None = Field(default=None, max_length=255)


class SahiplikBitisGirdi(Girdi):
    neden: Literal["satis", "devir", "diger"] = "satis"
    aciklama: str | None = Field(default=None, max_length=500)


class MusteriGirdi(Girdi):
    ad_soyad: Annotated[str, StringConstraints(strip_whitespace=True, min_length=2, max_length=120)]
    telefon: str | None = Field(default=None, max_length=30)


class AracBilgiGuncelle(Girdi):
    marka: KisaMetin | None = None
    model: KisaMetin | None = None
    yil: int | None = Field(default=None, ge=1900)
    km: Km | None = None
    musteri_adi: str | None = Field(default=None, max_length=120)
    musteri_telefon: str | None = Field(default=None, max_length=30)


class KalemGirdi(Girdi):
    ad: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=100)]
    aciklama: str | None = Field(default=None, max_length=255)
    miktar: Decimal = Field(default=Decimal("1"), gt=0, max_digits=10, decimal_places=2)
    birim_fiyat: Tutar = Decimal("0")
    maliyet: Tutar | None = None
    iscilik: Tutar = Decimal("0")


class TahsilatGirdi(Girdi):
    tutar: Tutar
    yontem: Literal["nakit", "kredi_karti", "havale", "diger"] = "kredi_karti"
    tarih: date | None = None


class HedefGirdi(Girdi):
    tur: BakimTuru
    aralik_km: int | None = Field(default=None, ge=1, le=500_000)
    hedef_km: Km | None = None
    hedef_tarih: date | None = None

    @model_validator(mode="after")
    def hedef_dogrula(self):
        if self.aralik_km is not None and self.hedef_km is not None:
            raise ValueError("Bakım aralığı veya hedef kilometreden birini girin.")
        if not any((self.aralik_km, self.hedef_km, self.hedef_tarih)) and self.tur != "Periyodik bakım":
            raise ValueError("Bu bakım türü için bir hedef girin.")
        return self


class IsEmriGirdi(Girdi):
    istek_id: UUID
    tarih: date
    km: Km
    kategori: Literal["Bakım", "Onarım", "Kontrol"] = "Bakım"
    islemler: list[str] = Field(default_factory=list, max_length=30)
    aciklama: str | None = Field(default=None, max_length=3000)
    parcalar: str | None = Field(default=None, max_length=1500)
    malzemeler: str | None = Field(default=None, max_length=1500)
    iscilik: str | None = Field(default=None, max_length=1500)
    tutar: Tutar | None = None
    durum: Literal["bekliyor", "devam", "tamamlandi"] = "tamamlandi"
    hedefler: list[HedefGirdi] = Field(default_factory=list, max_length=5)
    kalemler: list[KalemGirdi] = Field(default_factory=list, max_length=30)
    tahsilat: TahsilatGirdi | None = None
    musteri: MusteriGirdi | None = None

    @model_validator(mode="after")
    def dogrula(self):
        if self.tarih > bugun():
            raise ValueError("İşlem tarihi gelecekte olamaz.")
        if self.kalemler:
            if not self.islemler:
                self.islemler = [k.ad for k in self.kalemler]
            satis_toplami = sum(
                (round(k.miktar * k.birim_fiyat + k.iscilik, 2) for k in self.kalemler),
                Decimal("0.00"),
            )
            if self.tutar is None:
                self.tutar = satis_toplami
            if self.tahsilat and self.tahsilat.tutar > satis_toplami:
                raise ValueError("Tahsil edilen tutar toplam satış tutarını aşamaz.")
        else:
            if not self.islemler:
                raise ValueError("En az bir işlem seçin veya iş kalemi ekleyin.")
            if set(self.islemler) - set(ISLEMLER) or len(set(self.islemler)) != len(self.islemler):
                raise ValueError("Geçerli ve farklı işlemler seçin.")
            if self.tahsilat and self.tutar is not None and self.tahsilat.tutar > self.tutar:
                raise ValueError("Tahsil edilen tutar toplam satış tutarını aşamaz.")
        if len({hedef.tur for hedef in self.hedefler}) != len(self.hedefler):
            raise ValueError("Her bakım türü için tek hedef girin.")
        for hedef in self.hedefler:
            if hedef.hedef_km is not None and hedef.hedef_km <= self.km:
                raise ValueError("Hedef kilometre işlem kilometresinden büyük olmalı.")
            if hedef.hedef_tarih is not None and hedef.hedef_tarih <= self.tarih:
                raise ValueError("Hedef tarih işlem tarihinden sonra olmalı.")
        return self
