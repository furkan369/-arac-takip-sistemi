"""Merkez Otomotiv işletmesi için referans ekranlarla uyumlu, idempotent örnek müşteri, araç, iş emri, iş kalemi ve tahsilat verisi."""
from datetime import datetime, timedelta
from decimal import Decimal
from uuid import uuid4

from sqlalchemy import select

from sunucu.modeller.arac import Araclar
from sunucu.modeller.kullanici import Kullanicilar
from sunucu.modeller.servis import (
    ServisAraci,
    ServisIsEmri,
    ServisIsKalemi,
    ServisIsletmesi,
    ServisMusterisi,
    ServisTahsilati,
)
from sunucu.semalar.servis_sema import bugun
from sunucu.servisler.servis_finans import musteri_kaydet_veya_getir
from sunucu.veritabani import SessionLocal


ORNEK_KAYITLAR = [
    {
        "plaka": "34CL1500",
        "marka": "Renault",
        "model": "Clio",
        "yil": 2018,
        "km": 124560,
        "musteri": ("Ahmet Yılmaz", "0532 345 67 89"),
        "gun_farki": 0,
        "durum": "tamamlandi",
        "kategori": "Bakım",
        "islemler": ["Yağ değişimi", "Yağ filtresi"],
        "aciklama": "Periyodik yağ ve filtre bakımı tamamlandı.",
        "kalemler": [
            ("Motor Yağı Değişimi", "5W-30 Tam Sentetik (4 L)", 1, "2400.00", "1600.00", "600.00"),
            ("Yağ & Hava Filtresi Seti", "Orijinal filtre seti", 1, "1200.00", "900.00", "300.00"),
        ],
        "tahsilat": ("4500.00", "kredi_karti"),
    },
    {
        "plaka": "34NDE094",
        "marka": "Hyundai",
        "model": "i20",
        "yil": 2012,
        "km": 179000,
        "musteri": ("Mehmet Demir", "0544 987 65 43"),
        "gun_farki": 0,
        "durum": "devam",
        "kategori": "Bakım",
        "islemler": ["Fren balatası", "Fren hidroliği"],
        "aciklama": "Ön-arka fren balatası ve hidrolik değişimi.",
        "kalemler": [
            ("Fren Balatası Değişimi", "Ön fren balata takımı", 1, "1900.00", "1150.00", "500.00"),
            ("Fren Hidroliği", "DOT4 hidrolik yenileme", 1, "600.00", "300.00", "200.00"),
        ],
        "tahsilat": ("2000.00", "nakit"),
    },
    {
        "plaka": "42ABC123",
        "marka": "Volkswagen",
        "model": "Golf",
        "yil": 2019,
        "km": 60000,
        "musteri": ("Ayşe Kaya", "0553 112 23 34"),
        "gun_farki": 0,
        "durum": "tamamlandi",
        "kategori": "Bakım",
        "islemler": ["Periyodik bakım (60.000 km)"],
        "aciklama": "60.000 km kapsamlı periyodik bakım.",
        "kalemler": [
            ("Periyodik Bakım Paketi", "60.000 km filtre ve sıvı seti", 1, "2250.00", "1120.00", "500.00"),
        ],
        "tahsilat": ("2750.00", "kredi_karti"),
    },
    {
        "plaka": "06FRT558",
        "marka": "Ford",
        "model": "Focus",
        "yil": 2016,
        "km": 142300,
        "musteri": ("Ali Can", "0506 778 90 21"),
        "gun_farki": 0,
        "durum": "bekliyor",
        "kategori": "Onarım",
        "islemler": ["Triger kayışı", "Devirdaim"],
        "aciklama": "Triger seti ve devirdaim pompası değişimi.",
        "kalemler": [
            ("Triger Seti & Devirdaim", "Orijinal triger ve devirdaim seti", 1, "7500.00", "5200.00", "2000.00"),
        ],
        "tahsilat": ("3000.00", "havale"),
    },
    {
        "plaka": "34KLM245",
        "marka": "Opel",
        "model": "Astra",
        "yil": 2017,
        "km": 98400,
        "musteri": ("Zeynep Arslan", "0530 456 78 90"),
        "gun_farki": 2,
        "durum": "tamamlandi",
        "kategori": "Bakım",
        "islemler": ["Klima bakımı ve gaz dolumu"],
        "aciklama": "Klima gazı dolumu ve polen filtresi değişimi.",
        "kalemler": [
            ("Klima Gazı & Polen Filtresi", "R134a gaz dolumu + karbonlu filtre", 1, "1500.00", "750.00", "400.00"),
        ],
        "tahsilat": ("1900.00", "kredi_karti"),
    },
    {
        "plaka": "41TOY232",
        "marka": "Toyota",
        "model": "Corolla",
        "yil": 2020,
        "km": 54200,
        "musteri": ("Hasan Şahin", "0541 223 44 55"),
        "gun_farki": 4,
        "durum": "tamamlandi",
        "kategori": "Bakım",
        "islemler": ["Periyodik bakım", "Fren kontrolü"],
        "aciklama": "50.000 km periyodik bakım ve balata temizliği.",
        "kalemler": [
            ("Periyodik Bakım", "Tam sentetik yağ + 3 filtre", 1, "3800.00", "2200.00", "800.00"),
        ],
        "tahsilat": ("4600.00", "kredi_karti"),
    },
]


def ornek_verileri_yukle():
    with SessionLocal() as db:
        isletme = db.scalar(select(ServisIsletmesi).order_by(ServisIsletmesi.id))
        usta = db.scalar(select(Kullanicilar).where(Kullanicilar.email == "usta@example.com"))
        if not isletme or not usta:
            print("İşletme veya usta bulunamadı, örnek veri atlandı.")
            return

        bugun_tarih = bugun()
        for veri in ORNEK_KAYITLAR:
            arac = db.scalar(select(Araclar).where(Araclar.plaka == veri["plaka"]))
            if arac is None:
                arac = Araclar(
                    plaka=veri["plaka"],
                    marka=veri["marka"],
                    model=veri["model"],
                    yil=veri["yil"],
                    km=veri["km"],
                )
                db.add(arac)
                db.flush()
            else:
                if not arac.yil:
                    arac.yil = veri["yil"]

            musteri_ad, musteri_tel = veri["musteri"]
            musteri = musteri_kaydet_veya_getir(db, isletme.id, musteri_ad, musteri_tel)

            bag = db.get(ServisAraci, (isletme.id, arac.id))
            if bag is None:
                bag = ServisAraci(servis_id=isletme.id, arac_id=arac.id, musteri_id=musteri.id, aktif=True)
                db.add(bag)
                db.flush()
            else:
                bag.musteri_id = musteri.id
                bag.aktif = True

            islem_tarihi = bugun_tarih - timedelta(days=veri["gun_farki"])
            istek_anahtari = f"seed-ref-{veri['plaka']}"
            mevcut_emir = db.scalar(
                select(ServisIsEmri).where(
                    ServisIsEmri.servis_id == isletme.id,
                    ServisIsEmri.istek_id == istek_anahtari,
                )
            )
            if mevcut_emir is None:
                satis_toplam = sum(
                    Decimal(bf) * Decimal(str(m)) + Decimal(isc)
                    for _, _, m, bf, _, isc in veri["kalemler"]
                )
                tamam_zamani = datetime.combine(islem_tarihi, datetime.min.time()) if veri["durum"] == "tamamlandi" else None
                emir = ServisIsEmri(
                    servis_id=isletme.id,
                    arac_id=arac.id,
                    usta_id=usta.id,
                    istek_id=istek_anahtari,
                    istek_ozeti="seed" * 16,
                    tarih=islem_tarihi,
                    km=veri["km"],
                    kategori=veri["kategori"],
                    islemler=veri["islemler"],
                    aciklama=veri["aciklama"],
                    tutar=satis_toplam,
                    durum=veri["durum"],
                    tamamlanma=tamam_zamani,
                )
                db.add(emir)
                db.flush()

                for idx, (k_ad, k_aciklama, k_miktar, k_birim, k_maliyet, k_iscilik) in enumerate(veri["kalemler"], start=1):
                    db.add(ServisIsKalemi(
                        is_emri_id=emir.id,
                        sira=idx,
                        ad=k_ad,
                        aciklama=k_aciklama,
                        miktar=Decimal(str(k_miktar)),
                        birim_fiyat=Decimal(k_birim),
                        maliyet=Decimal(k_maliyet),
                        iscilik=Decimal(k_iscilik),
                    ))

                t_tutar, t_yontem = veri["tahsilat"]
                db.add(ServisTahsilati(
                    servis_id=isletme.id,
                    is_emri_id=emir.id,
                    tutar=Decimal(t_tutar),
                    yontem=t_yontem,
                    tarih=islem_tarihi,
                    kaydeden_id=usta.id,
                ))

        # Son 30 gün ve son 6 ay grafikleri için geçmiş gün tahsilat/işlem kayıtları
        ana_arac = db.scalar(select(Araclar).where(Araclar.plaka == "34CL1500"))
        if ana_arac:
            for gun_once in range(1, 28, 2):
                istek_gun = f"seed-gunluk-{gun_once:02d}"
                if not db.scalar(select(ServisIsEmri).where(ServisIsEmri.servis_id == isletme.id, ServisIsEmri.istek_id == istek_gun)):
                    t_gun = bugun_tarih - timedelta(days=gun_once)
                    satis = Decimal(str(3200 + (gun_once % 7) * 650))
                    alis = Decimal(str(1800 + (gun_once % 7) * 350))
                    isc = Decimal("500.00")
                    pe = ServisIsEmri(
                        servis_id=isletme.id,
                        arac_id=ana_arac.id,
                        usta_id=usta.id,
                        istek_id=istek_gun,
                        istek_ozeti="seedgun" + "0" * 57,
                        tarih=t_gun,
                        km=max(10000, 120000 - gun_once * 50),
                        kategori="Bakım",
                        islemler=["Periyodik bakım"] if gun_once % 3 == 0 else (["Fren balatası değişimi"] if gun_once % 3 == 1 else ["Motor yağı değişimi"]),
                        aciklama="Periyodik servis işlemi",
                        tutar=satis,
                        durum="tamamlandi",
                        tamamlanma=datetime.combine(t_gun, datetime.min.time()),
                    )
                    db.add(pe)
                    db.flush()
                    db.add(ServisIsKalemi(
                        is_emri_id=pe.id, sira=1, ad=pe.islemler[0], aciklama="Standart servis paketi",
                        miktar=Decimal("1"), birim_fiyat=satis - isc, maliyet=alis, iscilik=isc,
                    ))
                    db.add(ServisTahsilati(
                        servis_id=isletme.id, is_emri_id=pe.id, tutar=satis,
                        yontem="kredi_karti", tarih=t_gun, kaydeden_id=usta.id,
                    ))

        db.commit()
        print("Örnek servis verileri başarıyla hazırlandı.")


if __name__ == "__main__":
    ornek_verileri_yukle()
