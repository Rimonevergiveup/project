FROM python:3.11-slim

# Set environment variables
ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1
ENV PORT=8000

# Production by default in containers. Local docker-compose overrides this
# with APP_ENV=development; running `python run.py` outside Docker is also
# unaffected (no ENV present -> development). Prevents uvicorn's dev
# file-watcher/reload from running on Railway.
ENV APP_ENV=production

# Model cache locations, grouped under /data so a single Railway Volume
# mounted at /data persists all AI model downloads across deploys/restarts
# (SBERT ~471MB, EasyOCR ~100MB, DeepFace ArcFace ~130MB). Without a volume
# these paths still work — they are simply ephemeral.
#   - HF_HOME: huggingface_hub / sentence-transformers cache
#   - EASYOCR_MODULE_PATH: easyocr model dir (easyocr/config.py reads this)
#   - DEEPFACE_HOME: deepface appends "/.deepface" to this parent dir
ENV HF_HOME=/data/cache/huggingface
ENV EASYOCR_MODULE_PATH=/data/cache/easyocr
ENV DEEPFACE_HOME=/data/cache

# Set work directory
WORKDIR /app

# Install system dependencies
# NOTE: python:3.11-slim is Debian bookworm — the old transitional package
# `libgl1-mesa-glx` no longer exists there (build would fail). `libgl1` is
# the correct package providing libGL for OpenCV.
RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential \
    libpq-dev \
    libgl1 \
    libglib2.0-0 \
    && rm -rf /var/lib/apt/lists/*

# Pre-create writable model cache dirs (harmless if a volume shadows /data)
RUN mkdir -p /data/cache/huggingface /data/cache/easyocr /data/cache/.deepface

# Install python dependencies
COPY requirements.txt /app/
RUN pip install --no-cache-dir -r requirements.txt

# Copy project files
COPY . /app/

# Expose port (informational; Railway injects PORT at runtime and run.py reads it)
EXPOSE 8000

# Run uvicorn server
CMD ["python", "run.py"]
