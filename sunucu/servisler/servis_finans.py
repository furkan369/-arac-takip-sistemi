"""Servis işletmesi finansal hesaplamaları, müşteri yönetimi, aylık raporlar ve Excel dışa aktarma."""
from calendar import monthrange
from collections import defaultdict
from datetime import date, datetime, timedelta
from decimal import Decimal
from io import BytesIO

from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from sqlalchemy import and_, func, or_, select

from sunucu.bagimliliklar.servis_erisim import servis_arac_sorgusu
from sunucu.modeller.arac import Araclar
from sunucu.modeller.kullanici import Kullanicilar
from sunucu.modeller.servis import (
    ServisAraci,
    ServisIsEmri,
    ServisIsKalemi,
    ServisMusterisi,
    ServisTahsilati,
    utc_simdi,
)
from sunucu.semalar.servis_sema import bugun

AY_ADLARI_KISA = ("", "Oca", "Şub", "Mar", "Nis", "May", "Haz", "Tem", "Ağu", "Eyl", "Eki", "Kas", "Ara")
AY_ADLARI_TAM = (
    "", "Ocak", "Şubat", "Mart", "Nisan", "Mayıs", "Haziran",
    "Temmuz", "Ağustos", "Eylül", "Ekim", "Kasım", "Aralık",
)
GUN_ADLARI = ("Pazartesi", "Salı", "Çarşamba", "Perşembe", "Cuma", "Cumartesi", "Pazar")


def tarih_etiketi_tr(d: date) -> str:
    return f"{d.day} {AY_ADLARI_TAM[d.month]} {d.year}, {GUN_ADLARI[d.weekday()]}"


def kisa_tarih_tr(d: date | None) -> str | None:
    if not d:
        return None
    return f"{d.day:02d} {AY_ADLARI_KISA[d.month]} {d.year}"


def ay_araligi(yil_ay: str | None = None) -> tuple[date, date, str, str]:
    simdiki = bugun()
    if yil_ay:
        try:
            yil_s, ay_s = yil_ay.split("-")
            yil, ay = int(yil_s), int(ay_s)
            bas = date(yil, ay, 1)
        except Exception:
            bas = date(simdiki.year, simdiki.month, 1)
    else:
        bas = date(simdiki.year, simdiki.month, 1)
    son_gun = monthrange(bas.year, bas.month)[1]
    bit = date(bas.year, bas.month, son_gun)
    etiket = f"{AY_ADLARI_TAM[bas.month]} {bas.year}"
    kod = f"{bas.year:04d}-{bas.month:02d}"
    return bas, bit, etiket, kod


def onceki_ay_basi(d: date) -> date:
    if d.month == 1:
        return date(d.year - 1, 12, 1)
    return date(d.year, d.month - 1, 1)


def musteri_kaydet_veya_getir(db, servis_id: int, ad_soyad: str, telefon: str | None = None) -> ServisMusterisi:
    temiz_ad = (ad_soyad or "").strip()
    temiz_tel = (telefon or "").strip() or None
    musteri = None
    if temiz_tel:
        musteri = db.scalar(
            select(ServisMusterisi).where(
                ServisMusterisi.servis_id == servis_id,
                ServisMusterisi.telefon == temiz_tel,
            )
        )
    if musteri is None and temiz_ad:
        musteri = db.scalar(
            select(ServisMusterisi).where(
                ServisMusterisi.servis_id == servis_id,
                ServisMusterisi.ad_soyad == temiz_ad,
            )
        )
    if musteri is None:
        musteri = ServisMusterisi(servis_id=servis_id, ad_soyad=temiz_ad, telefon=temiz_tel)
        db.add(musteri)
        db.flush()
    else:
        if temiz_ad and musteri.ad_soyad != temiz_ad:
            musteri.ad_soyad = temiz_ad
        if temiz_tel and musteri.telefon != temiz_tel:
            musteri.telefon = temiz_tel
    return musteri


def emir_finansi(emir: ServisIsEmri, kalemler: list[ServisIsKalemi], tahsilatlar: list[ServisTahsilati]) -> dict:
    """
    Tek bir iş emrinin satış, alış maliyeti, işçilik, brüt kâr, tahsilat ve kalan alacak değerlerini hesaplar.
    Maliyeti girilmemiş eski kayıtlarda sahte kâr üretmez (maliyet_eksik=True, brut_kar=None).
    """
    if kalemler:
        satis = Decimal("0.00")
        alis = Decimal("0.00")
        iscilik = Decimal("0.00")
        maliyet_eksik = False
        kalem_listesi = []
        for k in sorted(kalemler, key=lambda x: (x.sira, x.id or 0)):
            miktar = Decimal(str(k.miktar if k.miktar is not None else 1))
            birim = Decimal(str(k.birim_fiyat if k.birim_fiyat is not None else 0))
            isc = Decimal(str(k.iscilik if k.iscilik is not None else 0))
            kalem_satis = round(miktar * birim + isc, 2)
            satis += kalem_satis
            iscilik += isc
            if k.maliyet is None:
                maliyet_eksik = True
                kalem_alis = None
            else:
                kalem_alis = round(miktar * Decimal(str(k.maliyet)), 2)
                alis += kalem_alis
            kalem_listesi.append({
                "id": k.id,
                "sira": k.sira,
                "ad": k.ad,
                "aciklama": k.aciklama,
                "miktar": float(miktar),
                "birim_fiyat": float(birim),
                "maliyet": float(k.maliyet) if k.maliyet is not None else None,
                "iscilik": float(isc),
                "toplam": float(kalem_satis),
            })
        satis = round(satis, 2)
        iscilik = round(iscilik, 2)
        alis = round(alis, 2)
        islem_maliyeti = None if maliyet_eksik else round(alis + iscilik, 2)
        brut_kar = None if maliyet_eksik else round(satis - islem_maliyeti, 2)
    else:
        satis = round(Decimal(str(emir.tutar or 0)), 2)
        alis = None
        iscilik = Decimal("0.00")
        maliyet_eksik = True
        islem_maliyeti = None
        brut_kar = None
        kalem_listesi = []

    gecerli_tahsilatlar = [t for t in tahsilatlar if not t.iptal]
    tahsilat = round(
        sum((Decimal(str(t.tutar)) for t in gecerli_tahsilatlar), Decimal("0.00")),
        2,
    )
    son_odeme_yontemi = gecerli_tahsilatlar[-1].yontem if gecerli_tahsilatlar else None

    if emir.durum == "iptal":
        kalan = Decimal("0.00")
    else:
        kalan = max(Decimal("0.00"), round(satis - tahsilat, 2))

    return {
        "satis": float(satis),
        "alis": float(alis) if alis is not None else None,
        "iscilik": float(iscilik),
        "islem_maliyeti": float(islem_maliyeti) if islem_maliyeti is not None else None,
        "maliyet_eksik": maliyet_eksik,
        "brut_kar": float(brut_kar) if brut_kar is not None else None,
        "tahsilat": float(tahsilat),
        "kalan_alacak": float(kalan),
        "odeme_yontemi": son_odeme_yontemi,
        "kalemler": kalem_listesi,
    }


def emirlere_ait_finans_haritasi(db, emirler: list[ServisIsEmri]) -> dict[int, dict]:
    if not emirler:
        return {}
    emir_idleri = [e.id for e in emirler]
    kalem_haritasi = defaultdict(list)
    for k in db.scalars(
        select(ServisIsKalemi).where(ServisIsKalemi.is_emri_id.in_(emir_idleri)).order_by(ServisIsKalemi.sira, ServisIsKalemi.id)
    ):
        kalem_haritasi[k.is_emri_id].append(k)

    tahsilat_haritasi = defaultdict(list)
    for t in db.scalars(
        select(ServisTahsilati).where(ServisTahsilati.is_emri_id.in_(emir_idleri)).order_by(ServisTahsilati.id)
    ):
        tahsilat_haritasi[t.is_emri_id].append(t)

    return {
        e.id: emir_finansi(e, kalem_haritasi[e.id], tahsilat_haritasi[e.id])
        for e in emirler
    }


def islem_grubu_belirle(ad_veya_islemler: list[str]) -> str:
    metin = " ".join(ad_veya_islemler).lower()
    if "periyodik" in metin or "genel kontrol" in metin or "bakım" in metin and "fren" not in metin and "triger" not in metin:
        return "Periyodik Bakım"
    if "fren" in metin or "balata" in metin or "disk" in metin or "hidrolik" in metin:
        return "Fren Sistemi"
    if "yağ" in metin or "yag" in metin or "filtre" in metin:
        return "Yağ & Filtre"
    if "triger" in metin or "motor" in metin or "devirdaim" in metin or "arıza" in metin or "kavrama" in metin or "şanzıman" in metin:
        return "Motor Onarımı"
    return "Diğer İşlemler"


def emir_tamamlanma_tarihi(emir: ServisIsEmri) -> date:
    if emir.tamamlanma:
        if isinstance(emir.tamamlanma, datetime):
            return emir.tamamlanma.date()
        return emir.tamamlanma
    return emir.tarih


def donem_ozeti_hesapla(db, servis_id: int, baslangic: date, bitis: date) -> dict:
    aktif_arac_idleri = select(Araclar.id).join(
        ServisAraci, ServisAraci.arac_id == Araclar.id
    ).where(
        ServisAraci.servis_id == servis_id,
        ServisAraci.aktif.is_(True),
        Araclar.silinmis_mi.is_(False),
    )

    emirler = db.scalars(
        select(ServisIsEmri).where(
            ServisIsEmri.servis_id == servis_id,
            ServisIsEmri.arac_id.in_(aktif_arac_idleri),
            ServisIsEmri.durum != "iptal",
            ServisIsEmri.tarih >= baslangic,
            ServisIsEmri.tarih <= bitis,
        )
    ).all()

    finans_haritasi = emirlere_ait_finans_haritasi(db, emirler)

    islem_goren_araclar = {e.arac_id for e in emirler}
    tamamlananlar = [e for e in emirler if e.durum == "tamamlandi"]

    toplam_ciro = Decimal("0.00")
    toplam_maliyet = Decimal("0.00")
    brut_kar = Decimal("0.00")
    maliyeti_eksik_sayisi = 0

    for e in tamamlananlar:
        f = finans_haritasi[e.id]
        toplam_ciro += Decimal(str(f["satis"]))
        if f["maliyet_eksik"] or f["islem_maliyeti"] is None:
            maliyeti_eksik_sayisi += 1
        else:
            toplam_maliyet += Decimal(str(f["islem_maliyeti"]))
            brut_kar += Decimal(str(f["brut_kar"]))

    # Dönem içinde gerçekten alınan tahsilatlar (iptal edilmemiş iş emirlerine ait)
    tahsilat_toplami = db.scalar(
        select(func.coalesce(func.sum(ServisTahsilati.tutar), 0))
        .join(ServisIsEmri, ServisIsEmri.id == ServisTahsilati.is_emri_id)
        .where(
            ServisTahsilati.servis_id == servis_id,
            ServisTahsilati.iptal.is_(False),
            ServisIsEmri.durum != "iptal",
            ServisIsEmri.arac_id.in_(aktif_arac_idleri),
            ServisTahsilati.tarih >= baslangic,
            ServisTahsilati.tarih <= bitis,
        )
    ) or 0

    return {
        "islem_goren_arac": len(islem_goren_araclar),
        "tamamlanan_islem": len(tamamlananlar),
        "toplam_islem": len(emirler),
        "toplam_ciro": float(round(toplam_ciro, 2)),
        "toplam_islem_maliyeti": float(round(toplam_maliyet, 2)),
        "tahsil_edilen_tutar": float(round(Decimal(str(tahsilat_toplami)), 2)),
        "brut_kar": float(round(brut_kar, 2)),
        "maliyeti_eksik_sayisi": maliyeti_eksik_sayisi,
    }


def gunluk_hasilat_serisi(db, servis_id: int, bitis: date | None = None, gun_sayisi: int = 30) -> list[dict]:
    son_gun = bitis or bugun()
    ilk_gun = son_gun - timedelta(days=gun_sayisi - 1)
    aktif_arac_idleri = select(Araclar.id).join(
        ServisAraci, ServisAraci.arac_id == Araclar.id
    ).where(
        ServisAraci.servis_id == servis_id,
        ServisAraci.aktif.is_(True),
        Araclar.silinmis_mi.is_(False),
    )
    satirlar = db.execute(
        select(ServisTahsilati.tarih, func.coalesce(func.sum(ServisTahsilati.tutar), 0))
        .join(ServisIsEmri, ServisIsEmri.id == ServisTahsilati.is_emri_id)
        .where(
            ServisTahsilati.servis_id == servis_id,
            ServisTahsilati.iptal.is_(False),
            ServisIsEmri.durum != "iptal",
            ServisIsEmri.arac_id.in_(aktif_arac_idleri),
            ServisTahsilati.tarih >= ilk_gun,
            ServisTahsilati.tarih <= son_gun,
        )
        .group_by(ServisTahsilati.tarih)
    ).all()
    harita = {tarih: float(round(Decimal(str(tutar)), 2)) for tarih, tutar in satirlar}
    sonuc = []
    for i in range(gun_sayisi):
        g = ilk_gun + timedelta(days=i)
        sonuc.append({
            "tarih": g.isoformat(),
            "etiket": f"{g.day} {AY_ADLARI_KISA[g.month]}",
            "tutar": harita.get(g, 0.0),
        })
    return sonuc


def aylik_trend_serisi(db, servis_id: int, referans_ay_basi: date, ay_sayisi: int = 6) -> list[dict]:
    aylar = []
    gecerli = date(referans_ay_basi.year, referans_ay_basi.month, 1)
    for _ in range(ay_sayisi):
        aylar.append(gecerli)
        gecerli = onceki_ay_basi(gecerli)
    aylar.reverse()

    seri = []
    for bas in aylar:
        son_gun = monthrange(bas.year, bas.month)[1]
        bit = date(bas.year, bas.month, son_gun)
        ozet = donem_ozeti_hesapla(db, servis_id, bas, bit)
        seri.append({
            "yil_ay": f"{bas.year:04d}-{bas.month:02d}",
            "etiket": f"{AY_ADLARI_KISA[bas.month]} {bas.year}",
            "ciro": ozet["toplam_ciro"],
            "maliyet": ozet["toplam_islem_maliyeti"],
        })
    return seri


def islem_dagilimi_hesapla(db, servis_id: int, baslangic: date, bitis: date) -> list[dict]:
    aktif_arac_idleri = select(Araclar.id).join(
        ServisAraci, ServisAraci.arac_id == Araclar.id
    ).where(
        ServisAraci.servis_id == servis_id,
        ServisAraci.aktif.is_(True),
        Araclar.silinmis_mi.is_(False),
    )
    emirler = db.scalars(
        select(ServisIsEmri).where(
            ServisIsEmri.servis_id == servis_id,
            ServisIsEmri.arac_id.in_(aktif_arac_idleri),
            ServisIsEmri.durum == "tamamlandi",
            ServisIsEmri.tarih >= baslangic,
            ServisIsEmri.tarih <= bitis,
        )
    ).all()
    gruplar = ["Periyodik Bakım", "Fren Sistemi", "Yağ & Filtre", "Motor Onarımı", "Diğer İşlemler"]
    sayac = {g: 0 for g in gruplar}
    for e in emirler:
        g = islem_grubu_belirle(e.islemler or [e.kategori])
        sayac[g] = sayac.get(g, 0) + 1
    toplam = sum(sayac.values())
    return [
        {
            "grup": g,
            "adet": sayac[g],
            "oran": round(sayac[g] * 100 / toplam, 1) if toplam else 0.0,
        }
        for g in gruplar
    ]


def excel_musteri_araclari_uret(kayitlar: list[dict], isletme_adi: str) -> bytes:
    wb = Workbook()
    ws = wb.active
    ws.title = "Müşteri Araçları"
    baslik_font = Font(bold=True, color="FFFFFF")
    baslik_fill = PatternFill("solid", fgColor="5B2BD6")

    sutunlar = ["Müşteri Adı", "Telefon", "Marka", "Model", "Yıl", "Plaka", "Son İşlem Tarihi", "Toplam Servis Tutarı (₺)", "Durum"]
    ws.append([f"{isletme_adi} – Müşteri Araçları Listesi"])
    ws.append(sutunlar)
    for col_idx in range(1, len(sutunlar) + 1):
        hucre = ws.cell(row=2, column=col_idx)
        hucre.font = baslik_font
        hucre.fill = baslik_fill
        hucre.alignment = Alignment(horizontal="center")

    for k in kayitlar:
        ws.append([
            k.get("musteri_adi") or "Belirtilmemiş",
            k.get("musteri_telefon") or "—",
            k.get("marka"),
            k.get("model"),
            k.get("yil"),
            k.get("plaka"),
            k.get("son_islem_tarihi") or "—",
            k.get("toplam_servis_tutari", 0),
            k.get("durum_etiketi") or k.get("durum"),
        ])

    cikti = BytesIO()
    wb.save(cikti)
    return cikti.getvalue()


def excel_servis_gecmisi_uret(kayitlar: list[dict], ozet: dict, ay_etiketi: str, isletme_adi: str) -> bytes:
    wb = Workbook()
    ws = wb.active
    ws.title = "Servis Geçmişi"
    baslik_font = Font(bold=True, color="FFFFFF")
    baslik_fill = PatternFill("solid", fgColor="5B2BD6")

    ws.append([f"{isletme_adi} – {ay_etiketi} Servis Geçmişi ve Aylık Rapor"])
    ws.append([
        f"İşlem Gören Araç: {ozet['islem_goren_arac']}",
        f"Tamamlanan İşlem: {ozet['tamamlanan_islem']}",
        f"Toplam Ciro: {ozet['toplam_ciro']:.2f} ₺",
        f"Toplam Maliyet: {ozet['toplam_islem_maliyeti']:.2f} ₺",
        f"Tahsilat: {ozet['tahsil_edilen_tutar']:.2f} ₺",
        f"Brüt Kâr: {ozet['brut_kar']:.2f} ₺",
    ])
    sutunlar = [
        "İşlem Tarihi", "Müşteri Adı", "Araç", "Plaka", "Yapılan İşlemler",
        "Durum", "İşlem Tutarı (Satış ₺)", "İşlem Maliyeti (₺)", "Tahsilat (₺)", "Kalan Alacak (₺)",
    ]
    ws.append(sutunlar)
    for col_idx in range(1, len(sutunlar) + 1):
        hucre = ws.cell(row=3, column=col_idx)
        hucre.font = baslik_font
        hucre.fill = baslik_fill
        hucre.alignment = Alignment(horizontal="center")

    for k in kayitlar:
        ws.append([
            k.get("tarih"),
            k.get("musteri_adi") or "—",
            f"{k.get('marka', '')} {k.get('model', '')}".strip(),
            k.get("plaka"),
            ", ".join(k.get("islemler") or []),
            k.get("durum"),
            k.get("satis", 0),
            k.get("islem_maliyeti") if k.get("islem_maliyeti") is not None else "Belirtilmedi",
            k.get("tahsilat", 0),
            k.get("kalan_alacak", 0),
        ])

    cikti = BytesIO()
    wb.save(cikti)
    return cikti.getvalue()
