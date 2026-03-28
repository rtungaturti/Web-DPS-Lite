FROM python:3.12-slim

WORKDIR /app

# Install system deps
RUN apt-get update && apt-get install -y --no-install-recommends \
    gcc \
    libxml2-dev \
    libxslt1-dev \
    libffi-dev \
    fonts-noto-core \
    wget \
    && rm -rf /var/lib/apt/lists/*

# Download Noto Sans Devanagari for Hindi PDF reports
RUN mkdir -p /app/fonts && \
    (wget -q -O /app/fonts/NotoSansDevanagari-Regular.ttf \
      "https://github.com/google/fonts/raw/main/ofl/notosansdevanagari/NotoSansDevanagari%5Bwdth%2Cwght%5D.ttf" 2>/dev/null || \
    cp /usr/share/fonts/truetype/freefont/FreeSerif.ttf /app/fonts/NotoSansDevanagari-Regular.ttf 2>/dev/null || true) && \
    (wget -q -O /app/fonts/NotoSansDevanagari-Bold.ttf \
      "https://github.com/google/fonts/raw/main/ofl/notosansdevanagari/NotoSansDevanagari%5Bwdth%2Cwght%5D.ttf" 2>/dev/null || \
    cp /usr/share/fonts/truetype/freefont/FreeSansBold.ttf /app/fonts/NotoSansDevanagari-Bold.ttf 2>/dev/null || true)

COPY backend/requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY backend/ .
COPY frontend/ /app/frontend/
COPY landing/ /app/landing/

# Link fonts dir
RUN ln -sf /app/fonts /app/fonts 2>/dev/null || true

EXPOSE 8000

CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8000"]
