from typing import Annotated

from fastapi import Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from sunucu.bagimliliklar.auth import mevcut_kullanici_al
from sunucu.modeller.arac import Araclar
from sunucu.modeller.kullanici import Kullanicilar
from sunucu.modeller.servis import ServisAraci, ServisIsletmesi, ServisUyesi, VARSAYILAN_USTA_IZINLERI
from sunucu.servisler.servis_bakim import arac_kilitle
from sunucu.veritabani import veritabani_baglantisi_al

Oturum = Annotated[Session, Depends(veritabani_baglantisi_al)]
Kullanici = Annotated[Kullanicilar, Depends(mevcut_kullanici_al)]


def servis_uyesi(servis_id: int, db: Oturum, kullanici: Kullanici):
    uye = db.get(ServisUyesi, (servis_id, kullanici.id))
    if uye is None or not uye.aktif:
        raise HTTPException(404, "İşletme bulunamadı.")
    return uye


def isletme_sahibi(uye: Annotated[ServisUyesi, Depends(servis_uyesi)]):
    if uye.rol != "sahip":
        raise HTTPException(403, "İşletme sahibi yetkisi gerekiyor.")
    return uye


def uye_etkin_izinleri(uye: ServisUyesi) -> dict:
    if uye.rol == "sahip":
        return {k: True for k in VARSAYILAN_USTA_IZINLERI}
    return {**VARSAYILAN_USTA_IZINLERI, **(uye.izinler or {})}


def izin_kontrol(uye: ServisUyesi, izin_adi: str):
    izinler = uye_etkin_izinleri(uye)
    if not izinler.get(izin_adi, True):
        raise HTTPException(403, f"Bu işlem için personel yetkiniz bulunmuyor ({izin_adi}).")


def isletme_dogrulama_kontrol(db: Session, servis_id: int):
    isletme = db.get(ServisIsletmesi, servis_id)
    durum = getattr(isletme, "dogrulama_durumu", "onaylandi") or "onaylandi"
    if durum != "onaylandi":
        raise HTTPException(
            403,
            "İşletme doğrulaması henüz tamamlanmadığı için bu özellik sınırlandırılmıştır.",
        )


Uye = Annotated[ServisUyesi, Depends(servis_uyesi)]
IsletmeSahibi = Annotated[ServisUyesi, Depends(isletme_sahibi)]


def servis_arac_sorgusu(servis_id):
    return (
        select(Araclar).join(ServisAraci, ServisAraci.arac_id == Araclar.id)
        .where(ServisAraci.servis_id == servis_id, ServisAraci.aktif.is_(True),
               Araclar.silinmis_mi.is_(False))
    )


def servis_araci(db, servis_id, arac_id, *, kilitle=False):
    arac = db.scalar(servis_arac_sorgusu(servis_id).where(Araclar.id == arac_id))
    if arac is None:
        raise HTTPException(404, "Araç servis listenizde bulunamadı.")
    if kilitle:
        arac = arac_kilitle(db, arac_id)
        bag = db.get(ServisAraci, (servis_id, arac.id), with_for_update=True, populate_existing=True)
        if bag is None or not bag.aktif:
            raise HTTPException(404, "Araç servis listenizde bulunamadı.")
    return arac


def sahip_araci(db, kullanici_id, arac_id, *, kilitle=False):
    arac = db.scalar(select(Araclar).where(
        Araclar.id == arac_id, Araclar.kullanici_id == kullanici_id, Araclar.silinmis_mi.is_(False),
    ))
    if arac is None:
        raise HTTPException(404, "Araç hesabınızda bulunamadı.")
    if kilitle:
        arac = arac_kilitle(db, arac_id)
        if arac.kullanici_id != kullanici_id:
            raise HTTPException(404, "Araç hesabınızda bulunamadı.")
    return arac
