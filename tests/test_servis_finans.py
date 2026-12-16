from datetime import date, timedelta
from decimal import Decimal
import os
import unittest
from uuid import uuid4

from fastapi.testclient import TestClient
from sqlalchemy import create_engine, event
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

os.environ.setdefault("SECRET_KEY", "yalnizca-testler-icin-gecici-anahtar")
os.environ.setdefault("HATA_AYIKLAMA_MODU", "false")

from sunucu.ana import uygulama
from sunucu.modeller.kullanici import Kullanicilar
from sunucu.modeller.servis import ServisIsEmri
from sunucu.semalar.servis_sema import bugun
from sunucu.servisler.auth_servisi import sifre_hashle
from sunucu.veritabani import Base, veritabani_baglantisi_al

API = "/api/v1"
SIFRE = "Test-Finans-2026!"


class ServisFinansVeAkisTesti(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.engine = create_engine(
            "sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool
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
            for ad in ("admin", "servis1", "servis2", "musteri"):
                db.add(
                    Kullanicilar(
                        email=f"{ad}@example.com",
                        ad_soyad=ad,
                        sifre_hash=self.sifre_hash,
                        rol="admin" if ad == "admin" else "kullanici",
                    )
                )
            db.commit()

        self.admin = self.giris("admin")
        self.s1_token = self.giris("servis1")
        self.s2_token = self.giris("servis2")
        self.musteri = self.giris("musteri")

        s1_id = self.istek("GET", "/auth/me", self.s1_token).json()["id"]
        s2_id = self.istek("GET", "/auth/me", self.s2_token).json()["id"]
        self.s1 = "/servis/" + str(
            self.istek("POST", "/servis/isletmeler", self.admin, 201, json={"ad": "Merkez Otomotiv", "sahip_id": s1_id}).json()["id"]
        )
        self.s2 = "/servis/" + str(
            self.istek("POST", "/servis/isletmeler", self.admin, 201, json={"ad": "Diğer Servis", "sahip_id": s2_id}).json()["id"]
        )

    def istek(self, method, yol, kullanici=None, beklenen=200, **kwargs):
        yanit = self.client.request(method, API + yol, headers=kullanici, **kwargs)
        self.assertEqual(yanit.status_code, beklenen, yanit.text[:350])
        return yanit

    def giris(self, ad):
        veri = self.istek("POST", "/auth/giris", json={"email": f"{ad}@example.com", "sifre": SIFRE}).json()
        return {"Authorization": "Bearer " + veri["access_token"]}

    def test_servis_gecmisi_arac_gruplari_tum_filtreli_islemleri_sayar(self):
        def arac_ekle(plaka):
            return self.istek("POST", f"{self.s1}/araclar", self.s1_token, 201, json={
                "plaka": plaka, "marka": "Renault", "model": "Clio", "yil": 2018, "km": 125000,
                "musteri_adi": "Ahmet Yılmaz", "musteri_telefon": "05323456789",
            }).json()["id"]

        ilk = arac_ekle("34CL1500")
        diger = arac_ekle("34CL1501")
        usta = self.istek("GET", "/auth/me", self.s1_token).json()["id"]
        servis = int(self.s1.rsplit("/", 1)[-1])

        def emir(arac, gun, kategori, durum, tutar):
            return ServisIsEmri(
                servis_id=servis, arac_id=arac, usta_id=usta, istek_id=str(uuid4()), istek_ozeti="test",
                tarih=gun, km=125000, kategori=kategori, islemler=[kategori], durum=durum, tutar=tutar,
            )

        with self.session.begin() as db:
            db.add_all([
                *(emir(ilk, date(2024, 7, 8), "Bakım", "tamamlandi", "10.10") for _ in range(101)),
                emir(ilk, date(2024, 7, 9), "Onarım", "devam", "30.25"),
                emir(ilk, date(2024, 7, 10), "Bakım", "iptal", "9000.00"),
                emir(ilk, date(2024, 6, 29), "Bakım", "tamamlandi", "300.00"),
                emir(diger, date(2024, 7, 5), "Onarım", "tamamlandi", "100.00"),
            ])

        yol = f"{self.s1}/is-emirleri"
        def getir(**filtre):
            return self.istek("GET", yol, self.s1_token, params={"ay": "2024-07", **filtre}).json()

        sayfa = getir(gorunum="arac", limit=1)
        self.assertEqual((sayfa["toplam_grup"], sayfa["toplam_islem"]), (2, 103))
        grup = sayfa["gruplar"][0]
        self.assertEqual(grup["arac_id"], ilk)
        self.assertEqual(grup["musteri_adi"], "Ahmet Yılmaz")
        self.assertEqual(grup["islem_sayisi"], 102)
        self.assertEqual(Decimal(str(grup["toplam_satis"])), Decimal("1050.35"))
        self.assertEqual(grup["kayitlar"][0]["kategori"], "Onarım")
        self.assertEqual(len({k["id"] for k in grup["kayitlar"]}), 102)
        self.assertEqual(getir(gorunum="arac", atlama=1, limit=1)["gruplar"][0]["arac_id"], diger)
        filtreli = getir(gorunum="arac", q="34CL1500", kategori="Bakım", sadece_tamamlanan=True)
        self.assertEqual((filtreli["toplam_grup"], filtreli["toplam_islem"]), (1, 101))
        self.assertEqual(filtreli["gruplar"][0]["toplam_satis"], 1020.10)
        tarih = getir(gorunum="tarih", atlama=100, limit=10)
        self.assertEqual(tarih["toplam_islem"], 103)
        self.assertEqual(tarih["kayitlar"], getir(atlama=100, limit=10))
        self.istek("GET", yol, self.s2_token, 404, params={"gorunum": "arac"})

        araclar = self.istek("GET", f"{self.s1}/musteri-araclari", self.s1_token).json()["kayitlar"]
        self.assertEqual(len(araclar), 2)
        araclar = {a["id"]: a for a in araclar}
        self.assertEqual(araclar[ilk]["son_bakim_tarihi"], "2024-07-08")
        self.assertEqual(araclar[ilk]["son_islem_tarihi"], "2024-07-09")
        self.assertEqual(araclar[ilk]["toplam_servis_tutari"], 1320.10)
        self.assertIsNone(araclar[diger]["son_bakim_tarihi"])

    def test_gorsel_d_kalem_finans_hesabi_tahsilat_rapor_ve_izolasyon(self):
        # 1. Müşteri bilgisiyle araç kabulü
        arac = self.istek(
            "POST",
            f"{self.s1}/araclar",
            self.s1_token,
            201,
            json={
                "plaka": "34 CL 1500",
                "marka": "Renault",
                "model": "Clio",
                "yil": 2018,
                "km": 124560,
                "musteri_adi": "Ahmet Yılmaz",
                "musteri_telefon": "0532 345 67 89",
            },
        ).json()

        # 2. Bakım başlangıç bilgisinin müşteri ve önerilen km ile gelmesi
        baslangic = self.istek("GET", f"{self.s1}/araclar/{arac['id']}/bakim-baslangic", self.s1_token).json()
        self.assertEqual(baslangic["plaka"], "34CL1500")
        self.assertEqual(baslangic["musteri_adi"], "Ahmet Yılmaz")
        self.assertEqual(baslangic["sonraki_onerilen_km"], 134560)

        # 3. Görsel D'deki birebir kalem ve tahsilat değerleriyle Yeni Bakım Kaydı oluşturma
        # Satış: (1200+400) + 350 + (450+100) = 2500 | Alış: 680+200+280 = 1160 | İşçilik: 500 | Brüt Kâr: 840
        # Tahsilat: 2000 | Kalan Alacak: 500
        emir = self.istek(
            "POST",
            f"{self.s1}/araclar/{arac['id']}/is-emirleri",
            self.s1_token,
            201,
            json={
                "istek_id": str(uuid4()),
                "tarih": bugun().isoformat(),
                "km": 124560,
                "kategori": "Bakım",
                "durum": "tamamlandi",
                "aciklama": "Periyodik bakım yapıldı.",
                "musteri": {"ad_soyad": "Ahmet Yılmaz", "telefon": "0532 345 67 89"},
                "kalemler": [
                    {"ad": "Motor Yağı Değişimi", "aciklama": "5W-30", "miktar": "1", "birim_fiyat": "1200", "maliyet": "680", "iscilik": "400"},
                    {"ad": "Yağ Filtresi", "aciklama": "Orijinal", "miktar": "1", "birim_fiyat": "350", "maliyet": "200", "iscilik": "0"},
                    {"ad": "Hava Filtresi", "aciklama": "Hava filtresi", "miktar": "1", "birim_fiyat": "450", "maliyet": "280", "iscilik": "100"},
                ],
                "tahsilat": {"tutar": "2000.00", "yontem": "kredi_karti"},
            },
        ).json()
        self.assertEqual(emir["satis"], 2500.0)
        self.assertEqual(emir["islem_maliyeti"], 1660.0)
        self.assertEqual(emir["brut_kar"], 840.0)
        self.assertEqual(emir["tahsilat"], 2000.0)
        self.assertEqual(emir["kalan_alacak"], 500.0)

        # 4. Tahsilat satış toplamını aşamaz (422)
        self.istek(
            "POST",
            f"{self.s1}/araclar/{arac['id']}/is-emirleri/{emir['id']}/tahsilat",
            self.s1_token,
            422,
            json={"tutar": "600.00", "yontem": "nakit"},
        )

        # 5. Genel Bakış (Görsel A) verilerinin doğrulanması: Bugünkü Hasılat = 2000, Ciro = 2500
        panel = self.istek("GET", f"{self.s1}/panel", self.s1_token).json()
        self.assertEqual(panel["kayitli_arac"], 1)
        self.assertEqual(panel["bugun_islem_goren"], 1)
        self.assertEqual(panel["bugun_tamamlanan"], 1)
        self.assertEqual(panel["bugun_hasilat"], 2000.0)
        self.assertEqual(panel["aylik_ozet"]["toplam_ciro"], 2500.0)
        self.assertEqual(panel["aylik_ozet"]["toplam_islem_maliyeti"], 1660.0)
        self.assertEqual(panel["aylik_ozet"]["tahsil_edilen_tutar"], 2000.0)
        self.assertEqual(panel["aylik_ozet"]["brut_kar"], 840.0)

        # 6. Müşteri Araçları (Görsel B) ve Excel dışa aktarma
        ma = self.istek("GET", f"{self.s1}/musteri-araclari", self.s1_token).json()
        self.assertEqual(ma["ozet"]["toplam_musteri"], 1)
        self.assertEqual(ma["ozet"]["toplam_arac"], 1)
        self.assertEqual(ma["ozet"]["toplam_servis_tutari"], 2500.0)
        self.assertEqual(ma["kayitlar"][0]["durum"], "aktif")
        excel_ma = self.istek("GET", f"{self.s1}/musteri-araclari/excel", self.s1_token)
        self.assertTrue(excel_ma.content.startswith(b"PK"))

        # 7. Servis Geçmişi ve Aylık Raporlar (Görsel C) + İkinci bakım kaydının eski kaydın üzerine yazmaması
        ikinci_emir = self.istek(
            "POST",
            f"{self.s1}/araclar/{arac['id']}/is-emirleri",
            self.s1_token,
            201,
            json={
                "istek_id": str(uuid4()),
                "tarih": bugun().isoformat(),
                "km": 124600,
                "kategori": "Onarım",
                "durum": "bekliyor",
                "kalemler": [
                    {"ad": "Fren Balatası", "miktar": "1", "birim_fiyat": "1500", "maliyet": "900", "iscilik": "400"}
                ],
            },
        ).json()
        self.assertNotEqual(emir["id"], ikinci_emir["id"])
        gecmis = self.istek("GET", f"{self.s1}/is-emirleri", self.s1_token).json()
        self.assertEqual(len(gecmis), 2)
        rapor = self.istek("GET", f"{self.s1}/rapor", self.s1_token).json()
        # Bekliyor durumundaki iş emri tamamlanan ciroya dahil edilmemeli
        self.assertEqual(rapor["ozet"]["toplam_ciro"], 2500.0)
        excel_rapor = self.istek("GET", f"{self.s1}/rapor/excel", self.s1_token)
        self.assertTrue(excel_rapor.content.startswith(b"PK"))

        # 8. Tenant izolasyonu ve bireysel kullanıcı engeli
        self.istek("GET", f"{self.s1}/musteri-araclari", self.s2_token, 404)
        self.istek("GET", f"{self.s1}/rapor", self.s2_token, 404)
        self.istek("GET", f"{self.s1}/panel", self.musteri, 404)
        emir_yolu = f"{self.s1}/araclar/{arac['id']}/is-emirleri/{ikinci_emir['id']}"
        self.istek("POST", f"{emir_yolu}/tamamla", self.s1_token, 409)
        self.istek("POST", f"{emir_yolu}/baslat", self.s2_token, 404)
        for _ in range(2):
            baslat = self.istek("POST", f"{emir_yolu}/baslat", self.s1_token).json()
            self.assertEqual(baslat["durum"], "devam")
        self.assertEqual(self.istek("POST", f"{emir_yolu}/tamamla", self.s1_token).json()["durum"], "tamamlandi")
        self.istek("POST", f"{emir_yolu}/baslat", self.s1_token, 409)


if __name__ == "__main__":
    unittest.main()
