"""Kullanıcıya ait fiş taslağı ile onaylanmış yakıt kaydını ilişkilendirir."""
from datetime import timedelta
from hashlib import sha256
from uuid import uuid4

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from starlette.concurrency import run_in_threadpool

from sunucu.modeller.arac import Araclar
from sunucu.modeller.servis import utc_simdi
from sunucu.modeller.yakit_takibi import YakitFisi, Yakit_Takibi
from sunucu.semalar.servis_sema import bugun, plaka_anahtari
from sunucu.semalar.yakit_sema import YakitOlustur
from sunucu.servisler import arac_gorseli, yakit_fisi_ocr, yakit_servisi
from sunucu.servisler.servis_bakim import arac_kilitle, bildirimleri_degerlendir, kilometre_yaz, son_olcum
from sunucu.servisler.yakit_fisi_ayristir import duzlestir, tutar_farki_var

TASLAK_OMRU = timedelta(hours=24)
OCR_SURUMU = 3


def taslak_sorgusu(kullanici_id):
    return select(YakitFisi).where(YakitFisi.kullanici_id == kullanici_id)


def taslak_guncel(fis, simdi, db=None):
    if fis.yakit_id is not None:
        if db is not None:
            kayit = db.get(Yakit_Takibi, fis.yakit_id)
            if not kayit or kayit.silinmis_mi:
                return False
        return True
    return (
        fis.olusturulma >= simdi - TASLAK_OMRU and fis.alanlar.get("ocr_surumu") == OCR_SURUMU
    )


def taslak_yaniti(db, fis):
    plaka = fis.alanlar.get("alanlar", {}).get("plaka")
    arac_id = db.scalar(select(Araclar.id).where(
        Araclar.kullanici_id == fis.kullanici_id, Araclar.silinmis_mi.is_(False), Araclar.plaka == plaka,
    )) if plaka else None
    kayit = db.get(Yakit_Takibi, fis.yakit_id) if fis.yakit_id else None
    mukerrer = None
    if kayit and not kayit.silinmis_mi:
        arac = db.get(Araclar, kayit.arac_id)
        erisim = arac and not arac.silinmis_mi and arac.kullanici_id == fis.kullanici_id
        mukerrer = {"mesaj": "Bu fotoğraf daha önce bir yakıt kaydıyla kullanılmış.",
                    "arac_id": kayit.arac_id if erisim else None,
                    "yakit_id": kayit.id if erisim else None}
    return {**fis.alanlar, "fis_id": fis.id, "onerilen_arac_id": arac_id, "mukerrer": mukerrer}


async def fis_tara(db, kullanici_id, veri, tur):
    gorsel, jpg = await run_in_threadpool(arac_gorseli.fotografi_dogrula, veri, tur)
    ozet = sha256(jpg).hexdigest()
    sorgu = taslak_sorgusu(kullanici_id).where(YakitFisi.dosya_hash == ozet)
    mevcut = await run_in_threadpool(db.scalar, sorgu)
    if mevcut and await run_in_threadpool(taslak_guncel, mevcut, utc_simdi(), db):
        return await run_in_threadpool(taslak_yaniti, db, mevcut)
    # OCR çalışırken veritabanı bağlantısını tutma.
    await run_in_threadpool(db.rollback)
    sonuc = await run_in_threadpool(yakit_fisi_ocr.belgeyi_oku, gorsel)
    sonuc = {**sonuc, "ocr_surumu": OCR_SURUMU}
    return await run_in_threadpool(taslagi_yaz, db, sorgu, kullanici_id, ozet, jpg, sonuc)


def taslagi_yaz(db, sorgu, kullanici_id, ozet, jpg, sonuc):
    mevcut = db.scalar(sorgu.with_for_update())
    simdi = utc_simdi()
    if mevcut and taslak_guncel(mevcut, simdi, db):
        return taslak_yaniti(db, mevcut)
    if mevcut:
        mevcut.yakit_id = None
        mevcut.onaylanma = None
        mevcut.alanlar = sonuc
        mevcut.fotograf = jpg
        mevcut.olusturulma = simdi
    else:
        mevcut = YakitFisi(id=str(uuid4()), kullanici_id=kullanici_id, dosya_hash=ozet,
                           alanlar=sonuc, fotograf=jpg, olusturulma=simdi)
        db.add(mevcut)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        bulunan = db.scalar(sorgu)
        if bulunan is None:
            raise
        mevcut = bulunan
    return taslak_yaniti(db, mevcut)


def ayni_aracta_benzer(db, girdi):
    if not girdi.istasyon:
        return None
    yakit = Yakit_Takibi
    adaylar = db.execute(select(yakit, YakitFisi.alanlar)
                         .outerjoin(YakitFisi, YakitFisi.yakit_id == yakit.id)
                         .where(yakit.arac_id == girdi.arac_id, yakit.tarih == girdi.tarih,
                                yakit.silinmis_mi.is_(False))).all()
    for kayit, meta in adaylar:
        if duzlestir(kayit.istasyon or "").strip() != duzlestir(girdi.istasyon).strip():
            continue
        meta = meta or {}
        numara = girdi.fis_no and meta.get("fis_no")
        if numara and girdi.fis_no != meta["fis_no"]:
            continue
        ayni_saat = girdi.saat and girdi.saat.isoformat() == meta.get("saat")
        ayni_degerler = (kayit.toplam_tutar, kayit.litre, kayit.fiyat) == (girdi.toplam_tutar, girdi.litre, girdi.fiyat)
        if numara or (ayni_degerler and (ayni_saat or girdi.km == kayit.km)):
            return {"yakit_id": kayit.id, "arac_id": kayit.arac_id}
    return None


def km_tutarsiz(db, girdi, arac):
    yakit = Yakit_Takibi
    kayitlar = db.execute(select(yakit.tarih, yakit.km, YakitFisi.alanlar)
                          .outerjoin(YakitFisi, YakitFisi.yakit_id == yakit.id)
                          .where(yakit.arac_id == arac.id, yakit.silinmis_mi.is_(False))
                          .order_by(yakit.tarih, yakit.km, yakit.id)).all()
    onceki, sonraki = [], []
    for tarih, km, meta in kayitlar:
        if tarih == girdi.tarih:
            saat = (meta or {}).get("saat")
            if saat and girdi.saat:
                if saat < girdi.saat.isoformat():
                    onceki.append((tarih, km))
                elif saat > girdi.saat.isoformat():
                    sonraki.append((tarih, km))
        elif tarih < girdi.tarih:
            onceki.append((tarih, km))
        else:
            sonraki.append((tarih, km))
    onceki_sinir = max(onceki)[1] if onceki else None
    sonraki_sinir = min(sonraki)[1] if sonraki else None
    return ((onceki_sinir is not None and girdi.km < onceki_sinir)
            or (sonraki_sinir is not None and girdi.km > sonraki_sinir)
            or (girdi.tarih == bugun() and arac.km is not None and girdi.km < arac.km))


def fis_onayla(db, kullanici_id, fis_id, girdi):
    fis = db.scalar(taslak_sorgusu(kullanici_id).where(YakitFisi.id == str(fis_id)).with_for_update())
    if fis is None:
        raise HTTPException(404, "Fiş taslağı bulunamadı. Fişi yeniden tarayın.")
    if fis.yakit_id:
        kayit = db.get(Yakit_Takibi, fis.yakit_id)
        sahip = db.get(Araclar, kayit.arac_id)
        if kayit.silinmis_mi or not sahip or sahip.silinmis_mi or sahip.kullanici_id != kullanici_id:
            raise HTTPException(409, "Bu fiş daha önce kaydedildi.")
        return {"id": kayit.id, "arac_id": kayit.arac_id, "tekrar": True}
    if fis.olusturulma < utc_simdi() - TASLAK_OMRU:
        raise HTTPException(410, "Fiş taslağının süresi doldu. Fişi yeniden tarayın.")
    arac = arac_kilitle(db, girdi.arac_id)
    if arac.kullanici_id != kullanici_id:
        raise HTTPException(403, "Bu araca fiş kaydetme yetkiniz yok.")
    if girdi.tarih > bugun():
        raise HTTPException(422, "İşlem tarihi gelecekte olamaz.")
    if tutar_farki_var(girdi.litre, girdi.fiyat, girdi.toplam_tutar) and not girdi.tutar_farkini_onayla:
        raise HTTPException(409, {"kod": "tutar_farki", "mesaj": "Litre × birim fiyat ile tutar farklı. Fişteki gerçek yakıt tutarını doğrulayın."})

    olcum = son_olcum(db, arac.id)
    if girdi.km_kaynagi == "arac_kaydi" and (not olcum or olcum.tarih != girdi.tarih or olcum.km != girdi.km):
        raise HTTPException(409, {"kod": "km_kaynagi", "mesaj": "Araçta işlem tarihiyle eşleşen bir kilometre ölçümü yok. Fişin kilometresini girin."})
    if km_tutarsiz(db, girdi, arac) and not girdi.km_duzeltme_gerekcesi:
        raise HTTPException(409, {"kod": "km_tutarsiz", "mesaj": "Kilometre önceki veya sonraki kayıtla uyumsuz. Değeri kontrol edin; sayaç değiştiyse gerekçesini girin."})
    benzer = ayni_aracta_benzer(db, girdi)
    if benzer and not girdi.benzer_kaydi_onayla:
        raise HTTPException(409, {"kod": "benzer_fis", "mesaj": "Bu yakıt fişi daha önce kaydedilmiş olabilir.", **benzer})

    ana_alanlar = YakitOlustur.model_fields.keys()
    kayit = yakit_servisi.yakit_kaydi_ekle(db, YakitOlustur(**girdi.model_dump(include=ana_alanlar)))
    fis.yakit_id = kayit.id
    fis.onaylanma = utc_simdi()
    okunan = fis.alanlar.get("alanlar", {})
    fis.alanlar = {
        "durum": fis.alanlar.get("durum"), "guven": fis.alanlar.get("guven", {}),
        "urun_adi": okunan.get("urun_adi"), "onaylanan_urun": girdi.urun_adi,
        "fis_no": girdi.fis_no, "saat": girdi.saat.isoformat() if girdi.saat else None,
        "km_kaynagi": girdi.km_kaynagi, "km_duzeltme_gerekcesi": girdi.km_duzeltme_gerekcesi,
        "fis_plakasi": girdi.fis_plakasi if plaka_anahtari(arac.plaka) == girdi.fis_plakasi else None,
    }
    if not girdi.fotografi_sakla:
        fis.fotograf = None
    simdiki_olcum = girdi.tarih == bugun() and (not olcum or olcum.tarih <= girdi.tarih)
    if simdiki_olcum and not girdi.km_duzeltme_gerekcesi and (arac.km is None or girdi.km > arac.km):
        kilometre_yaz(db, arac, kullanici_id, girdi.km, "arac_sahibi")
        bildirimleri_degerlendir(db, arac)
    db.flush()
    yakit_servisi.tuketimleri_yenile(db, arac.id)
    db.commit()
    return {"id": kayit.id, "arac_id": kayit.arac_id, "tekrar": False}
