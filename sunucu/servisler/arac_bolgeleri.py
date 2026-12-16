"""Plaka bölgelerini ve plaka yakınındaki görsel amblemleri yerel olarak arar."""
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

import cv2
import numpy as np

cv2.setNumThreads(1)

AMBLEMLER = {
    "Audi": "audi", "BMW": "bmw", "Citroën": "citroen", "Honda": "honda",
    "Hyundai": "hyundai", "Mazda": "mazda", "Mitsubishi": "mitsubishi",
    "Opel": "opel", "Peugeot": "peugeot", "Renault": "renault",
    "SEAT": "seat", "Škoda": "skoda", "Subaru": "subaru",
    "Suzuki": "suzuki", "Tesla": "tesla", "Toyota": "toyota",
    "Volkswagen": "volkswagen",
}


@dataclass(frozen=True)
class PlakaBolgesi:
    koseler: np.ndarray
    genislik: float
    yukseklik: float

    @property
    def kutu(self):
        x, y, w, h = cv2.boundingRect(self.koseler)
        return x, y, w, h


def _kontur_adaylarini_ekle(adaylar, konturlar, mavi, h, w):
    for kontur in konturlar:
        alan = cv2.contourArea(kontur)
        if not 220 <= alan <= h * w / 5:
            continue
        merkez, boyut, aci = rect = cv2.minAreaRect(kontur)
        kisa, uzun = sorted(boyut)
        if kisa < 8 or uzun < 36 or not 2.5 <= uzun / kisa <= 7.8:
            continue
        doluluk = alan / (kisa * uzun)
        uzun_kenar_acisi = aci + (90 if boyut[0] < boyut[1] else 0)
        yatay_aci = (uzun_kenar_acisi + 90) % 180 - 90
        if doluluk < .60 or abs(yatay_aci) > 35:
            continue
        puan = doluluk - .08 * abs(uzun / kisa - 4.6) + .08 * min(uzun / (w * .18), 1)
        # Ülke şeridi görünüyorsa benzer boyuttaki ızgara ve bina çizgilerinin önüne al.
        radyan = np.deg2rad(yatay_aci)
        sol_x = merkez[0] - .50 * uzun * np.cos(radyan)
        sol_y = merkez[1] - .50 * uzun * np.sin(radyan)
        serit = mavi[max(0, int(sol_y - .35 * kisa)):max(0, int(sol_y + .35 * kisa)),
                     max(0, int(sol_x - .07 * uzun)):max(0, int(sol_x + .06 * uzun))]
        if serit.size and cv2.countNonZero(serit) > .28 * serit.size:
            puan += .25
        adaylar.append((puan, merkez, uzun, kisa, rect))


def plaka_bolgeleri(rgb):
    """Zemin, dikey karakter gradyanı ve geometriye göre dikdörtgen adayları çıkar."""
    h, w = rgb.shape[:2]
    hsv = cv2.cvtColor(rgb, cv2.COLOR_RGB2HSV)
    mavi = cv2.inRange(hsv, (95, 85, 45), (135, 255, 255))
    cekirdek = cv2.getStructuringElement(cv2.MORPH_RECT, (max(5, min(19, w // 80) | 1), 3))
    adaylar = []
    for parlaklik in (95, 115, 135, 145, 160, 175, 185, 205):
        maske = cv2.inRange(hsv, (0, 0, parlaklik), (179, 105, 255))
        kapali = cv2.morphologyEx(maske, cv2.MORPH_CLOSE, cekirdek)
        for kaynak in (maske, kapali):
            konturlar, _ = cv2.findContours(kaynak, cv2.RETR_LIST, cv2.CHAIN_APPROX_SIMPLE)
            _kontur_adaylarini_ekle(adaylar, konturlar, mavi, h, w)

    # Gölgede veya koyu zeminde kalan plakalar için Blackhat + dikey Sobel gradyanı.
    gri = cv2.cvtColor(rgb, cv2.COLOR_RGB2GRAY)
    bh_cekirdek = cv2.getStructuringElement(cv2.MORPH_RECT, (max(13, min(25, w // 28) | 1), 5))
    bh = cv2.morphologyEx(gri, cv2.MORPH_BLACKHAT, bh_cekirdek)
    grad = np.absolute(cv2.Sobel(bh, cv2.CV_32F, 1, 0, ksize=3))
    azami = float(grad.max())
    if azami > 0:
        grad_u8 = (255 * (grad / azami)).astype(np.uint8)
        grad_kapali = cv2.morphologyEx(grad_u8, cv2.MORPH_CLOSE, bh_cekirdek)
        _, grad_esik = cv2.threshold(grad_kapali, 0, 255, cv2.THRESH_BINARY | cv2.THRESH_OTSU)
        grad_esik = cv2.morphologyEx(grad_esik, cv2.MORPH_OPEN, cv2.getStructuringElement(cv2.MORPH_RECT, (3, 3)))
        grad_esik = cv2.morphologyEx(grad_esik, cv2.MORPH_CLOSE, bh_cekirdek)
        konturlar, _ = cv2.findContours(grad_esik, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        _kontur_adaylarini_ekle(adaylar, konturlar, mavi, h, w)

    bolgeler = []
    secilen = []
    for _, merkez, uzun, kisa, rect in sorted(adaylar, key=lambda a: a[0], reverse=True):
        if any(np.hypot(merkez[0] - x, merkez[1] - y) < uzun * .18 and
               abs(uzun - uw) < uzun * .45 for (x, y), uw in secilen):
            continue
        noktalar = cv2.boxPoints(rect)
        noktalar = noktalar[noktalar[:, 0].argsort()]
        sol = noktalar[:2][noktalar[:2, 1].argsort()]
        sag = noktalar[2:][noktalar[2:, 1].argsort()]
        koseler = np.float32([sol[0], sag[0], sag[1], sol[1]])
        x, y, kw, kh = cv2.boundingRect(koseler)
        sol_serit = mavi[max(0, y):min(h, y + kh), max(0, x):min(w, x + max(1, int(kw * .18)))]
        if sol_serit.size and cv2.countNonZero(sol_serit) > .15 * sol_serit.size:
            sutunlar = np.where(sol_serit.mean(axis=0) > 40)[0]
            if len(sutunlar):
                kayma = min(.16, (int(sutunlar[-1]) + 2) / max(kw, 1))
                koseler[0] = koseler[0] + (koseler[1] - koseler[0]) * kayma
                koseler[3] = koseler[3] + (koseler[2] - koseler[3]) * kayma
                uzun = uzun * (1 - kayma)
        bolgeler.append(PlakaBolgesi(koseler, uzun, kisa))
        secilen.append((merkez, uzun))
        if len(bolgeler) == 5:
            break
    return bolgeler


def plaka_kirp(gri, bolge, kenar_paylari):
    """Plakayı hizala ve karakterleri OCR için büyüt."""
    donusum, boyut = plaka_perspektifi(bolge, kenar_paylari)
    return cv2.warpPerspective(gri, donusum, boyut, flags=cv2.INTER_CUBIC, borderValue=255)


def plaka_perspektifi(bolge, kenar_paylari):
    h = 84
    w = round(h * bolge.genislik / bolge.yukseklik)
    pay_x, pay_y = w * kenar_paylari[0], h * kenar_paylari[1]
    hedef = np.float32([
        [-pay_x, -pay_y], [w - 1 + pay_x, -pay_y],
        [w - 1 + pay_x, h - 1 + pay_y], [-pay_x, h - 1 + pay_y],
    ])
    return cv2.getPerspectiveTransform(bolge.koseler, hedef), (w, h)


def plaka_satiri_egimi(gri, sol, ust, h):
    y1 = max(0, round(ust - .9 * h))
    alan = gri[y1:round(ust + 1.65 * h), sol:round(sol + 5.4 * h)]
    if min(alan.shape) < 8:
        return 0
    kenarlar = cv2.Canny(alan, 40, 90)
    cizgiler = cv2.HoughLinesP(kenarlar, 1, np.pi / 180, max(8, h // 2),
                              minLineLength=round(1.4 * h), maxLineGap=max(3, h // 5))
    if cizgiler is None:
        return 0
    ust_kenarlar, alt_kenarlar = [], []
    for x1, ya, x2, yb in cizgiler[:, 0]:
        if abs(x2 - x1) < 1.4 * h or min(x1, x2) > 1.6 * h:
            continue
        egim = (int(yb) - int(ya)) / (int(x2) - int(x1))
        kesisim = (y1 + ya - egim * x1 - ust) / h
        if abs(egim) > .34:
            continue
        if -.35 <= kesisim <= .14:
            ust_kenarlar.append(egim)
        elif .74 <= kesisim <= 1.22:
            alt_kenarlar.append(egim)
    egimler = ust_kenarlar or alt_kenarlar
    return float(np.median(egimler)) if egimler else 0


def mavi_serit_bolgeleri(rgb, gri):
    """Parlak zemin bulunamadığında plakanın solundaki ülke şeridinden ilerle."""
    h, w = gri.shape
    hsv = cv2.cvtColor(rgb, cv2.COLOR_RGB2HSV)
    maske = cv2.inRange(hsv, (95, 85, 45), (135, 255, 255))
    konturlar, _ = cv2.findContours(maske, cv2.RETR_LIST, cv2.CHAIN_APPROX_SIMPLE)
    seritler = []
    for kontur in konturlar:
        x, y, en, boy = cv2.boundingRect(kontur)
        if not max(8, h * .016) <= boy <= h * .28 or not .16 <= en / boy <= .85:
            continue
        doluluk = cv2.contourArea(kontur) / (en * boy)
        if doluluk < .55 or x + en + 2.3 * boy > w:
            continue
        puan = doluluk - abs(en / boy - .39) + min(boy / (h * .13), 1) * .16
        seritler.append((puan, x, y, en, boy, kontur))

    for _, x, y, en, boy, kontur in sorted(seritler, key=lambda serit: serit[0], reverse=True)[:4]:
        sol = round(x + en * .72)
        genislik = min(5.4 * boy, w - sol)
        egim = plaka_satiri_egimi(gri, sol, y, boy)
        ust = np.array([sol, y - .20 * boy])
        alt = np.array([sol, y + 1.07 * boy])
        serit = cv2.boxPoints(cv2.minAreaRect(kontur))
        serit = serit[serit[:, 1].argsort()]
        sag_ust = serit[:2][serit[:2, 0].argmax()]
        sag_alt = serit[2:][serit[2:, 0].argmax()]
        dikey = sag_alt - sag_ust
        if abs(dikey[0]) > .08 * boy and dikey[1] > .7 * boy:
            pay = np.array([.25 * en, 0])
            ust = sag_ust - .20 * dikey - pay
            alt = sag_alt + .07 * dikey - pay
        yatay = np.array([genislik, egim * genislik])
        koseler = np.float32([ust, ust + yatay, alt + yatay, alt])
        yield PlakaBolgesi(koseler, genislik, float(np.linalg.norm(alt - ust)))


@lru_cache(maxsize=1)
def amblem_sablonlari():
    sablonlar = {}
    dizin = Path(__file__).with_name("amblem_maskeleri")
    for marka, ad in AMBLEMLER.items():
        yol = dizin / f"{ad}.png"
        if not yol.is_file():
            continue
        veri = np.frombuffer(yol.read_bytes(), np.uint8)
        maske = cv2.imdecode(veri, cv2.IMREAD_GRAYSCALE)
        x, y, en, boy = cv2.boundingRect(maske)
        maske = maske[y:y + boy, x:x + en]
        kenarlar = []
        for genislik in range(29, 63, 3):
            for oran in (.83, .95, 1.07):
                yukseklik = round(genislik * boy / en * oran)
                if yukseklik < 10:
                    continue
                bicim = cv2.resize(maske, (genislik, yukseklik), interpolation=cv2.INTER_AREA)
                bicim = cv2.copyMakeBorder(bicim, 3, 3, 3, 3, cv2.BORDER_CONSTANT, value=0)
                h, w = bicim.shape
                for aci in (-8, 0, 8):
                    donusum = cv2.getRotationMatrix2D(((w - 1) / 2, (h - 1) / 2), aci, 1)
                    sablon = cv2.warpAffine(bicim, donusum, (w, h))
                    kenar = cv2.Canny(sablon, 65, 150).astype(np.float32) / 255
                    if kenar.sum() >= 15:
                        kenarlar.append((kenar, float(kenar.sum()), sablon))
        sablonlar[marka] = kenarlar
    return sablonlar


def amblem_ara(gri, plaka_kutusu):
    """Dar arama alanında şekil/kenar eşleşmesi, doluluk korelasyonu ve sınıflar arası fark kullan."""
    x, y, w, _ = plaka_kutusu
    if w < 36:
        return None
    merkez = x + w / 2
    x1 = max(0, int(merkez - .69 * w))
    x2 = min(gri.shape[1], int(merkez + .69 * w))
    y1 = max(0, int(y - 1.05 * w))
    y2 = max(0, int(y - .03 * w))
    if x2 - x1 < 12 or y2 - y1 < 10:
        return None
    oran = 110 / w
    bolge = cv2.resize(gri[y1:y2, x1:x2], None, fx=oran, fy=oran, interpolation=cv2.INTER_CUBIC)
    kontrast = cv2.createCLAHE(clipLimit=2.0, tileGridSize=(5, 4)).apply(bolge)
    kenar = cv2.Canny(cv2.GaussianBlur(kontrast, (3, 3), 0), 42, 110)
    mesafe = cv2.distanceTransform(255 - kenar, cv2.DIST_L2, 3)
    yakinlik = .7 * (mesafe <= 1.35).astype(np.float32) + .3 * (mesafe <= .7).astype(np.float32)
    en_iyi = []
    for marka, sablonlar in amblem_sablonlari().items():
        puan = 0
        for sablon_kenar, toplam, sablon_dolu in sablonlar:
            if any(a > b for a, b in zip(sablon_kenar.shape, yakinlik.shape)):
                continue
            kenar_uyumu = cv2.matchTemplate(yakinlik, sablon_kenar, cv2.TM_CCORR) / toplam
            dolu_uyumu = cv2.matchTemplate(kontrast, sablon_dolu, cv2.TM_CCOEFF_NORMED)
            # Metalik/krom logolarda hem kenar hem de parlak iç doluluk yüksek korelasyon verir.
            # Arka plan ızgara çizgileri ise yüksek kenar yoğunluğuna rağmen düşük doluluk korelasyonunda kalır.
            birlesik = np.where(
                dolu_uyumu >= .48,
                np.maximum(kenar_uyumu, .58 * kenar_uyumu + .85 * dolu_uyumu),
                np.where(dolu_uyumu >= .18, kenar_uyumu, kenar_uyumu * .85),
            )
            puan = max(puan, float(birlesik.max()))
        en_iyi.append((puan, marka))
    en_iyi.sort(reverse=True)
    if len(en_iyi) < 2:
        return None
    (puan, marka), (ikinci, _) = en_iyi[:2]
    if puan >= .76 and puan - ikinci >= .035:
        return marka, min(100, round(puan * 100))
    return None
