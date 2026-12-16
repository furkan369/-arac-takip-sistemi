"""Kilometre kayıtları, aktif bakım döngüleri ve uygulama içi bildirimler."""
from datetime import timedelta

from fastapi import HTTPException
from sqlalchemy import func, select

from sunucu.modeller.arac import Araclar
from sunucu.modeller.bakim import Bakimlar
from sunucu.modeller.servis import BakimBildirimi, BakimDongusu, KilometreKaydi, ServisIsEmri
from sunucu.semalar.servis_sema import bugun


def arac_kilitle(db, arac_id):
    arac = db.scalar(
        select(Araclar)
        .where(Araclar.id == arac_id, Araclar.silinmis_mi.is_(False))
        .with_for_update().execution_options(populate_existing=True)
    )
    if arac is None:
        raise HTTPException(404, "Araç bulunamadı.")
    return arac


def son_olcum(db, arac_id):
    return db.scalar(
        select(KilometreKaydi)
        .where(KilometreKaydi.arac_id == arac_id, KilometreKaydi.guncel_olcum.is_(True))
        .order_by(KilometreKaydi.id.desc()).limit(1)
    )


def kilometre_yaz(db, arac, kullanici_id, km, kaynak, *, is_emri=None, gerekce=None):
    onceki = arac.km
    bugunun_tarihi = bugun()
    tarih = is_emri.tarih if is_emri else bugunun_tarihi
    olcum = son_olcum(db, arac.id)
    eski_olcum = tarih < (olcum.tarih if olcum else bugunun_tarihi)
    if eski_olcum and onceki is not None and km > onceki:
        raise HTTPException(409, "Geçmiş işlem kilometresi güncel kilometreden büyük olamaz.")
    if not eski_olcum and onceki is not None and km < onceki:
        if not gerekce:
            raise HTTPException(409, "Daha düşük kilometre için düzeltme gerekçesi girin.")
        servis_km = db.scalar(select(func.max(ServisIsEmri.km)).where(
            ServisIsEmri.arac_id == arac.id, ServisIsEmri.durum == "tamamlandi",
        ))
        bireysel_km = db.scalar(select(func.max(Bakimlar.km)).where(
            Bakimlar.arac_id == arac.id, Bakimlar.silinmis_mi.is_(False),
        ))
        if km < max(servis_km or 0, bireysel_km or 0):
            raise HTTPException(409, "Düzeltme, tamamlanmış bakım kilometrelerinin altına inemez.")
    if not eski_olcum:
        arac.km = km
    db.add(KilometreKaydi(
        arac_id=arac.id, kullanici_id=kullanici_id, km=km, kaynak=kaynak, tarih=tarih,
        onceki_km=onceki if not eski_olcum else None, gerekce=gerekce,
        guncel_olcum=not eski_olcum, is_emri_id=is_emri.id if is_emri else None,
    ))


def aktif_donguler(*, arac_id=None, arac_idleri=None, servis_id=None):
    sorgu = (
        select(
            BakimDongusu.id.label("dongu_id"), ServisIsEmri.arac_id.label("arac_id"),
            func.row_number().over(
                partition_by=(ServisIsEmri.arac_id, BakimDongusu.tur),
                order_by=(ServisIsEmri.tarih.desc(), ServisIsEmri.km.desc(), ServisIsEmri.id.desc()),
            ).label("sira"),
        )
        .join(ServisIsEmri, ServisIsEmri.id == BakimDongusu.is_emri_id)
        .where(ServisIsEmri.durum == "tamamlandi")
    )
    if arac_id is not None:
        sorgu = sorgu.where(ServisIsEmri.arac_id == arac_id)
    if arac_idleri is not None:
        sorgu = sorgu.where(ServisIsEmri.arac_id.in_(arac_idleri))
    if servis_id is not None:
        sorgu = sorgu.where(ServisIsEmri.servis_id == servis_id)
    return sorgu.subquery()


def bakim_durumu(dongu, km, tarih):
    kalan_km = dongu.hedef_km - km if dongu.hedef_km is not None and km is not None else None
    kalan_gun = (dongu.hedef_tarih - tarih).days if dongu.hedef_tarih else None
    kalanlar = [kalan for kalan in (kalan_km, kalan_gun) if kalan is not None]
    if any(kalan < 0 for kalan in kalanlar):
        return "gecikti", kalan_km, kalan_gun
    if 0 in kalanlar:
        return "geldi", kalan_km, kalan_gun
    if (kalan_km is not None and kalan_km <= 1000) or (kalan_gun is not None and kalan_gun <= 7):
        return "yaklasiyor", kalan_km, kalan_gun
    return "planlandi" if kalanlar else "km_bekleniyor", kalan_km, kalan_gun


def bakim_planlari(db, arac, servis_id=None, *, olcum_km=None):
    aktif = aktif_donguler(arac_id=arac.id, servis_id=servis_id)
    donguler = db.scalars(
        select(BakimDongusu).join(aktif, aktif.c.dongu_id == BakimDongusu.id)
        .where(aktif.c.sira == 1).order_by(BakimDongusu.tur)
    )
    km = arac.km if servis_id is None else olcum_km
    tarih = bugun()
    return [
        dict(id=d.id, tur=d.tur, hedef_km=d.hedef_km, hedef_tarih=d.hedef_tarih,
             durum=durum, kalan_km=kalan_km, kalan_gun=kalan_gun)
        for d in donguler
        for durum, kalan_km, kalan_gun in [bakim_durumu(d, km, tarih)]
    ]


def bildirimleri_degerlendir(db, arac):
    """Araç satırı kilitliyken çağırılır. Bildirimler yazmayı başlatan işlemle commit edilir."""
    if arac.kullanici_id is None:
        return
    db.flush()
    aktif = aktif_donguler(arac_id=arac.id)
    donguler = db.scalars(
        select(BakimDongusu).join(aktif, aktif.c.dongu_id == BakimDongusu.id)
        .where(aktif.c.sira == 1)
    ).all()
    onceki = set(db.execute(
        select(BakimBildirimi.dongu_id, BakimBildirimi.seviye)
        .where(BakimBildirimi.kullanici_id == arac.kullanici_id,
               BakimBildirimi.dongu_id.in_([d.id for d in donguler]))
    ).tuples())
    for dongu in donguler:
        durum, km, gun = bakim_durumu(dongu, arac.km, bugun())
        seviye = "geldi" if durum == "gecikti" else durum
        if seviye not in {"yaklasiyor", "geldi"} or (dongu.id, seviye) in onceki:
            continue
        if seviye == "yaklasiyor":
            kalan = f"{km:,} km".replace(",", ".") if km is not None and 0 < km <= 1000 else f"{gun} gün"
            metin = f"yaklaşık {kalan} kaldı."
        else:
            metin = "zamanı geldi."
        hedef = []
        if dongu.hedef_km is not None:
            hedef.append(f"{dongu.hedef_km:,} km".replace(",", "."))
        if dongu.hedef_tarih is not None:
            hedef.append(dongu.hedef_tarih.strftime("%d.%m.%Y"))
        db.add(BakimBildirimi(
            dongu_id=dongu.id, kullanici_id=arac.kullanici_id, seviye=seviye,
            mesaj=f"{arac.plaka} plakalı aracınız için {dongu.tur.lower()} {metin} Hedef {' / '.join(hedef)}.",
        ))


def tarihli_bakimlari_degerlendir(db):
    aktif = aktif_donguler()
    arac_idleri = db.scalars(
        select(Araclar.id).join(aktif, aktif.c.arac_id == Araclar.id)
        .join(BakimDongusu, BakimDongusu.id == aktif.c.dongu_id)
        .where(aktif.c.sira == 1, BakimDongusu.hedef_tarih <= bugun() + timedelta(days=7),
               Araclar.silinmis_mi.is_(False), Araclar.kullanici_id.is_not(None))
        .distinct().order_by(Araclar.id)
    ).all()
    db.commit()
    for arac_id in arac_idleri:
        try:
            arac = arac_kilitle(db, arac_id)
        except HTTPException:
            db.rollback()
            continue
        bildirimleri_degerlendir(db, arac)
        db.commit()
