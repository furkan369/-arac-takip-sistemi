"""Servis platformu şemasını mevcut araçları ve kayıtları koruyarak ekler."""
from collections import defaultdict

from sqlalchemy import inspect, select, text, update

from sunucu.modeller.arac import Araclar
from sunucu.modeller.kullanici import Kullanicilar  # noqa: F401
from sunucu.modeller.servis import ServisIsletmesi
from sunucu.semalar.servis_sema import plaka_anahtari
from sunucu.veritabani import Base, engine


def uygula(baglanti):
    araclar = Araclar.__table__
    denetci = inspect(baglanti)
    if not denetci.has_table("araclar") or not denetci.has_table("kullanicilar"):
        raise RuntimeError("Önce mevcut uygulamanın temel tablolarını oluşturun.")
    tur = baglanti.dialect.name
    if tur not in {"postgresql", "mysql", "mariadb", "sqlite"}:
        raise RuntimeError(f"Desteklenmeyen veritabanı: {tur}")

    plakalar = defaultdict(list)
    degisiklikler = []
    for arac_id, plaka in baglanti.execute(select(araclar.c.id, araclar.c.plaka)):
        anahtar = plaka_anahtari(plaka)
        if not anahtar or len(anahtar) > 20:
            raise RuntimeError(f"Geçersiz plaka alanı. Araç ID: {arac_id}")
        plakalar[anahtar].append(arac_id)
        if anahtar != plaka:
            degisiklikler.append({"arac_id": arac_id, "yeni_plaka": anahtar})
    cakismalar = [ids for ids in plakalar.values() if len(ids) > 1]
    if cakismalar:
        raise RuntimeError(f"Plaka çakışmaları incelenmeli. Araç ID grupları: {cakismalar}")

    sahip_sutunu = next(c for c in denetci.get_columns("araclar") if c["name"] == "kullanici_id")
    if not sahip_sutunu["nullable"]:
        if tur == "postgresql":
            baglanti.execute(text("ALTER TABLE araclar ALTER COLUMN kullanici_id DROP NOT NULL"))
        elif tur in {"mysql", "mariadb"}:
            tip = sahip_sutunu["type"].compile(dialect=baglanti.dialect)
            baglanti.execute(text(f"ALTER TABLE araclar MODIFY kullanici_id {tip} NULL"))
        else:
            raise RuntimeError("SQLite yalnızca sıfırdan oluşturulan test şeması için desteklenir.")

    servis_tablolari = [
        tablo for tablo in Base.metadata.sorted_tables
        if tablo.name.startswith("servis_") or tablo.name in {"arac_esleme_davetleri", "arac_kilometre_gecmisi"}
    ]
    Base.metadata.create_all(baglanti, tables=servis_tablolari)

    denetci = inspect(baglanti)
    ek_sutunlar = {
        "kullanicilar": [
            ("telefon", "VARCHAR(30) NULL"),
            ("email_dogrulandi", "BOOLEAN NOT NULL DEFAULT TRUE" if tur != "sqlite" else "INTEGER NOT NULL DEFAULT 1"),
            ("hesap_tipi", "VARCHAR(30) NOT NULL DEFAULT 'individual_owner'"),
        ],
        "servis_isletmeleri": [
            ("telefon", "VARCHAR(30) NULL"),
            ("adres", "VARCHAR(500) NULL"),
            ("vergi_no", "VARCHAR(50) NULL"),
            ("dogrulama_bilgisi", "VARCHAR(255) NULL"),
            ("dogrulama_durumu", "VARCHAR(20) NOT NULL DEFAULT 'onaylandi'"),
        ],
        "servis_uyeleri": [
            ("izinler", "JSON NULL" if tur in {"mysql", "mariadb", "postgresql"} else "TEXT NULL"),
        ],
        "servis_araclari": [
            ("musteri_id", "INTEGER NULL"),
        ],
        "servis_is_emirleri": [
            ("tamamlanma", "DATETIME NULL" if tur != "postgresql" else "TIMESTAMP NULL"),
        ],
    }
    for tablo_adi, sutun_listesi in ek_sutunlar.items():
        if denetci.has_table(tablo_adi):
            mevcut_adlar = {c["name"] for c in denetci.get_columns(tablo_adi)}
            for sutun_adi, tanim in sutun_listesi:
                if sutun_adi not in mevcut_adlar:
                    baglanti.execute(text(f"ALTER TABLE {tablo_adi} ADD COLUMN {sutun_adi} {tanim}"))

    if tur in {"mysql", "mariadb"} and denetci.has_table("servis_is_emirleri"):
        try:
            baglanti.execute(text("ALTER TABLE servis_is_emirleri DROP CHECK ck_servis_is_emri_durum"))
        except Exception:
            pass
        try:
            baglanti.execute(text(
                "ALTER TABLE servis_is_emirleri ADD CONSTRAINT ck_servis_is_emri_durum "
                "CHECK (durum IN ('bekliyor', 'devam', 'tamamlandi', 'iptal'))"
            ))
        except Exception:
            pass

    if denetci.has_table("servis_is_emirleri"):
        baglanti.execute(text(
            "UPDATE servis_is_emirleri SET tamamlanma = olusturulma "
            "WHERE durum = 'tamamlandi' AND tamamlanma IS NULL"
        ))

    baglanti.execute(text("UPDATE kullanicilar SET hesap_tipi = 'platform_admin' WHERE rol = 'admin'"))
    baglanti.execute(text(
        "UPDATE kullanicilar SET hesap_tipi = 'service_owner' "
        "WHERE id IN (SELECT kullanici_id FROM servis_uyeleri WHERE rol = 'sahip' AND aktif = 1) "
        "AND rol != 'admin'"
    ))
    baglanti.execute(text(
        "UPDATE kullanicilar SET hesap_tipi = 'service_staff' "
        "WHERE id IN (SELECT kullanici_id FROM servis_uyeleri WHERE rol = 'usta' AND aktif = 1) "
        "AND hesap_tipi = 'individual_owner' AND rol != 'admin'"
    ))

    if degisiklikler:
        from sqlalchemy import bindparam

        baglanti.execute(
            update(araclar).where(araclar.c.id == bindparam("arac_id")).values(plaka=bindparam("yeni_plaka")),
            degisiklikler,
        )


if __name__ == "__main__":
    with engine.begin() as baglanti:
        uygula(baglanti)
    print("Servis platformu şeması hazır.")
