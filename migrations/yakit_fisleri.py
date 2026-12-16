"""Yeni fiş tablosunu ekler ve var olan yakıt miktarlarının hassasiyetini artırır."""
from sqlalchemy import inspect, text

from sunucu.modeller import kullanici  # Fiş tablosunun yabancı anahtar hedefini yükler.
from sunucu.modeller.yakit_takibi import YakitFisi
from sunucu.veritabani import engine


def uygula(baglanti):
    denetci = inspect(baglanti)
    if not denetci.has_table("yakit_takibi"):
        raise RuntimeError("Önce temel yakıt takip tablosunu oluşturun.")

    tur = baglanti.dialect.name
    sutunlar = {c["name"]: c["type"] for c in denetci.get_columns("yakit_takibi")}
    for ad, hassasiyet, ondalik in (("litre", 9, 3), ("fiyat", 10, 4)):
        mevcut = sutunlar[ad]
        if tur == "sqlite" or (mevcut.scale >= ondalik and mevcut.precision - mevcut.scale >= hassasiyet - ondalik):
            continue
        tip = f"NUMERIC({hassasiyet},{ondalik})"
        if tur == "postgresql":
            ifade = f"ALTER TABLE yakit_takibi ALTER COLUMN {ad} TYPE {tip}"
        elif tur in {"mysql", "mariadb"}:
            yorum = {"litre": "Alinan yakit miktari", "fiyat": "Litre basina fiyat"}[ad]
            ifade = f"ALTER TABLE yakit_takibi MODIFY {ad} {tip} NOT NULL COMMENT '{yorum}'"
        else:
            raise RuntimeError(f"Desteklenmeyen veritabanı: {tur}")
        baglanti.execute(text(ifade))

    YakitFisi.__table__.create(baglanti, checkfirst=True)


if __name__ == "__main__":
    with engine.begin() as baglanti:
        uygula(baglanti)
    print("Yakıt fişi şeması hazır.")
