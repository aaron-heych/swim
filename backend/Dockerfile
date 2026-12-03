# -------- base --------
FROM python:3.11-slim AS base
ENV DEBIAN_FRONTEND=noninteractive
ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1

# ffmpeg for OpenCV VideoCapture (H264/H265 mp4 etc.)
RUN apt-get update && \
    apt-get install -y --no-install-recommends \
        ffmpeg \
        libgl1 \
        libglib2.0-0 \
        build-essential && \
    rm -rf /var/lib/apt/lists/*

WORKDIR /app

# -------- deps --------
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# -------- source --------
COPY swimcoach/ ./swimcoach/
COPY app/ ./app/
COPY alembic.ini .
COPY alembic/ ./alembic/

RUN mkdir -p /app/data/uploads /app/data/landmarks /app/data/reports /app/models

EXPOSE 8000
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000", "--workers", "2"]
