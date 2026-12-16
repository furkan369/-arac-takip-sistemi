from uuid import UUID

from fastapi import APIRouter, HTTPException, Query
from sqlalchemy import func, literal, select, union_all
from sqlalchemy.exc import IntegrityError

from sunucu.bagimliliklar.servis_erisim import Kullanici, Oturum, sahip_araci
from sunucu.modeller.arac import Araclar
from sunucu.modeller.bakim import Bakimlar
from sunucu.modeller.kullanici import Kullanicilar
from sunucu.modeller.servis import (
    BakimBildirimi, EslemeDaveti, ServisAraci, ServisDosyasi, ServisIsEmri,
    ServisIsletmesi, ServisUyesi,
)
from sunucu.semalar.servis_sema import EslemeGirdi, KmGirdi, SahiplikBitisGirdi, ServisIzniGirdi, YeniArac
from sunucu.servisler.servis_bakim import (
    aktif_donguler, arac_kilitle, bakim_planlari, bildirimleri_degerlendir, kilometre_yaz, son_olcum,
)
from sunucu.servisler.servis_platformu import (
    arac_yaniti, daveti_getir, denetle, dosyayi_sun, emirlere_ait_dosyalar,
    is_emri_yaniti, kaydet, son_fotograf,
)

router = APIRouter(prefix="/aracim", tags=["Araç sahibi"])


@router.get("/araclar")
def araclarim(db: Oturum, kullanici: Kullanici, atlama: int = Query(0, ge=0)):
    araclar = db.scalars(select(Araclar).where(
        Araclar.kullanici_id == kullanici.id, Araclar.silinmis_mi.is_(False),
    ).order_by(Araclar.plaka).offset(atlama).limit(30))
    return [arac_yaniti(arac) for arac in araclar]


@router.post("/araclar", status_code=201)
def bireysel_arac_ekle(girdi: YeniArac, db: Oturum, kullanici: Kullanici):
    mevcut = db.scalar(select(Araclar).where(Araclar.plaka == girdi.plaka))
    if mevcut is not None:
        raise HTTPException(
            409,
            "Bu plaka sistemde kayıtlı. Aracın servis geçmişine erişmek için servisin verdiği eşleştirme kodunu kullanın.",
        )
    arac = Araclar(
        **girdi.model_dump(exclude={"fotograf_id", "musteri_adi", "musteri_telefon"}),
        kullanici_id=kullanici.id,
    )
    db.add(arac)
    try:
        db.flush()
    except IntegrityError as hata:
        db.rollback()
        raise HTTPException(
            409,
            "Bu plaka veya şasi numarası sistemde kayıtlı. Eşleştirme koduyla aracınızı bağlayın.",
        ) from hata
    kilometre_yaz(db, arac, kullanici.id, girdi.km, "arac_sahibi")
    denetle(db, kullanici.id, "bireysel_arac_eklendi", arac_id=arac.id, plaka=arac.plaka)
    yanit = arac_yaniti(arac)
    kaydet(db)
    return yanit


@router.post("/araclar/{arac_id}/sahiplik-birak")
def arac_sahipligi_birak(arac_id: int, girdi: SahiplikBitisGirdi, db: Oturum, kullanici: Kullanici):
    arac = sahip_araci(db, kullanici.id, arac_id, kilitle=True)
    arac.kullanici_id = None
    denetle(
        db, kullanici.id, "arac_sahipligi_birakildi",
        arac_id=arac.id, neden=girdi.neden, aciklama=girdi.aciklama,
    )
    kaydet(db)
    return {"ayrildi": True, "arac_id": arac.id}


@router.post("/esle")
def arac_esle(girdi: EslemeGirdi, db: Oturum, kullanici: Kullanici):
    davet = daveti_getir(db, EslemeDaveti, girdi.kod)
    arac = arac_kilitle(db, davet.arac_id)
    bag = db.get(ServisAraci, (davet.servis_id, arac.id))
    uye = db.get(ServisUyesi, (davet.servis_id, davet.olusturan_id))
    if (arac.plaka != girdi.plaka or arac.kullanici_id is not None or bag is None or not bag.aktif or
            uye is None or not uye.aktif or not db.get(Kullanicilar, davet.olusturan_id).aktif_mi):
        raise HTTPException(404, "Geçerli bir plaka ve davet eşleşmesi bulunamadı.")
    arac.kullanici_id = kullanici.id
    davet.kullanildi = True
    denetle(db, kullanici.id, "sahip_eslendi", servis_id=davet.servis_id, arac_id=arac.id)
    bildirimleri_degerlendir(db, arac)
    yanit = arac_yaniti(arac)
    kaydet(db)
    return yanit


@router.get("/araclar/{arac_id}")
def arac_detayi(arac_id: int, db: Oturum, kullanici: Kullanici):
    arac = sahip_araci(db, kullanici.id, arac_id)
    olcum = son_olcum(db, arac.id)
    son_olcum_bilgisi = (
        {"kaynak": olcum.kaynak, "tarih": olcum.tarih, "duzeltildi": olcum.gerekce is not None}
        if olcum else {"kaynak": "eski_kayit", "tarih": None, "duzeltildi": False}
    )
    servisler = db.execute(
        select(ServisIsletmesi.id, ServisIsletmesi.ad).join(ServisAraci, ServisAraci.servis_id == ServisIsletmesi.id)
        .where(ServisAraci.arac_id == arac.id, ServisAraci.aktif.is_(True)).order_by(ServisIsletmesi.ad)
    )
    bakimlar = union_all(
        select(ServisIsEmri.tarih, ServisIsEmri.km).where(
            ServisIsEmri.arac_id == arac.id, ServisIsEmri.durum == "tamamlandi", ServisIsEmri.kategori == "Bakım",
        ),
        select(Bakimlar.tarih, Bakimlar.km).where(
            Bakimlar.arac_id == arac.id, Bakimlar.silinmis_mi.is_(False),
        ),
    ).subquery()
    son_bakim = db.execute(
        select(bakimlar).order_by(bakimlar.c.tarih.desc(), bakimlar.c.km.desc()).limit(1)
    ).mappings().first()
    return {**arac_yaniti(arac), "fotograf_id": son_fotograf(db, arac.id), "olcum": son_olcum_bilgisi,
            "son_bakim": dict(son_bakim) if son_bakim else None,
            "planlar": bakim_planlari(db, arac), "servis_izinleri": [dict(s._mapping) for s in servisler]}


@router.patch("/araclar/{arac_id}/kilometre")
def kilometre_guncelle(arac_id: int, girdi: KmGirdi, db: Oturum, kullanici: Kullanici):
    arac = sahip_araci(db, kullanici.id, arac_id, kilitle=True)
    if arac.km != girdi.km or son_olcum(db, arac.id) is None:
        kilometre_yaz(db, arac, kullanici.id, girdi.km, "arac_sahibi", gerekce=girdi.duzeltme_gerekcesi)
    bildirimleri_degerlendir(db, arac)
    yanit = arac_yaniti(arac)
    kaydet(db)
    return yanit


@router.post("/araclar/{arac_id}/servis-izinleri")
def servis_izni_ver(arac_id: int, girdi: ServisIzniGirdi, db: Oturum, kullanici: Kullanici):
    arac = sahip_araci(db, kullanici.id, arac_id, kilitle=True)
    servis = db.scalar(select(ServisIsletmesi).where(ServisIsletmesi.erisim_kodu == str(girdi.erisim_kodu)))
    if servis is None:
        raise HTTPException(404, "Bu kodla bir servis bulunamadı.")
    bag = db.get(ServisAraci, (servis.id, arac.id))
    if bag is None:
        db.add(ServisAraci(servis_id=servis.id, arac_id=arac.id))
    elif not bag.aktif:
        bag.aktif = True
    if bag is None or db.is_modified(bag):
        denetle(db, kullanici.id, "servis_izni_verildi", servis_id=servis.id, arac_id=arac.id)
    yanit = {"id": servis.id, "ad": servis.ad}
    kaydet(db)
    return yanit


@router.delete("/araclar/{arac_id}/servis-izinleri/{servis_id}")
def servis_iznini_kaldir(arac_id: int, servis_id: int, db: Oturum, kullanici: Kullanici):
    arac = sahip_araci(db, kullanici.id, arac_id, kilitle=True)
    bag = db.get(ServisAraci, (servis_id, arac.id), with_for_update=True)
    if bag is None or not bag.aktif:
        raise HTTPException(404, "Etkin servis izni bulunamadı.")
    bag.aktif = False
    denetle(db, kullanici.id, "servis_izni_kaldirildi", servis_id=servis_id, arac_id=arac.id)
    kaydet(db)
    return {"iptal": True}


@router.get("/araclar/{arac_id}/gecmis")
def bakim_gecmisi(arac_id: int, db: Oturum, kullanici: Kullanici, atlama: int = Query(0, ge=0)):
    sahip_araci(db, kullanici.id, arac_id)
    kayitlar = union_all(
        select(ServisIsEmri.id, ServisIsEmri.tarih, literal("servis").label("kaynak")).where(
            ServisIsEmri.arac_id == arac_id, ServisIsEmri.durum == "tamamlandi"),
        select(Bakimlar.id, Bakimlar.tarih, literal("bireysel").label("kaynak")).where(
            Bakimlar.arac_id == arac_id, Bakimlar.silinmis_mi.is_(False)),
    ).subquery()
    sayfa = db.execute(select(kayitlar).order_by(
        kayitlar.c.tarih.desc(), kayitlar.c.kaynak.desc(), kayitlar.c.id.desc(),
    ).offset(atlama).limit(30)).all()
    servis_ids = [s.id for s in sayfa if s.kaynak == "servis"]
    bireysel_ids = [s.id for s in sayfa if s.kaynak == "bireysel"]
    birlesik = {}
    if servis_ids:
        emirler = db.execute(select(ServisIsEmri, Kullanicilar.ad_soyad, ServisIsletmesi.ad)
            .join(Kullanicilar, Kullanicilar.id == ServisIsEmri.usta_id)
            .join(ServisIsletmesi, ServisIsletmesi.id == ServisIsEmri.servis_id)
            .where(ServisIsEmri.id.in_(servis_ids), ServisIsEmri.durum == "tamamlandi")).all()
        dosyalar = emirlere_ait_dosyalar(db, [emir for emir, _, _ in emirler])
        for emir, usta, servis in emirler:
            birlesik[("servis", emir.id)] = {"kaynak": "servis", **is_emri_yaniti(emir, usta, servis, dosyalar=dosyalar[emir.id])}
    if bireysel_ids:
        for bakim in db.scalars(select(Bakimlar).where(Bakimlar.id.in_(bireysel_ids), Bakimlar.silinmis_mi.is_(False))):
            birlesik[("bireysel", bakim.id)] = dict(
                id=bakim.id, kaynak="bireysel", tarih=bakim.tarih, km=bakim.km, kategori="Bireysel bakım",
                islemler=[bakim.bakim_turu], aciklama=bakim.aciklama, tutar=bakim.tutar,
                servis=bakim.servis_yeri, sonraki_bakim_km=bakim.sonraki_bakim_km,
                sonraki_bakim_tarih=bakim.sonraki_bakim_tarih, dosyalar=[],
            )
    return [birlesik[(s.kaynak, s.id)] for s in sayfa if (s.kaynak, s.id) in birlesik]


def bildirim_sorgusu(kullanici_id):
    sahibi_olunanlar = select(Araclar.id).where(
        Araclar.kullanici_id == kullanici_id, Araclar.silinmis_mi.is_(False),
    )
    aktif = aktif_donguler(arac_idleri=sahibi_olunanlar)
    return (
        select(BakimBildirimi).join(aktif, aktif.c.dongu_id == BakimBildirimi.dongu_id)
        .where(
            aktif.c.sira == 1, BakimBildirimi.kullanici_id == kullanici_id,
        )
    )


@router.get("/bildirimler")
def bildirimler(db: Oturum, kullanici: Kullanici, atlama: int = Query(0, ge=0)):
    sorgu = bildirim_sorgusu(kullanici.id).order_by(BakimBildirimi.id.desc()).offset(atlama).limit(30)
    return [
        dict(id=b.id, seviye=b.seviye, mesaj=b.mesaj, okundu=b.okundu, tarih=b.olusturulma.isoformat() + "Z")
        for b in db.scalars(sorgu)
    ]


@router.get("/bildirimler/okunmamis")
def okunmamis_bildirimler(db: Oturum, kullanici: Kullanici):
    sorgu = bildirim_sorgusu(kullanici.id).where(BakimBildirimi.okundu.is_(False))
    return {"sayi": db.scalar(select(func.count()).select_from(sorgu.subquery()))}


@router.patch("/bildirimler/{bildirim_id}/okundu")
def bildirimi_oku(bildirim_id: int, db: Oturum, kullanici: Kullanici):
    kayit = db.scalar(bildirim_sorgusu(kullanici.id).where(BakimBildirimi.id == bildirim_id))
    if kayit is None:
        raise HTTPException(404, "Bildirim bulunamadı.")
    kayit.okundu = True
    kaydet(db)
    return {"okundu": True}


@router.get("/dosyalar/{dosya_id}")
def dosya_getir(dosya_id: UUID, db: Oturum, kullanici: Kullanici):
    dosya = db.get(ServisDosyasi, str(dosya_id))
    if dosya is None or dosya.arac_id is None:
        raise HTTPException(404, "Dosya bulunamadı.")
    sahip_araci(db, kullanici.id, dosya.arac_id)
    if dosya.is_emri_id is not None:
        emir = db.get(ServisIsEmri, dosya.is_emri_id)
        if emir is None or emir.durum != "tamamlandi":
            raise HTTPException(404, "Dosya bulunamadı.")
    return dosyayi_sun(dosya)
