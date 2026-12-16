"""Yerel fotoğraf doğrulama, plaka OCR ve marka önerisi."""
from collections import defaultdict
import csv
from io import BytesIO, StringIO
from math import cos, radians, sin
import os
import re
import subprocess
from threading import BoundedSemaphore
from time import monotonic
from unicodedata import combining, normalize

import cv2
from fastapi import HTTPException, Request
import numpy as np
from PIL import Image, ImageFilter, ImageOps, ImageStat, UnidentifiedImageError
from pypdf import PdfReader

from sunucu.ayarlar import ayarlar
from sunucu.semalar.servis_sema import turkiye_plakasi
from sunucu.servisler.arac_bolgeleri import (
    amblem_ara, mavi_serit_bolgeleri, plaka_bolgeleri, plaka_kirp, plaka_perspektifi,
)

AZAMI_DOSYA = 5 * 1024 * 1024
FOTOGRAF_TURLERI = {"image/jpeg": "JPEG", "image/png": "PNG", "image/webp": "WEBP"}
OCR_YUVASI = BoundedSemaphore(2)
OCR_HATALARI = (OSError, subprocess.SubprocessError, ValueError)
PLAKA_SATIRI = re.compile(r"([0-9OISDGBZ]{2})[ -]+([A-Z]{1,3})[ -]+([0-9OISDGBZ]{2,5})")
RAKAM_DUZELTME = str.maketrans({"O": "0", "D": "0", "Q": "0", "I": "1", "S": "5", "B": "8", "Z": "2", "G": "6"})
MARKALAR = {
    "AUDI": "Audi", "BMW": "BMW", "CITROEN": "Citroën", "DACIA": "Dacia",
    "FIAT": "Fiat", "FORD": "Ford", "HONDA": "Honda", "HYUNDAI": "Hyundai",
    "ISUZU": "Isuzu", "JEEP": "Jeep", "KIA": "Kia", "LEXUS": "Lexus",
    "MAZDA": "Mazda", "MERCEDES": "Mercedes-Benz", "MERCEDES BENZ": "Mercedes-Benz",
    "MITSUBISHI": "Mitsubishi", "NISSAN": "Nissan", "OPEL": "Opel",
    "PEUGEOT": "Peugeot", "RENAULT": "Renault", "SEAT": "SEAT", "SKODA": "Škoda",
    "SUBARU": "Subaru", "SUZUKI": "Suzuki", "TESLA": "Tesla", "TOGG": "Togg",
    "TOYOTA": "Toyota", "VOLKSWAGEN": "Volkswagen", "VW": "Volkswagen", "VOLVO": "Volvo",
}
MODEL_MARKALARI = {
    "CLIO": "Renault", "MEGANE": "Renault", "FLUENCE": "Renault", "SYMBOL": "Renault",
    "TALISMAN": "Renault", "CAPTUR": "Renault", "KADJAR": "Renault", "AUSTRAL": "Renault",
    "KANGOO": "Renault", "MASTER": "Renault", "TRAFIC": "Renault",
    "EGEA": "Fiat", "LINEA": "Fiat", "DOBLO": "Fiat", "FIORINO": "Fiat", "PUNTO": "Fiat", "ALBEA": "Fiat",
    "COROLLA": "Toyota", "YARIS": "Toyota", "AURIS": "Toyota", "HILUX": "Toyota", "RAV4": "Toyota",
    "PASSAT": "Volkswagen", "GOLF": "Volkswagen", "POLO": "Volkswagen", "JETTA": "Volkswagen",
    "TIGUAN": "Volkswagen", "CADDY": "Volkswagen", "TRANSPORTER": "Volkswagen", "AMAROK": "Volkswagen",
    "FOCUS": "Ford", "FIESTA": "Ford", "MONDEO": "Ford", "KUGA": "Ford", "PUMA": "Ford",
    "TRANSIT": "Ford", "COURIER": "Ford", "TOURNEO": "Ford", "RANGER": "Ford",
    "I10": "Hyundai", "I20": "Hyundai", "I30": "Hyundai", "ACCENT": "Hyundai",
    "ELANTRA": "Hyundai", "TUCSON": "Hyundai", "KONA": "Hyundai", "BAYON": "Hyundai",
    "CIVIC": "Honda", "JAZZ": "Honda", "CITY": "Honda", "CRV": "Honda", "HRV": "Honda",
    "ASTRA": "Opel", "CORSA": "Opel", "INSIGNIA": "Opel", "MOKKA": "Opel", "CROSSLAND": "Opel", "GRANDLAND": "Opel",
    "208": "Peugeot", "308": "Peugeot", "508": "Peugeot", "2008": "Peugeot", "3008": "Peugeot",
    "5008": "Peugeot", "PARTNER": "Peugeot", "RIFTER": "Peugeot",
    "C3": "Citroën", "C4": "Citroën", "C5": "Citroën", "BERLINGO": "Citroën", "ELYSEE": "Citroën",
    "DUSTER": "Dacia", "SANDERO": "Dacia", "LOGAN": "Dacia", "JOGGER": "Dacia", "LODGY": "Dacia",
    "OCTAVIA": "Škoda", "SUPERB": "Škoda", "FABIA": "Škoda", "SCALA": "Škoda",
    "KAMIQ": "Škoda", "KAROQ": "Škoda", "KODIAQ": "Škoda",
    "LEON": "SEAT", "IBIZA": "SEAT", "ARONA": "SEAT", "ATECA": "SEAT",
    "QASHQAI": "Nissan", "JUKE": "Nissan", "MICRA": "Nissan", "XTRAIL": "Nissan",
    "SPORTAGE": "Kia", "CEED": "Kia", "RIO": "Kia", "PICANTO": "Kia", "STONIC": "Kia",
    "A3": "Audi", "A4": "Audi", "A5": "Audi", "A6": "Audi", "Q2": "Audi", "Q3": "Audi", "Q5": "Audi", "Q7": "Audi",
    "XC40": "Volvo", "XC60": "Volvo", "XC90": "Volvo", "S60": "Volvo", "S90": "Volvo",
    "L200": "Mitsubishi", "LANCER": "Mitsubishi", "ASX": "Mitsubishi",
    "VITARA": "Suzuki", "SWIFT": "Suzuki", "JIMNY": "Suzuki",
    "T10X": "Togg",
}


async def dosya_oku(istek: Request, *, pdf_olabilir=False):
    tur = istek.headers.get("content-type", "").split(";")[0].lower()
    if tur not in FOTOGRAF_TURLERI and not (pdf_olabilir and tur == "application/pdf"):
        raise HTTPException(415, "JPEG, PNG veya WebP yükleyin." if not pdf_olabilir else "Görsel veya PDF yükleyin.")
    uzunluk = istek.headers.get("content-length")
    if uzunluk and (not uzunluk.isdigit() or int(uzunluk) > AZAMI_DOSYA):
        raise HTTPException(413, "Dosya en fazla 5 MB olabilir.")
    veri = bytearray()
    async for parca in istek.stream():
        if len(veri) + len(parca) > AZAMI_DOSYA:
            raise HTTPException(413, "Dosya en fazla 5 MB olabilir.")
        veri.extend(parca)
    return bytes(veri), tur


def fotografi_dogrula(veri, tur):
    try:
        with Image.open(BytesIO(veri), formats=[FOTOGRAF_TURLERI[tur]]) as orijinal:
            if (orijinal.width * orijinal.height > 24_000_000 or
                    min(orijinal.size) < 64 or getattr(orijinal, "is_animated", False)):
                raise HTTPException(422, "Tek kare ve 64 piksel ile 24 megapiksel sınırlarına uygun bir görsel yükleyin.")
            gorsel = ImageOps.exif_transpose(orijinal).convert("RGB")
            gorsel.thumbnail((1800, 1800))
    except (UnidentifiedImageError, OSError, ValueError, Image.DecompressionBombError) as hata:
        raise HTTPException(422, "Fotoğraf bozuk veya seçilen dosya türüyle uyumsuz.") from hata
    # Yeni bir JPEG yazarak EXIF ve diğer yükleme metadatasını kaldır.
    sonuc = BytesIO()
    gorsel.save(sonuc, format="JPEG", quality=86)
    return gorsel, sonuc.getvalue()


def belgeyi_dogrula(veri):
    if not veri.startswith(b"%PDF-") or not veri.rstrip().endswith(b"%%EOF"):
        raise HTTPException(422, "Geçerli bir PDF dosyası yükleyin.")
    try:
        belge = PdfReader(BytesIO(veri), strict=True)
        if belge.is_encrypted or "/Root" not in belge.trailer:
            raise ValueError("Geçersiz veya şifreli PDF")
    except Exception as hata:
        raise HTTPException(422, "PDF okunamadı veya şifreli.") from hata


def ocr_satirlari(gorsel, bolumleme="3", zaman_asimi=6, dil="eng"):
    cikti = BytesIO()
    gorsel.save(cikti, format="PNG")
    sonuc = subprocess.run(
        [ayarlar.TESSERACT_YOLU, "stdin", "stdout", "-l", dil, "--oem", "1",
         "--psm", bolumleme, "-c", "tessedit_create_tsv=1"],
        input=cikti.getvalue(), capture_output=True, check=True, timeout=zaman_asimi,
        env={**os.environ, "OMP_THREAD_LIMIT": "1"},
    )
    satirlar = defaultdict(list)
    okuyucu = csv.DictReader(
        StringIO(sonuc.stdout.decode("utf-8", errors="replace")), delimiter="\t", quoting=csv.QUOTE_NONE,
    )
    if not okuyucu.fieldnames or "text" not in okuyucu.fieldnames:
        raise ValueError("OCR metin bölgesi bilgisi döndürmedi.")
    for kayit in okuyucu:
        if kayit.get("level") != "5" or not kayit.get("text", "").strip():
            continue
        alan = tuple(int(kayit[k]) for k in ("left", "top", "width", "height"))
        grup = tuple(kayit[k] for k in ("block_num", "par_num", "line_num"))
        satirlar[grup].append((kayit["text"].strip().upper(), float(kayit["conf"]), alan))
    return satirlar.values()


def metin_adaylari(satirlar, genislik, yukseklik):
    plakalar = {}
    markalar = {}
    for satir in satirlar:
        for bas in range(len(satir)):
            for uzunluk in range(1, min(4, len(satir) - bas) + 1):
                parcalar = satir[bas:bas + uzunluk]
                metin = " ".join(kelime for kelime, _, _ in parcalar)
                guven = min(skor for _, skor, _ in parcalar)
                left = min(alan[0] for _, _, alan in parcalar)
                top = min(alan[1] for _, _, alan in parcalar)
                right = max(alan[0] + alan[2] for _, _, alan in parcalar)
                bottom = max(alan[1] + alan[3] for _, _, alan in parcalar)
                marka_metni = "".join(harf for harf in normalize("NFKD", metin) if not combining(harf))
                marka_metni = re.sub(r"[^A-Z0-9 ]+", " ", marka_metni).strip()
                marka = MARKALAR.get(marka_metni)
                if guven >= 68 and marka:
                    markalar[marka] = max(guven, markalar.get(marka, 0))
                elif guven >= 75 and marka_metni in MODEL_MARKALARI:
                    model_markasi = MODEL_MARKALARI[marka_metni]
                    markalar[model_markasi] = max(guven, markalar.get(model_markasi, 0))
                aday_metin = re.sub(r"^TR\s*(?=[0-9])", "", metin.strip("().,:;[]{}|/_'\""))
                if guven < 40 or not re.fullmatch(r"[0-9A-Z -]+", aday_metin):
                    continue
                if not 1.6 <= (right - left) / max(bottom - top, 1) <= 12:
                    continue
                try:
                    plaka = turkiye_plakasi(aday_metin)
                except ValueError:
                    continue
                if plaka not in plakalar or plakalar[plaka][0] < guven:
                    bolge = [left / genislik, top / yukseklik, (right - left) / genislik, (bottom - top) / yukseklik]
                    plakalar[plaka] = (guven, bolge)
    return plakalar, markalar


def bolgeyi_geri_dondur(bolge, aci, genislik, yukseklik):
    """Eğik kopyada okunan kutuyu özgün fotoğrafın koordinatlarına taşır."""
    sol, ust, en, boy = bolge
    merkez_x, merkez_y = genislik / 2, yukseklik / 2
    c, s = cos(radians(aci)), sin(radians(aci))
    noktalar = []
    for x, y in [(sol, ust), (sol + en, ust), (sol, ust + boy), (sol + en, ust + boy)]:
        x, y = x * genislik - merkez_x, y * yukseklik - merkez_y
        noktalar.append(((c * x - s * y + merkez_x) / genislik, (s * x + c * y + merkez_y) / yukseklik))
    xs, ys = zip(*noktalar)
    sol, ust, sag, alt = max(0, min(xs)), max(0, min(ys)), min(1, max(xs)), min(1, max(ys))
    return [sol, ust, sag - sol, alt - ust]


def kirpilmis_satir_adayi(satir):
    kelimeler = [(metin.strip("().,:;[]{}|/_'\"°~"), guven) for metin, guven, _ in satir]
    kelimeler = [(metin, guven) for metin, guven in kelimeler if metin]
    if len(kelimeler) > 1 and kelimeler[0][0] == "TR":
        kelimeler = kelimeler[1:]
    if not kelimeler:
        return None
    metin = " ".join(kelime for kelime, _ in kelimeler)
    metin = re.sub(r"^TR\s+(?=[0-9OISDGBZ]{2}\b)", "", metin)
    guven = min(skor for _, skor in kelimeler)
    if not re.fullmatch(r"[0-9A-Z -]+", metin) or guven < 38:
        return None
    gruplar = PLAKA_SATIRI.fullmatch(metin)
    duzeltildi = False
    if gruplar:
        il, harfler, rakamlar = gruplar.groups()
        yeni_il = il.translate(RAKAM_DUZELTME)
        yeni_rakamlar = rakamlar.translate(RAKAM_DUZELTME)
        duzeltildi = (yeni_il != il) or (yeni_rakamlar != rakamlar)
        if duzeltildi:
            # İl kodu ve son grup Türkiye plaka biçiminde yalnızca rakam içerir.
            metin = yeni_il + harfler + yeni_rakamlar
    try:
        return turkiye_plakasi(metin), guven, duzeltildi
    except ValueError:
        return None


def plaka_bolgesi_oku(gri, bolge, bitis):
    sonuclar = defaultdict(list)
    # Kontrast yükseltme ve eşikleme küçük harflerin iç boşluklarını kapatabilir.
    # Önce farklı kenar paylarında gri tonları koruyarak oku.
    denemeler = (("gri", (.045, .06)), ("yumusak", (.025, .03)),
                 ("kontrast", (.025, .03)), ("kontrast", (.045, .06)), ("esik", (0, 0)))
    for kip, paylar in denemeler:
        kalan = bitis - monotonic()
        if kalan <= .2:
            break
        kirpilmis = plaka_kirp(gri, bolge, paylar)
        if kip == "esik":
            _, duzeltilmis = cv2.threshold(kirpilmis, 0, 255, cv2.THRESH_BINARY | cv2.THRESH_OTSU)
        elif kip == "kontrast":
            duzeltilmis = cv2.createCLAHE(clipLimit=2.0, tileGridSize=(8, 4)).apply(kirpilmis)
        elif kip == "yumusak":
            duzeltilmis = cv2.GaussianBlur(kirpilmis, (5, 5), 1.0)
        else:
            duzeltilmis = kirpilmis
        cerceveli = cv2.copyMakeBorder(duzeltilmis, 14, 14, 14, 14, cv2.BORDER_CONSTANT, value=255)
        try:
            satirlar = ocr_satirlari(Image.fromarray(cerceveli), "7", min(2.5, kalan))
        except OCR_HATALARI:
            continue
        tani = {}
        for satir in satirlar:
            aday = kirpilmis_satir_adayi(satir)
            if aday:
                plaka, guven, duzeltildi = aday
                tani[plaka] = (guven, duzeltildi)
        for plaka, bulgu in tani.items():
            sonuclar[plaka].append(bulgu)
        if len(sonuclar) == 1:
            bulgular = next(iter(sonuclar.values()))
            if len(bulgular) >= 2 and max(g for g, _ in bulgular) >= 55:
                break

    adaylar = {}
    for plaka, bulgular in sonuclar.items():
        kesin = [skor for skor, duzeltildi in bulgular if not duzeltildi and skor >= 60]
        tekrarlandi = len(bulgular) >= 2 and max(skor for skor, _ in bulgular) >= 55
        if kesin or tekrarlandi:
            en_yuksek = max(kesin) if kesin else min(74, max(skor for skor, _ in bulgular))
            if len(kesin) >= 2:
                # Birden fazla kopyada düzeltmesiz doğrulanan plakanın güvenini güçlendir.
                en_yuksek = min(98, en_yuksek + 4 * (len(kesin) - 1))
            adaylar[plaka] = (en_yuksek, len(bulgular))
    if not adaylar:
        return {}
    en_iyi_plaka = max(adaylar, key=lambda p: (adaylar[p][1], adaylar[p][0]))
    return {en_iyi_plaka: adaylar[en_iyi_plaka][0]}


def seritli_plaka_oku(gri, bolge, bitis):
    donusum, boyut = plaka_perspektifi(bolge, (0, 0))
    kirpim = cv2.warpPerspective(gri, donusum, boyut, flags=cv2.INTER_CUBIC, borderValue=255)
    esik, _ = cv2.threshold(kirpim, 0, 255, cv2.THRESH_BINARY_INV | cv2.THRESH_OTSU)
    h, w = kirpim.shape
    bulgular = defaultdict(list)
    for fark in (0, -12, 12, -24, 24):
        kalan = bitis - monotonic()
        if kalan <= .2:
            break
        _, maske = cv2.threshold(kirpim, np.clip(esik + fark, 0, 255), 255, cv2.THRESH_BINARY_INV)
        _, etiketler, olculer, _ = cv2.connectedComponentsWithStats(maske)
        # Benzer yükseklikteki karakterleri tut, ızgarayı ve plakalık yazısını dışarıda bırak.
        harfler = [(i, x, y, en, boy) for i, (x, y, en, boy, alan) in enumerate(olculer[1:], 1)
                   if x > 1 and x + en < w - 1 and .38 * h <= boy <= .82 * h
                   and .14 <= en / boy <= .92 and alan >= .15 * en * boy and 1 < y < .45 * h]
        if not harfler:
            continue
        taban = np.median([y + boy for _, _, y, _, boy in harfler])
        harfler = sorted((harf for harf in harfler if abs(harf[2] + harf[4] - taban) <= .14 * h),
                         key=lambda harf: harf[1])
        if not 5 <= len(harfler) <= 10 or harfler[0][1] > .52 * h:
            continue
        if any(sag[1] - (sol[1] + sol[3]) > .92 * h for sol, sag in zip(harfler, harfler[1:])):
            continue
        yazi = np.where(np.isin(etiketler, [a[0] for a in harfler]), 0, 255).astype(np.uint8)
        x1, y1 = harfler[0][1], min(a[2] for a in harfler)
        x2, y2 = max(a[1] + a[3] for a in harfler), max(a[2] + a[4] for a in harfler)
        cerceve = cv2.copyMakeBorder(yazi[y1:y2, x1:x2], 16, 16, 16, 16, cv2.BORDER_CONSTANT, value=255)
        try:
            satirlar = ocr_satirlari(Image.fromarray(cerceve), "7", min(2.5, kalan))
        except OCR_HATALARI:
            continue
        for satir in satirlar:
            aday = kirpilmis_satir_adayi(satir)
            if not aday:
                continue
            plaka, guven, duzeltildi = aday
            if abs(len(plaka) - len(harfler)) <= 1 and not duzeltildi:
                bulgular[plaka].append((guven, (x1, y1, x2, y2)))
        if len(bulgular) == 1:
            tekrarlar = next(iter(bulgular.values()))
            if len(tekrarlar) >= 3 and max(tekrarlar)[0] >= 75:
                break

    adaylar = {}
    for plaka, tekrarlar in bulgular.items():
        guven, (x1, y1, x2, y2) = max(tekrarlar)
        if len(tekrarlar) < 2 or guven < 60:
            continue
        guven = min(96, guven + 3 * (len(tekrarlar) - 1))
        koseler = np.float32([[[x1, y1], [x2, y1], [x2, y2], [x1, y2]]])
        x, y, en, boy = cv2.boundingRect(cv2.perspectiveTransform(koseler, np.linalg.inv(donusum))[0])
        yukseklik, genislik = gri.shape
        adaylar[plaka] = (guven, [x / genislik, y / yukseklik, en / genislik, boy / yukseklik])
    return adaylar


def fotografi_incele(gorsel):
    gri = ImageOps.autocontrast(ImageOps.grayscale(gorsel), cutoff=1)
    olcekli = gri.copy()
    olcekli.thumbnail((500, 500))
    kenar = olcekli.filter(ImageFilter.FIND_EDGES).crop((1, 1, olcekli.width - 1, olcekli.height - 1))
    kalite = "dusuk" if min(gorsel.size) < 200 or ImageStat.Stat(kenar).stddev[0] < 8 else "uygun"
    yanit = dict(plaka=None, marka=None, plaka_guveni=None, marka_guveni=None, plaka_bolgesi=None,
                 plaka_durumu="okunamadi", marka_durumu="manuel", kalite=kalite, marka_yontemi=None)
    if not OCR_YUVASI.acquire(timeout=8):
        raise HTTPException(429, "Fotoğraf analizi şu anda yoğun. Tekrar deneyin.")
    try:
        bitis = monotonic() + 14
        rgb = np.asarray(gorsel.convert("RGB"))
        ham_gri = cv2.cvtColor(rgb, cv2.COLOR_RGB2GRAY)
        plakalar, markalar = {}, {}
        try:
            plakalar, markalar = metin_adaylari(ocr_satirlari(gri), *gri.size)
        except OCR_HATALARI:
            yanit["plaka_durumu"] = "ocr_kullanilamiyor"

        bolgeler = []
        if not plakalar or max(skor for skor, _ in plakalar.values()) < 75:
            bolgeler = plaka_bolgeleri(rgb)
            if yanit["plaka_durumu"] != "ocr_kullanilamiyor":
                kirpilmis = {}
                for bolge in bolgeler:
                    x, y, w, h = bolge.kutu
                    for plaka, skor in plaka_bolgesi_oku(ham_gri, bolge, bitis).items():
                        kutu = [x / gri.width, y / gri.height, w / gri.width, h / gri.height]
                        if plaka not in kirpilmis or skor > kirpilmis[plaka][0]:
                            kirpilmis[plaka] = (skor, kutu)
                    if kirpilmis:
                        break
                if kirpilmis:
                    plakalar = kirpilmis

        if (not plakalar or max(skor for skor, _ in plakalar.values()) < 78) and yanit["plaka_durumu"] != "ocr_kullanilamiyor":
            serit_adaylari = {}
            for bolge in mavi_serit_bolgeleri(rgb, ham_gri):
                if bitis - monotonic() <= .2:
                    break
                for plaka, sonuc in seritli_plaka_oku(ham_gri, bolge, bitis).items():
                    if plaka not in serit_adaylari or sonuc[0] > serit_adaylari[plaka][0]:
                        serit_adaylari[plaka] = sonuc
            if serit_adaylari and (not plakalar or max(s for s, _ in serit_adaylari.values()) >= max(s for s, _ in plakalar.values())):
                plakalar = serit_adaylari

        if not plakalar and kalite == "uygun" and yanit["plaka_durumu"] != "ocr_kullanilamiyor":
            for aci, kip in ((0, "11"), (-10, "6"), (10, "6")):
                kalan = bitis - monotonic()
                if kalan <= .2:
                    break
                kopya = gri if not aci else gri.rotate(aci, resample=Image.Resampling.BICUBIC, fillcolor=128)
                try:
                    adaylar, marka_adaylari = metin_adaylari(ocr_satirlari(kopya, kip, min(3, kalan)), *kopya.size)
                except OCR_HATALARI:
                    continue
                for marka, skor in marka_adaylari.items():
                    markalar[marka] = max(skor, markalar.get(marka, 0))
                for plaka, (skor, bolge) in adaylar.items():
                    if plaka not in plakalar or plakalar[plaka][0] < skor:
                        plakalar[plaka] = (skor, bolgeyi_geri_dondur(bolge, aci, *gri.size) if aci else bolge)
                if not aci and plakalar:
                    break

        amblem = None
        if len(plakalar) == 1:
            _, (x, y, w, h) = next(iter(plakalar.values()))
            px, py, pw, ph = x * gri.width, y * gri.height, w * gri.width, h * gri.height
            amblem = amblem_ara(ham_gri, (px, py, pw, ph))
            if not amblem and bolgeler:
                for bolge in bolgeler[:2]:
                    bx, by, bw, bh = bolge.kutu
                    if abs(bx + bw / 2 - (px + pw / 2)) < bw * .35 and abs(by - py) < bh * .75:
                        amblem = amblem_ara(ham_gri, (bx, by, bw, bh))
                        if amblem:
                            break
        elif not plakalar and bolgeler:
            amblem = amblem_ara(ham_gri, bolgeler[0].kutu)
    finally:
        OCR_YUVASI.release()

    if len(plakalar) == 1:
        plaka, (guven, bolge) = next(iter(plakalar.items()))
        yanit.update(plaka=plaka, plaka_guveni=round(guven), plaka_bolgesi=bolge,
                     plaka_durumu="dogrula" if guven >= 75 and kalite == "uygun" else "dusuk_guven")
    elif plakalar:
        yanit["plaka_durumu"] = "birden_fazla_aday"
    if amblem and (not markalar or set(markalar) == {amblem[0]}):
        marka, guven = amblem
        yanit.update(marka=marka, marka_guveni=guven, marka_durumu="dogrula", marka_yontemi="gorsel_amblem")
    elif len(markalar) == 1 and not amblem:
        marka, guven = next(iter(markalar.items()))
        yanit.update(marka=marka, marka_guveni=round(guven), marka_durumu="dogrula", marka_yontemi="marka_yazisi")
    return yanit
