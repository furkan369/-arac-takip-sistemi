from datetime import timedelta
from decimal import Decimal
from io import BytesIO
import os
from pathlib import Path
import shutil
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from fastapi.testclient import TestClient
from PIL import Image, ImageDraw, ImageFont
from sqlalchemy import create_engine, func, select
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

os.environ.setdefault("SECRET_KEY", "yalnizca-testler-icin-gecici-anahtar")
os.environ.setdefault("HATA_AYIKLAMA_MODU", "false")

from migrations.yakit_fisleri import uygula
from sunucu.ana import uygulama
from sunucu.ayarlar import ayarlar
from sunucu.modeller.arac import Araclar
from sunucu.modeller.kullanici import Kullanicilar
from sunucu.modeller.servis import utc_simdi
from sunucu.modeller.yakit_takibi import YakitFisi, Yakit_Takibi
from sunucu.semalar.servis_sema import bugun
from sunucu.servis_gorevleri import gecici_dosyalari_temizle
from sunucu.servisler.auth_servisi import sifre_hashle
from sunucu.servisler.yakit_analizi import araliklar_hesapla
from sunucu.servisler.yakit_fisi_ayristir import fis_ayristir, gostergeden_km
from sunucu.servisler.yakit_fisi_ocr import belgeyi_oku, metni_duzelt, okunabilir_satirlar
from sunucu.veritabani import Base, veritabani_baglantisi_al
import numpy as np


ORNEK = """BOSTANCILAR PETROL
TARİH 21.06.2024 SAAT 18:16
PLAKA 52ACG293
VP DIESEL
ALINAN YAKIT 18,440 L
BİRİM FİYAT 40,68 TL/L
YAKIT İŞLEM TUTARI 750,00 TL
KDV 125,00 TL
AYLIK İŞLEM TOPLAMI 1.250,00 TL
FİŞ NO 01327"""
SIFRE = "Test-Akaryakit-85!"
TURKCE_FONT = next((p for p in (
    Path(os.environ.get("SystemRoot", "C:/Windows")) / "Fonts/cour.ttf",
    Path("/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf"),
) if p.is_file()), None)
GERCEK_OCR = bool(shutil.which(ayarlar.TESSERACT_YOLU) and TURKCE_FONT)


def ayris(metin):
    return fis_ayristir([(satir, 95) for satir in metin.splitlines()])


def belge_gorseli(metin, *, zemin=250, aci=0):
    font = ImageFont.truetype(str(TURKCE_FONT), 39) if TURKCE_FONT else ImageFont.load_default(size=42)
    img = Image.new("L", (1000, len(metin.splitlines()) * 62 + 120), zemin)
    ciz = ImageDraw.Draw(img)
    for i, satir in enumerate(metin.splitlines()):
        ciz.text((62, 56 + i * 62), satir, font=font, fill=28)
    return img.rotate(aci, expand=True, fillcolor=zemin, resample=Image.Resampling.BICUBIC).convert("RGB")


def png(img):
    b = BytesIO()
    img.save(b, format="PNG")
    return b.getvalue()


class AyristirmaTesti(unittest.TestCase):
    def test_ornek_fiste_kdv_aylik_toplam_ve_litre_ayrimi(self):
        r = ayris(ORNEK)
        self.assertEqual(r["durum"], "okundu")
        alan = r["alanlar"]
        self.assertEqual({a: alan[a] for a in ("toplam_tutar", "kdv_tutari", "aylik_islem_toplami", "litre",
                                                "birim_fiyat", "plaka", "urun_adi", "yakit_turu", "saat")}, {
            "toplam_tutar": "750.00", "kdv_tutari": "125.00", "aylik_islem_toplami": "1250.00",
            "litre": "18.440", "birim_fiyat": "40.68", "plaka": "52ACG293", "urun_adi": "VP DIESEL",
            "yakit_turu": "Motorin", "saat": "18:16:00",
        })

    def test_farkli_formatlar_market_ve_indirim(self):
        tablo = ayris("SHELL\n21/06/2024 18:16\n45.500 LT X 40.50\nKURŞUNSUZ 95 1842.75\nSU 50,00\nTOPLAM 1.892,75")
        self.assertEqual(tablo["alanlar"]["toplam_tutar"], "1842.75")
        self.assertEqual(tablo["alanlar"]["yakit_turu"], "Benzin")
        lpg = ayris("OPET\n2024-06-21\nLPG\n20,000 L\n25,00 TL/L\nYAKIT TUTARI 500,00\nİNDİRİM 10,00\nÖDENEN 490,00")
        self.assertEqual(lpg["alanlar"]["toplam_tutar"], "490.00")
        self.assertEqual(lpg["alanlar"]["yakit_turu"], "LPG")
        self.assertTrue(lpg["uyarilar"])
        market = ayris("MARKET SATIŞ\nSU 20,00\nTOPLAM 20,00")
        self.assertEqual(market["durum"], "yakit_bulunamadi")
        self.assertNotIn("toplam_tutar", market["alanlar"])

    def test_coklu_yakit_ve_dusuk_guven(self):
        karisik = ayris("OPET\n21.06.2024\nMOTORİN 20 L X 40,00 800,00\nLPG 15 L X 25,00 375,00")
        self.assertNotIn("toplam_tutar", karisik["alanlar"])
        self.assertIn("litre", karisik["eksik"])
        dusuk = fis_ayristir([(s, 49) for s in ORNEK.splitlines()])
        self.assertIn("toplam_tutar", dusuk["dusuk_guven"])

    def test_dar_termal_fis_sutunlari_ve_ocr_isaretleri(self):
        metin = """ÖRNEK AKAR. TİC.
TİCARET SİCİL NO: 1010
21-03-2020 SAAT: 13:57
FİŞ NO: 124
S5 AB 2O1
29,900 LT X 5,520
ULTRA MOTORIN 418 #165,05
KDU #25,18 |
TOP #165,05
NAKİT *165,05
POMPA: 005
OPET MOBIL ODEME"""
        sonuc = ayris(metin)
        alan = sonuc["alanlar"]
        self.assertEqual((alan["litre"], alan["birim_fiyat"], alan["toplam_tutar"]), ("29.900", "5.520", "165.05"))
        self.assertEqual((alan["istasyon"], alan["yakit_turu"], alan["kdv_tutari"]), ("Opet", "Motorin", "25.18"))
        self.assertEqual((alan["plaka"], alan["pompa_no"]), ("55AB201", "005"))
        self.assertIn("plaka", sonuc["dusuk_guven"])
        self.assertIn("kdv_tutari", sonuc["dusuk_guven"])
        yanlis = ayris(metin.replace("#25,18", "#425,18"))
        self.assertNotIn("kdv_tutari", yanlis["alanlar"])

    def test_vergi_oranini_dolum_saymaz(self):
        r = ayris("SHELL\n02.06.2024\nBENZİN 95 18 X #165,05\nKDV 25,18\nTOP #165,05")
        self.assertNotIn("litre", r["alanlar"])
        self.assertNotIn("birim_fiyat", r["alanlar"])

    @unittest.skipUnless(GERCEK_OCR, "Tesseract veya Türkçe karakterli test yazı tipi bulunamadı")
    def test_renkli_zeminde_golgeli_ve_egik_fis(self):
        metin = """YILDIZ AKAR. TİC.
12-04-2025 SAAT: 16:21
31 AZ 234
30,125 LT X 41,00
EURO DIESEL %20 *1235,13
KDV *205,85
TOP *1235,13
NAKİT *1235,13
POMPA: 006
PETROL OFİSİ"""
        fis = belge_gorseli(metin).crop((20, 15, 680, 695)).convert("RGB")
        # Ton farkı, geniş desenli zemin ve açılı kenarlar kâğıt fotoğrafını temsil eder.
        perde = Image.new("L", fis.size, 0)
        ImageDraw.Draw(perde).rectangle((0, 360, fis.width, 480), fill=82)
        fis.paste((95, 95, 95), mask=perde)
        ortam = Image.new("RGB", (850, 810), "#c29c77")
        ortam.paste(fis, (110, 70))
        fiili = ortam.rotate(7, Image.Resampling.BICUBIC, expand=True, fillcolor="#c29c77")
        alan = belgeyi_oku(fiili)["alanlar"]
        self.assertEqual((Decimal(alan["litre"]), Decimal(alan["birim_fiyat"]), Decimal(alan["toplam_tutar"])),
                         (Decimal("30.125"), Decimal("41.00"), Decimal("1235.13")))

    def test_gosterge_yalnizca_toplam_kilometre(self):
        r = gostergeden_km([("MENZIL 330 KM", 98), ("TRIP 110.4 KM", 97), ("ODO 50.123 KM", 95)])
        self.assertEqual(r["km"], 50123)
        self.assertIsNone(gostergeden_km([("MENZIL 330 KM", 98), ("TRIP 50123 KM", 98)])["km"])

    @unittest.skipUnless(GERCEK_OCR, "Tesseract veya Türkçe karakterli test yazı tipi bulunamadı")
    def test_gercek_ocr_net_dusuk_isik_egik_ve_gosterge(self):
        for ad, zemin, aci in [("net", 250, 0), ("düşük ışık", 124, 0), ("eğik", 250, 7)]:
            with self.subTest(goruntu=ad):
                img = belge_gorseli(ORNEK, zemin=zemin, aci=aci)
                r = belgeyi_oku(img)
                alan = r["alanlar"]
                self.assertEqual(alan["plaka"], "52ACG293")
                self.assertEqual(Decimal(alan["litre"]), Decimal("18.440"))
                self.assertEqual(Decimal(alan["toplam_tutar"]), Decimal("750.00"))
                self.assertEqual(alan["yakit_turu"], "Motorin")
        img = belge_gorseli("TRIP 128.4 KM\nMENZİL 359 KM\nODO 50.123 KM")
        self.assertEqual(belgeyi_oku(img, gosterge=True)["km"], 50123)

    @unittest.skipUnless(GERCEK_OCR, "Tesseract veya Türkçe karakterli test yazı tipi bulunamadı")
    def test_gercek_ocr_farkli_fisler(self):
        for metin, tutar, tur in [
            ("SHELL\n21/06/2024 18:16\n45.500 LT X 40.50\nKURŞUNSUZ 95 1842.75\nSU 50,00\nTOPLAM 1.892,75", "1842.75", "Benzin"),
            ("OPET\n2024-06-21\nLPG\n20,000 L\n25,00 TL/L\nYAKIT TUTARI 500,00\nİNDİRİM 10,00\nÖDENEN 490,00", "490.00", "LPG"),
        ]:
            with self.subTest(tur=tur):
                alan = belgeyi_oku(belge_gorseli(metin))["alanlar"]
                self.assertEqual(Decimal(alan["toplam_tutar"]), Decimal(tutar))
                self.assertEqual(alan["yakit_turu"], tur)

    def test_tam_depo_beklenen_araliklar_ve_sayac_degisiminde_kesinti(self):
        def kayit(id_, km, litre, tutar, tam):
            return SimpleNamespace(id=id_, km=km, litre=Decimal(litre), toplam_tutar=Decimal(tutar),
                                   tarih=bugun(), tam_depo=tam, yakit_turu="Motorin")
        kayitlar = [
            kayit(1, 49511, "50", "2200", True), kayit(2, 49811, "20", "810", False),
            kayit(3, 50123, "25.5", "1032.75", True), kayit(4, 50735, "41.5", "1800", True),
        ]
        araliklar, sorun = araliklar_hesapla(kayitlar, {})
        self.assertFalse(sorun)
        self.assertEqual(len(araliklar), 2)
        ilk = araliklar[0]
        self.assertEqual((ilk["mesafe"], ilk["litre"], ilk["tutar"]), (612, Decimal("45.5"), Decimal("1842.75")))
        self.assertEqual(round(ilk["tuketim"], 2), Decimal("7.43"))
        self.assertEqual(round(ilk["yuz_km_maliyeti"], 2), Decimal("301.10"))
        self.assertEqual(round(500 * ilk["km_maliyeti"], 2), Decimal("1505.51"))
        kopuk, _ = araliklar_hesapla(kayitlar, {3: {"km_duzeltme_gerekcesi": "Sayaç değişti."}})
        self.assertEqual(len(kopuk), 1)


class FisApiTesti(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.parola = sifre_hashle(SIFRE)

    def setUp(self):
        engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
        Base.metadata.create_all(engine, tables=[t for t in Base.metadata.sorted_tables if t.name != "yakit_fisleri"])
        with engine.begin() as baglanti:
            uygula(baglanti)
            uygula(baglanti)
        self.addCleanup(engine.dispose)
        self.Session = sessionmaker(engine, autoflush=False)
        def oturum():
            with self.Session() as db:
                yield db
        uygulama.dependency_overrides[veritabani_baglantisi_al] = oturum
        self.addCleanup(uygulama.dependency_overrides.clear)
        self.client = TestClient(uygulama)
        self.addCleanup(self.client.close)
        with self.Session.begin() as db:
            k = Kullanicilar(email="yakit@example.com", ad_soyad="Sahip", sifre_hash=self.parola)
            b = Kullanicilar(email="diger@example.com", ad_soyad="Diğer", sifre_hash=self.parola)
            db.add_all([k, b])
            db.flush()
            a = Araclar(kullanici_id=k.id, plaka="52ACG293", marka="Hyundai", model="i20", yil=2020, km=65000)
            c = Araclar(kullanici_id=b.id, plaka="06ABC123", marka="Toyota", model="Corolla", yil=2020, km=1000)
            db.add_all([a, c])
            db.flush()
            self.arac, self.baska_arac = a.id, c.id
        self.kimlik = self.giris("yakit@example.com")
        self.baska = self.giris("diger@example.com")
        self.foto = png(belge_gorseli(ORNEK))

    def giris(self, email):
        r = self.client.post("/api/v1/auth/giris", json={"email": email, "sifre": SIFRE})
        return {"Authorization": "Bearer " + r.json()["access_token"]}

    def istek(self, method, path, durum=200, kimlik=None, **kwargs):
        r = self.client.request(method, "/api/v1/yakit" + path, headers=self.kimlik if kimlik is None else kimlik, **kwargs)
        self.assertEqual(r.status_code, durum, r.text[:350])
        return r

    def tara(self, foto=None, kimlik=None, ocr=None):
        with patch("sunucu.servisler.yakit_fisi_ocr.belgeyi_oku", return_value=ocr or ayris(ORNEK)):
            return self.istek("POST", "/fisler/analiz", kimlik={**(kimlik or self.kimlik), "Content-Type": "image/png"},
                              content=foto or self.foto).json()

    def veri(self, **fark):
        return {**dict(arac_id=self.arac, tarih="2024-06-21", saat="18:16", km=50123, litre="18.440",
                       fiyat="40.68", toplam_tutar="750.00", yakit_turu="Motorin", istasyon="Bostancılar Petrol",
                       tam_depo=True, fis_no="01327", fotografi_sakla=True), **fark}

    def test_kendi_araci_onay_saklama_yetki_ve_tekrar(self):
        fis = self.tara()
        self.assertEqual(fis["onerilen_arac_id"], self.arac)
        with self.Session() as db:
            self.assertEqual(db.scalar(select(func.count()).select_from(Yakit_Takibi)), 0)
        self.assertIsNone(self.tara(kimlik=self.baska)["onerilen_arac_id"])
        yol = f"/fisler/{fis['fis_id']}/onayla"
        self.istek("POST", yol, 404, self.baska, json=self.veri())
        self.istek("POST", yol, 403, json=self.veri(arac_id=self.baska_arac))
        self.istek("POST", yol, 422, json={a: b for a, b in self.veri().items() if a != "tam_depo"})
        r = self.istek("POST", yol, 201, json=self.veri()).json()
        yakit = r["id"]
        self.assertEqual(self.istek("POST", yol, 201, json=self.veri()).json()["id"], yakit)
        self.assertEqual(self.tara()["mukerrer"]["yakit_id"], yakit)
        with self.Session() as db:
            self.assertEqual(db.get(Araclar, self.arac).km, 65000)
            self.assertEqual(db.get(Yakit_Takibi, yakit).litre, Decimal("18.440"))
        gecmis = self.istek("GET", f"/arac/{self.arac}/gecmis?kayit_id={yakit}").json()[0]
        self.assertTrue(gecmis["fotograf_var"])
        self.assertEqual(gecmis["fis"]["urun_adi"], "VP DIESEL")
        self.istek("GET", f"/{yakit}/fis-fotografi", 404, self.baska)
        self.assertEqual(self.istek("GET", f"/{yakit}/fis-fotografi").headers["Cache-Control"], "private, no-store")
        self.istek("DELETE", f"/{yakit}/fis-fotografi")
        self.istek("GET", f"/{yakit}/fis-fotografi", 404)
        self.istek("DELETE", f"/{yakit}")
        self.assertEqual(self.istek("GET", f"/arac/{self.arac}/gecmis?kayit_id={yakit}").json(), [])
        yeniden_taslak = self.tara()
        self.assertIsNone(yeniden_taslak["mukerrer"])
        self.istek("DELETE", f"/fisler/{yeniden_taslak['fis_id']}")
        self.istek("DELETE", f"/fisler/{yeniden_taslak['fis_id']}", 404)

    def test_benzer_islem_uyarisi_tutar_onayi_ve_fotograf_izni(self):
        ilk = self.tara()
        yol = f"/fisler/{ilk['fis_id']}/onayla"
        r = self.istek("POST", yol, 409, json=self.veri(toplam_tutar="700.00")).json()["detail"]
        self.assertEqual(r["kod"], "tutar_farki")
        r = self.istek("POST", yol, 201, json=self.veri(toplam_tutar="700.00", tutar_farkini_onayla=True,
                                                      fotografi_sakla=False)).json()
        self.istek("GET", f"/{r['id']}/fis-fotografi", 404)
        yeni = self.tara(png(belge_gorseli(ORNEK, zemin=235)))
        ikinci = f"/fisler/{yeni['fis_id']}/onayla"
        veri = self.veri(toplam_tutar="700.00", tutar_farkini_onayla=True)
        r = self.istek("POST", ikinci, 409, json=veri).json()["detail"]
        self.assertEqual(r["kod"], "benzer_fis")
        self.istek("POST", ikinci, 201, json={**veri, "benzer_kaydi_onayla": True})

    def test_bir_ay_arayla_iki_kismi_fisten_tuketim_tahmini(self):
        ilk_fis = self.tara()["fis_id"]
        ilk = self.istek("POST", f"/fisler/{ilk_fis}/onayla", 201,
                         json=self.veri(tam_depo=False)).json()["id"]
        yol = f"/arac/{self.arac}/ozet"
        self.assertIsNone(self.istek("GET", yol).json()["son_iki_dolum"])

        ikinci_fis = self.tara(png(belge_gorseli(ORNEK, zemin=235)))["fis_id"]
        ikinci = self.istek("POST", f"/fisler/{ikinci_fis}/onayla", 201,
                            json=self.veri(tarih="2024-07-21", km=50621, litre="20", fiyat="40.00",
                                           toplam_tutar="800.00", tam_depo=False)).json()["id"]
        ozet = self.istek("GET", yol).json()
        karsilastirma = ozet["son_iki_dolum"]
        self.assertEqual(karsilastirma["km_farki"], 498)
        self.assertEqual(karsilastirma["toplam_litre"], 38.44)
        self.assertEqual(karsilastirma["toplam_tutar"], 1550)
        self.assertEqual([k["id"] for k in karsilastirma["kayitlar"]], [ilk, ikinci])
        self.assertEqual([k["fiyat"] for k in karsilastirma["kayitlar"]], [40.68, 40])
        tahmin = karsilastirma["tahmin"]
        self.assertEqual((tahmin["litre"], tahmin["tutar"], tahmin["mesafe"]), (20, 800, 498))
        self.assertAlmostEqual(tahmin["tuketim"], 2000 / 498)
        self.assertAlmostEqual(tahmin["km_maliyeti"], 800 / 498)
        self.assertAlmostEqual(tahmin["yuz_km_maliyeti"], 80000 / 498)
        self.assertIsNone(ozet["son_aralik"])
        self.assertIsNone(ozet["tuketim_degisim"])
        self.assertIsNone(self.istek("GET", f"/{ikinci}").json()["ortalama_tuketim"])

        for gecersiz in ({"km": 50123}, {"km": 50122}, {"yakit_turu": "Benzin"}):
            with self.subTest(gecersiz=gecersiz):
                self.istek("PUT", f"/{ikinci}", json={"km": 50621, "yakit_turu": "Motorin", **gecersiz})
                self.assertIsNone(self.istek("GET", yol).json()["son_iki_dolum"]["tahmin"])
        self.istek("PUT", f"/{ikinci}", json={"yakit_turu": "Motorin"})
        with self.Session.begin() as db:
            fis = db.get(YakitFisi, ikinci_fis)
            fis.alanlar = {**fis.alanlar, "km_duzeltme_gerekcesi": "Sayaç değişti."}
        self.assertIsNone(self.istek("GET", yol).json()["son_iki_dolum"]["tahmin"])
        with self.Session.begin() as db:
            fis = db.get(YakitFisi, ikinci_fis)
            fis.alanlar = {**fis.alanlar, "km_duzeltme_gerekcesi": None}

        for kayit in (ilk, ikinci):
            self.istek("PUT", f"/{kayit}", json={"tam_depo": True})
        ozet = self.istek("GET", yol).json()
        self.assertEqual(ozet["gecerli_aralik_sayisi"], 1)
        self.assertIsNone(ozet["son_iki_dolum"]["tahmin"])
        self.assertEqual(ozet["son_aralik"]["litre"], 20)
        self.assertIsNone(ozet["tuketim_degisim"])

    def test_manuel_kayit_duzenleme_aylik_toplam_ve_kilometre(self):
        def manuel(tarih, km, litre, tutar, tam):
            return self.istek("POST", "/", 201, json=dict(arac_id=self.arac, tarih=tarih.isoformat(), km=km,
                litre=litre, fiyat="40.50", toplam_tutar=tutar, yakit_turu="Motorin", tam_depo=tam)).json()
        bugun_ = bugun()
        ilk = manuel(bugun_ - timedelta(days=5), 64000, "50", "2000", True)
        yol = f"/arac/{self.arac}/ozet"
        self.assertIsNone(self.istek("GET", yol).json()["son_aralik"])
        manuel(bugun_ - timedelta(days=3), 64300, "20", "810", False)
        son = manuel(bugun_, 64612, "25.500", "1032.75", True)
        r = self.istek("GET", yol).json()
        self.assertEqual(float(r["son_aralik"]["litre"]), 45.5)
        self.assertEqual(r["son_aralik"]["mesafe"], 612)
        self.assertIsNone(r["tuketim_degisim"])
        self.assertGreaterEqual(float(r["aylik_harcama"]), 1032.75)
        self.istek("PUT", f"/{son['id']}", json={"toplam_tutar":"1000.00"})
        self.assertEqual(float(self.istek("GET", yol).json()["son_aralik"]["tutar"]), 1810)
        fis = self.tara()
        r = self.istek("POST", f"/fisler/{fis['fis_id']}/onayla", 409,
                       json=self.veri(tarih=bugun_.isoformat(), km=63000)).json()["detail"]
        self.assertEqual(r["kod"], "km_tutarsiz")
        self.istek("GET", yol, 403, self.baska)
        self.assertIsNone(ilk["ortalama_tuketim"])

    def test_hatalari_ve_suresi_dolan_taslagi(self):
        self.istek("POST", "/fisler/analiz", 415, {**self.kimlik,"Content-Type":"text/plain"}, content=b"hata")
        self.istek("POST", "/fisler/analiz", 422, {**self.kimlik,"Content-Type":"image/png"}, content=b"hata")
        self.istek("POST", "/fisler/analiz", 413, {**self.kimlik,"Content-Type":"image/png"},
                   content=b"x" * (5 * 1024 * 1024 + 1))
        fis = self.tara()
        with self.Session.begin() as db:
            db.get(YakitFisi, fis["fis_id"]).olusturulma = utc_simdi() - timedelta(days=2)
        self.istek("POST", f"/fisler/{fis['fis_id']}/onayla", 410, json=self.veri())
        with self.Session() as db:
            gecici_dosyalari_temizle(db)
            self.assertIsNone(db.get(YakitFisi, fis["fis_id"]))

    def test_eski_ocr_taslagi_ayni_fotografla_guncellenir(self):
        ilk = self.tara()
        with self.Session.begin() as db:
            fis = db.get(YakitFisi, ilk["fis_id"])
            fis.alanlar = {"alanlar": {}, "durum": "yakit_bulunamadi"}
        yeniden = self.tara()
        self.assertEqual(yeniden["fis_id"], ilk["fis_id"])
        self.assertEqual(yeniden["alanlar"]["toplam_tutar"], "750.00")
        with patch("sunucu.servisler.yakit_fisi_ocr.belgeyi_oku", side_effect=AssertionError("Tekrar OCR çalıştırıldı")):
            r = self.istek("POST", "/fisler/analiz", kimlik={**self.kimlik, "Content-Type": "image/png"},
                           content=self.foto)
        self.assertEqual(r.json()["fis_id"], ilk["fis_id"])


if __name__ == "__main__":
    unittest.main()
