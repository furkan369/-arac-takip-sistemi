"""
Authentication Servisleri
Şifre hashing, JWT token oluşturma ve kullanıcı doğrulama
"""
import bcrypt
import jwt
from datetime import datetime, timedelta, timezone
from uuid import uuid4
from sqlalchemy import func, select
from sqlalchemy.orm import Session
from sqlalchemy.exc import IntegrityError
from fastapi import HTTPException
from sunucu.modeller.arac import Araclar
from sunucu.modeller.kullanici import Kullanicilar
from sunucu.modeller.servis import ServisDenetimi, ServisIsletmesi, ServisUyesi, VARSAYILAN_USTA_IZINLERI
from sunucu.ayarlar import ayarlar


def sifre_hashle(sifre: str) -> str:
    """Şifreyi bcrypt ile hashler"""
    # String'i bytes'a çevir
    sifre_bytes = sifre.encode('utf-8')
    # Hash oluştur
    salt = bcrypt.gensalt()
    hash_bytes = bcrypt.hashpw(sifre_bytes, salt)
    # Bytes'ı stringe çevir (veritabanı için)
    return hash_bytes.decode('utf-8')


def sifre_dogrula(duz_sifre: str, hash_sifre: str) -> bool:
    """Şifre doğrulama"""
    try:
        duz_sifre_bytes = duz_sifre.encode('utf-8')
        hash_sifre_bytes = hash_sifre.encode('utf-8')
        return bcrypt.checkpw(duz_sifre_bytes, hash_sifre_bytes)
    except Exception:
        return False


def token_olustur(data: dict) -> str:
    """JWT access token oluşturur"""
    to_encode = data.copy()
    simdi = datetime.now(timezone.utc)
    expire = simdi + timedelta(minutes=ayarlar.ACCESS_TOKEN_EXPIRE_MINUTES)
    to_encode.update({"exp": expire, "iat": simdi})
    
    encoded_jwt = jwt.encode(to_encode, ayarlar.SECRET_KEY, algorithm=ayarlar.ALGORITHM)
    return encoded_jwt


def token_dogrula(token: str) -> dict:
    """JWT token doğrulama ve payload çıkarma"""
    try:
        payload = jwt.decode(
            token, ayarlar.SECRET_KEY, algorithms=[ayarlar.ALGORITHM],
            options={"require": ["exp", "iat", "sub"]},
        )
        return payload
    except Exception:
        return None


def kullanici_baglamlarini_hesapla(db: Session, kullanici: Kullanicilar) -> dict:
    """Kullanıcının veritabanındaki gerçek rollerini ve yetkili hesap bağlamlarını hesaplar."""
    roller = []
    baglamlar = []

    if kullanici.rol == "admin" or getattr(kullanici, "hesap_tipi", None) == "platform_admin":
        roller.append("platform_admin")
        baglamlar.append({
            "tip": "platform_admin",
            "etiket": "Platform Yöneticisi",
            "hedef": "/genel-bakis",
        })

    uyelikler = db.execute(
        select(ServisIsletmesi, ServisUyesi)
        .join(ServisUyesi, ServisUyesi.servis_id == ServisIsletmesi.id)
        .where(ServisUyesi.kullanici_id == kullanici.id, ServisUyesi.aktif.is_(True))
        .order_by(ServisIsletmesi.ad)
    ).all()

    tam_izinler = {k: True for k in VARSAYILAN_USTA_IZINLERI}
    for isletme, uye in uyelikler:
        durum = getattr(isletme, "dogrulama_durumu", "onaylandi") or "onaylandi"
        if uye.rol == "sahip":
            if "service_owner" not in roller:
                roller.append("service_owner")
            baglamlar.append({
                "tip": "service_owner",
                "servis_id": isletme.id,
                "servis_adi": isletme.ad,
                "etiket": f"{isletme.ad} (İşletme Sahibi)",
                "hedef": f"/servis/{isletme.id}",
                "dogrulama_durumu": durum,
                "izinler": tam_izinler,
            })
        else:
            if "service_staff" not in roller:
                roller.append("service_staff")
            etkin_izinler = {**VARSAYILAN_USTA_IZINLERI, **(uye.izinler or {})}
            baglamlar.append({
                "tip": "service_staff",
                "servis_id": isletme.id,
                "servis_adi": isletme.ad,
                "etiket": f"{isletme.ad} (Servis Çalışanı)",
                "hedef": f"/servis/{isletme.id}",
                "dogrulama_durumu": durum,
                "izinler": etkin_izinler,
            })

    arac_sayisi = db.scalar(
        select(func.count()).select_from(Araclar).where(
            Araclar.kullanici_id == kullanici.id, Araclar.silinmis_mi.is_(False)
        )
    ) or 0

    kayitli_tip = getattr(kullanici, "hesap_tipi", "individual_owner") or "individual_owner"
    if (
        kayitli_tip == "individual_owner"
        or arac_sayisi > 0
        or (not uyelikler and kullanici.rol != "admin")
    ):
        if "individual_owner" not in roller:
            roller.append("individual_owner")
        baglamlar.append({
            "tip": "individual_owner",
            "etiket": "Bireysel Araç Sahibi",
            "hedef": "/aracim",
        })

    if "platform_admin" in roller:
        incelikli_tip = "platform_admin"
        varsayilan_hedef = "/genel-bakis"
    elif "service_owner" in roller:
        incelikli_tip = "service_owner"
        varsayilan_hedef = "/servis"
    elif "service_staff" in roller:
        incelikli_tip = "service_staff"
        varsayilan_hedef = "/servis"
    else:
        incelikli_tip = "individual_owner"
        varsayilan_hedef = "/aracim"

    return {
        "hesap_tipi": incelikli_tip,
        "roller": roller,
        "baglamlar": baglamlar,
        "varsayilan_hedef": varsayilan_hedef,
    }


def kullanici_yaniti_hazirla(db: Session, kullanici: Kullanicilar) -> dict:
    baglam_bilgisi = kullanici_baglamlarini_hesapla(db, kullanici)
    return {
        "id": kullanici.id,
        "email": kullanici.email,
        "ad_soyad": kullanici.ad_soyad,
        "telefon": getattr(kullanici, "telefon", None),
        "rol": kullanici.rol,
        "aktif_mi": kullanici.aktif_mi,
        "email_dogrulandi": getattr(kullanici, "email_dogrulandi", True),
        "olusturulma_tarihi": kullanici.olusturulma_tarihi,
        **baglam_bilgisi,
    }


def kullanici_kaydet(
    db: Session,
    email: str,
    ad_soyad: str,
    sifre: str,
    *,
    telefon: str | None = None,
    hesap_tipi: str = "individual_owner",
    isletme_adi: str | None = None,
    isletme_adresi: str | None = None,
    vergi_no: str | None = None,
    dogrulama_bilgisi: str | None = None,
    dogrulama_beklemede: bool = False,
) -> Kullanicilar:
    """Yeni kullanıcı (ve seçildiyse servis işletmesi) kaydı"""
    if hesap_tipi not in {"individual_owner", "service_owner"}:
        raise HTTPException(403, "Bu hesap türü açık kayıt ekranından oluşturulamaz.")

    sifre_hash = sifre_hashle(sifre)
    kullanici = Kullanicilar(
        email=email,
        ad_soyad=ad_soyad,
        telefon=telefon,
        sifre_hash=sifre_hash,
        rol="kullanici",
        hesap_tipi=hesap_tipi,
        email_dogrulandi=True,
    )
    db.add(kullanici)
    try:
        db.flush()
        if hesap_tipi == "service_owner":
            if not isletme_adi or len(isletme_adi.strip()) < 2:
                raise HTTPException(422, "İşletme adı en az 2 karakter olmalıdır.")
            dogrulama_durumu = (
                "beklemede"
                if dogrulama_beklemede or not (vergi_no or dogrulama_bilgisi)
                else "onaylandi"
            )
            isletme = ServisIsletmesi(
                ad=isletme_adi.strip(),
                erisim_kodu=str(uuid4()),
                telefon=telefon,
                adres=isletme_adresi,
                vergi_no=vergi_no,
                dogrulama_bilgisi=dogrulama_bilgisi,
                dogrulama_durumu=dogrulama_durumu,
            )
            db.add(isletme)
            db.flush()
            db.add(ServisUyesi(
                servis_id=isletme.id,
                kullanici_id=kullanici.id,
                rol="sahip",
                aktif=True,
                izinler={k: True for k in VARSAYILAN_USTA_IZINLERI},
            ))
            db.add(ServisDenetimi(
                kullanici_id=kullanici.id,
                servis_id=isletme.id,
                eylem="servis_isletmesi_kayit_oldu",
                ayrinti={"dogrulama_durumu": dogrulama_durumu, "vergi_no": bool(vergi_no)},
            ))
        db.commit()
    except IntegrityError as hata:
        db.rollback()
        raise HTTPException(409, "Bu e-posta adresi zaten kayıtlı.") from hata
    db.refresh(kullanici)
    return kullanici


def kullanici_dogrula(db: Session, email: str, sifre: str) -> Kullanicilar | None:
    """Kullanıcı doğrulama (email + şifre)"""
    kullanici = db.query(Kullanicilar).filter(Kullanicilar.email == email).first()
    if not kullanici:
        return None
    if not sifre_dogrula(sifre, kullanici.sifre_hash):
        return None
    if not kullanici.aktif_mi:
        return None
    return kullanici


def email_ile_kullanici_getir(db: Session, email: str) -> Kullanicilar | None:
    """Email ile kullanıcı getir"""
    return db.query(Kullanicilar).filter(Kullanicilar.email == email).first()


def kullanici_guncelle(db: Session, db_kullanici: Kullanicilar, ad_soyad: str) -> Kullanicilar:
    """Kullanıcı bilgilerini günceller"""
    db_kullanici.ad_soyad = ad_soyad
    db.commit()
    db.refresh(db_kullanici)
    return db_kullanici


def sifre_degistir(db: Session, db_kullanici: Kullanicilar, yeni_sifre: str) -> None:
    """Kullanıcı şifresini günceller"""
    db_kullanici.sifre_hash = sifre_hashle(yeni_sifre)
    db.commit()
