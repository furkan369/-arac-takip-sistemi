"""OCR satırlarından yakıt işlemini ve kontrol alanlarını ayırır."""
from datetime import date, time
from decimal import Decimal, InvalidOperation
import re
from unicodedata import combining, normalize

from sunucu.semalar.servis_sema import turkiye_plakasi

SAYI = r"\d{1,3}(?:[.,]\d{3})+[.,]\d{1,4}|\d+(?:[.,]\d{1,4})?"
PARA_ISARETI = r"[*#₺«»×xX¥]"
PARA = r"(?:" + PARA_ISARETI + r"\s*|TL\s*)?(" + SAYI + r")(?![\d.,])(?:\s*(?:TL|₺))?"
TARIH = re.compile(r"\b(\d{1,2})[./-](\d{1,2})[./-](\d{4}|\d{2})\b")
ISO_TARIH = re.compile(r"\b(\d{4})-(\d{2})-(\d{2})\b")
SAAT = re.compile(r"\b(\d{1,2}):(\d{2})(?::(\d{2}))?\b")
PLAKA = re.compile(r"\b\d{2}[ -]*[A-Z]{1,3}[ -]*\d{2,5}\b")
PLAKA_GRUPLARI = re.compile(r"([0-9SOIBZGDQ]{2})[ -]+([A-Z]{1,3})[ -]+([0-9SOIBZGDQ]{2,5})")
RAKAM_BICIMLERI = str.maketrans({"S": "5", "O": "0", "D": "0", "Q": "0", "I": "1", "B": "8", "Z": "2", "G": "6"})
YAKIT = re.compile(
    r"\b(?:(?:V[ -]?POWER|VP|EURO|ULTRA|PO|MAXI|OPTIMUM|FUEL\s*SAVE)[ -]+(?:DIESEL|DIZEL|MOTORIN)|"
    r"M[O0]T[O0]R[I1]N|D[I1]ESEL|D[I1]ZEL|"
    r"(?:KURSUNSUZ|BENZ[I1]N)(?:\s*(?:95|97|98|100)(?:\s*OKTAN)?)?|(?:AUTO\s*)?LPG|[O0]T[O0]GAZ)\b"
)
DISLA = re.compile(
    r"\b(?:KDV|VAT|VERGI|VKN|MERSIS|TCKN|TCK|BAKIYE|PUAN|KAMPANYA|AYLIK|KUMULATIF|"
    r"KART NO|PAN|BANKA|ONAY KODU|PARA USTU|TOPKDV|Z NO|EKU NO|QR)\b"
)
LITRE = re.compile(r"\b(" + SAYI + r")\s*(?:L[I1]TRE|L[I1]TR[E]?[S]?|LT|LTR|L)\b")
CARPIM = re.compile(r"\b(" + SAYI + r")\s*(?:L[I1]TRE|LT|L)\s*[X×*]\s*" + PARA)
TEK_CARPIM = re.compile(r"\s*(" + SAYI + r")\s*[X×]\s*" + PARA + r"\s*")
BIRIM = re.compile(r"\b(" + SAYI + r")\s*(?:TL|₺)?\s*/\s*(?:LT|L[I1]TRE|L)\b")
ISTASYON = re.compile(r"^\s*(?:ISTASYON(?: ADI)?|ISLETME(?: ADI)?)\s*[:=-]\s*")
MARKA = re.compile(
    r"\b(?:SHELL|OPET|PETROL OFISI|BP|TOTAL(?:ENERGIES)?|AYTEMIZ|ALPET|TP PETROL|LUKOIL|"
    r"GO AKARYAKIT|KADOIL|TURKIYE PETROLLERI|MOIL|SUNPET|HYPCO|BIZIM PETROL|SOIL|QPLUS)\b"
)


def duzlestir(metin):
    return "".join(c for c in normalize("NFKD", metin.upper()) if not combining(c))


def sayi_oku(deger, basamak):
    """Türkiye biçimine öncelik verir, iki ayraç varsa son ayraç ondalıktır."""
    deger = re.sub(r"\s+", "", deger)
    if "." in deger and "," in deger:
        if deger.rindex(",") > deger.rindex("."):
            deger = deger.replace(".", "").replace(",", ".")
        else:
            deger = deger.replace(",", "")
    elif "," in deger:
        deger = deger.replace(",", "." if deger.count(",") == 1 else "")
    elif "." in deger:
        tam, _, son = deger.rpartition(".")
        if deger.count(".") > 1 or (len(son) == 3 and basamak < 3):
            deger = (tam + son).replace(".", "")
    try:
        n = Decimal(deger)
        if not n.is_finite() or not 0 <= n < Decimal("1000000"):
            return None
        if n != n.quantize(Decimal(1).scaleb(-basamak)):
            return None
        return n
    except InvalidOperation:
        return None


def tutar_farki_var(litre, fiyat, tutar):
    beklenen = litre * fiyat
    # İki kuruş hassasiyetinden ve fişte gösterilmeyen yuvarlama basamaklarından doğan küçük farklar.
    return abs(beklenen - tutar) > max(Decimal("0.30"), beklenen * Decimal("0.003"))


def tarih_oku(metin):
    iso = ISO_TARIH.search(metin)
    tr = TARIH.search(metin)
    try:
        if iso:
            return date(*(int(p) for p in iso.groups())).isoformat()
        if tr:
            gun, ay, yil = (int(p) for p in tr.groups())
            return date(yil + 2000 if yil < 100 else yil, ay, gun).isoformat()
    except ValueError:
        return None


def saat_oku(metin):
    eslesme = SAAT.search(metin)
    if eslesme:
        try:
            return time(*(int(p or 0) for p in eslesme.groups())).isoformat()
        except ValueError:
            return None


def plakayi_oku(metin):
    for aday in PLAKA.findall(metin):
        try:
            return turkiye_plakasi(aday)
        except ValueError:
            continue


def plaka_bilgisi(metin, guven):
    etiket = re.match(r"^\s*(?:ARAC\s+)?PLAKA(?:SI)?\b\s*[:=-]?\s*", metin)
    aday = metin[etiket.end():].strip() if etiket else metin.strip()
    aday = re.sub(r"^TR\s+(?=[0-9])", "", aday)
    if etiket or re.fullmatch(r"[\dA-Z -]+", aday):
        plaka = plakayi_oku(aday)
        if plaka:
            return plaka, guven, 3 if etiket else 2
    gruplar = PLAKA_GRUPLARI.fullmatch(aday)
    if not gruplar or guven < 50:
        return None, guven, 0
    il, harfler, sira = gruplar.groups()
    sekiller = il + sira
    if sum(karakter.isdigit() for karakter in sekiller) < 2:
        return None, guven, 0
    try:
        plaka = turkiye_plakasi(il.translate(RAKAM_BICIMLERI) + harfler + sira.translate(RAKAM_BICIMLERI))
        return plaka, min(guven, 63), 1
    except ValueError:
        return None, guven, 0


def yakit_turu(urun):
    temiz = urun.replace("0", "O").replace("1", "I")
    if any(ad in temiz for ad in ("MOTORIN", "DIESEL", "DIZEL")):
        return "Motorin"
    return "LPG" if "LPG" in temiz or "OTOGAZ" in temiz else "Benzin"


def etiket_degeri(metin, etiket, basamak):
    eslesme = re.search(etiket + r"\s*(?:[:=]\s*)?(?:\*\s*)?" + PARA, metin)
    return sayi_oku(eslesme.group(1), basamak) if eslesme else None


def fis_ayristir(satirlar):
    alan = {}
    puan = {}
    siralar = {}
    uyarilar = []
    yakit_satirlari = set()
    toplamlar = []
    belge_istasyonu = None

    def yaz(ad, deger, guven, oncelik=1):
        if deger is not None and oncelik >= siralar.get(ad, 0):
            alan[ad] = str(deger) if isinstance(deger, Decimal) else deger
            puan[ad] = round(max(0, min(100, guven)))
            siralar[ad] = oncelik

    for i, (ham, g) in enumerate(satirlar):
        metin = re.sub(r"(?<=\d)([.,])\s+(?=\d{1,4}\b)", r"\1", duzlestir(ham))
        istasyon = ISTASYON.search(metin) if i < 8 else None
        if istasyon:
            yaz("istasyon", ham[istasyon.end():].strip()[:100], g, 5)
        if i < 8 and (MARKA.search(metin) or re.search(r"\b(?:PETROL|AKARYAKIT|BENZIN ISTASYONU|PET\.|AKAR\.)\b", metin)):
            if not DISLA.search(metin) and not YAKIT.search(metin):
                yaz("istasyon", ham.strip()[:100], g, 4 if MARKA.search(metin) or "PETROL" in metin or "AKARYAKIT" in metin else 2)
        marka = MARKA.match(metin)
        if marka and (metin == marka.group() or re.search(r"\bMOBIL\s+ODEME\b", metin)) and g >= 65:
            yaz("istasyon", marka.group().title() if marka.group() != "BP" else "BP", g, 3)
        if i < 5 and belge_istasyonu is None and sum(c.isalpha() for c in ham) >= 5 and not re.search(
            r"\b(?:FIS|FATURA|MUSTERI|BILGI|SAYIN|TARIH|SAAT|BELGE|SATIS|ODEME|KASA)\b", metin
        ) and not DISLA.search(metin) and not re.search(r"\d{5,}", metin) and not YAKIT.search(metin):
            belge_istasyonu = (ham.strip()[:100], min(g, 64))

        kdv_etiketi = r"\b(?:TOPKDV|KDV(?:\s+TUTARI)?|VAT)\b|^KDU\b"
        if re.search(kdv_etiketi, metin):
            # Oran (örn. %20) yerine KDV etiketinden sonraki parasal değeri al.
            kdv = etiket_degeri(metin, rf"(?:{kdv_etiketi})(?:\s*%\s*\d+(?:[.,]\d+)?)?", 2)
            if kdv is not None:
                yaz("kdv_tutari", kdv, min(g, 67) if metin.startswith("KDU") else g)
            continue
        if re.search(r"\bAYLIK\b", metin):
            yaz("aylik_islem_toplami", etiket_degeri(metin, r"\bAYLIK(?:\s+ISLEM)?\s+TOPLAM[I]?\b", 2), g)
        if DISLA.search(metin):
            continue
        if re.search(r"\b(?:NAKIT|KREDI KARTI|BANKA KARTI|KARTLA|TEMASSIZ|PESIN)\b", metin):
            odeme = re.search(r"\b(?:NAKIT|KREDI KARTI|BANKA KARTI|KARTLA|TEMASSIZ|PESIN)\b", metin)
            yaz("odeme_yontemi", odeme.group(), g)
        if re.search(r"\b(?:INDIRIM|ISKONTO)\b", metin):
            yaz("indirim", etiket_degeri(metin, r"\b(?:INDIRIM|ISKONTO)(?:\s+TUTARI)?\b\s*-?", 2), g)
            continue
        yaz("tarih", tarih_oku(metin), g, 3 if "TARIH" in metin or "TAR1H" in metin else 1)
        yaz("saat", saat_oku(metin), g, 3 if "SAAT" in metin or "5AAT" in metin else 1)
        yaz("plaka", *plaka_bilgisi(metin, g))

        for ad, etiket in (
            ("fis_no", r"(?:F[I1]S|BELGE)"), ("islem_no", r"[I1]SLEM"), ("pompa_no", r"P[O0]MPA"),
        ):
            no = re.search(r"\b" + etiket + r"\s*(?:N[O0]|NUMARASI|#)\s*[:.]?\s*([A-Z0-9-]{1,24})\b", metin)
            if no:
                yaz(ad, no.group(1), g)
        pompa = re.match(r"^P[O0]MPA\s*:\s*(\d{1,4})\b", metin)
        if pompa:
            yaz("pompa_no", pompa.group(1), g)

        urun = YAKIT.search(metin)
        if urun:
            yaz("urun_adi", ham[urun.start():urun.end()], g)
            yaz("yakit_turu", yakit_turu(urun.group()), g)
        elif re.match(r"\s*(?:YAKIT TURU|URUN ADI)\s*:", metin):
            yaz("urun_adi", ham.split(":", 1)[1].strip()[:80], g, 0)
        miktar = LITRE.search(metin)
        carpim = CARPIM.search(metin) or TEK_CARPIM.fullmatch(metin)
        birim = BIRIM.search(metin)
        yaz("litre", sayi_oku(miktar.group(1), 3) if miktar else None, g, 3)
        yaz("birim_fiyat", sayi_oku(birim.group(1), 4) if birim else None, g, 3)
        yaz("litre", etiket_degeri(metin, r"\b(?:ALINAN\s+)?(?:YAKIT\s+MIKTARI|L[I1]TRE|MIKTAR)\b", 3), g, 2)
        yaz("birim_fiyat", etiket_degeri(metin, r"\b(?:B[I1]R[I1]M(?:\s+F[I1]YAT[I]?)?|L[I1]TRE\s+F[I1]YAT[I]?)\b", 4), g, 2)
        if carpim:
            yaz("litre", sayi_oku(carpim.group(1), 3), g, 3)
            yaz("birim_fiyat", sayi_oku(carpim.group(2), 4), g, 3)

        dogrudan = etiket_degeri(
            metin, r"\b(?:YAKIT(?:\s+ISLEM)?\s+(?:TUTARI|TOPLAMI)|ISLEM\s+TUTARI|YAKIT\s+TUTAR)\b", 2
        )
        if urun and (carpim or miktar):
            son = re.search(PARA + r"\s*$", metin)
            # Miktar ve fiyat dışında ayrı bir rakam olmalı.
            if son and len(re.findall(SAYI, metin[urun.end():])) >= 3 and not dogrudan:
                dogrudan = sayi_oku(son.group(1), 2)
        elif urun and ("litre" in alan or "birim_fiyat" in alan):
            # Bazı fişlerde miktar × fiyat bir satırda, ürün ve tutar bir sonraki satırdadır.
            urun_sonu = metin[urun.end():]
            son = re.fullmatch(r"\s*" + PARA + r"\s*", urun_sonu)
            if not son:
                # Bir vergi oranı veya ürün eki, sağ sütundaki para işaretli tutardan önce bulunabilir.
                son = re.search(r"(?=" + PARA_ISARETI + r")" + PARA + r"\s*[|.]?\s*$", urun_sonu)
            if not son:
                # Para işareti silik çıktığında (%18 165,05 gibi) satır sonundaki ondalıklı tutarı yakala.
                son = re.search(r"(?:%\s*\d{1,2}|\b\d{2,3})\s+(" + SAYI + r")\s*[|.]?\s*$", urun_sonu)
            if son and re.search(r"[.,]\d{2}$", son.group(1)):
                dogrudan = sayi_oku(son.group(1), 2)
        if urun and (miktar or carpim or dogrudan):
            yakit_satirlari.add((urun.group(), miktar.group(1) if miktar else None, dogrudan))
        if dogrudan is not None:
            toplamlar.append((3, dogrudan, g))
        net = etiket_degeri(metin, r"\b(?:NET YAKIT TUTARI|ODENEN YAKIT TUTARI)\b", 2)
        if net is not None:
            toplamlar.append((4, net, g))
        genel = etiket_degeri(
            metin, r"\b(?:GENEL\s+T[O0]PLAM|T[O0]PLAM\s+TUTAR|[O0]DENEN(?:\s+TUTAR)?|T[O0]PLAM|T[O0]P)\b", 2
        )
        if genel is not None:
            toplamlar.append((1, genel, g))

    if "istasyon" not in alan and belge_istasyonu:
        yaz("istasyon", *belge_istasyonu)
    if len(yakit_satirlari) > 1:
        uyarilar.append("Fişte birden fazla yakıt satırı var. Kaydedilecek dolumu seçip bilgileri girin.")
        for ad in ("litre", "birim_fiyat", "yakit_turu", "urun_adi"):
            alan.pop(ad, None)
            puan.pop(ad, None)
    elif "litre" in alan and "birim_fiyat" in alan and toplamlar:
        litre, fiyat = Decimal(alan["litre"]), Decimal(alan["birim_fiyat"])
        guvenilir_toplam = [a for a in toplamlar if a[0] == 4] or [a for a in toplamlar if a[0] == 3]
        if len({n for _, n, _ in guvenilir_toplam}) > 1:
            uyarilar.append("Birden fazla yakıt tutarı bulundu. Fişteki yakıt işlem tutarını girin.")
        else:
            adaylar = guvenilir_toplam or [a for a in toplamlar if not tutar_farki_var(litre, fiyat, a[1])]
            if "indirim" in alan and not any(a[0] == 4 for a in adaylar):
                # Tahsilatla fark açıkça gösterilmiş indirimse ödenen tutarı öner.
                indirim = Decimal(alan["indirim"])
                net_adaylar = [a for a in toplamlar if a[0] == 1 and a[1] < litre * fiyat
                               and not tutar_farki_var(litre, fiyat, a[1] + indirim)]
                if net_adaylar:
                    adaylar = net_adaylar
            if adaylar:
                _, tutar, _ = max(adaylar, key=lambda a: (a[0], a[2], -abs(a[1] - litre * fiyat)))
                yaz("toplam_tutar", tutar, max(p for _, n, p in toplamlar if n == tutar))
                if tutar_farki_var(litre, fiyat, tutar):
                    uyarilar.append("Yakıt tutarı litre × birim fiyattan farklı. Fişteki indirim ve gerçek tutarı kontrol edin.")
            else:
                uyarilar.append("Genel toplam yakıt satırıyla uyuşmuyor. Yakıt işlem tutarını girin.")
    elif len({n for p, n, _ in toplamlar if p >= 3}) == 1:
        _, tutar, g = next(a for a in toplamlar if a[0] >= 3)
        yaz("toplam_tutar", tutar, min(g, 64))

    # Matematiksel çapraz doğrulama: Tutar, litre ve birim fiyat üçlüsü birbirini doğruluyorsa
    # termal baskı nedeniyle orta güvende kalan yakıt satırı alanlarının güvenini yükselt.
    if "litre" in alan and "birim_fiyat" in alan and "toplam_tutar" in alan:
        litre, fiyat, tutar = Decimal(alan["litre"]), Decimal(alan["birim_fiyat"]), Decimal(alan["toplam_tutar"])
        if not tutar_farki_var(litre, fiyat, tutar):
            for ad in ("litre", "birim_fiyat", "toplam_tutar", "yakit_turu", "urun_adi"):
                if ad in puan and 60 <= puan[ad] < 72:
                    puan[ad] = 74

    if "kdv_tutari" in alan and "toplam_tutar" in alan and Decimal(alan["kdv_tutari"]) > Decimal(alan["toplam_tutar"]):
        alan.pop("kdv_tutari")
        puan.pop("kdv_tutari")
    beklenenler = ("istasyon", "tarih", "yakit_turu", "litre", "birim_fiyat", "toplam_tutar")
    eksik = [ad for ad in beklenenler if ad not in alan]
    dusuk = [ad for ad, g in puan.items() if g < 69]
    yakit_belgesi = bool(set(alan).intersection({"yakit_turu", "litre", "birim_fiyat"}))
    return {"alanlar": alan, "guven": puan, "eksik": eksik, "dusuk_guven": dusuk, "uyarilar": uyarilar,
            "durum": "yakit_bulunamadi" if not yakit_belgesi else "kontrol" if eksik or dusuk or uyarilar else "okundu"}


def gostergeden_km(satirlar):
    adaylar = {}
    for sira, (ham, guven) in enumerate(satirlar):
        metin = duzlestir(ham)
        if re.search(r"\b(?:TRIP|MENZIL|RANGE|L/100|KM/H|ORTALAMA|AVERAGE)\b", metin):
            continue
        odo = re.search(r"\b(?:ODO(?:METER)?|TOPLAM(?:\s+KILOMETRE|\s+KM)?|KILOMETRE SAYACI)\b", metin)
        if not odo:
            continue
        deger = metin[odo.end():]
        if not re.search(r"\d", deger) and sira + 1 < len(satirlar):
            deger = duzlestir(satirlar[sira + 1][0])
            guven = min(guven, satirlar[sira + 1][1])
            if not re.fullmatch(r"\s*[\d. ]+(?:KM)?\s*", deger):
                continue
        eslesme = re.fullmatch(r"[\s:=\-]*(\d{1,7}|\d{1,3}(?:[. ]\d{3}){1,2})\s*(?:KM)?\s*", deger)
        if eslesme:
            km = int(re.sub(r"\D", "", eslesme.group(1)))
            if km <= 5_000_000 and guven >= 47:
                adaylar[km] = max(adaylar.get(km, 0), round(guven))
    if len(adaylar) == 1:
        km, guven = next(iter(adaylar.items()))
        return {"km": km, "guven": guven}
    return {"km": None, "guven": None}
