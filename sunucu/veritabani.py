"""
Veritabani Baglanti Yonetimi
MySQL baglantisini kurar ve SQLAlchemy session yonetimini saglar.
"""
from sqlalchemy import URL, create_engine
from sqlalchemy.orm import declarative_base
from sqlalchemy.orm import sessionmaker
from sunucu.ayarlar import ayarlar


# Veritabani baglanti URL'i olustur (MySQL veya PostgreSQL)
surucu = "postgresql+psycopg2" if ayarlar.VERITABANI_TIP.lower() == "postgresql" else "mysql+pymysql"
VERITABANI_URL = URL.create(
    surucu, username=ayarlar.VERITABANI_KULLANICI, password=ayarlar.VERITABANI_SIFRE,
    host=ayarlar.VERITABANI_SUNUCU, port=ayarlar.VERITABANI_PORT, database=ayarlar.VERITABANI_ADI,
)

# SQLAlchemy engine olustur
engine = create_engine(
    VERITABANI_URL,
    isolation_level="READ COMMITTED",
    pool_pre_ping=True,  # Baglanti sagligini kontrol et
    pool_recycle=3600,   # Her 1 saatte bir baglantilari yenile
    echo=ayarlar.HATA_AYIKLAMA_MODU,
    hide_parameters=True,
)

# Session factory olustur
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

# Base model sinifi
Base = declarative_base()


def veritabani_baglantisi_al():
    """
    Veritabani baglantisi (session) olusturur ve yield ile dondurur.
    FastAPI dependency olarak kullanilir.
    
    Yields:
        Session: SQLAlchemy veritabani session'i
    """
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def tablolari_olustur():
    """
    Tum veritabani tablolarini olusturur.
    Modeller import edildikten sonra calistirilmalidir.
    """
    # Tum modelleri import et
    from sunucu.modeller import arac, bakim, harcama, yakit_takibi, hatirlatici, kullanici, servis
    
    # Tablolari olustur
    Base.metadata.create_all(bind=engine)
    print("✅ Tum veritabani tablolari basariyla olusturuldu!")


if __name__ == "__main__":
    """
    Bu dosya direkt calistirildiginda tablolari olusturur.
    Kullanim: python sunucu/veritabani.py
    """
    print("Veritabani tablolari olusturuluyor...")
    tablolari_olustur()
