"""Servis dosyaları, iş emirleri ve API yanıtları için ortak işlemler."""
import hashlib
import secrets
from datetime import timedelta
from uuid import uuid4

from fastapi import HTTPException
from fastapi.responses import Response
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from sunucu.modeller.servis import BakimDongusu, ServisDenetimi, ServisDosyasi, ServisIsEmri, utc_simdi
from sunucu.semalar.servis_sema import HedefGirdi
from sunucu.servisler.servis_bakim import bildirimleri_degerlendir, kilometre_yaz


def hashle(metin):
    return hashlib.sha256(metin.encode()).hexdigest()


def davet_olustur(db, model, olusturan_id, **alanlar):
    kod = secrets.token_urlsafe(32)
    son_gecerlilik = utc_simdi() + timedelta(hours=24)
    db.add(model(kod_hash=hashle(kod), olusturan_id=olusturan_id, son_gecerlilik=son_gecerlilik, **alanlar))
    return {"kod": kod, "son_gecerlilik": son_gecerlilik.isoformat() + "Z"}


def daveti_getir(db, model, kod):
    davet = db.get(model, hashle(kod), with_for_update=True)
    if davet is None or davet.kullanildi or davet.son_gecerlilik <= utc_simdi():
        raise HTTPException(404, "Davet bulunamadı veya süresi doldu.")
    return davet


def denetle(db, kullanici_id, eylem, *, servis_id=None, arac_id=None, **ayrinti):
    db.add(ServisDenetimi(kullanici_id=kullanici_id, eylem=eylem, servis_id=servis_id,
                         arac_id=arac_id, ayrinti=ayrinti))


def kaydet(db, mesaj="Kayıt çakıştı. Bilgileri kontrol edin ve tekrar deneyin."):
    try:
        db.commit()
    except IntegrityError as hata:
        db.rollback()
        raise HTTPException(409, mesaj) from hata


def arac_yaniti(arac):
    return dict(id=arac.id, plaka=arac.plaka, marka=arac.marka, model=arac.model, yil=arac.yil, km=arac.km)


def is_emri_yaniti(emir, usta_adi, servis_adi, *, dosyalar=()):
    return dict(id=emir.id, tarih=emir.tarih, km=emir.km, kategori=emir.kategori, islemler=emir.islemler,
                aciklama=emir.aciklama, parcalar=emir.parcalar, malzemeler=emir.malzemeler,
                iscilik=emir.iscilik, tutar=emir.tutar, durum=emir.durum, usta=usta_adi,
                servis=servis_adi, dosyalar=dosyalar)


def fotografi_bagla(db, fotograf_id, uye, arac):
    dosya = db.get(ServisDosyasi, str(fotograf_id), with_for_update=True)
    if (dosya is None or dosya.servis_id != uye.servis_id or dosya.yukleyen_id != uye.kullanici_id or
            dosya.tur != "arac_fotografi" or dosya.olusturulma < utc_simdi() - timedelta(hours=24) or
            (dosya.arac_id is not None and dosya.arac_id != arac.id)):
        raise HTTPException(404, "Kullanılabilir fotoğraf bulunamadı.")
    dosya.arac_id = arac.id


def son_fotograf(db, arac_id, servis_id=None):
    sorgu = select(ServisDosyasi.id).where(
        ServisDosyasi.arac_id == arac_id, ServisDosyasi.tur == "arac_fotografi",
    )
    if servis_id is not None:
        sorgu = sorgu.where(ServisDosyasi.servis_id == servis_id)
    return db.scalar(sorgu.order_by(ServisDosyasi.olusturulma.desc(), ServisDosyasi.id.desc()).limit(1))


def dosyayi_sun(dosya):
    pdf = dosya.tur == "belge"
    basliklar = {"Cache-Control": "private, no-store", "X-Content-Type-Options": "nosniff",
                 "Content-Security-Policy": "sandbox"}
    if pdf:
        basliklar["Content-Disposition"] = 'attachment; filename="servis-belgesi.pdf"'
    return Response(dosya.icerik, media_type="application/octet-stream" if pdf else "image/jpeg", headers=basliklar)


def dosya_ekle(db, uye, icerik, tur, *, analiz=None, arac_id=None, is_emri_id=None):
    dosya = ServisDosyasi(
        id=str(uuid4()), servis_id=uye.servis_id, yukleyen_id=uye.kullanici_id, icerik=icerik,
        tur=tur, analiz=analiz, arac_id=arac_id, is_emri_id=is_emri_id,
    )
    db.add(dosya)
    return dosya


def bakim_hedeflerini_yaz(db, emir, girdi):
    hedefler = list(girdi.hedefler)
    if "Periyodik bakım" in emir.islemler and not any(h.tur == "Periyodik bakım" for h in hedefler):
        hedefler.append(HedefGirdi(tur="Periyodik bakım"))
    for hedef in hedefler:
        hedef_km = hedef.hedef_km
        if hedef.aralik_km:
            hedef_km = emir.km + hedef.aralik_km
        elif hedef_km is None and hedef.hedef_tarih is None:
            hedef_km = emir.km + 10_000
        db.add(BakimDongusu(is_emri_id=emir.id, tur=hedef.tur, hedef_km=hedef_km, hedef_tarih=hedef.hedef_tarih))


def emri_tamamla(db, arac, emir, kullanici_id):
    kilometre_yaz(db, arac, kullanici_id, emir.km, "servis", is_emri=emir)
    emir.durum = "tamamlandi"
    if not getattr(emir, "tamamlanma", None):
        emir.tamamlanma = utc_simdi()
    bildirimleri_degerlendir(db, arac)


def servis_emri(db, servis_id, arac_id, emir_id, *, kilitle=False):
    sorgu = select(ServisIsEmri).where(
        ServisIsEmri.id == emir_id, ServisIsEmri.servis_id == servis_id, ServisIsEmri.arac_id == arac_id,
    )
    if kilitle:
        sorgu = sorgu.with_for_update().execution_options(populate_existing=True)
    emir = db.scalar(sorgu)
    if emir is None:
        raise HTTPException(404, "Servis kaydı bulunamadı.")
    return emir


def emirlere_ait_dosyalar(db, emirler):
    gruplar = {emir.id: [] for emir in emirler}
    if gruplar:
        for id_, emir_id, tur in db.execute(
            select(ServisDosyasi.id, ServisDosyasi.is_emri_id, ServisDosyasi.tur)
            .where(ServisDosyasi.is_emri_id.in_(gruplar)).order_by(ServisDosyasi.olusturulma, ServisDosyasi.id)
        ):
            gruplar[emir_id].append({"id": id_, "tur": tur})
    return gruplar
