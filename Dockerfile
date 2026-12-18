FROM python:3.12-slim

# Install ffmpeg, unzip, curl, ca-certificates, and Deno (recommended JS runtime for yt-dlp)
RUN apt-get update && \
    apt-get install -y --no-install-recommends ffmpeg curl unzip ca-certificates && \
    curl -fsSL https://deno.land/install.sh | DENO_INSTALL=/usr/local sh && \
    rm -rf /var/lib/apt/lists/*

ENV PATH="/usr/local/bin:${PATH}"

WORKDIR /app

# Install Python dependencies with latest yt-dlp[default] and curl_cffi
COPY requirements.txt .
RUN pip install --no-cache-dir --upgrade pip && \
    pip install --no-cache-dir -r requirements.txt && \
    pip install --no-cache-dir -U "yt-dlp[default]"

# Copy application code
COPY backend/ ./backend/
COPY static/ ./static/

# Create temp dir
RUN mkdir -p /app/tmp_downloads && chmod 777 /app/tmp_downloads

ENV PORT=8000 \
    TEMP_DIR=/app/tmp_downloads \
    PYTHONUNBUFFERED=1

EXPOSE 8000

CMD ["sh", "-c", "uvicorn backend.main:app --host 0.0.0.0 --port ${PORT:-8000}"]
