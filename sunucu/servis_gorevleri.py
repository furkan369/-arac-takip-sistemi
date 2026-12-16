"""Zamanlanmış çalıştırma: python -m sunucu.servis_gorevleri"""
from datetime import timedelta

from sqlalchemy import delete

from sunucu.modeller.servis import EslemeDaveti, PersonelDaveti, ServisDosyasi, utc_simdi
from sunucu.modeller.yakit_takibi import YakitFisi
from sunucu.servisler.servis_bakim import tarihli_bakimlari_degerlendir
from sunucu.veritabani import SessionLocal


def gecici_dosyalari_temizle(db):
    simdi = utc_simdi()
    db.execute(delete(ServisDosyasi).where(
        ServisDosyasi.arac_id.is_(None), ServisDosyasi.olusturulma < simdi - timedelta(hours=24),
    ))
    db.execute(delete(YakitFisi).where(
        YakitFisi.yakit_id.is_(None), YakitFisi.olusturulma < simdi - timedelta(hours=24),
    ))
    for model in (EslemeDaveti, PersonelDaveti):
        db.execute(delete(model).where(model.son_gecerlilik < simdi))
    db.commit()


if __name__ == "__main__":
    with SessionLocal() as oturum:
        tarihli_bakimlari_degerlendir(oturum)
        gecici_dosyalari_temizle(oturum)
