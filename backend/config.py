import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
STATIC_DIR = BASE_DIR / "static"
TEMP_DIR = Path(os.getenv("TEMP_DIR", str(BASE_DIR / "tmp_downloads")))
TEMP_DIR.mkdir(parents=True, exist_ok=True)

# Limits & cleanup
MAX_DURATION_SECONDS = int(os.getenv("MAX_DURATION_SECONDS", str(90 * 60)))  # 90 min default
MAX_PLAYLIST_ITEMS = int(os.getenv("MAX_PLAYLIST_ITEMS", "15"))
FILE_TTL_SECONDS = int(os.getenv("FILE_TTL_SECONDS", str(30 * 60)))  # 30 min auto-cleanup
MAX_CONCURRENT_JOBS = int(os.getenv("MAX_CONCURRENT_JOBS", "4"))

# Optional YouTube cookies support (for cloud hosting deployments)
COOKIES_FILE = os.getenv("YT_DLP_COOKIES_FILE", "")
COOKIES_B64 = os.getenv("YT_DLP_COOKIES_B64", "")

ALLOWED_FORMATS = {
    "mp3": {"ext": "mp3", "mime": "audio/mpeg", "label": "MP3", "supports_art": True},
    "m4a": {"ext": "m4a", "mime": "audio/mp4", "label": "M4A (AAC)", "supports_art": True},
    "opus": {"ext": "opus", "mime": "audio/ogg", "label": "OPUS", "supports_art": False},
    "wav": {"ext": "wav", "mime": "audio/wav", "label": "WAV", "supports_art": False},
    "flac": {"ext": "flac", "mime": "audio/flac", "label": "FLAC", "supports_art": True},
}

ALLOWED_BITRATES = {"128", "192", "256", "320"}
