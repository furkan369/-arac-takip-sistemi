"""Servis işletmelerinin araç erişimi, iş emirleri ve bildirimleri."""
from datetime import datetime, timezone

from sqlalchemy import (
    JSON, Boolean, CheckConstraint, Column, Date, DateTime, ForeignKey,
    ForeignKeyConstraint, Index, Integer, LargeBinary, Numeric, String, Text,
    UniqueConstraint,
)
from sqlalchemy.dialects.mysql import MEDIUMBLOB
from sqlalchemy.orm import deferred

from sunucu.veritabani import Base


def utc_simdi():
    return datetime.now(timezone.utc).replace(tzinfo=None)


class ServisIsletmesi(Base):
    __tablename__ = "servis_isletmeleri"

    id = Column(Integer, primary_key=True)
    ad = Column(String(100), nullable=False)
    erisim_kodu = Column(String(36), nullable=False, unique=True)
    telefon = Column(String(30), nullable=True)
    adres = Column(String(500), nullable=True)
    vergi_no = Column(String(50), nullable=True)
    dogrulama_bilgisi = Column(String(255), nullable=True)
    dogrulama_durumu = Column(String(20), nullable=False, default="onaylandi")


VARSAYILAN_USTA_IZINLERI = {
    "fotograf_yukleme": True,
    "arac_kabul": True,
    "bakim_kaydi": True,
    "is_emri_tamamlama": True,
}


class ServisUyesi(Base):
    __tablename__ = "servis_uyeleri"
    __table_args__ = (CheckConstraint("rol IN ('sahip', 'usta')", name="ck_servis_uye_rol"),)

    servis_id = Column(ForeignKey("servis_isletmeleri.id"), primary_key=True)
    kullanici_id = Column(ForeignKey("kullanicilar.id"), primary_key=True, index=True)
    rol = Column(String(10), nullable=False)
    aktif = Column(Boolean, nullable=False, default=True)
    izinler = Column(JSON, nullable=True)


class ServisMusterisi(Base):
    __tablename__ = "servis_musterileri"

    id = Column(Integer, primary_key=True)
    servis_id = Column(ForeignKey("servis_isletmeleri.id"), nullable=False, index=True)
    ad_soyad = Column(String(120), nullable=False)
    telefon = Column(String(30), nullable=True)
    olusturulma = Column(DateTime, nullable=False, default=utc_simdi)
    __table_args__ = (
        UniqueConstraint("servis_id", "telefon", name="uq_servis_musteri_telefon"),
    )


class ServisAraci(Base):
    __tablename__ = "servis_araclari"

    servis_id = Column(ForeignKey("servis_isletmeleri.id"), primary_key=True)
    arac_id = Column(ForeignKey("araclar.id"), primary_key=True, index=True)
    musteri_id = Column(ForeignKey("servis_musterileri.id"), nullable=True, index=True)
    aktif = Column(Boolean, nullable=False, default=True)
    eklenme = Column(DateTime, nullable=False, default=utc_simdi)


class EslemeDaveti(Base):
    __tablename__ = "arac_esleme_davetleri"

    kod_hash = Column(String(64), primary_key=True)
    servis_id = Column(Integer, nullable=False)
    arac_id = Column(Integer, nullable=False)
    olusturan_id = Column(ForeignKey("kullanicilar.id"), nullable=False)
    son_gecerlilik = Column(DateTime, nullable=False, index=True)
    kullanildi = Column(Boolean, nullable=False, default=False)
    __table_args__ = (
        ForeignKeyConstraint(
            ["servis_id", "arac_id"], ["servis_araclari.servis_id", "servis_araclari.arac_id"],
        ),
    )


class PersonelDaveti(Base):
    __tablename__ = "servis_personel_davetleri"

    kod_hash = Column(String(64), primary_key=True)
    servis_id = Column(ForeignKey("servis_isletmeleri.id"), nullable=False, index=True)
    olusturan_id = Column(ForeignKey("kullanicilar.id"), nullable=False)
    son_gecerlilik = Column(DateTime, nullable=False)
    kullanildi = Column(Boolean, nullable=False, default=False)


class ServisDosyasi(Base):
    __tablename__ = "servis_dosyalari"

    id = Column(String(36), primary_key=True)
    servis_id = Column(ForeignKey("servis_isletmeleri.id"), nullable=False)
    yukleyen_id = Column(ForeignKey("kullanicilar.id"), nullable=False)
    arac_id = Column(ForeignKey("araclar.id"), nullable=True)
    is_emri_id = Column(ForeignKey("servis_is_emirleri.id"), nullable=True, index=True)
    tur = Column(String(15), nullable=False)
    icerik = deferred(Column(LargeBinary().with_variant(MEDIUMBLOB(), "mysql", "mariadb"), nullable=False))
    analiz = Column(JSON, nullable=True)
    olusturulma = Column(DateTime, nullable=False, default=utc_simdi, index=True)
    __table_args__ = (
        Index("ix_servis_dosya_arac", "servis_id", "arac_id", "tur", "olusturulma"),
        Index("ix_servis_dosya_sahip", "arac_id", "tur", "olusturulma"),
    )


class ServisIsEmri(Base):
    __tablename__ = "servis_is_emirleri"

    id = Column(Integer, primary_key=True)
    servis_id = Column(Integer, nullable=False)
    arac_id = Column(Integer, nullable=False)
    usta_id = Column(ForeignKey("kullanicilar.id"), nullable=False)
    istek_id = Column(String(36), nullable=False)
    istek_ozeti = Column(String(64), nullable=False)
    tarih = Column(Date, nullable=False)
    km = Column(Integer, nullable=False)
    kategori = Column(String(30), nullable=False)
    islemler = Column(JSON, nullable=False)
    aciklama = Column(Text)
    parcalar = Column(Text)
    malzemeler = Column(Text)
    iscilik = Column(Text)
    tutar = Column(Numeric(10, 2))
    durum = Column(String(15), nullable=False)
    olusturulma = Column(DateTime, nullable=False, default=utc_simdi)
    tamamlanma = Column(DateTime, nullable=True, index=True)
    __table_args__ = (
        ForeignKeyConstraint(
            ["servis_id", "arac_id"], ["servis_araclari.servis_id", "servis_araclari.arac_id"],
        ),
        UniqueConstraint("servis_id", "istek_id", name="uq_servis_is_emri_istek"),
        CheckConstraint("km >= 0", name="ck_servis_is_emri_km"),
        CheckConstraint("durum IN ('bekliyor', 'devam', 'tamamlandi', 'iptal')", name="ck_servis_is_emri_durum"),
        Index("ix_servis_is_emri_panel", "servis_id", "durum", "tarih"),
        Index("ix_servis_is_emri_gecmis", "arac_id", "durum", "tarih", "id"),
    )


class ServisIsKalemi(Base):
    __tablename__ = "servis_is_kalemleri"

    id = Column(Integer, primary_key=True)
    is_emri_id = Column(ForeignKey("servis_is_emirleri.id"), nullable=False, index=True)
    sira = Column(Integer, nullable=False, default=1)
    ad = Column(String(100), nullable=False)
    aciklama = Column(String(255), nullable=True)
    miktar = Column(Numeric(10, 2), nullable=False, default=1)
    birim_fiyat = Column(Numeric(10, 2), nullable=False, default=0)
    maliyet = Column(Numeric(10, 2), nullable=True)
    iscilik = Column(Numeric(10, 2), nullable=False, default=0)


class ServisTahsilati(Base):
    __tablename__ = "servis_tahsilatlari"

    id = Column(Integer, primary_key=True)
    servis_id = Column(ForeignKey("servis_isletmeleri.id"), nullable=False, index=True)
    is_emri_id = Column(ForeignKey("servis_is_emirleri.id"), nullable=False, index=True)
    tutar = Column(Numeric(10, 2), nullable=False)
    yontem = Column(String(30), nullable=False, default="nakit")
    tarih = Column(Date, nullable=False, index=True)
    kaydeden_id = Column(ForeignKey("kullanicilar.id"), nullable=False)
    iptal = Column(Boolean, nullable=False, default=False)
    olusturulma = Column(DateTime, nullable=False, default=utc_simdi)
    __table_args__ = (
        CheckConstraint("tutar > 0", name="ck_servis_tahsilat_tutar"),
    )


class KilometreKaydi(Base):
    __tablename__ = "arac_kilometre_gecmisi"

    id = Column(Integer, primary_key=True)
    arac_id = Column(ForeignKey("araclar.id"), nullable=False)
    kullanici_id = Column(ForeignKey("kullanicilar.id"), nullable=False)
    is_emri_id = Column(ForeignKey("servis_is_emirleri.id"), nullable=True)
    km = Column(Integer, nullable=False)
    kaynak = Column(String(20), nullable=False)
    tarih = Column(Date, nullable=False)
    onceki_km = Column(Integer)
    gerekce = Column(String(500))
    guncel_olcum = Column(Boolean, nullable=False, default=True)
    olusturulma = Column(DateTime, nullable=False, default=utc_simdi)
    __table_args__ = (
        CheckConstraint("km >= 0", name="ck_kilometre_kaydi_km"),
        Index("ix_kilometre_arac_guncel", "arac_id", "guncel_olcum", "id"),
    )


class BakimDongusu(Base):
    __tablename__ = "servis_bakim_donguleri"

    id = Column(Integer, primary_key=True)
    is_emri_id = Column(ForeignKey("servis_is_emirleri.id"), nullable=False)
    tur = Column(String(40), nullable=False)
    hedef_km = Column(Integer)
    hedef_tarih = Column(Date, index=True)
    __table_args__ = (
        UniqueConstraint("is_emri_id", "tur", name="uq_dongu_is_emri_tur"),
        CheckConstraint("hedef_km IS NOT NULL OR hedef_tarih IS NOT NULL", name="ck_dongu_hedef"),
    )


class BakimBildirimi(Base):
    __tablename__ = "servis_bakim_bildirimleri"

    id = Column(Integer, primary_key=True)
    dongu_id = Column(ForeignKey("servis_bakim_donguleri.id"), nullable=False)
    kullanici_id = Column(ForeignKey("kullanicilar.id"), nullable=False, index=True)
    seviye = Column(String(12), nullable=False)
    mesaj = Column(String(400), nullable=False)
    okundu = Column(Boolean, nullable=False, default=False)
    olusturulma = Column(DateTime, nullable=False, default=utc_simdi)
    __table_args__ = (
        UniqueConstraint("dongu_id", "kullanici_id", "seviye", name="uq_bakim_bildirimi_seviye"),
    )


class ServisDenetimi(Base):
    __tablename__ = "servis_denetim_kayitlari"

    id = Column(Integer, primary_key=True)
    servis_id = Column(ForeignKey("servis_isletmeleri.id"), index=True)
    arac_id = Column(ForeignKey("araclar.id"), index=True)
    kullanici_id = Column(ForeignKey("kullanicilar.id"), nullable=False)
    eylem = Column(String(40), nullable=False)
    ayrinti = Column(JSON, nullable=False, default=dict)
    olusturulma = Column(DateTime, nullable=False, default=utc_simdi)
