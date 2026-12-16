FROM python:3.11-slim

WORKDIR /app

# Sistem paketleri (gcc PyJWT için gerekli)
RUN apt-get update && apt-get install -y \
  gcc \
  default-libmysqlclient-dev \
  pkg-config \
  tesseract-ocr \
  tesseract-ocr-eng \
  tesseract-ocr-tur \
  && rm -rf /var/lib/apt/lists/*

# Python dependencies
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Uygulama kodu
COPY sunucu/ ./sunucu/
COPY migrations/servis_platformu.py ./migrations/servis_platformu.py
COPY migrations/yakit_fisleri.py ./migrations/yakit_fisleri.py
COPY tablolari_olustur.py .

# Port
EXPOSE 8000

# Healthcheck
HEALTHCHECK --interval=30s --timeout=10s --start-period=5s --retries=3 \
  CMD python -c "from urllib.request import urlopen; urlopen('http://localhost:8000/health', timeout=5)"

# Start command - tablolar önce oluşturulsun
CMD python tablolari_olustur.py && python -m migrations.servis_platformu && python -m migrations.yakit_fisleri && exec uvicorn sunucu.ana:uygulama --host 0.0.0.0 --port 8000
