from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
from io import BytesIO
import os
from pathlib import Path
import re
import shutil
import unittest
from unittest.mock import patch
from uuid import uuid4

from fastapi.testclient import TestClient
from PIL import Image, ImageDraw, ImageFont
from pypdf import PdfWriter
from sqlalchemy import create_engine, event, func, select, text
from sqlalchemy.engine import make_url
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

os.environ.setdefault("SECRET_KEY", "yalnizca-testler-icin-gecici-anahtar")
os.environ.setdefault("HATA_AYIKLAMA_MODU", "false")

from migrations.servis_platformu import uygula
from sunucu.ana import uygulama
from sunucu.modeller.arac import Araclar
from sunucu.modeller.kullanici import Kullanicilar
from sunucu.modeller.servis import BakimBildirimi, ServisDosyasi
from sunucu.semalar.servis_sema import bugun, turkiye_plakasi
from sunucu.servis_gorevleri import gecici_dosyalari_temizle
from sunucu.servisler import arac_gorseli
from sunucu.servisler.arac_gorseli import ayarlar, fotografi_incele, kirpilmis_satir_adayi, metin_adaylari
from sunucu.servisler.auth_servisi import sifre_hashle
from sunucu.servisler.servis_bakim import tarihli_bakimlari_degerlendir
from sunucu.veritabani import Base, veritabani_baglantisi_al


API = "/api/v1"
SIFRE = "Testi-Zn10!"
ARAC = {"plaka": "42 ABC 123", "marka": "Volkswagen", "model": "Golf", "yil": 2020, "km": 50_000}
MYSQL = os.environ.get("VIBE_TEST_MYSQL_URL")


def test_fotografi(metin=None):
    gorsel = Image.new("RGB", (860, 420), "#121d2b")
    ciz = ImageDraw.Draw(gorsel)
    ciz.rectangle((190, 135, 670, 280), fill="white", outline="#444444", width=3)
    if metin:
        ciz.text((430, 207), metin, anchor="mm", fill="black", font=ImageFont.load_default(size=62))
    return gorsel


def png(gorsel):
    cikti = BytesIO()
    gorsel.save(cikti, format="PNG")
    return cikti.getvalue()


class ServisPlatformuTesti(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if MYSQL:
            adres = make_url(MYSQL)
            if (adres.get_backend_name() != "mysql" or adres.host != "127.0.0.1" or adres.port in {None, 3306} or
                    not re.fullmatch(r"vibe_servis_test_[a-f0-9]{12}", adres.database or "")):
                raise ValueError("Testler yalnızca geçici loopback MySQL şemasında çalıştırılabilir.")
            cls.engine = create_engine(adres, isolation_level="READ COMMITTED")
        else:
            cls.engine = create_engine(
                "sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool,
            )

            @event.listens_for(cls.engine, "connect")
            def yabanci_anahtarlar(baglanti, _):
                baglanti.execute("PRAGMA foreign_keys=ON")
        cls.session = sessionmaker(cls.engine, autoflush=False)
        cls.sifre_hash = sifre_hashle(SIFRE)

    @classmethod
    def tearDownClass(cls):
        cls.engine.dispose()

    def setUp(self):
        Base.metadata.create_all(self.engine)
        self.addCleanup(Base.metadata.drop_all, self.engine)
        self.addCleanup(uygulama.dependency_overrides.clear)
        self.client = TestClient(uygulama)
        self.addCleanup(self.client.close)

        def oturum():
            with self.session() as db:
                yield db
        uygulama.dependency_overrides[veritabani_baglantisi_al] = oturum
        with self.session() as db:
            for ad in ("admin", "usta", "isletme", "diger-servis", "musteri", "baska"):
                db.add(Kullanicilar(
                    email=f"{ad}@example.com", ad_soyad=ad, sifre_hash=self.sifre_hash,
                    rol="admin" if ad == "admin" else "kullanici",
                ))
            db.commit()
        self.admin = self.giris("admin")
        self.servis = self.giris("isletme")
        self.usta = self.giris("usta")
        self.diger = self.giris("diger-servis")
        self.musteri = self.giris("musteri")
        self.baska = self.giris("baska")
        self.s1 = self.isletme_kur(self.servis, "Servis Bir")
        self.s2 = self.isletme_kur(self.diger, "Servis İki")

    def istek(self, method, yol, kullanici=None, beklenen=200, **kwargs):
        yanit = self.client.request(method, API + yol, headers=kullanici, **kwargs)
        self.assertEqual(yanit.status_code, beklenen, yanit.text[:300])
        return yanit

    def giris(self, ad):
        veri = self.istek("POST", "/auth/giris", json={"email": f"{ad}@example.com", "sifre": SIFRE}).json()
        return {"Authorization": "Bearer " + veri["access_token"]}

    def isletme_kur(self, sahip, ad):
        id_ = self.istek("GET", "/auth/me", sahip).json()["id"]
        servis = self.istek("POST", "/servis/isletmeler", self.admin, 201, json={"ad": ad, "sahip_id": id_}).json()
        return f"/servis/{servis['id']}"

    def arac_ekle(self, fotograf_id=None):
        veri = {**ARAC, "fotograf_id": fotograf_id}
        sonuc = self.istek("POST", self.s1 + "/araclar", self.servis, 201, json=veri).json()
        return sonuc["id"]

    def esle(self, id_):
        davet = self.istek("POST", self.s1 + f"/araclar/{id_}/esleme-daveti", self.servis, 201).json()
        self.istek("POST", "/aracim/esle", self.musteri, json={"plaka": ARAC["plaka"], "kod": davet["kod"]})
        return davet["kod"]

    def emir(self, arac_id, kullanici=None, servis=None, **alanlar):
        girdi = {
            "istek_id": str(uuid4()), "tarih": bugun().isoformat(), "km": ARAC["km"], "kategori": "Bakım",
            "islemler": ["Periyodik bakım", "Yağ filtresi değişimi"], **alanlar,
        }
        yol = (servis or self.s1) + f"/araclar/{arac_id}/is-emirleri"
        yanit = self.istek("POST", yol, kullanici or self.servis, 201, json=girdi)
        return yanit.json(), girdi

    def test_filo_ozeti_ve_arac_detayi_sahiplik(self):
        arac_id = self.arac_ekle()
        self.esle(arac_id)
        emir, _ = self.emir(arac_id, tutar="750.00")
        self.istek("POST", f"{self.s1}/araclar/{arac_id}/is-emirleri/{emir['id']}/tamamla", self.servis)
        self.istek("POST", "/harcamalar/", self.musteri, 201, json={
            "arac_id": arac_id, "kategori": "Otopark", "tarih": bugun().isoformat(), "tutar": "125.50",
        })

        ozet = "/istatistikler/filo-ozeti"
        self.assertEqual(self.istek("GET", ozet, self.musteri).json(),
                         {"bakim_sayisi": 1, "toplam_harcama": 875.50})
        self.assertEqual(self.istek("GET", ozet, self.baska).json(),
                         {"bakim_sayisi": 0, "toplam_harcama": 0})
        liste = self.istek("GET", "/araclar?sadece_aktifler=false", self.musteri).json()
        self.assertEqual((liste[0]["id"], liste[0]["km"], liste[0]["aktif_mi"]), (arac_id, ARAC["km"], True))
        detay = f"/araclar/{arac_id}/detay"
        self.assertEqual(self.istek("GET", detay, self.musteri).json()["servis_bakimlari"][0]["tutar"], 750)
        self.istek("GET", detay, self.baska, 403)

    def test_manuel_plaka_marka_ve_cift_kayit(self):
        self.assertEqual(turkiye_plakasi(" 42 abc-123 "), "42ABC123")
        with self.assertRaises(ValueError):
            turkiye_plakasi("82ABC123")
        with patch.object(ayarlar, "TESSERACT_YOLU", "olmayan-tesseract"):
            sonuc = self.istek(
                "POST", self.s1 + "/fotograf-analiz", {**self.servis, "Content-Type": "image/png"}, 201,
                content=png(test_fotografi()),
            ).json()
        self.assertIsNone(sonuc["plaka"])
        self.assertIsNone(sonuc["marka"])
        self.assertEqual(sonuc["plaka_durumu"], "ocr_kullanilamiyor")
        id_ = self.arac_ekle(sonuc["fotograf_id"])
        self.istek("POST", self.s1 + "/araclar", self.servis, 409, json={**ARAC, "plaka": "42-abc123"})
        arac = self.istek("POST", self.s1 + "/plaka-ara", self.servis, json={"plaka": "42abc123"}).json()["arac"]
        self.assertEqual(arac["id"], id_)
        detay = self.istek("GET", self.s1 + f"/araclar/{id_}", self.servis).json()
        self.assertEqual(detay["marka"], "Volkswagen")
        self.assertEqual(detay["fotograf_id"], sonuc["fotograf_id"])

    def test_fotograf_dosya_kurallari_ve_erisim(self):
        yukle = self.s1 + "/fotograf-analiz"
        baslik = {**self.servis, "Content-Type": "image/png"}
        self.istek("POST", yukle, baslik, 422, content=b"foto degil")
        self.istek("POST", yukle, baslik, 413, content=b"x" * (5 * 1024 * 1024 + 1))
        self.istek("POST", yukle, {**self.servis, "Content-Type": "text/html"}, 415, content=b"<html>")
        with patch.object(ayarlar, "TESSERACT_YOLU", "olmayan-tesseract"):
            foto = self.istek("POST", yukle, baslik, 201, content=png(test_fotografi())).json()["fotograf_id"]
        self.istek("GET", f"{self.s1}/dosyalar/{foto}", self.servis, 404)
        self.istek("POST", self.s2 + "/araclar", self.diger, 404, json={**ARAC, "fotograf_id": foto})
        id_ = self.arac_ekle(foto)
        self.esle(id_)
        yanit = self.istek("GET", f"/aracim/dosyalar/{foto}", self.musteri)
        self.assertEqual(yanit.headers["cache-control"], "private, no-store")
        self.assertEqual(yanit.headers["content-type"], "image/jpeg")
        self.istek("GET", f"/aracim/dosyalar/{foto}", self.baska, 404)
        self.istek("GET", f"{self.s2}/dosyalar/{foto}", self.diger, 404)
        with self.session() as db:
            foto_kaydi = db.get(ServisDosyasi, foto)
            foto_kaydi.olusturulma -= timedelta(days=2)
            db.commit()
            gecici_dosyalari_temizle(db)
            self.assertIsNotNone(db.get(ServisDosyasi, foto))

    def test_gercek_tesseract_plaka_ve_markasiz_gorsel(self):
        if not shutil.which(ayarlar.TESSERACT_YOLU):
            self.skipTest("Tesseract çalıştırılabilir dosyası kurulu değil.")
        sonuc = self.istek(
            "POST", self.s1 + "/fotograf-analiz", {**self.servis, "Content-Type": "image/png"}, 201,
            content=png(test_fotografi("42 ABC 123")),
        ).json()
        self.assertEqual(sonuc["plaka"], "42ABC123", sonuc)
        self.assertIsNone(sonuc["marka"])
        self.assertEqual(len(sonuc["plaka_bolgesi"]), 4)
        self.assertIsNone(fotografi_incele(test_fotografi())["plaka"])

    def test_kucuk_plaka_kirpma_ve_yazisiz_amblem(self):
        if not shutil.which(ayarlar.TESSERACT_YOLU):
            self.skipTest("Tesseract çalıştırılabilir dosyası kurulu değil.")
        gorsel = Image.new("RGB", (680, 450), "#222f41")
        ciz = ImageDraw.Draw(gorsel)
        ciz.ellipse((110, 75, 570, 520), fill="#9ba8b5")
        ciz.rectangle((164, 198, 516, 358), fill="#26313c")
        ciz.rectangle((266, 293, 418, 328), fill="#ededee", outline="#1f2328")
        ciz.rectangle((267, 295, 280, 326), fill="#10336a")
        ciz.text((348, 310), "06 KJ 507", anchor="mm", font=ImageFont.load_default(size=26), fill="#102030")
        maske_yolu = Path(arac_gorseli.__file__).with_name("amblem_maskeleri") / "hyundai.png"
        with Image.open(maske_yolu) as dosya:
            maske = dosya.convert("L")
        logo = maske.crop(maske.getbbox()).resize((53, 29))
        gorsel.paste("#e6edf2", (315, 252, 368, 281), logo)

        ocr = arac_gorseli.ocr_satirlari

        def tam_kare_bos(gorsel, bolumleme="3", zaman_asimi=6):
            if bolumleme == "3":
                return []
            return ocr(gorsel, bolumleme, zaman_asimi)

        with patch.object(arac_gorseli, "ocr_satirlari", side_effect=tam_kare_bos):
            sonuc = fotografi_incele(gorsel)
            self.assertEqual((sonuc["plaka"], sonuc["marka"], sonuc["marka_yontemi"]),
                             ("06KJ507", "Hyundai", "gorsel_amblem"))
            jpeg = BytesIO()
            gorsel.save(jpeg, format="JPEG", quality=65)
            sonuc = fotografi_incele(arac_gorseli.fotografi_dogrula(jpeg.getvalue(), "image/jpeg")[0])
            self.assertEqual((sonuc["plaka"], sonuc["marka"]), ("06KJ507", "Hyundai"))
            ciz.rectangle((309, 246, 375, 284), fill="#26313c")
            sonuc = fotografi_incele(gorsel)
            self.assertEqual(sonuc["plaka"], "06KJ507")
            self.assertIsNone(sonuc["marka"])

    def test_izgaradaki_egik_plaka_mavi_seritten_okunur(self):
        if not shutil.which(ayarlar.TESSERACT_YOLU):
            self.skipTest("Tesseract çalıştırılabilir dosyası kurulu değil.")
        gorsel = Image.new("RGB", (640, 380), "#233443")
        cizim = ImageDraw.Draw(gorsel)
        cizim.rectangle((65, 143, 600, 362), fill="#181819")
        for y in range(180, 360, 12):
            cizim.line((62, y, 601, y), fill="#545454", width=2)

        plaka = Image.new("RGB", (166, 45), "#24242a")
        cizim = ImageDraw.Draw(plaka)
        cizim.rectangle((2, 1, 163, 31), fill="#bababa")
        cizim.rectangle((2, 1, 14, 31), fill="#155298")
        cizim.text((19, 2), "42 BK 705", font=ImageFont.load_default(size=28), fill="#16161b")
        cizim.text((82, 32), "SERVIS", font=ImageFont.load_default(size=9), fill="#eee", anchor="ma")
        egik = plaka.transform(plaka.size, Image.Transform.AFFINE, (1, 0, 0, .049, 1, -2),
                               resample=Image.Resampling.BICUBIC, fillcolor="#24242a")
        gorsel.paste(egik, (374, 281))

        ocr = arac_gorseli.ocr_satirlari

        def tam_kare_bos(gorsel, bolumleme="3", zaman_asimi=6):
            return [] if bolumleme == "3" else ocr(gorsel, bolumleme, zaman_asimi)

        with patch.object(arac_gorseli, "plaka_bolgeleri", return_value=[]), \
                patch.object(arac_gorseli, "ocr_satirlari", side_effect=tam_kare_bos):
            sonuc = fotografi_incele(gorsel)
        self.assertEqual(sonuc["plaka"], "42BK705", sonuc)
        x, y, en, boy = sonuc["plaka_bolgesi"]
        self.assertGreaterEqual(x * gorsel.width, 389)
        self.assertLess((y + boy) * gorsel.height, 314)

    def test_kirpilmis_plakada_ocr_karakter_dogrulamasi(self):
        satir = [("06", 90, (0, 0, 20, 20)), ("KJ", 86, (25, 0, 20, 20)), ("O17", 74, (50, 0, 30, 20))]
        self.assertEqual(kirpilmis_satir_adayi(satir), ("06KJ017", 74, True))
        tr_satiri = [("TR", 92, (0, 0, 12, 20)), ("S5", 80, (16, 0, 20, 20)),
                     ("GL", 88, (40, 0, 20, 20)), ("39O", 78, (65, 0, 30, 20))]
        self.assertEqual(kirpilmis_satir_adayi(tr_satiri), ("55GL390", 78, True))
        satir[1] = ("K0", 86, (25, 0, 20, 20))
        self.assertIsNone(kirpilmis_satir_adayi(satir))

    def test_belge_erisim_ve_kayit_duzeltme(self):
        arac_id = self.arac_ekle()
        self.esle(arac_id)
        emir, _ = self.emir(arac_id, durum="devam")
        emir_yolu = self.s1 + f"/araclar/{arac_id}/is-emirleri/{emir['id']}"
        baslik = {**self.servis, "Content-Type": "application/pdf"}
        self.istek("POST", emir_yolu + "/dosyalar", baslik, 422, content=b"%PDF-gecersiz%%EOF")
        belge = PdfWriter()
        belge.add_blank_page(width=100, height=100)
        cikti = BytesIO()
        belge.write(cikti)
        sonuc = self.istek("POST", emir_yolu + "/dosyalar", baslik, 201, content=cikti.getvalue()).json()
        sahip_dosya_yolu = f"/aracim/dosyalar/{sonuc['id']}"
        self.istek("GET", sahip_dosya_yolu, self.musteri, 404)
        self.istek("POST", emir_yolu + "/tamamla", self.servis)
        yanit = self.istek("GET", sahip_dosya_yolu, self.musteri)
        self.assertTrue(yanit.headers["content-disposition"].startswith("attachment;"))
        self.assertEqual(yanit.content, cikti.getvalue())
        self.istek("POST", emir_yolu + "/iptal", self.servis, json={"gerekce": "Yanlış araç işlemi"})
        self.istek("GET", sahip_dosya_yolu, self.musteri, 404)
        self.assertEqual(self.istek("GET", f"/aracim/araclar/{arac_id}/gecmis", self.musteri).json(), [])
        self.assertEqual(self.istek("GET", emir_yolu.rsplit("/", 1)[0], self.servis).json()[0]["durum"], "iptal")

    def test_ocr_metin_bolgeleri_ve_bagimsiz_marka(self):
        satirlar = [[("42", 96, (20, 100, 30, 24)), ("ABC", 94, (56, 100, 51, 24)),
                     ("123", 92, (114, 100, 54, 24))], [("VOLKSWAGEN", 93, (30, 40, 110, 20))]]
        plakalar, markalar = metin_adaylari(satirlar, 250, 160)
        self.assertEqual(plakalar["42ABC123"][0], 92)
        self.assertEqual(markalar, {"Volkswagen": 93})
        self.assertEqual(metin_adaylari(satirlar[:1], 250, 160)[1], {})
        model_satiri = [[("TR41", 88, (10, 100, 40, 24)),
                         ("GL", 90, (56, 100, 38, 24)), ("390", 92, (100, 100, 46, 24))],
                        [("CLIO", 84, (40, 40, 60, 20))]]
        model_plaka, model_marka = metin_adaylari(model_satiri, 250, 160)
        self.assertEqual(model_plaka["41GL390"][0], 88)
        self.assertEqual(model_marka, {"Renault": 84})

    def test_davetler_rol_ve_sahiplik_siniri(self):
        id_ = self.arac_ekle()
        self.istek("GET", f"/aracim/araclar/{id_}/gecmis", self.musteri, 404)
        self.istek("GET", self.s1 + "/panel", self.usta, 404)
        davet = self.istek("POST", self.s1 + "/personel-davet", self.servis, 201).json()["kod"]
        self.istek("POST", "/servis/personel-katil", self.usta, json={"kod": davet})
        self.istek("POST", "/servis/personel-katil", self.baska, 404, json={"kod": davet})
        self.istek("POST", self.s1 + "/personel-davet", self.usta, 403)
        self.istek("POST", self.s1 + f"/araclar/{id_}/esleme-daveti", self.usta, 403)
        kod = self.esle(id_)
        self.assertEqual(self.istek("GET", "/aracim/araclar", self.musteri).json()[0]["id"], id_)
        self.istek("POST", "/aracim/esle", self.baska, 404, json={"plaka": ARAC["plaka"], "kod": kod})
        self.istek("GET", f"/aracim/araclar/{id_}/gecmis", self.baska, 404)
        self.istek("GET", f"/aracim/araclar/{id_}/gecmis", self.admin, 404)
        usta_id = self.istek("GET", "/auth/me", self.usta).json()["id"]
        self.istek("DELETE", self.s1 + f"/personel/{usta_id}", self.servis)
        self.istek("GET", self.s1 + "/panel", self.usta, 404)

    def test_tenant_isolasyonu_ve_is_emri_durumu(self):
        id_ = self.arac_ekle()
        self.esle(id_)
        arac_yolu = f"/araclar/{id_}"
        self.istek("GET", self.s2 + arac_yolu, self.diger, 404)
        self.assertIsNone(self.istek("POST", self.s2 + "/plaka-ara", self.diger, json={"plaka": ARAC["plaka"]}).json()["arac"])
        kod = self.istek("GET", "/servis/isletmeler", self.diger).json()[0]["erisim_kodu"]
        self.istek("POST", "/aracim" + arac_yolu + "/servis-izinleri", self.musteri, json={"erisim_kodu": kod})
        emir, girdi = self.emir(id_, durum="devam")
        emir_yolu = self.s1 + arac_yolu + f"/is-emirleri/{emir['id']}"
        self.assertEqual(self.istek("GET", "/aracim" + arac_yolu + "/gecmis", self.musteri).json(), [])
        self.istek("POST", emir_yolu.replace(self.s1, self.s2) + "/tamamla", self.diger, 404)
        self.assertEqual(self.istek("GET", self.s1 + "/panel", self.servis).json()["devam"], 1)
        self.istek("POST", emir_yolu + "/tamamla", self.servis)
        tekrar = self.istek("POST", self.s1 + arac_yolu + "/is-emirleri", self.servis, 201, json=girdi).json()
        self.assertEqual(tekrar["id"], emir["id"])
        self.assertEqual(self.istek("GET", self.s2 + arac_yolu + "/is-emirleri", self.diger).json(), [])
        self.assertEqual(len(self.istek("GET", "/aracim" + arac_yolu + "/gecmis", self.musteri).json()), 1)
        self.istek("DELETE", "/aracim" + arac_yolu + "/servis-izinleri/" + self.s2.split("/")[-1], self.musteri)
        self.istek("GET", self.s2 + arac_yolu, self.diger, 404)

    def test_kilometre_bildirim_donguleri_denetimli_duzeltme(self):
        id_ = self.arac_ekle()
        self.esle(id_)
        yol = f"/aracim/araclar/{id_}"
        self.emir(id_)
        self.assertEqual(self.istek("GET", yol, self.musteri).json()["planlar"][0]["hedef_km"], 60000)
        for km in (58_999, 59_000, 59_100, 60_000, 60_001):
            self.istek("PATCH", yol + "/kilometre", self.musteri, json={"km": km})
        self.assertEqual(self.istek("GET", yol, self.musteri).json()["planlar"][0]["durum"], "gecikti")
        bildirim = self.istek("GET", "/aracim/bildirimler", self.musteri).json()
        self.assertEqual({b["seviye"] for b in bildirim}, {"yaklasiyor", "geldi"})
        self.assertEqual(len(bildirim), 2)
        self.assertIn("1.000 km", bildirim[1]["mesaj"])
        self.istek("PATCH", f"/aracim/bildirimler/{bildirim[0]['id']}/okundu", self.baska, 404)
        self.istek("PATCH", f"/aracim/bildirimler/{bildirim[0]['id']}/okundu", self.musteri)
        self.assertEqual(self.istek("GET", "/aracim/bildirimler/okunmamis", self.musteri).json(), {"sayi": 1})
        self.istek("PATCH", yol + "/kilometre", self.musteri, 409, json={"km": 59_000})
        self.istek("PATCH", yol + "/kilometre", self.musteri, 409, json={"km": 49_000, "duzeltme_gerekcesi": "Yanlış giriş"})
        self.istek("PATCH", yol + "/kilometre", self.musteri, json={"km": 60_000, "duzeltme_gerekcesi": "Yanlış giriş"})
        self.emir(id_, km=60_000)
        self.assertEqual(self.istek("GET", yol, self.musteri).json()["planlar"][0]["hedef_km"], 70000)
        self.assertEqual(self.istek("GET", "/aracim/bildirimler", self.musteri).json(), [])
        with self.session() as db:
            self.assertEqual(db.scalar(select(func.count()).select_from(BakimBildirimi)), 2)

    def test_tarih_gorevi_ve_bagimsiz_bakim_turleri(self):
        id_ = self.arac_ekle()
        self.esle(id_)
        hedef_tarih = (bugun() + timedelta(days=9)).isoformat()
        self.emir(id_, hedefler=[{"tur": "Fren bakımı", "hedef_tarih": hedef_tarih}])
        self.assertEqual(self.istek("GET", "/aracim/bildirimler", self.musteri).json(), [])
        with patch("sunucu.servisler.servis_bakim.bugun", return_value=bugun() + timedelta(days=9)), self.session() as db:
            tarihli_bakimlari_degerlendir(db)
            tarihli_bakimlari_degerlendir(db)
        bildirimler = self.istek("GET", "/aracim/bildirimler", self.musteri).json()
        self.assertEqual(len(bildirimler), 1)
        self.assertIn("fren bakımı", bildirimler[0]["mesaj"])

    def test_eski_arac_ve_gecmis_migration(self):
        self.istek("POST", "/araclar", beklenen=401, json=ARAC)
        self.istek("POST", "/admin/import-data", beklenen=404, json={})
        arac_id = self.istek("POST", "/araclar", self.musteri, 201, json=ARAC).json()["id"]
        with self.engine.begin() as db:
            db.execute(Araclar.__table__.update().where(Araclar.id == arac_id).values(plaka="42 - ABC 123"))
            if MYSQL:
                db.execute(text("ALTER TABLE araclar MODIFY kullanici_id INTEGER NOT NULL"))
            uygula(db)
            uygula(db)
        yanit = self.istek("PATCH", f"/araclar/{arac_id}/kilometre", self.musteri, json={"yeni_km": 51_000}).json()
        self.assertEqual(yanit["plaka"], "42ABC123")
        self.assertEqual(yanit["km"], 51_000)
        yanit = self.istek("PATCH", f"/araclar/{arac_id}/kilometre", self.musteri, json={"km": 51_001}).json()
        self.assertEqual(yanit["km"], 51_001)
        self.istek("POST", "/bakimlar/", self.musteri, 201, json={
            "arac_id": arac_id, "bakim_turu": "Yağ değişimi", "tarih": bugun().isoformat(), "km": 51_000, "tutar": 250,
        })
        self.istek("GET", f"/araclar/{arac_id}/detay", self.musteri)
        gecmis = self.istek("GET", f"/aracim/araclar/{arac_id}/gecmis", self.musteri).json()
        self.assertEqual(gecmis[0]["kaynak"], "bireysel")
        self.istek("GET", f"/araclar/{arac_id}", self.baska, 403)
        self.arac_ekle_farkli_plaka()

    def arac_ekle_farkli_plaka(self):
        self.istek("POST", self.s1 + "/araclar", self.servis, 201, json={**ARAC, "plaka": "34 CD 1234"})

    def test_rol_tabanli_kayit_dogrulama_personel_izinleri_ve_sahiplik_devri(self):
        # 1. Açık kayıt ekranından platform_admin veya service_staff rolü seçilememeli
        self.istek("POST", "/auth/kayit", beklenen=422, json={
            "email": "hacker@example.com", "ad_soyad": "Yetkisiz", "sifre": SIFRE, "hesap_tipi": "platform_admin",
        })
        self.istek("POST", "/auth/kayit", beklenen=422, json={
            "email": "hacker2@example.com", "ad_soyad": "Yetkisiz", "sifre": SIFRE, "hesap_tipi": "service_staff",
        })
        self.istek("POST", "/auth/kayit", beklenen=422, json={
            "email": "hacker3@example.com", "ad_soyad": "Yetkisiz", "sifre": SIFRE, "rol": "admin",
        })

        # 2. Bireysel kullanıcı kaydı (individual_owner) ve yönlendirme kontrolü
        bireysel_kayit = self.istek("POST", "/auth/kayit", beklenen=201, json={
            "email": "bireysel_yeni@example.com",
            "ad_soyad": "Bireysel Kullanıcı",
            "telefon": "05551112233",
            "sifre": SIFRE,
            "hesap_tipi": "individual_owner",
        }).json()
        self.assertEqual(bireysel_kayit["hesap_tipi"], "individual_owner")
        self.assertEqual(bireysel_kayit["varsayilan_hedef"], "/aracim")
        bireysel_giris = self.istek("POST", "/auth/giris", json={
            "email": "bireysel_yeni@example.com", "sifre": SIFRE,
        }).json()
        self.assertEqual(bireysel_giris["hesap_tipi"], "individual_owner")
        self.assertEqual(bireysel_giris["varsayilan_hedef"], "/aracim")
        bireysel_token = {"Authorization": "Bearer " + bireysel_giris["access_token"]}

        # Bireysel kullanıcı servis paneline veya başka işletmeye erişememeli
        self.assertEqual(self.istek("GET", "/servis/isletmeler", bireysel_token).json(), [])
        self.istek("GET", self.s1 + "/panel", bireysel_token, 404)
        self.istek("POST", self.s1 + "/araclar", bireysel_token, 404, json=ARAC)

        # 3. Servis işletmesi kaydı (service_owner) ve doğrulama kısıtlamaları
        servis_kayit = self.istek("POST", "/auth/kayit", beklenen=201, json={
            "email": "servis_yeni@example.com",
            "ad_soyad": "Usta Sahip",
            "telefon": "05329998877",
            "sifre": SIFRE,
            "hesap_tipi": "service_owner",
            "isletme_adi": "Örnek Oto Servis",
            "isletme_adresi": "Sanayi Mah. 1. Sok. No:5",
            "dogrulama_beklemede": True,
        }).json()
        self.assertEqual(servis_kayit["hesap_tipi"], "service_owner")
        self.assertEqual(servis_kayit["varsayilan_hedef"], "/servis")
        servis_giris = self.istek("POST", "/auth/giris", json={
            "email": "servis_yeni@example.com", "sifre": SIFRE,
        }).json()
        yeni_servis_token = {"Authorization": "Bearer " + servis_giris["access_token"]}
        isletmeler = self.istek("GET", "/servis/isletmeler", yeni_servis_token).json()
        self.assertEqual(len(isletmeler), 1)
        yeni_servis_id = isletmeler[0]["id"]
        self.assertEqual(isletmeler[0]["dogrulama_durumu"], "beklemede")

        # Doğrulaması beklemede olan işletmede personel daveti ve müşteri eşleştirme daveti sınırlandırılmış olmalı
        self.istek("POST", f"/servis/{yeni_servis_id}/personel-davet", yeni_servis_token, 403)
        yeni_arac = self.istek("POST", f"/servis/{yeni_servis_id}/araclar", yeni_servis_token, 201, json={
            **ARAC, "plaka": "06 YEN 123",
        }).json()
        self.istek("POST", f"/servis/{yeni_servis_id}/araclar/{yeni_arac['id']}/esleme-daveti", yeni_servis_token, 403)

        # İşletme doğrulama bilgileri tamamlandığında kısıtlamalar kalkmalı
        self.istek("PATCH", f"/servis/{yeni_servis_id}/dogrulama-bilgileri", yeni_servis_token, 200, json={
            "vergi_no": "1234567890", "dogrulama_bilgisi": "Ostim VD",
        })
        davet = self.istek("POST", f"/servis/{yeni_servis_id}/personel-davet", yeni_servis_token, 201).json()

        # 4. Personel davet kabulü ve granüler personel izinleri (service_staff)
        self.istek("POST", "/servis/personel-katil", self.usta, 200, json={"kod": davet["kod"]})
        usta_id = self.istek("GET", "/auth/me", self.usta).json()["id"]
        # Servis personeli kendi izinlerini veya rolünü yükseltememeli
        self.istek("PATCH", f"/servis/{yeni_servis_id}/personel/{usta_id}/izinler", self.usta, 403, json={
            "fotograf_yukleme": True, "arac_kabul": True, "bakim_kaydi": True, "is_emri_tamamlama": True,
        })
        # İşletme sahibi personelin bakım kaydı oluşturma yetkisini kapattığında usta iş emri açamamalı
        self.istek("PATCH", f"/servis/{yeni_servis_id}/personel/{usta_id}/izinler", yeni_servis_token, 200, json={
            "fotograf_yukleme": True, "arac_kabul": False, "bakim_kaydi": False, "is_emri_tamamlama": False,
        })
        self.istek("POST", f"/servis/{yeni_servis_id}/araclar", self.usta, 403, json={**ARAC, "plaka": "06 UST 999"})
        self.emir(yeni_arac["id"], kullanici=self.usta, servis=f"/servis/{yeni_servis_id}") if False else None
        self.istek("POST", f"/servis/{yeni_servis_id}/araclar/{yeni_arac['id']}/is-emirleri", self.usta, 403, json={
            "istek_id": str(uuid4()), "tarih": bugun().isoformat(), "km": 50000,
            "kategori": "Bakım", "islemler": ["Periyodik bakım"],
        })

        # 5. Sadece plaka bilen bireysel kullanıcı servisteki aracı kendi hesabına ekleyememeli
        self.istek("POST", "/aracim/araclar", bireysel_token, 409, json={**ARAC, "plaka": "06 YEN 123"})

        # 6. Henüz sistemde olmayan aracı bireysel kullanıcı kendi oluşturabilmeli ve satışta sahipliği bırakabilmeli
        kendi_araci = self.istek("POST", "/aracim/araclar", bireysel_token, 201, json={
            **ARAC, "plaka": "35 BRY 456",
        }).json()
        self.assertEqual(kendi_araci["plaka"], "35BRY456")
        self.istek("POST", f"/aracim/araclar/{kendi_araci['id']}/sahiplik-birak", bireysel_token, 200, json={
            "neden": "satis", "aciklama": "Araç satıldı",
        })
        self.assertEqual(self.istek("GET", "/aracim/araclar", bireysel_token).json(), [])

    @unittest.skipUnless(MYSQL, "Eşzamanlı satır kilidi testi için geçici MySQL gereklidir.")
    def test_es_zamanli_esleme_ve_kilometre_yazimi(self):
        id_ = self.arac_ekle()
        davet_yolu = self.s1 + f"/araclar/{id_}/esleme-daveti"
        davet = self.istek("POST", davet_yolu, self.servis, 201).json()
        esle = {"plaka": ARAC["plaka"], "kod": davet["kod"]}

        def sahiplen(kullanici):
            return kullanici, self.client.post(API + "/aracim/esle", headers=kullanici, json=esle).status_code

        with ThreadPoolExecutor(max_workers=2) as havuz:
            sonuclar = list(havuz.map(sahiplen, (self.musteri, self.baska)))
        self.assertEqual(sorted(kod for _, kod in sonuclar), [200, 404])
        sahip = next(k for k, kod in sonuclar if kod == 200)
        self.emir(id_)

        def kilometre(km):
            return self.client.patch(API + f"/aracim/araclar/{id_}/kilometre", headers=sahip, json={"km": km}).status_code

        with ThreadPoolExecutor(max_workers=2) as havuz:
            self.assertEqual(list(havuz.map(kilometre, (59_000, 59_000))), [200, 200])
        self.assertEqual(len(self.istek("GET", "/aracim/bildirimler", sahip).json()), 1)


if __name__ == "__main__":
    unittest.main()
