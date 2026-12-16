from collections import defaultdict
from datetime import date, timedelta
from decimal import Decimal
from typing import Annotated, Literal
from uuid import UUID, uuid4

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from fastapi.responses import Response
from sqlalchemy import and_, func, or_, select
from sqlalchemy.exc import IntegrityError
from starlette.concurrency import run_in_threadpool

from sunucu.bagimliliklar.servis_erisim import (
    IsletmeSahibi, Kullanici, Oturum, Uye, isletme_dogrulama_kontrol,
    izin_kontrol, servis_araci, servis_arac_sorgusu, uye_etkin_izinleri,
)
from sunucu.modeller.arac import Araclar
from sunucu.modeller.kullanici import Kullanicilar
from sunucu.modeller.servis import (
    BakimDongusu, EslemeDaveti, PersonelDaveti, ServisAraci, ServisDosyasi,
    ServisIsEmri, ServisIsKalemi, ServisIsletmesi, ServisMusterisi, ServisTahsilati,
    ServisUyesi, VARSAYILAN_USTA_IZINLERI, utc_simdi,
)
from sunucu.semalar.servis_sema import (
    AracBilgiGuncelle, FotografBagla, GerekceGirdi, IsEmriGirdi, IsletmeDogrulamaBilgisiGirdi,
    IsletmeDogrulamaGirdi, IsletmeGirdi, KodGirdi, MusteriGirdi, PersonelIzinGirdi,
    PlakaDegisikligi, PlakaGirdi, TahsilatGirdi, YeniArac, bugun, plaka_anahtari, turkiye_plakasi,
)
from sunucu.servisler import arac_gorseli
from sunucu.servisler.servis_bakim import (
    aktif_donguler, arac_kilitle, bakim_planlari, bildirimleri_degerlendir, kilometre_yaz,
)
from sunucu.servisler.servis_finans import (
    ay_araligi, aylik_trend_serisi, donem_ozeti_hesapla, emirlere_ait_finans_haritasi,
    excel_musteri_araclari_uret, excel_servis_gecmisi_uret, gunluk_hasilat_serisi,
    islem_dagilimi_hesapla, kisa_tarih_tr, musteri_kaydet_veya_getir, onceki_ay_basi,
    tarih_etiketi_tr,
)
from sunucu.servisler.servis_platformu import (
    arac_yaniti, bakim_hedeflerini_yaz, davet_olustur, daveti_getir, denetle, dosya_ekle,
    dosyayi_sun, emirlere_ait_dosyalar, emri_tamamla, fotografi_bagla, hashle, is_emri_yaniti,
    kaydet, servis_emri, son_fotograf,
)
from sunucu.yonlendiriciler.kullanici_yonlendirici import admin_dogrula

router = APIRouter(prefix="/servis", tags=["Servis işletmesi"])
Admin = Annotated[Kullanicilar, Depends(admin_dogrula)]


@router.get("/isletmeler")
def isletmelerim(db: Oturum, kullanici: Kullanici):
    return [
        {
            "id": isletme.id,
            "ad": isletme.ad,
            "erisim_kodu": isletme.erisim_kodu,
            "rol": uye.rol,
            "telefon": getattr(isletme, "telefon", None),
            "adres": getattr(isletme, "adres", None),
            "vergi_no": getattr(isletme, "vergi_no", None),
            "dogrulama_bilgisi": getattr(isletme, "dogrulama_bilgisi", None),
            "dogrulama_durumu": getattr(isletme, "dogrulama_durumu", "onaylandi") or "onaylandi",
            "izinler": uye_etkin_izinleri(uye),
        }
        for isletme, uye in db.execute(
            select(ServisIsletmesi, ServisUyesi)
            .join(ServisUyesi, ServisUyesi.servis_id == ServisIsletmesi.id)
            .where(ServisUyesi.kullanici_id == kullanici.id, ServisUyesi.aktif.is_(True))
            .order_by(ServisIsletmesi.ad)
        )
    ]


@router.get("/tum-isletmeler")
def tum_isletmeler(db: Oturum, _admin: Admin):
    return [
        {
            "id": isletme.id,
            "ad": isletme.ad,
            "erisim_kodu": isletme.erisim_kodu,
            "telefon": getattr(isletme, "telefon", None),
            "adres": getattr(isletme, "adres", None),
            "vergi_no": getattr(isletme, "vergi_no", None),
            "dogrulama_bilgisi": getattr(isletme, "dogrulama_bilgisi", None),
            "dogrulama_durumu": getattr(isletme, "dogrulama_durumu", "onaylandi") or "onaylandi",
        }
        for isletme in db.scalars(select(ServisIsletmesi).order_by(ServisIsletmesi.id.desc()))
    ]


@router.patch("/isletmeler/{servis_id}/dogrulama")
def isletme_dogrulama_guncelle(servis_id: int, girdi: IsletmeDogrulamaGirdi, db: Oturum, admin: Admin):
    isletme = db.get(ServisIsletmesi, servis_id, with_for_update=True)
    if isletme is None:
        raise HTTPException(404, "İşletme bulunamadı.")
    isletme.dogrulama_durumu = girdi.dogrulama_durumu
    denetle(
        db, admin.id, "isletme_dogrulama_guncellendi",
        servis_id=isletme.id, durum=girdi.dogrulama_durumu, notlar=girdi.notlar,
    )
    kaydet(db)
    return {"id": isletme.id, "ad": isletme.ad, "dogrulama_durumu": isletme.dogrulama_durumu}


@router.patch("/{servis_id}/dogrulama-bilgileri")
def isletme_dogrulama_bilgisi_gonder(
    servis_id: int, girdi: IsletmeDogrulamaBilgisiGirdi, db: Oturum, uye: IsletmeSahibi
):
    isletme = db.get(ServisIsletmesi, uye.servis_id, with_for_update=True)
    if isletme is None:
        raise HTTPException(404, "İşletme bulunamadı.")
    isletme.vergi_no = girdi.vergi_no
    if girdi.dogrulama_bilgisi is not None:
        isletme.dogrulama_bilgisi = girdi.dogrulama_bilgisi
    if girdi.telefon is not None:
        isletme.telefon = girdi.telefon
    if girdi.adres is not None:
        isletme.adres = girdi.adres
    isletme.dogrulama_durumu = "onaylandi"
    denetle(
        db, uye.kullanici_id, "isletme_dogrulama_bilgisi_tamamlandi",
        servis_id=isletme.id, vergi_no=girdi.vergi_no,
    )
    kaydet(db)
    return {
        "id": isletme.id,
        "ad": isletme.ad,
        "vergi_no": isletme.vergi_no,
        "dogrulama_bilgisi": isletme.dogrulama_bilgisi,
        "dogrulama_durumu": isletme.dogrulama_durumu,
    }


@router.post("/isletmeler", status_code=201)
def isletme_olustur(girdi: IsletmeGirdi, db: Oturum, admin: Admin):
    sahip = db.get(Kullanicilar, girdi.sahip_id)
    if sahip is None or not sahip.aktif_mi:
        raise HTTPException(404, "Etkin kullanıcı bulunamadı.")
    isletme = ServisIsletmesi(ad=girdi.ad, erisim_kodu=str(uuid4()))
    db.add(isletme)
    db.flush()
    db.add(ServisUyesi(servis_id=isletme.id, kullanici_id=sahip.id, rol="sahip"))
    denetle(db, admin.id, "isletme_olusturuldu", servis_id=isletme.id, sahip_id=sahip.id)
    yanit = {"id": isletme.id, "ad": isletme.ad}
    kaydet(db)
    return yanit


@router.post("/personel-katil")
def personel_katil(girdi: KodGirdi, db: Oturum, kullanici: Kullanici):
    davet = daveti_getir(db, PersonelDaveti, girdi.kod)
    olusturan = db.get(ServisUyesi, (davet.servis_id, davet.olusturan_id))
    if olusturan is None or not olusturan.aktif or not db.get(Kullanicilar, davet.olusturan_id).aktif_mi:
        raise HTTPException(404, "Davet bulunamadı veya süresi doldu.")
    uye = db.get(ServisUyesi, (davet.servis_id, kullanici.id))
    if uye is None:
        uye = ServisUyesi(
            servis_id=davet.servis_id,
            kullanici_id=kullanici.id,
            rol="usta",
            aktif=True,
            izinler=dict(VARSAYILAN_USTA_IZINLERI),
        )
        db.add(uye)
    else:
        uye.aktif = True
        if not uye.izinler:
            uye.izinler = dict(VARSAYILAN_USTA_IZINLERI)
    if getattr(kullanici, "hesap_tipi", "individual_owner") == "individual_owner" and kullanici.rol != "admin":
        kullanici.hesap_tipi = "service_staff"
    davet.kullanildi = True
    denetle(db, kullanici.id, "personel_katildi", servis_id=davet.servis_id)
    yanit = {"servis_id": davet.servis_id}
    kaydet(db)
    return yanit


@router.get("/{servis_id}/personel")
def personel(db: Oturum, uye: IsletmeSahibi):
    return [
        dict(
            id=k.id,
            ad=k.ad_soyad,
            email=k.email,
            rol=u.rol,
            aktif=u.aktif and k.aktif_mi,
            izinler=uye_etkin_izinleri(u),
        )
        for k, u in db.execute(
            select(Kullanicilar, ServisUyesi).join(ServisUyesi, ServisUyesi.kullanici_id == Kullanicilar.id)
            .where(ServisUyesi.servis_id == uye.servis_id).order_by(Kullanicilar.ad_soyad)
        )
    ]


@router.patch("/{servis_id}/personel/{kullanici_id}/izinler")
def personel_izinlerini_guncelle(
    kullanici_id: int, girdi: PersonelIzinGirdi, db: Oturum, uye: IsletmeSahibi
):
    calisan = db.get(ServisUyesi, (uye.servis_id, kullanici_id), with_for_update=True)
    if calisan is None or calisan.rol != "usta":
        raise HTTPException(404, "Personel bulunamadı.")
    yeni_izinler = girdi.model_dump()
    calisan.izinler = yeni_izinler
    denetle(
        db, uye.kullanici_id, "personel_izinleri_guncellendi",
        servis_id=uye.servis_id, personel_id=kullanici_id, izinler=yeni_izinler,
    )
    kaydet(db)
    return {"id": kullanici_id, "izinler": yeni_izinler}


@router.post("/{servis_id}/personel-davet", status_code=201)
def personel_davet(db: Oturum, uye: IsletmeSahibi):
    isletme_dogrulama_kontrol(db, uye.servis_id)
    yanit = davet_olustur(db, PersonelDaveti, uye.kullanici_id, servis_id=uye.servis_id)
    denetle(db, uye.kullanici_id, "personel_daveti_olusturuldu", servis_id=uye.servis_id)
    kaydet(db)
    return yanit


@router.delete("/{servis_id}/personel-davet")
def personel_daveti_iptal(girdi: KodGirdi, db: Oturum, uye: IsletmeSahibi):
    davet = db.get(PersonelDaveti, hashle(girdi.kod), with_for_update=True)
    if davet is None or davet.servis_id != uye.servis_id or davet.kullanildi:
        raise HTTPException(404, "Bekleyen personel daveti bulunamadı.")
    davet.kullanildi = True
    denetle(db, uye.kullanici_id, "personel_daveti_iptal", servis_id=uye.servis_id)
    kaydet(db)
    return {"iptal": True}


@router.delete("/{servis_id}/personel/{kullanici_id}")
def personeli_cikar(kullanici_id: int, db: Oturum, uye: IsletmeSahibi):
    calisan = db.get(ServisUyesi, (uye.servis_id, kullanici_id), with_for_update=True)
    if calisan is None or calisan.rol != "usta":
        raise HTTPException(404, "Personel bulunamadı.")
    if calisan.aktif:
        calisan.aktif = False
        denetle(db, uye.kullanici_id, "personel_cikarildi", servis_id=uye.servis_id, personel_id=kullanici_id)
    kaydet(db)
    return {"iptal": True}


def _arac_musteri_bilgisi(db, servis_id: int, arac: Araclar) -> dict:
    bag = db.get(ServisAraci, (servis_id, arac.id))
    if bag and bag.musteri_id:
        m = db.get(ServisMusterisi, bag.musteri_id)
        if m:
            return {"musteri_id": m.id, "musteri_adi": m.ad_soyad, "musteri_telefon": m.telefon}
    if arac.kullanici_id:
        sahip = db.get(Kullanicilar, arac.kullanici_id)
        if sahip:
            return {"musteri_id": None, "musteri_adi": sahip.ad_soyad, "musteri_telefon": getattr(sahip, "telefon", None)}
    return {"musteri_id": None, "musteri_adi": None, "musteri_telefon": None}


@router.get("/{servis_id}/panel")
def panel(db: Oturum, uye: Uye):
    servis_id = uye.servis_id
    simdiki_gun = bugun()
    araclar = servis_arac_sorgusu(servis_id).subquery()
    emirler = select(ServisIsEmri).where(
        ServisIsEmri.servis_id == servis_id,
        ServisIsEmri.arac_id.in_(select(araclar.c.id)),
    ).subquery()
    aktif = aktif_donguler(servis_id=servis_id)
    bakimi_yaklasan = db.scalar(
        select(func.count(func.distinct(araclar.c.id))).join(aktif, aktif.c.arac_id == araclar.c.id)
        .join(BakimDongusu, BakimDongusu.id == aktif.c.dongu_id)
        .where(aktif.c.sira == 1, or_(
            BakimDongusu.hedef_km <= araclar.c.km + 1000,
            BakimDongusu.hedef_tarih <= simdiki_gun + timedelta(days=7),
        ))
    )
    son_araclar = db.scalars(
        servis_arac_sorgusu(servis_id).order_by(ServisAraci.eklenme.desc(), Araclar.id.desc()).limit(6)
    ).all()
    sayilar = {
        durum: sayi for durum, sayi in
        db.execute(select(emirler.c.durum, func.count()).group_by(emirler.c.durum))
    }
    bugun_arac = db.scalar(select(func.count(func.distinct(emirler.c.arac_id))).where(
        emirler.c.tarih == simdiki_gun, emirler.c.durum != "iptal",
    )) or 0
    bugun_tamamlanan = db.scalar(select(func.count()).select_from(emirler).where(
        emirler.c.durum == "tamamlandi",
        or_(
            func.date(emirler.c.tamamlanma) == simdiki_gun,
            and_(emirler.c.tamamlanma.is_(None), emirler.c.tarih == simdiki_gun),
        ),
    )) or 0

    bugun_hasilat = db.scalar(
        select(func.coalesce(func.sum(ServisTahsilati.tutar), 0))
        .join(ServisIsEmri, ServisIsEmri.id == ServisTahsilati.is_emri_id)
        .where(
            ServisTahsilati.servis_id == servis_id,
            ServisTahsilati.iptal.is_(False),
            ServisIsEmri.durum != "iptal",
            ServisIsEmri.arac_id.in_(select(araclar.c.id)),
            ServisTahsilati.tarih == simdiki_gun,
        )
    ) or 0

    # Bugünkü (veya en son) işlemler listesi
    bugunku_satirlar = db.execute(
        select(ServisIsEmri, Araclar)
        .join(Araclar, Araclar.id == ServisIsEmri.arac_id)
        .where(
            ServisIsEmri.servis_id == servis_id,
            ServisIsEmri.arac_id.in_(select(araclar.c.id)),
            ServisIsEmri.durum != "iptal",
            ServisIsEmri.tarih == simdiki_gun,
        )
        .order_by(ServisIsEmri.id.desc())
        .limit(6)
    ).all()
    if not bugunku_satirlar:
        bugunku_satirlar = db.execute(
            select(ServisIsEmri, Araclar)
            .join(Araclar, Araclar.id == ServisIsEmri.arac_id)
            .where(
                ServisIsEmri.servis_id == servis_id,
                ServisIsEmri.arac_id.in_(select(araclar.c.id)),
                ServisIsEmri.durum != "iptal",
            )
            .order_by(ServisIsEmri.tarih.desc(), ServisIsEmri.id.desc())
            .limit(4)
        ).all()

    finans_haritasi = emirlere_ait_finans_haritasi(db, [e for e, _ in bugunku_satirlar])
    bugunku_islemler = []
    for emir, arac in bugunku_satirlar:
        m_bilgi = _arac_musteri_bilgisi(db, servis_id, arac)
        f = finans_haritasi.get(emir.id, {})
        bugunku_islemler.append({
            "id": emir.id,
            "arac_id": arac.id,
            "plaka": arac.plaka,
            "marka": arac.marka,
            "model": arac.model,
            "musteri_adi": m_bilgi["musteri_adi"] or "Müşteri Kaydı Yok",
            "durum": emir.durum,
            "tutar": f.get("satis", float(emir.tutar or 0)),
            "tarih": emir.tarih.isoformat(),
        })

    ay_bas, ay_bit, ay_etiketi, ay_kodu = ay_araligi()
    aylik_ozet = donem_ozeti_hesapla(db, servis_id, ay_bas, ay_bit)
    gunluk_hasilat = gunluk_hasilat_serisi(db, servis_id, simdiki_gun, 30)
    toplam_arac = db.scalar(select(func.count()).select_from(araclar)) or 0

    return dict(
        toplam=toplam_arac,
        kayitli_arac=toplam_arac,
        bugun=bugun_arac,
        bugun_islem_goren=bugun_arac,
        devam=sayilar.get("devam", 0),
        bekliyor=sayilar.get("bekliyor", 0),
        tamamlandi=sayilar.get("tamamlandi", 0),
        bugun_tamamlanan=bugun_tamamlanan,
        bugun_hasilat=float(round(Decimal(str(bugun_hasilat)), 2)),
        bakimi_yaklasan=bakimi_yaklasan or 0,
        tarih_etiketi=tarih_etiketi_tr(simdiki_gun),
        ay_etiketi=ay_etiketi,
        ay_kodu=ay_kodu,
        son_araclar=[arac_yaniti(a) for a in son_araclar],
        bugunku_islemler=bugunku_islemler,
        aylik_ozet=aylik_ozet,
        gunluk_hasilat=gunluk_hasilat,
    )


@router.get("/{servis_id}/araclar")
def araclar(db: Oturum, uye: Uye, q: str = Query("", max_length=20),
            atlama: int = Query(0, ge=0), limit: int = Query(30, ge=1, le=100)):
    sorgu = servis_arac_sorgusu(uye.servis_id)
    if q:
        sorgu = sorgu.where(Araclar.plaka.startswith(plaka_anahtari(q), autoescape=True))
    return [arac_yaniti(arac) for arac in db.scalars(sorgu.order_by(Araclar.plaka).offset(atlama).limit(limit))]


@router.post("/{servis_id}/plaka-ara")
def plaka_ara(girdi: PlakaGirdi, db: Oturum, uye: Uye):
    arac = db.scalar(servis_arac_sorgusu(uye.servis_id).where(Araclar.plaka == girdi.plaka))
    if not arac:
        return {"arac": None}
    m_bilgi = _arac_musteri_bilgisi(db, uye.servis_id, arac)
    return {
        "arac": {
            **arac_yaniti(arac),
            **m_bilgi,
            "fotograf_id": son_fotograf(db, arac.id, uye.servis_id),
        }
    }


def _musteri_araclari_hesapla(
    db,
    servis_id: int,
    q: str = "",
    marka: str = "",
    durum: str = "",
    son_islem_gun: int | None = None,
) -> tuple[dict, list[dict], list[str]]:
    simdiki_gun = bugun()
    ay_bas = date(simdiki_gun.year, simdiki_gun.month, 1)
    arac_baglari = db.execute(
        select(Araclar, ServisAraci)
        .join(ServisAraci, ServisAraci.arac_id == Araclar.id)
        .where(
            ServisAraci.servis_id == servis_id,
            ServisAraci.aktif.is_(True),
            Araclar.silinmis_mi.is_(False),
        )
        .order_by(ServisAraci.eklenme.desc(), Araclar.id.desc())
    ).all()

    arac_idleri = [a.id for a, _ in arac_baglari]
    emirler = db.scalars(
        select(ServisIsEmri).where(
            ServisIsEmri.servis_id == servis_id,
            ServisIsEmri.arac_id.in_(arac_idleri) if arac_idleri else False,
            ServisIsEmri.durum != "iptal",
        ).order_by(ServisIsEmri.tarih.desc(), ServisIsEmri.id.desc())
    ).all() if arac_idleri else []

    finans_haritasi = emirlere_ait_finans_haritasi(db, emirler)
    arac_emirleri = defaultdict(list)
    for e in emirler:
        arac_emirleri[e.arac_id].append(e)

    musteri_anahtarlari = set()
    yeni_musteri_bu_ay = 0
    yeni_arac_bu_ay = 0
    bu_ay_islem_araclari = set()
    genel_servis_tutari = Decimal("0.00")
    tum_markalar = sorted({a.marka for a, _ in arac_baglari if a.marka})

    musteriler_db = {
        m.id: m
        for m in db.scalars(select(ServisMusterisi).where(ServisMusterisi.servis_id == servis_id))
    }
    for m in musteriler_db.values():
        if m.olusturulma and m.olusturulma.date() >= ay_bas:
            yeni_musteri_bu_ay += 1

    satirlar = []
    for arac, bag in arac_baglari:
        if bag.eklenme and bag.eklenme.date() >= ay_bas:
            yeni_arac_bu_ay += 1
        m = musteriler_db.get(bag.musteri_id) if bag.musteri_id else None
        if m:
            musteri_adi = m.ad_soyad
            musteri_telefon = m.telefon
            musteri_anahtarlari.add(f"m:{m.id}")
        else:
            m_bilgi = _arac_musteri_bilgisi(db, servis_id, arac)
            musteri_adi = m_bilgi["musteri_adi"]
            musteri_telefon = m_bilgi["musteri_telefon"]
            if musteri_adi:
                musteri_anahtarlari.add(f"a:{musteri_adi}:{musteri_telefon or ''}")
            else:
                musteri_anahtarlari.add(f"arac:{arac.id}")

        a_emirler = arac_emirleri.get(arac.id, [])
        son_islem = a_emirler[0].tarih if a_emirler else None
        son_bakim = next((e.tarih for e in a_emirler if e.durum == "tamamlandi" and e.kategori == "Bakım"), None)
        arac_toplam_tutar = Decimal("0.00")
        durum_kodu = "aktif"
        durum_etiketi = "Aktif"

        for e in a_emirler:
            if e.tarih >= ay_bas:
                bu_ay_islem_araclari.add(arac.id)
            if e.durum == "tamamlandi":
                satis = Decimal(str(finans_haritasi[e.id]["satis"]))
                arac_toplam_tutar += satis
                genel_servis_tutari += satis

        if any(e.durum == "devam" for e in a_emirler):
            durum_kodu = "serviste"
            durum_etiketi = "Serviste"
        elif any(e.durum == "bekliyor" for e in a_emirler):
            durum_kodu = "bekliyor"
            durum_etiketi = "Bekliyor"

        satirlar.append({
            "id": arac.id,
            "plaka": arac.plaka,
            "marka": arac.marka,
            "model": arac.model,
            "yil": arac.yil,
            "km": arac.km,
            "musteri_id": m.id if m else None,
            "musteri_adi": musteri_adi or "Müşteri Belirtilmedi",
            "musteri_telefon": musteri_telefon,
            "son_islem_tarihi": son_islem.isoformat() if son_islem else None,
            "son_islem_etiketi": kisa_tarih_tr(son_islem) if son_islem else "İşlem Yok",
            "son_bakim_tarihi": son_bakim.isoformat() if son_bakim else None,
            "toplam_servis_tutari": float(round(arac_toplam_tutar, 2)),
            "durum": durum_kodu,
            "durum_etiketi": durum_etiketi,
        })

    # Filtreleme
    q_temiz = (q or "").strip().lower()
    q_plaka = plaka_anahtari(q) if q else ""
    filtreli = []
    for s in satirlar:
        if marka and s["marka"].lower() != marka.strip().lower():
            continue
        if durum and s["durum"] != durum.strip().lower():
            continue
        if son_islem_gun:
            if not s["son_islem_tarihi"]:
                continue
            fark = (simdiki_gun - date.fromisoformat(s["son_islem_tarihi"])).days
            if fark > son_islem_gun:
                continue
        if q_temiz:
            hedef_metin = f"{s['musteri_adi']} {s['musteri_telefon'] or ''} {s['marka']} {s['model']} {s['plaka']}".lower()
            if q_temiz not in hedef_metin and (not q_plaka or q_plaka not in s["plaka"]):
                continue
        filtreli.append(s)

    filtreli.sort(key=lambda x: (x["son_islem_tarihi"] or "0000-00-00", x["id"]), reverse=True)

    ozet = {
        "toplam_musteri": len(musteri_anahtarlari),
        "yeni_musteri_bu_ay": yeni_musteri_bu_ay,
        "toplam_arac": len(arac_baglari),
        "yeni_arac_bu_ay": yeni_arac_bu_ay,
        "bu_ay_islem_goren": len(bu_ay_islem_araclari),
        "toplam_servis_tutari": float(round(genel_servis_tutari, 2)),
    }
    return ozet, filtreli, tum_markalar


@router.get("/{servis_id}/musteri-araclari")
def musteri_araclari_listele(
    db: Oturum,
    uye: Uye,
    q: str = Query("", max_length=60),
    marka: str = Query("", max_length=50),
    durum: str = Query("", max_length=20),
    son_islem_gun: int | None = Query(None, ge=1, le=3650),
    atlama: int = Query(0, ge=0),
    limit: int = Query(10, ge=1, le=100),
):
    ozet, filtreli, tum_markalar = _musteri_araclari_hesapla(
        db, uye.servis_id, q=q, marka=marka, durum=durum, son_islem_gun=son_islem_gun
    )
    return {
        "ozet": ozet,
        "toplam": len(filtreli),
        "toplam_musteri": ozet["toplam_musteri"],
        "markalar": tum_markalar,
        "kayitlar": filtreli[atlama : atlama + limit],
    }


@router.get("/{servis_id}/musteri-araclari/excel")
def musteri_araclari_excel(
    db: Oturum,
    uye: Uye,
    q: str = Query("", max_length=60),
    marka: str = Query("", max_length=50),
    durum: str = Query("", max_length=20),
    son_islem_gun: int | None = Query(None, ge=1, le=3650),
):
    isletme = db.get(ServisIsletmesi, uye.servis_id)
    _, filtreli, _ = _musteri_araclari_hesapla(
        db, uye.servis_id, q=q, marka=marka, durum=durum, son_islem_gun=son_islem_gun
    )
    icerik = excel_musteri_araclari_uret(filtreli, isletme.ad if isletme else "Servis")
    return Response(
        icerik,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": 'attachment; filename="musteri-araclari.xlsx"'},
    )


@router.post("/{servis_id}/fotograf-analiz", status_code=201)
async def fotograf_analiz(istek: Request, db: Oturum, uye: Uye):
    izin_kontrol(uye, "fotograf_yukleme")
    veri, tur = await arac_gorseli.dosya_oku(istek)
    gorsel, jpeg = await run_in_threadpool(arac_gorseli.fotografi_dogrula, veri, tur)
    analiz = await run_in_threadpool(arac_gorseli.fotografi_incele, gorsel)
    dosya = dosya_ekle(db, uye, jpeg, "arac_fotografi", analiz=analiz)
    yanit = {"fotograf_id": dosya.id, **analiz}
    kaydet(db)
    return yanit


@router.post("/{servis_id}/araclar", status_code=201)
def arac_ekle(girdi: YeniArac, db: Oturum, uye: Uye):
    izin_kontrol(uye, "arac_kabul")
    arac = Araclar(**girdi.model_dump(exclude={"fotograf_id", "musteri_adi", "musteri_telefon"}))
    db.add(arac)
    try:
        db.flush()
    except IntegrityError as hata:
        db.rollback()
        raise HTTPException(409, "Bu plaka veya şasiyle kayıt açılamadı. Araç sahibinden servis erişimi isteyin.") from hata
    musteri_id = None
    if girdi.musteri_adi and girdi.musteri_adi.strip():
        musteri = musteri_kaydet_veya_getir(db, uye.servis_id, girdi.musteri_adi, girdi.musteri_telefon)
        musteri_id = musteri.id
    db.add(ServisAraci(servis_id=uye.servis_id, arac_id=arac.id, musteri_id=musteri_id))
    if girdi.fotograf_id:
        fotografi_bagla(db, girdi.fotograf_id, uye, arac)
    kilometre_yaz(db, arac, uye.kullanici_id, girdi.km, "servis")
    denetle(db, uye.kullanici_id, "arac_eklendi", servis_id=uye.servis_id, arac_id=arac.id)
    yanit = arac_yaniti(arac)
    kaydet(db)
    return yanit


@router.put("/{servis_id}/araclar/{arac_id}/musteri")
def arac_musterisini_guncelle(arac_id: int, girdi: MusteriGirdi, db: Oturum, uye: Uye):
    arac = servis_araci(db, uye.servis_id, arac_id, kilitle=True)
    bag = db.get(ServisAraci, (uye.servis_id, arac.id), with_for_update=True)
    musteri = musteri_kaydet_veya_getir(db, uye.servis_id, girdi.ad_soyad, girdi.telefon)
    bag.musteri_id = musteri.id
    denetle(db, uye.kullanici_id, "arac_musterisi_guncellendi", servis_id=uye.servis_id, arac_id=arac.id, musteri_id=musteri.id)
    kaydet(db)
    return {"musteri_id": musteri.id, "musteri_adi": musteri.ad_soyad, "musteri_telefon": musteri.telefon}


@router.patch("/{servis_id}/araclar/{arac_id}/bilgiler")
def arac_ve_musteri_bilgisi_guncelle(arac_id: int, girdi: AracBilgiGuncelle, db: Oturum, uye: Uye):
    arac = servis_araci(db, uye.servis_id, arac_id, kilitle=True)
    if girdi.marka:
        arac.marka = girdi.marka
    if girdi.model:
        arac.model = girdi.model
    if girdi.yil:
        arac.yil = girdi.yil
    if girdi.km is not None and girdi.km != arac.km:
        kilometre_yaz(db, arac, uye.kullanici_id, girdi.km, "servis")
    if girdi.musteri_adi and girdi.musteri_adi.strip():
        bag = db.get(ServisAraci, (uye.servis_id, arac.id), with_for_update=True)
        musteri = musteri_kaydet_veya_getir(db, uye.servis_id, girdi.musteri_adi, girdi.musteri_telefon)
        bag.musteri_id = musteri.id
    denetle(db, uye.kullanici_id, "arac_bilgisi_guncellendi", servis_id=uye.servis_id, arac_id=arac.id)
    kaydet(db)
    return {**arac_yaniti(arac), **_arac_musteri_bilgisi(db, uye.servis_id, arac)}


@router.get("/{servis_id}/araclar/{arac_id}/bakim-baslangic")
def bakim_baslangic_bilgisi(arac_id: int, db: Oturum, uye: Uye):
    arac = servis_araci(db, uye.servis_id, arac_id)
    m_bilgi = _arac_musteri_bilgisi(db, uye.servis_id, arac)
    son_bakim = db.execute(
        select(ServisIsEmri.tarih, ServisIsEmri.km).where(
            ServisIsEmri.arac_id == arac.id,
            ServisIsEmri.servis_id == uye.servis_id,
            ServisIsEmri.durum == "tamamlandi",
        ).order_by(ServisIsEmri.tarih.desc(), ServisIsEmri.id.desc()).limit(1)
    ).mappings().first()
    planlar = bakim_planlari(db, arac, uye.servis_id, olcum_km=arac.km)
    onerilen_km = (
        planlar[0]["hedef_km"]
        if planlar and planlar[0].get("hedef_km")
        else ((arac.km or 0) + 10_000)
    )
    return {
        **arac_yaniti(arac),
        **m_bilgi,
        "fotograf_id": son_fotograf(db, arac.id, uye.servis_id),
        "son_bakim": dict(son_bakim) if son_bakim else None,
        "sonraki_onerilen_km": onerilen_km,
        "planlar": planlar,
    }


@router.get("/{servis_id}/rapor")
def aylik_servis_raporu(
    db: Oturum,
    uye: Uye,
    ay: str | None = Query(None, pattern=r"^\d{4}-\d{2}$"),
):
    bas, bit, ay_etiketi, ay_kodu = ay_araligi(ay)
    ozet = donem_ozeti_hesapla(db, uye.servis_id, bas, bit)
    onc_bas = onceki_ay_basi(bas)
    onc_bit = bas - timedelta(days=1)
    onceki_ozet = donem_ozeti_hesapla(db, uye.servis_id, onc_bas, onc_bit)

    def yuzde_degisim(yeni_deger, eski_deger):
        if not eski_deger:
            return None
        return round((yeni_deger - eski_deger) * 100 / eski_deger, 1)

    return {
        "ay": ay_kodu,
        "ay_etiketi": ay_etiketi,
        "ozet": ozet,
        "degisim": {
            "arac": yuzde_degisim(ozet["islem_goren_arac"], onceki_ozet["islem_goren_arac"]),
            "tamamlanan": yuzde_degisim(ozet["tamamlanan_islem"], onceki_ozet["tamamlanan_islem"]),
            "ciro": yuzde_degisim(ozet["toplam_ciro"], onceki_ozet["toplam_ciro"]),
        },
        "trend": aylik_trend_serisi(db, uye.servis_id, bas, 6),
        "dagilim": islem_dagilimi_hesapla(db, uye.servis_id, bas, bit),
    }


def _servis_gecmisi_sorgula(
    db,
    uye: ServisUyesi,
    *,
    ay: str | None = None,
    q: str = "",
    durum: str = "",
    kategori: str = "",
    sadece_tamamlanan: bool = False,
) -> list[dict]:
    araclar_sorgu = servis_arac_sorgusu(uye.servis_id).subquery()
    kosullar = [
        ServisIsEmri.servis_id == uye.servis_id,
        ServisIsEmri.arac_id.in_(select(araclar_sorgu.c.id)),
        ServisIsEmri.durum != "iptal",
    ]
    if ay:
        bas, bit, _, _ = ay_araligi(ay)
        kosullar.append(ServisIsEmri.tarih >= bas)
        kosullar.append(ServisIsEmri.tarih <= bit)
    if sadece_tamamlanan:
        kosullar.append(ServisIsEmri.durum == "tamamlandi")
    elif durum:
        kosullar.append(ServisIsEmri.durum == durum)
    if kategori:
        kosullar.append(ServisIsEmri.kategori == kategori)

    satirlar = db.execute(
        select(ServisIsEmri, Araclar, Kullanicilar.ad_soyad, ServisIsletmesi.ad)
        .join(Araclar, Araclar.id == ServisIsEmri.arac_id)
        .join(Kullanicilar, Kullanicilar.id == ServisIsEmri.usta_id)
        .join(ServisIsletmesi, ServisIsletmesi.id == ServisIsEmri.servis_id)
        .where(*kosullar)
        .order_by(ServisIsEmri.tarih.desc(), ServisIsEmri.id.desc())
    ).all()

    emir_listesi = [emir for emir, _, _, _ in satirlar]
    dosyalar = emirlere_ait_dosyalar(db, emir_listesi)
    finans_haritasi = emirlere_ait_finans_haritasi(db, emir_listesi)

    q_temiz = (q or "").strip().lower()
    q_plaka = plaka_anahtari(q) if q else ""
    sonuc = []
    for emir, arac, usta, servis in satirlar:
        m_bilgi = _arac_musteri_bilgisi(db, uye.servis_id, arac)
        f = finans_haritasi.get(emir.id, {})
        kayit = {
            **is_emri_yaniti(emir, usta, servis, dosyalar=dosyalar[emir.id]),
            "tarih_etiketi": kisa_tarih_tr(emir.tarih),
            "arac_id": arac.id,
            "plaka": arac.plaka,
            "marka": arac.marka,
            "model": arac.model,
            "yil": arac.yil,
            "musteri_adi": m_bilgi["musteri_adi"] or "Müşteri Belirtilmedi",
            "musteri_telefon": m_bilgi["musteri_telefon"],
            "satis": f.get("satis", float(emir.tutar or 0)),
            "alis": f.get("alis"),
            "iscilik_tutari": f.get("iscilik", 0.0),
            "islem_maliyeti": f.get("islem_maliyeti"),
            "maliyet_eksik": f.get("maliyet_eksik", True),
            "brut_kar": f.get("brut_kar"),
            "tahsilat": f.get("tahsilat", 0.0),
            "kalan_alacak": f.get("kalan_alacak", 0.0),
            "odeme_yontemi": f.get("odeme_yontemi"),
            "kalemler": f.get("kalemler", []),
            "duzenleyebilir": uye.rol == "sahip" or emir.usta_id == uye.kullanici_id,
        }
        if q_temiz:
            aranacak = f"{kayit['musteri_adi']} {arac.marka} {arac.model} {arac.plaka} {' '.join(emir.islemler or [])}".lower()
            if q_temiz not in aranacak and (not q_plaka or q_plaka not in arac.plaka):
                continue
        sonuc.append(kayit)
    return sonuc


@router.get("/{servis_id}/is-emirleri")
def isletme_servis_gecmisi(
    db: Oturum,
    uye: Uye,
    ay: str | None = Query(None, pattern=r"^\d{4}-\d{2}$"),
    q: str = Query("", max_length=60),
    durum: str = Query("", max_length=20),
    kategori: str = Query("", max_length=30),
    sadece_tamamlanan: bool = Query(False),
    atlama: int = Query(0, ge=0),
    limit: int = Query(20, ge=1, le=100),
    gorunum: Literal["tarih", "arac"] | None = None,
):
    sonuc = _servis_gecmisi_sorgula(
        db,
        uye,
        ay=ay,
        q=q,
        durum=durum,
        kategori=kategori,
        sadece_tamamlanan=sadece_tamamlanan,
    )
    if gorunum is None:
        return sonuc[atlama : atlama + limit]
    if gorunum == "tarih":
        return {"kayitlar": sonuc[atlama : atlama + limit], "toplam_islem": len(sonuc)}

    arac_kayitlari = defaultdict(dict)
    for kayit in sonuc:
        arac_kayitlari[kayit["arac_id"]].setdefault(kayit["id"], kayit)
    gruplar = list(arac_kayitlari.items())
    sayfa = []
    for arac_id, is_emirleri in gruplar[atlama : atlama + limit]:
        kayitlar = list(is_emirleri.values())
        ilk = kayitlar[0]
        sayfa.append({
            "arac_id": arac_id,
            **{alan: ilk[alan] for alan in ("musteri_adi", "marka", "model", "plaka")},
            "islem_sayisi": len(kayitlar),
            "toplam_satis": sum((Decimal(str(k["satis"])) for k in kayitlar), Decimal(0)),
            "kayitlar": kayitlar,
        })
    return {"gruplar": sayfa, "toplam_grup": len(gruplar),
            "toplam_islem": sum(len(kayitlar) for _, kayitlar in gruplar)}


@router.get("/{servis_id}/rapor/excel")
def servis_gecmisi_excel(
    db: Oturum,
    uye: Uye,
    ay: str | None = Query(None, pattern=r"^\d{4}-\d{2}$"),
    q: str = Query("", max_length=60),
    durum: str = Query("", max_length=20),
    kategori: str = Query("", max_length=30),
    sadece_tamamlanan: bool = Query(False),
):
    isletme = db.get(ServisIsletmesi, uye.servis_id)
    bas, bit, ay_etiketi, ay_kodu = ay_araligi(ay)
    ozet = donem_ozeti_hesapla(db, uye.servis_id, bas, bit)
    kayitlar = _servis_gecmisi_sorgula(
        db, uye, ay=ay_kodu, q=q, durum=durum, kategori=kategori, sadece_tamamlanan=sadece_tamamlanan
    )
    icerik = excel_servis_gecmisi_uret(kayitlar, ozet, ay_etiketi, isletme.ad if isletme else "Servis")
    return Response(
        icerik,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": f'attachment; filename="servis-raporu-{ay_kodu}.xlsx"'},
    )


@router.get("/{servis_id}/araclar/{arac_id}")
def arac_detay(arac_id: int, db: Oturum, uye: Uye):
    arac = servis_araci(db, uye.servis_id, arac_id)
    son_bakim = db.execute(
        select(ServisIsEmri.tarih, ServisIsEmri.km).where(
            ServisIsEmri.arac_id == arac.id, ServisIsEmri.servis_id == uye.servis_id,
            ServisIsEmri.durum == "tamamlandi", ServisIsEmri.kategori == "Bakım",
        ).order_by(ServisIsEmri.tarih.desc(), ServisIsEmri.id.desc()).limit(1)
    ).mappings().first()
    return {**arac_yaniti(arac), "fotograf_id": son_fotograf(db, arac.id, uye.servis_id),
            "sahip_eslendi": arac.kullanici_id is not None,
            "son_bakim": dict(son_bakim) if son_bakim else None,
            "planlar": bakim_planlari(db, arac, uye.servis_id, olcum_km=arac.km)}


@router.put("/{servis_id}/araclar/{arac_id}/fotograf")
def arac_fotografi_bagla(arac_id: int, girdi: FotografBagla, db: Oturum, uye: Uye):
    izin_kontrol(uye, "fotograf_yukleme")
    arac = servis_araci(db, uye.servis_id, arac_id, kilitle=True)
    fotografi_bagla(db, girdi.fotograf_id, uye, arac)
    denetle(db, uye.kullanici_id, "arac_fotografi_baglandi", servis_id=uye.servis_id, arac_id=arac_id)
    kaydet(db)
    return {"fotograf_id": girdi.fotograf_id}


@router.post("/{servis_id}/araclar/{arac_id}/esleme-daveti", status_code=201)
def sahip_davet(arac_id: int, db: Oturum, uye: IsletmeSahibi):
    isletme_dogrulama_kontrol(db, uye.servis_id)
    arac = servis_araci(db, uye.servis_id, arac_id, kilitle=True)
    if arac.kullanici_id is not None:
        raise HTTPException(409, "Araç bir hesapla eşleştirilmiş.")
    try:
        turkiye_plakasi(arac.plaka)
    except ValueError as hata:
        raise HTTPException(409, "Davet için plaka bilgisi doğrulanmalı.") from hata
    yanit = davet_olustur(db, EslemeDaveti, uye.kullanici_id, servis_id=uye.servis_id, arac_id=arac.id)
    denetle(db, uye.kullanici_id, "sahip_daveti_olusturuldu", servis_id=uye.servis_id, arac_id=arac.id)
    kaydet(db)
    return yanit


@router.delete("/{servis_id}/araclar/{arac_id}/esleme-daveti")
def sahip_daveti_iptal(arac_id: int, girdi: KodGirdi, db: Oturum, uye: IsletmeSahibi):
    servis_araci(db, uye.servis_id, arac_id)
    davet = db.get(EslemeDaveti, hashle(girdi.kod), with_for_update=True)
    if davet is None or davet.servis_id != uye.servis_id or davet.arac_id != arac_id or davet.kullanildi:
        raise HTTPException(404, "Bekleyen eşleştirme daveti bulunamadı.")
    davet.kullanildi = True
    denetle(db, uye.kullanici_id, "sahip_daveti_iptal", servis_id=uye.servis_id, arac_id=arac_id)
    kaydet(db)
    return {"iptal": True}


@router.patch("/araclar/{arac_id}/plaka")
def plaka_degistir(arac_id: int, girdi: PlakaDegisikligi, db: Oturum, admin: Admin):
    arac = arac_kilitle(db, arac_id)
    if arac.plaka != girdi.plaka:
        denetle(db, admin.id, "plaka_degistirildi", arac_id=arac.id, eski_plaka=arac.plaka,
                yeni_plaka=girdi.plaka, gerekce=girdi.gerekce)
        arac.plaka = girdi.plaka
    yanit = arac_yaniti(arac)
    kaydet(db, "Plaka başka bir araçta kayıtlı.")
    return yanit


@router.get("/{servis_id}/araclar/{arac_id}/is-emirleri")
def is_emirleri(arac_id: int, db: Oturum, uye: Uye, atlama: int = Query(0, ge=0)):
    servis_araci(db, uye.servis_id, arac_id)
    satirlar = db.execute(
        select(ServisIsEmri, Kullanicilar.ad_soyad, ServisIsletmesi.ad)
        .join(Kullanicilar, Kullanicilar.id == ServisIsEmri.usta_id)
        .join(ServisIsletmesi, ServisIsletmesi.id == ServisIsEmri.servis_id)
        .where(ServisIsEmri.servis_id == uye.servis_id, ServisIsEmri.arac_id == arac_id)
        .order_by(ServisIsEmri.tarih.desc(), ServisIsEmri.id.desc()).offset(atlama).limit(30)
    ).all()
    dosyalar = emirlere_ait_dosyalar(db, [emir for emir, _, _ in satirlar])
    return [
        {**is_emri_yaniti(emir, usta, servis, dosyalar=dosyalar[emir.id]),
         "duzenleyebilir": uye.rol == "sahip" or emir.usta_id == uye.kullanici_id}
        for emir, usta, servis in satirlar
    ]


@router.post("/{servis_id}/araclar/{arac_id}/is-emirleri", status_code=201)
def is_emri_ekle(arac_id: int, girdi: IsEmriGirdi, db: Oturum, uye: Uye, kullanici: Kullanici):
    izin_kontrol(uye, "bakim_kaydi")
    arac = servis_araci(db, uye.servis_id, arac_id, kilitle=True)
    istek_id = str(girdi.istek_id)
    ozet = hashle(girdi.model_dump_json())
    emir = db.scalar(select(ServisIsEmri).where(
        ServisIsEmri.servis_id == uye.servis_id, ServisIsEmri.istek_id == istek_id,
    ))
    servis_adi = db.get(ServisIsletmesi, uye.servis_id).ad
    if emir is not None:
        if emir.arac_id != arac.id or emir.usta_id != uye.kullanici_id or emir.istek_ozeti != ozet:
            raise HTTPException(409, "Bu istek kimliği başka bir kayıt için kullanıldı.")
        return is_emri_yaniti(emir, kullanici.ad_soyad, servis_adi)

    if girdi.musteri:
        bag = db.get(ServisAraci, (uye.servis_id, arac.id), with_for_update=True)
        musteri = musteri_kaydet_veya_getir(db, uye.servis_id, girdi.musteri.ad_soyad, girdi.musteri.telefon)
        bag.musteri_id = musteri.id

    baslangic_durum = "bekliyor" if girdi.durum == "bekliyor" else "devam"
    emir = ServisIsEmri(
        **girdi.model_dump(exclude={"hedefler", "istek_id", "durum", "kalemler", "tahsilat", "musteri"}),
        durum=baslangic_durum,
        istek_ozeti=ozet,
        istek_id=istek_id,
        arac_id=arac.id,
        servis_id=uye.servis_id,
        usta_id=uye.kullanici_id,
    )
    db.add(emir)
    try:
        db.flush()
    except IntegrityError as hata:
        db.rollback()
        raise HTTPException(409, "Servis kaydı zaten gönderildi.") from hata

    for sira_no, kalem in enumerate(girdi.kalemler, start=1):
        db.add(ServisIsKalemi(
            is_emri_id=emir.id,
            sira=sira_no,
            ad=kalem.ad,
            aciklama=kalem.aciklama,
            miktar=kalem.miktar,
            birim_fiyat=kalem.birim_fiyat,
            maliyet=kalem.maliyet,
            iscilik=kalem.iscilik,
        ))

    if girdi.tahsilat and girdi.tahsilat.tutar > 0:
        db.add(ServisTahsilati(
            servis_id=uye.servis_id,
            is_emri_id=emir.id,
            tutar=girdi.tahsilat.tutar,
            yontem=girdi.tahsilat.yontem,
            tarih=girdi.tahsilat.tarih or girdi.tarih,
            kaydeden_id=uye.kullanici_id,
        ))

    bakim_hedeflerini_yaz(db, emir, girdi)
    if girdi.durum == "tamamlandi":
        emri_tamamla(db, arac, emir, uye.kullanici_id)
    denetle(db, uye.kullanici_id, "is_emri_eklendi", servis_id=uye.servis_id, arac_id=arac.id,
            is_emri_id=emir.id, durum=emir.durum)
    db.flush()
    finans = emirlere_ait_finans_haritasi(db, [emir]).get(emir.id, {})
    yanit = {
        **is_emri_yaniti(emir, kullanici.ad_soyad, servis_adi),
        "satis": finans.get("satis", float(emir.tutar or 0)),
        "islem_maliyeti": finans.get("islem_maliyeti"),
        "brut_kar": finans.get("brut_kar"),
        "tahsilat": finans.get("tahsilat", 0.0),
        "kalan_alacak": finans.get("kalan_alacak", 0.0),
        "kalemler": finans.get("kalemler", []),
    }
    kaydet(db)
    return yanit


@router.post("/{servis_id}/araclar/{arac_id}/is-emirleri/{emir_id}/tahsilat", status_code=201)
def is_emri_tahsilat_ekle(
    arac_id: int, emir_id: int, girdi: TahsilatGirdi, db: Oturum, uye: Uye
):
    servis_araci(db, uye.servis_id, arac_id)
    emir = servis_emri(db, uye.servis_id, arac_id, emir_id, kilitle=True)
    if emir.durum == "iptal":
        raise HTTPException(409, "İptal edilen iş emrine tahsilat eklenemez.")
    if girdi.tutar <= 0:
        raise HTTPException(422, "Tahsilat tutarı sıfırdan büyük olmalıdır.")
    finans = emirlere_ait_finans_haritasi(db, [emir])[emir.id]
    kalan = Decimal(str(finans["kalan_alacak"]))
    if girdi.tutar > kalan:
        raise HTTPException(422, "Tahsilat tutarı kalan alacağı aşamaz.")
    tahsilat = ServisTahsilati(
        servis_id=uye.servis_id,
        is_emri_id=emir.id,
        tutar=girdi.tutar,
        yontem=girdi.yontem,
        tarih=girdi.tarih or bugun(),
        kaydeden_id=uye.kullanici_id,
    )
    db.add(tahsilat)
    denetle(
        db, uye.kullanici_id, "tahsilat_eklendi",
        servis_id=uye.servis_id, arac_id=arac_id, is_emri_id=emir.id, tutar=float(girdi.tutar),
    )
    db.flush()
    yeni_finans = emirlere_ait_finans_haritasi(db, [emir])[emir.id]
    kaydet(db)
    return {
        "id": tahsilat.id,
        "tahsilat": yeni_finans["tahsilat"],
        "kalan_alacak": yeni_finans["kalan_alacak"],
    }


@router.post("/{servis_id}/araclar/{arac_id}/is-emirleri/{emir_id}/baslat")
def is_emrini_baslat(arac_id: int, emir_id: int, db: Oturum, uye: Uye):
    izin_kontrol(uye, "bakim_kaydi")
    servis_araci(db, uye.servis_id, arac_id, kilitle=True)
    emir = servis_emri(db, uye.servis_id, arac_id, emir_id, kilitle=True)
    if uye.rol != "sahip" and emir.usta_id != uye.kullanici_id:
        raise HTTPException(403, "Bu kaydı atanan usta veya işletme sahibi başlatabilir.")
    if emir.durum not in {"bekliyor", "devam"}:
        raise HTTPException(409, "Sadece bekleyen kayıt başlatılabilir.")
    if emir.durum == "bekliyor":
        emir.durum = "devam"
        denetle(db, uye.kullanici_id, "is_emri_baslatildi", servis_id=uye.servis_id,
                arac_id=arac_id, is_emri_id=emir_id)
    kaydet(db)
    return {"id": emir_id, "durum": emir.durum}


@router.post("/{servis_id}/araclar/{arac_id}/is-emirleri/{emir_id}/tamamla")
def is_emrini_tamamla(arac_id: int, emir_id: int, db: Oturum, uye: Uye):
    izin_kontrol(uye, "is_emri_tamamlama")
    arac = servis_araci(db, uye.servis_id, arac_id, kilitle=True)
    emir = servis_emri(db, uye.servis_id, arac_id, emir_id, kilitle=True)
    if uye.rol != "sahip" and emir.usta_id != uye.kullanici_id:
        raise HTTPException(403, "Bu kaydı atanan usta veya işletme sahibi tamamlayabilir.")
    if emir.durum == "iptal":
        raise HTTPException(409, "İptal edilen servis kaydı tamamlanamaz.")
    if emir.durum == "bekliyor":
        raise HTTPException(409, "Tamamlamadan önce iş emrini başlatın.")
    if emir.durum == "devam":
        emri_tamamla(db, arac, emir, uye.kullanici_id)
        denetle(db, uye.kullanici_id, "is_emri_tamamlandi", servis_id=uye.servis_id, arac_id=arac_id, is_emri_id=emir_id)
    kaydet(db)
    return {"id": emir_id, "durum": "tamamlandi"}


@router.post("/{servis_id}/araclar/{arac_id}/is-emirleri/{emir_id}/iptal")
def is_emrini_iptal(arac_id: int, emir_id: int, girdi: GerekceGirdi, db: Oturum, uye: IsletmeSahibi):
    arac = servis_araci(db, uye.servis_id, arac_id, kilitle=True)
    emir = servis_emri(db, uye.servis_id, arac_id, emir_id, kilitle=True)
    if emir.durum != "iptal":
        emir.durum = "iptal"
        denetle(db, uye.kullanici_id, "is_emri_iptal", servis_id=uye.servis_id,
                arac_id=arac_id, is_emri_id=emir_id, gerekce=girdi.gerekce)
        bildirimleri_degerlendir(db, arac)
    kaydet(db)
    return {"id": emir_id, "durum": "iptal"}


@router.post("/{servis_id}/araclar/{arac_id}/is-emirleri/{emir_id}/dosyalar", status_code=201)
async def is_emri_dosyasi(arac_id: int, emir_id: int, istek: Request, db: Oturum, uye: Uye):
    servis_araci(db, uye.servis_id, arac_id)
    emir = servis_emri(db, uye.servis_id, arac_id, emir_id)
    if uye.rol != "sahip" and emir.usta_id != uye.kullanici_id:
        raise HTTPException(403, "Bu kayda dosya ekleme yetkiniz yok.")
    veri, tur = await arac_gorseli.dosya_oku(istek, pdf_olabilir=True)
    if tur == "application/pdf":
        await run_in_threadpool(arac_gorseli.belgeyi_dogrula, veri)
        dosya_turu = "belge"
    else:
        _, veri = await run_in_threadpool(arac_gorseli.fotografi_dogrula, veri, tur)
        dosya_turu = "islem_fotografi"
    servis_araci(db, uye.servis_id, arac_id, kilitle=True)
    emir = servis_emri(db, uye.servis_id, arac_id, emir_id, kilitle=True)
    if emir.durum == "iptal":
        raise HTTPException(409, "İptal edilen kayda dosya eklenemez.")
    dosya = dosya_ekle(db, uye, veri, dosya_turu, arac_id=arac_id, is_emri_id=emir_id)
    yanit = {"id": dosya.id, "tur": dosya_turu}
    denetle(db, uye.kullanici_id, "is_emri_dosyasi_eklendi", servis_id=uye.servis_id,
            arac_id=arac_id, is_emri_id=emir_id, dosya_id=dosya.id)
    kaydet(db)
    return yanit


@router.get("/{servis_id}/dosyalar/{dosya_id}")
def dosya_getir(dosya_id: UUID, db: Oturum, uye: Uye):
    dosya = db.get(ServisDosyasi, str(dosya_id))
    if dosya is None or dosya.servis_id != uye.servis_id or dosya.arac_id is None:
        raise HTTPException(404, "Dosya bulunamadı.")
    servis_araci(db, uye.servis_id, dosya.arac_id)
    return dosyayi_sun(dosya)
