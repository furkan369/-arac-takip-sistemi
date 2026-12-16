"""
Uygulama Konfigurasyon Ayarlari
Bu dosya ortam degiskenlerinden okunan ayarlari yonetir.
"""
from pydantic_settings import BaseSettings
from typing import Optional


class Ayarlar(BaseSettings):
    """Uygulama ayarlari sinifi"""
    
    # Veritabani Ayarlari
    VERITABANI_TIP: str = "mysql"  # "mysql" veya "postgresql"
    VERITABANI_SUNUCU: str = "localhost"
    VERITABANI_PORT: int = 5432
    VERITABANI_ADI: str = "arac_takip"
    VERITABANI_KULLANICI: str = "root"
    VERITABANI_SIFRE: str = ""
    
    # Uygulama Ayarlari
    HATA_AYIKLAMA_MODU: bool = False
    GUNLUK_SEVIYESI: str = "INFO"
    
    # Güvenlik Ayarları (JWT Authentication)
    SECRET_KEY: str = None  # ZORUNLU: .env dosyasından okunmalı
    ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 30
    ISTEMCI_KOKENLERI: str = "http://localhost:5173,http://127.0.0.1:5173"
    TESSERACT_YOLU: str = "tesseract"
    
    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        if not self.SECRET_KEY:
            import os
            self.SECRET_KEY = os.getenv("SECRET_KEY")
            if not self.SECRET_KEY:
                raise ValueError("SECRET_KEY environment variable zorunludur! Lütfen .env dosyasında tanımlayın.")
        self._tesseract_yapilandir()

    def _tesseract_yapilandir(self):
        import os
        from pathlib import Path
        import shutil

        if shutil.which(self.TESSERACT_YOLU) or Path(self.TESSERACT_YOLU).is_file():
            return
        adaylar = [
            Path(os.environ.get("ProgramFiles", "C:/Program Files")) / "Tesseract-OCR/tesseract.exe",
            Path(os.environ.get("ProgramFiles(x86)", "C:/Program Files (x86)")) / "Tesseract-OCR/tesseract.exe",
            Path(os.environ.get("LOCALAPPDATA", "")) / "Programs/Tesseract-OCR/tesseract.exe",
        ]
        gecici = Path(os.environ.get("LOCALAPPDATA", "")) / "Temp"
        if gecici.is_dir():
            adaylar.extend(sorted(gecici.glob("vibeuyg-preview-*/ocr-bin/tesseract.exe"), reverse=True))
        for yol in adaylar:
            if yol.is_file():
                self.TESSERACT_YOLU = str(yol)
                if not os.environ.get("TESSDATA_PREFIX"):
                    for veri in (yol.parent.parent / "tessdata", yol.parent / "tessdata"):
                        if (veri / "eng.traineddata").is_file():
                            os.environ["TESSDATA_PREFIX"] = str(veri)
                            break
                break
    
    class Config:
        env_file = ".env"
        case_sensitive = True


# Global ayarlar instance'i
ayarlar = Ayarlar()
