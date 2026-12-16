"""Fiş ve gösterge fotoğraflarını sınırlı CPU süresiyle yerel olarak okur."""
from collections import defaultdict
from math import atan2, degrees
from time import monotonic

import cv2
from fastapi import HTTPException
import numpy as np
from PIL import Image, ImageOps

from sunucu.servisler.arac_gorseli import OCR_HATALARI, OCR_YUVASI, ocr_satirlari
from sunucu.servisler.yakit_fisi_ayristir import fis_ayristir, gostergeden_km


def fis_kirp(gri, maske, *, renkli_zemin=False):
    konturlar, _ = cv2.findContours(maske, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    for kontur in sorted(konturlar, key=cv2.contourArea, reverse=True)[:4]:
        alan = cv2.contourArea(kontur)
        if not .28 * gri.size < alan < .97 * gri.size:
            continue
        sinir = cv2.convexHull(kontur) if renkli_zemin else kontur
        tolerans = .02 if renkli_zemin else .025
        noktalar = cv2.approxPolyDP(sinir, tolerans * cv2.arcLength(sinir, True), True)
        if len(noktalar) != 4 or not cv2.isContourConvex(noktalar):
            continue
        if renkli_zemin and alan < .84 * cv2.contourArea(noktalar):
            continue
        n = noktalar.reshape(4, 2).astype(np.float32)
        toplam, fark = n.sum(axis=1), np.diff(n, axis=1).ravel()
        sol_ust, sag_ust, sag_alt, sol_alt = n[[toplam.argmin(), fark.argmin(), toplam.argmax(), fark.argmax()]]
        if len({tuple(p) for p in (sol_ust, sag_ust, sag_alt, sol_alt)}) != 4:
            continue
        en = round(max(np.linalg.norm(sag_ust - sol_ust), np.linalg.norm(sag_alt - sol_alt)))
        boy = round(max(np.linalg.norm(sol_alt - sol_ust), np.linalg.norm(sag_alt - sag_ust)))
        if min(en, boy) < 160 or max(en, boy) > 2200:
            continue
        hedef = np.float32([[0, 0], [en - 1, 0], [en - 1, boy - 1], [0, boy - 1]])
        donusum = cv2.getPerspectiveTransform(np.float32([sol_ust, sag_ust, sag_alt, sol_alt]), hedef)
        return cv2.warpPerspective(gri, donusum, (en, boy), borderValue=255)
    return None


def fis_duzelt(gri, rgb):
    # Açık gri kâğıt, renkli yüzeyden doygunlukla ayrılabilir. İnce yazı boşluklarını
    # kapat, kağıt sınırı güvenilir değilse kenarlara veya tam kareye geri dön.
    doygunluk = cv2.cvtColor(rgb, cv2.COLOR_RGB2HSV)[:, :, 1]
    esik, maske = cv2.threshold(doygunluk, 0, 255, cv2.THRESH_BINARY_INV | cv2.THRESH_OTSU)
    if 14 <= esik <= 120:
        en = min(gri.shape)
        kapama = np.ones((max(5, int(en * .028) | 1),) * 2, np.uint8)
        acma = np.ones((max(3, int(en * .012) | 1),) * 2, np.uint8)
        maske = cv2.morphologyEx(maske, cv2.MORPH_CLOSE, kapama)
        maske = cv2.morphologyEx(maske, cv2.MORPH_OPEN, acma)
        kirpilmis = fis_kirp(gri, maske, renkli_zemin=True)
        if kirpilmis is not None:
            return kirpilmis
    kenar = cv2.Canny(cv2.GaussianBlur(gri, (5, 5), 0), 45, 135)
    kirpilmis = fis_kirp(gri, kenar)
    return gri if kirpilmis is None else kirpilmis


def aydinlatmayi_dengele(gri):
    en = min(gri.shape)
    boyut = min(71, max(15, round(en * .09) | 1))
    cekirdek = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (boyut, boyut))
    zemin = cv2.morphologyEx(gri, cv2.MORPH_CLOSE, cekirdek)
    yumusaklik = round(boyut * .66) | 1
    return cv2.divide(gri, cv2.GaussianBlur(zemin, (yumusaklik, yumusaklik), 0), scale=245)


def metni_duzelt(gri, hedef_uzunluk=1100):
    kenar = cv2.Canny(gri, 50, 130)
    en = gri.shape[1]
    cizgiler = cv2.HoughLinesP(kenar, 1, np.pi / 180, 35, minLineLength=max(28, en // 12),
                              maxLineGap=max(12, en // 24))
    acilar = []
    for x1, y1, x2, y2 in cizgiler[:, 0] if cizgiler is not None else ():
        aci = degrees(atan2(y2 - y1, x2 - x1))
        if abs(aci) <= 24:
            acilar.append(aci)
    gorsel = ImageOps.autocontrast(Image.fromarray(gri), cutoff=1)
    if len(acilar) >= 4:
        aci = float(np.median(acilar))
        if abs(aci) >= 1:
            gorsel = gorsel.rotate(aci, resample=Image.Resampling.BICUBIC, expand=True, fillcolor=255)
    if max(gorsel.size) < hedef_uzunluk:
        oran = min(2.5, hedef_uzunluk / max(gorsel.size))
        gorsel = gorsel.resize(tuple(round(n * oran) for n in gorsel.size), Image.Resampling.LANCZOS)
    return ImageOps.expand(gorsel, border=12, fill=255)


def ayni_hizada_birlestir(satirlar):
    """Seyrek OCR'nin ayrı blok saydığı sol etiket ve sağ tutarı birleştir."""
    gruplar = []
    for satir in satirlar:
        ust = min(k[2][1] for k in satir)
        alt = max(k[2][1] + k[2][3] for k in satir)
        gruplar.append((ust, alt, satir))
    sirali = []
    for ust, alt, satir in sorted(gruplar, key=lambda s: s[0]):
        if sirali:
            son_ust, son_alt, son_satir = sirali[-1]
            ortak = min(alt, son_alt) - max(ust, son_ust)
            if ortak >= .6 * min(alt - ust, son_alt - son_ust):
                sirali[-1] = (min(ust, son_ust), max(alt, son_alt), son_satir + satir)
                continue
        sirali.append((ust, alt, satir))
    return [sorted(satir, key=lambda k: k[2][0]) for _, _, satir in sirali]


def okunabilir_satirlar(gorsel, kip, sure, *, sutunlari_birlestir=False):
    satirlar = ocr_satirlari(gorsel, kip, sure, "tur+eng")
    if sutunlari_birlestir:
        satirlar = ayni_hizada_birlestir(satirlar)
    return [(" ".join(kelime for kelime, _, _ in satir),
             sum(puan for _, puan, _ in satir) / len(satir)) for satir in satirlar]


def fis_kopyalari(gri, rgb):
    kirpilmis = fis_duzelt(gri, rgb)
    dengeli = aydinlatmayi_dengele(kirpilmis)
    temiz = metni_duzelt(dengeli)
    if kirpilmis is not gri:
        yield temiz, "6"
        yield metni_duzelt(dengeli, max(1100, min(1500, 2 * max(kirpilmis.shape)))), "4"
    yield metni_duzelt(kirpilmis), "6"
    if kirpilmis is gri:
        yield temiz, "6"
    yield temiz, "11"
    # Isıl baskıda bazı karakterleri eşiklenmiş kopya daha iyi ayırır.
    blok = max(15, min(81, round(min(kirpilmis.shape) * .13) | 1))
    ikili = cv2.adaptiveThreshold(
        kirpilmis, 255, cv2.ADAPTIVE_THRESH_GAUSSIAN_C, cv2.THRESH_BINARY, blok, 14,
    )
    yield metni_duzelt(ikili), "6"
    if kirpilmis is not gri:
        if max(kirpilmis.shape) < 1100:
            yield metni_duzelt(kirpilmis, 1450), "6"
        yield metni_duzelt(gri), "6"
    donusler = (180,) if temiz.height >= temiz.width else (90, 270, 180)
    for aci in donusler:
        yield temiz.rotate(aci, expand=True), "6"


def kimlik_alanlarini_dogrula(en_iyi, sonuclar):
    """Aynı tarihe ait OCR denemelerinde kimlik adaylarını karşılaştır."""
    for ad in ("plaka", "fis_no"):
        adaylar = defaultdict(list)
        for sonuc in sonuclar:
            deger = sonuc["alanlar"].get(ad)
            if deger and sonuc["alanlar"].get("tarih") == en_iyi["alanlar"].get("tarih"):
                adaylar[deger].append(sonuc["guven"][ad])
        if not adaylar:
            continue
        deger, guvenler = max(adaylar.items(), key=lambda item: (len(item[1]), max(item[1])))
        en_iyi["alanlar"][ad] = deger
        en_iyi["guven"][ad] = max(guvenler)
        if len(adaylar) > 1:
            if len(guvenler) == 1:
                # Aynı alanı her kopya farklı okuduğunda otomatik önerme.
                del en_iyi["alanlar"][ad]
                del en_iyi["guven"][ad]
            else:
                en_iyi["guven"][ad] = min(65, max(guvenler))
        if ad == "fis_no" and len(deger) <= 3 and not deger.isdecimal():
            rakam_adayi = [n for n in adaylar if n.isdecimal() and len(n) == len(deger)]
            if rakam_adayi or any(harf in deger for harf in "DOQIS"):
                # Isıl baskıda 0/1/4 gibi rakamlar kısa fiş numaralarında harflerle karışabilir.
                # Belirsiz değer mükerrerlik hesabına önceden doldurulmaz.
                en_iyi["alanlar"].pop(ad, None)
                en_iyi["guven"].pop(ad, None)
    en_iyi["dusuk_guven"] = [ad for ad, g in en_iyi["guven"].items() if g < 69]
    if en_iyi["dusuk_guven"] and en_iyi["durum"] == "okundu":
        en_iyi["durum"] = "kontrol"


def belgeyi_oku(gorsel, *, gosterge=False):
    if not OCR_YUVASI.acquire(timeout=8):
        raise HTTPException(429, "Fotoğraf okuma yoğun. Biraz sonra tekrar deneyebilirsiniz.")
    try:
        bitis = monotonic() + 13
        gri = np.asarray(ImageOps.grayscale(gorsel))
        netlik_dusuk = min(gri.shape) < 240 or cv2.Laplacian(gri, cv2.CV_32F).var() < 22
        if gosterge:
            duz = metni_duzelt(gri)
            kopyalar = ((duz, "11"), (duz.rotate(180), "11"))
        else:
            kopyalar = fis_kopyalari(gri, np.asarray(gorsel.convert("RGB")))
        en_iyi = None
        en_iyi_puan = -1
        sonuclar = []
        temel_alanlar = {"tarih", "litre", "birim_fiyat", "toplam_tutar", "yakit_turu", "istasyon"}
        for sira, (kopya, kip) in enumerate(kopyalar, 1):
            kalan = bitis - monotonic()
            if kalan < .3:
                break
            try:
                satirlar = okunabilir_satirlar(kopya, kip, min(4, kalan), sutunlari_birlestir=not gosterge and kip == "11")
            except OCR_HATALARI:
                continue
            sonuc = gostergeden_km(satirlar) if gosterge else fis_ayristir(satirlar)
            if gosterge and sonuc["km"] is not None:
                return sonuc
            if gosterge:
                en_iyi = sonuc
                continue
            sonuclar.append(sonuc)
            puan = (6 - len(sonuc["eksik"])) * 100 - len(sonuc["uyarilar"]) * 45
            puan += sum(sonuc["guven"].get(ad, 0) for ad in
                        ("tarih", "litre", "birim_fiyat", "toplam_tutar", "yakit_turu")) / 6
            puan += sonuc["guven"].get("plaka", 0) / 8
            if puan > en_iyi_puan:
                en_iyi, en_iyi_puan = sonuc, puan
            if not en_iyi["eksik"] and not en_iyi["uyarilar"]:
                if not en_iyi["dusuk_guven"]:
                    break
                # Temel yakıt alanlarının tamamı yüksek güvenle okunduysa ve en az 3 kopya
                # karşılaştırıldıysa (kimlik doğrulaması için), yardımcı alanlar (ör. KDV)
                # yüzünden kalan tüm kopyaları tarayıp işlemi bekletme.
                if sira >= 3 and not temel_alanlar.intersection(en_iyi["dusuk_guven"]):
                    break
        if en_iyi is None:
            raise HTTPException(503, "Fotoğraf okuma şu anda kullanılamıyor. Bilgileri elle girebilirsiniz.")
        if not gosterge:
            kimlik_alanlarini_dogrula(en_iyi, sonuclar)
            if netlik_dusuk:
                en_iyi["uyarilar"].append("Fiş görüntüsü düşük çözünürlüklü veya bulanık. Alanları kontrol edin.")
                if en_iyi["durum"] == "okundu":
                    en_iyi["durum"] = "kontrol"
            en_iyi["kalite"] = "dusuk" if netlik_dusuk else "uygun"
            if en_iyi["eksik"] and en_iyi["durum"] != "yakit_bulunamadi":
                en_iyi["uyarilar"].append("Eksik alanları doldurun veya fişin tamamını yeniden çekin.")
        return en_iyi
    finally:
        OCR_YUVASI.release()
