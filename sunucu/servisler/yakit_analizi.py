"""Tam depo ölçümleri ve son iki doluma dayalı yakıt tahmini."""
from decimal import Decimal

from sqlalchemy import select

from sunucu.modeller.yakit_takibi import YakitFisi, Yakit_Takibi
from sunucu.semalar.servis_sema import bugun


def yakit_turu(kayit):
    tur = kayit.yakit_turu.casefold().split()
    ilk = tur[0] if tur else ""
    return "motorin" if ilk in {"dizel", "motorin", "diesel"} else ilk


def araligi_ozetle(baslangic, bitis, mesafe, litre, tutar):
    return dict(
        yakit_id=bitis.id, baslangic=baslangic.tarih, bitis=bitis.tarih, mesafe=mesafe,
        litre=litre, tutar=tutar, tuketim=litre * 100 / mesafe,
        km_maliyeti=tutar / mesafe, yuz_km_maliyeti=tutar * 100 / mesafe,
    )


def araliklar_hesapla(kayitlar, fisler):
    sinir = None
    sonuc = []
    litre = tutar = Decimal(0)
    sorun = False
    onceki_km = 0

    for kayit in kayitlar:
        if kayit.km is None or kayit.tam_depo is None:
            sinir = None
            continue
        if yakit_turu(kayit) not in {"motorin", "benzin", "lpg"}:
            sinir = None
            continue
        if fisler.get(kayit.id, {}).get("km_duzeltme_gerekcesi"):
            sinir = None  # Sayaç değişiminden geçen aralık hesaplanamaz.
        elif sinir and (kayit.km <= sinir.km or kayit.km < onceki_km):
            sorun = True
            sinir = None
        if sinir and yakit_turu(kayit) != yakit_turu(sinir):
            sinir = None
        if sinir:
            litre += kayit.litre
            tutar += kayit.toplam_tutar
            if kayit.tam_depo:
                mesafe = kayit.km - sinir.km
                sonuc.append(araligi_ozetle(sinir, kayit, mesafe, litre, tutar))
        if kayit.tam_depo:
            sinir = kayit
            litre = tutar = Decimal(0)
        onceki_km = kayit.km
    return sonuc, sorun


def sirali_dolumlar(db, arac_id):
    yakit = Yakit_Takibi
    kayitlar = db.scalars(select(yakit).where(yakit.arac_id == arac_id, yakit.silinmis_mi.is_(False))
                        .order_by(yakit.tarih, yakit.km, yakit.id)).all()
    fisler = dict(db.execute(select(YakitFisi.yakit_id, YakitFisi.alanlar)
                           .join(yakit, yakit.id == YakitFisi.yakit_id)
                           .where(yakit.arac_id == arac_id, yakit.silinmis_mi.is_(False))).all())
    def sira(kayit):
        saat = fisler.get(kayit.id, {}).get("saat")
        return kayit.tarih, saat or "", kayit.km, kayit.id
    # Bir gündeki tüm işlemlerin saati varsa saat bilgisini önceliklendir.
    saat_eksik = {k.tarih for k in kayitlar if not fisler.get(k.id, {}).get("saat")}
    kayitlar.sort(key=lambda k: (k.tarih, "", k.km, k.id) if k.tarih in saat_eksik else sira(k))
    return kayitlar, fisler


def analiz_verisi(db, arac_id):
    kayitlar, fisler = sirali_dolumlar(db, arac_id)
    araliklar, sorun = araliklar_hesapla(kayitlar, fisler)
    return kayitlar, araliklar, sorun


def son_iki_dolum(kayitlar, fisler):
    if len(kayitlar) < 2:
        return None
    onceki, son = kayitlar[-2:]
    km_farki = None
    if son.km is not None and onceki.km is not None and son.km >= onceki.km:
        if not fisler.get(son.id, {}).get("km_duzeltme_gerekcesi"):
            km_farki = son.km - onceki.km
    tahmin = None
    tur = yakit_turu(son)
    if (km_farki and not (onceki.tam_depo and son.tam_depo) and tur in {"motorin", "benzin", "lpg"}
            and tur == yakit_turu(onceki) and son.litre > 0 and son.toplam_tutar >= 0):
        # İlk dolumun kilometresi aralığı açar. Aralık içinde alınan yakıt son dolumdur.
        tahmin = araligi_ozetle(onceki, son, km_farki, son.litre, son.toplam_tutar)
    return dict(
        kayitlar=[dict(id=k.id, tarih=k.tarih, litre=k.litre, fiyat=k.fiyat, tutar=k.toplam_tutar,
                       tam_depo=k.tam_depo) for k in (onceki, son)],
        km_farki=km_farki, toplam_litre=onceki.litre + son.litre,
        toplam_tutar=onceki.toplam_tutar + son.toplam_tutar, tahmin=tahmin,
    )


def yuzde(son, onceki, alan):
    taban = onceki[alan]
    return (son[alan] - taban) / taban * 100 if taban else None


def yakit_ozeti(db, arac_id):
    kayitlar, fisler = sirali_dolumlar(db, arac_id)
    araliklar, sorun = araliklar_hesapla(kayitlar, fisler)
    son = araliklar[-1] if araliklar else None
    onceki = araliklar[-2] if len(araliklar) > 1 else None
    degisim = yuzde(son, onceki, "tuketim") if onceki else None
    maliyet_degisim = yuzde(son, onceki, "km_maliyeti") if onceki else None
    bugun_ = bugun()
    aylik = sum((k.toplam_tutar for k in kayitlar if k.tarih.year == bugun_.year and k.tarih.month == bugun_.month),
                Decimal(0))
    return dict(aylik_harcama=aylik, kayit_sayisi=len(kayitlar), gecerli_aralik_sayisi=len(araliklar),
                son_aralik=son, onceki_aralik=onceki, tuketim_degisim=degisim, maliyet_degisim=maliyet_degisim,
                km_tutarsiz=sorun, son_iki_dolum=son_iki_dolum(kayitlar, fisler))
