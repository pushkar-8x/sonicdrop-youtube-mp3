# SonicDrop — Premium YouTube to MP3 & Audio Studio

A polished, responsive, full-stack web app to convert YouTube videos, Shorts, Music tracks, and public Playlists into crisp studio-quality **MP3, M4A, OPUS, WAV, or FLAC** audio.

## Features

- **Instant Metadata Preview** — HD thumbnail, duration, channel, view count, upload date, and estimated file size per bitrate.
- **5 Audio Formats & Bitrates** — MP3 (128 / 192 / 256 / 320 kbps HQ), M4A (AAC), OPUS, WAV, and lossless FLAC.
- **Precision Audio Trimmer** — Cut exact start/end timestamps (`MM:SS`) with quick presets (`First 30s`, `First 60s`, `Middle 30s`, `Full Track`).
- **ID3 Metadata & Cover Art Embedding** — Automatically embeds title, artist, album, year, and thumbnail artwork (editable before converting).
- **Live SSE Progress Bar** — Real-time stages (`Fetch → Download → Encode → Tag → Ready`) with speed and ETA.
- **In-Browser Audio Preview Player** — Custom play/pause, seek bar, and volume control before downloading.
- **Playlist Support** — Paste a public YouTube playlist URL and convert up to 15 tracks in a batch queue.
- **One-Click HD Thumbnail Downloader** — Save the video cover image directly as `.jpg`.
- **Conversion History** — Saved locally in your browser with quick re-download and re-convert.
- **Dark Obsidian / Light Alabaster Theme** — Responsive glassmorphic UI with smooth animations.
- **Auto-Cleanup** — Temporary server files are automatically deleted after 30 minutes.

## Run Locally

```bash
python -m venv .venv
.venv\Scripts\activate      # Windows
# source .venv/bin/activate # macOS/Linux

pip install -r requirements.txt
uvicorn backend.main:app --reload --port 8000
```

Open `http://127.0.0.1:8000` in your browser. Requires **FFmpeg** installed on your system.

## Deploy for Free

### Option 1: Render (1-Click Free Docker Web Service)
[![Deploy to Render](https://render.com/images/deploy-to-render-button.svg)](https://render.com/deploy?repo=https://github.com/pushkar-8x/sonicdrop-youtube-mp3)

### Option 2: Hugging Face Spaces (Free Docker Space)
1. Create a new Space → SDK: **Docker** (Blank).
2. Connect/push this repository with `app_port: 8000` in the Space README frontmatter.
3. Optional: add secret `YT_DLP_COOKIES_B64` (base64-encoded Netscape `cookies.txt`) if YouTube requests bot verification on datacenter IPs.

### Option 3: Docker
```bash
docker build -t sonicdrop .
docker run -p 8000:8000 sonicdrop
```

## Environment Variables

| Variable | Default | Description |
| --- | --- | --- |
| `PORT` | `8000` | HTTP server port |
| `MAX_DURATION_SECONDS` | `5400` | Max allowed video duration (90 min) |
| `MAX_PLAYLIST_ITEMS` | `15` | Max tracks loaded from a playlist |
| `FILE_TTL_SECONDS` | `1800` | Auto-cleanup interval for converted files (30 min) |
| `YT_DLP_COOKIES_B64` | *(empty)* | Optional base64-encoded cookies.txt for cloud hosts |

## Disclaimer

Please only convert and download content that you own or have permission to download.
