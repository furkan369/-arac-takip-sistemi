"""Boş kurulumda ilk yönetici hesabını etkileşimli olarak oluşturur."""
from getpass import getpass

from pydantic import ValidationError
from sqlalchemy import select

from sunucu.modeller.kullanici import Kullanicilar
from sunucu.semalar.kullanici_sema import KullaniciOlustur
from sunucu.servisler.auth_servisi import sifre_hashle
from sunucu.veritabani import SessionLocal


def ana():
    with SessionLocal() as db:
        if db.scalar(select(Kullanicilar.id).where(Kullanicilar.rol == "admin").limit(1)):
            raise SystemExit("Bu veritabanında zaten yönetici hesabı var.")
        ad = input("Ad ve soyad: ")
        email = input("E-posta: ").strip()
        sifre = getpass("Yeni parola: ")
        if sifre != getpass("Yeni parola tekrar: "):
            raise SystemExit("Parolalar eşleşmiyor.")
        try:
            girdi = KullaniciOlustur(email=email, ad_soyad=ad, sifre=sifre)
        except ValidationError as hata:
            raise SystemExit(" ".join(sorun["msg"] for sorun in hata.errors())) from None
        if db.scalar(select(Kullanicilar.id).where(Kullanicilar.email == girdi.email)):
            raise SystemExit("Bu e-posta başka bir hesapta kullanılıyor.")
        db.add(Kullanicilar(email=girdi.email, ad_soyad=girdi.ad_soyad, sifre_hash=sifre_hashle(girdi.sifre), rol="admin"))
        db.commit()
    print("İlk yönetici hesabı oluşturuldu.")


if __name__ == "__main__":
    ana()
