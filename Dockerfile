FROM python:3.12-slim

# Install ffmpeg and nodejs (nodejs enables yt-dlp JS signature solving for YouTube)
RUN apt-get update && \
    apt-get install -y --no-install-recommends ffmpeg nodejs curl ca-certificates && \
    rm -rf /var/lib/apt/lists/*

WORKDIR /app

# Install Python dependencies first for better Docker layer caching
COPY requirements.txt .
RUN pip install --no-cache-dir --upgrade pip && \
    pip install --no-cache-dir -r requirements.txt

# Copy application code
COPY backend/ ./backend/
COPY static/ ./static/

# Create temp dir and non-root user for Hugging Face Spaces / Render compatibility
RUN mkdir -p /app/tmp_downloads && chmod 777 /app/tmp_downloads

ENV PORT=8000 \
    TEMP_DIR=/app/tmp_downloads \
    PYTHONUNBUFFERED=1

EXPOSE 8000

CMD ["sh", "-c", "uvicorn backend.main:app --host 0.0.0.0 --port ${PORT:-8000}"]
