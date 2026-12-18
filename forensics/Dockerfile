FROM python:3.11-slim

ENV PYTHONUNBUFFERED=1
WORKDIR /srv

# Couche séparée : torch est volumineux et change rarement.
RUN pip install --no-cache-dir --timeout 120 torch==2.6.0 \
    --index-url https://download.pytorch.org/whl/cu124

RUN apt-get update \
    && apt-get install -y --no-install-recommends \
        tesseract-ocr tesseract-ocr-ara tesseract-ocr-fra \
    && rm -rf /var/lib/apt/lists/*

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# CTranslate2 (Whisper) réutilise les bibliothèques CUDA installées avec torch.
ENV LD_LIBRARY_PATH=/usr/local/lib/python3.11/site-packages/nvidia/cublas/lib:/usr/local/lib/python3.11/site-packages/nvidia/cudnn/lib

# Utilisateur non root (UID 1000) : les fichiers écrits dans data/ restent
# modifiables depuis WSL.
RUN useradd --uid 1000 --create-home app \
    && mkdir -p /models /data/processed \
    && chown app:app /models /data/processed
ENV HF_HOME=/models
USER app

COPY app ./app

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8001"]
