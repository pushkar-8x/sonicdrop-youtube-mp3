import base64
import os
import re
import shutil
import subprocess
import tempfile
import threading
import time
import uuid
from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, List, Optional
from urllib.parse import parse_qs, urlparse

import httpx
import yt_dlp
from mutagen.flac import FLAC, Picture
from mutagen.id3 import APIC, ID3, TALB, TDRC, TIT2, TPE1, ID3NoHeaderError
from mutagen.mp3 import MP3
from mutagen.mp4 import MP4, MP4Cover

from backend.config import (
    ALLOWED_BITRATES,
    ALLOWED_FORMATS,
    COOKIES_B64,
    COOKIES_FILE,
    FILE_TTL_SECONDS,
    MAX_DURATION_SECONDS,
    MAX_PLAYLIST_ITEMS,
    TEMP_DIR,
)

YOUTUBE_HOSTS = {
    "youtube.com",
    "www.youtube.com",
    "m.youtube.com",
    "music.youtube.com",
    "youtu.be",
    "www.youtu.be",
    "youtube-nocookie.com",
    "www.youtube-nocookie.com",
}

_cookies_path_cache: Optional[str] = None
_cookies_lock = threading.Lock()


def get_cookies_path() -> Optional[str]:
    global _cookies_path_cache
    with _cookies_lock:
        if COOKIES_FILE and Path(COOKIES_FILE).is_file():
            return COOKIES_FILE
        if COOKIES_B64:
            if _cookies_path_cache and Path(_cookies_path_cache).is_file():
                return _cookies_path_cache
            try:
                raw = base64.b64decode(COOKIES_B64)
                tmp = TEMP_DIR / "_yt_cookies.txt"
                tmp.write_bytes(raw)
                _cookies_path_cache = str(tmp)
                return _cookies_path_cache
            except Exception:
                return None
    return None


def validate_youtube_url(url: str) -> str:
    if not url or not isinstance(url, str):
        raise ValueError("Please enter a valid YouTube URL.")
    cleaned = url.strip()
    if not cleaned.startswith(("http://", "https://")):
        cleaned = "https://" + cleaned
    parsed = urlparse(cleaned)
    host = (parsed.hostname or "").lower()
    if host not in YOUTUBE_HOSTS:
        raise ValueError("Only YouTube links (youtube.com, youtu.be, music.youtube.com) are supported.")
    return cleaned


def is_playlist_url(url: str) -> bool:
    parsed = urlparse(url)
    qs = parse_qs(parsed.query)
    if parsed.path.rstrip("/") == "/playlist" and "list" in qs:
        return True
    return False


def sanitize_filename(name: str, max_len: int = 120) -> str:
    cleaned = re.sub(r'[<>:"/\\|?*\x00-\x1f]', "", name or "audio")
    cleaned = re.sub(r"\s+", " ", cleaned).strip().strip(".")
    if not cleaned:
        cleaned = "audio"
    return cleaned[:max_len].strip()


def format_duration(seconds: Optional[float]) -> str:
    if not seconds or seconds < 0:
        return "0:00"
    total = int(round(seconds))
    h, rem = divmod(total, 3600)
    m, s = divmod(rem, 60)
    if h:
        return f"{h}:{m:02d}:{s:02d}"
    return f"{m}:{s:02d}"


def pick_best_thumbnail(info: dict) -> str:
    thumb = info.get("thumbnail") or ""
    thumbs = info.get("thumbnails") or []
    best_url = thumb
    best_score = -1
    for t in thumbs:
        u = t.get("url") or ""
        if not u:
            continue
        score = (t.get("width") or 0) * (t.get("height") or 0)
        if ".jpg" in u or ".jpeg" in u or "hqdefault" in u or "maxresdefault" in u:
            score += 5000
        if score > best_score:
            best_score = score
            best_url = u
    return best_url


def estimate_file_size(duration_sec: int, fmt: str, bitrate_kbps: int) -> int:
    if not duration_sec or duration_sec <= 0:
        return 0
    if fmt == "wav":
        return int(duration_sec * 176400)  # 44.1kHz 16-bit stereo
    if fmt == "flac":
        return int(duration_sec * 105000)  # approx compressed lossless
    if fmt == "opus":
        return int(duration_sec * (min(bitrate_kbps, 192) * 1000 / 8))
    return int(duration_sec * (bitrate_kbps * 1000 / 8))


def _base_ydl_opts() -> dict:
    opts = {
        "quiet": True,
        "no_warnings": True,
        "nocheckcertificate": True,
        "geo_bypass": True,
        "socket_timeout": 20,
        "retries": 3,
        "http_headers": {
            "User-Agent": (
                "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                "AppleWebKit/537.36 (KHTML, like Gecko) "
                "Chrome/134.0.0.0 Safari/537.36"
            ),
            "Accept-Language": "en-US,en;q=0.9",
        },
    }
    cookies = get_cookies_path()
    if cookies:
        opts["cookiefile"] = cookies
    return opts


# Ordered list of extractor_args fallback strategies for datacenter IPs (e.g. Render)
_CLIENT_STRATEGIES: List[Optional[dict]] = [
    None,  # Default yt-dlp auto selection (works best with Deno / local IPs)
    {"youtube": {"player_client": ["tv", "mweb", "web_safari"]}},
    {"youtube": {"player_client": ["ios", "android"]}},
]


def _extract_info_with_fallback(url: str, base_opts: dict, download: bool = False) -> tuple:
    """Try multiple YouTube player clients before giving up. Returns (info, used_opts)."""
    last_exc = None
    for strat in _CLIENT_STRATEGIES:
        opts = dict(base_opts)
        if strat is not None:
            opts["extractor_args"] = strat
        try:
            with yt_dlp.YoutubeDL(opts) as ydl:
                info = ydl.extract_info(url, download=download)
                return info, opts
        except Exception as exc:
            last_exc = exc
            msg = str(exc).lower()
            # Don't waste time retrying on permanent errors
            if any(k in msg for k in ("private video", "video unavailable", "has been removed", "copyright", "is live")):
                raise
            continue
    if last_exc:
        raise last_exc
    raise RuntimeError("Failed to extract video information.")


def fetch_metadata(url: str) -> dict:
    clean_url = validate_youtube_url(url)
    opts = _base_ydl_opts()
    if is_playlist_url(clean_url):
        opts["extract_flat"] = "in_playlist"
        opts["playlistend"] = MAX_PLAYLIST_ITEMS
        info, _ = _extract_info_with_fallback(clean_url, opts, download=False)
        entries = []
        for entry in (info.get("entries") or [])[:MAX_PLAYLIST_ITEMS]:
            if not entry:
                continue
            vid_id = entry.get("id")
            vid_url = entry.get("url") or (f"https://www.youtube.com/watch?v={vid_id}" if vid_id else "")
            if vid_url and not vid_url.startswith("http"):
                vid_url = f"https://www.youtube.com/watch?v={vid_url}"
            dur = int(entry.get("duration") or 0)
            entries.append(
                {
                    "id": vid_id,
                    "title": entry.get("title") or "Untitled video",
                    "channel": entry.get("channel") or entry.get("uploader") or "Unknown",
                    "duration": dur,
                    "duration_formatted": format_duration(dur),
                    "thumbnail": pick_best_thumbnail(entry) or (f"https://i.ytimg.com/vi/{vid_id}/hqdefault.jpg" if vid_id else ""),
                    "url": vid_url,
                }
            )
        return {
            "type": "playlist",
            "id": info.get("id"),
            "title": info.get("title") or "YouTube Playlist",
            "channel": info.get("uploader") or info.get("channel") or "",
            "count": len(entries),
            "entries": entries,
            "url": clean_url,
        }

    opts["noplaylist"] = True
    info, _ = _extract_info_with_fallback(clean_url, opts, download=False)

    if info.get("_type") == "playlist" and info.get("entries"):
        info = info["entries"][0]

    duration = int(info.get("duration") or 0)
    if duration > MAX_DURATION_SECONDS:
        raise ValueError(
            f"Video duration ({format_duration(duration)}) exceeds the maximum allowed limit "
            f"({format_duration(MAX_DURATION_SECONDS)})."
        )

    upload_date = info.get("upload_date") or ""
    year = upload_date[:4] if len(upload_date) >= 4 else ""
    formatted_date = (
        f"{upload_date[:4]}-{upload_date[4:6]}-{upload_date[6:8]}"
        if len(upload_date) == 8
        else ""
    )

    return {
        "type": "video",
        "id": info.get("id"),
        "title": info.get("title") or "Untitled",
        "channel": info.get("channel") or info.get("uploader") or "YouTube Artist",
        "duration": duration,
        "duration_formatted": format_duration(duration),
        "view_count": info.get("view_count") or 0,
        "upload_date": formatted_date,
        "year": year,
        "thumbnail": pick_best_thumbnail(info),
        "url": info.get("webpage_url") or clean_url,
        "is_live": bool(info.get("is_live")),
        "estimated_sizes": {
            "128": estimate_file_size(duration, "mp3", 128),
            "192": estimate_file_size(duration, "mp3", 192),
            "256": estimate_file_size(duration, "mp3", 256),
            "320": estimate_file_size(duration, "mp3", 320),
            "m4a": estimate_file_size(duration, "m4a", 192),
            "opus": estimate_file_size(duration, "opus", 160),
            "wav": estimate_file_size(duration, "wav", 1411),
            "flac": estimate_file_size(duration, "flac", 840),
        },
    }


def _embed_metadata(
    file_path: Path,
    fmt: str,
    title: str,
    artist: str,
    album: str,
    year: str,
    thumbnail_url: Optional[str],
    embed_art: bool,
) -> None:
    cover_bytes = None
    cover_mime = "image/jpeg"
    if embed_art and thumbnail_url and ALLOWED_FORMATS.get(fmt, {}).get("supports_art"):
        try:
            with httpx.Client(timeout=10.0, follow_redirects=True) as client:
                resp = client.get(thumbnail_url)
                if resp.status_code == 200 and resp.content:
                    cover_bytes = resp.content
                    ct = (resp.headers.get("content-type") or "").lower()
                    if "png" in ct:
                        cover_mime = "image/png"
                    elif "webp" in ct:
                        cover_mime = "image/jpeg"
        except Exception:
            cover_bytes = None

    # Convert webp cover to jpeg via ffmpeg if needed
    if cover_bytes and cover_bytes[:4] == b"RIFF" and b"WEBP" in cover_bytes[:16]:
        try:
            with tempfile.NamedTemporaryFile(suffix=".webp", delete=False) as tf_in:
                tf_in.write(cover_bytes)
                in_p = tf_in.name
            out_p = in_p + ".jpg"
            subprocess.run(
                ["ffmpeg", "-y", "-i", in_p, "-q:v", "2", out_p],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                timeout=15,
                check=True,
            )
            cover_bytes = Path(out_p).read_bytes()
            cover_mime = "image/jpeg"
            Path(in_p).unlink(missing_ok=True)
            Path(out_p).unlink(missing_ok=True)
        except Exception:
            cover_bytes = None

    try:
        if fmt == "mp3":
            try:
                audio = MP3(str(file_path), ID3=ID3)
            except Exception:
                return
            try:
                audio.add_tags()
            except Exception:
                pass
            if audio.tags is None:
                return
            if title:
                audio.tags["TIT2"] = TIT2(encoding=3, text=title)
            if artist:
                audio.tags["TPE1"] = TPE1(encoding=3, text=artist)
            if album:
                audio.tags["TALB"] = TALB(encoding=3, text=album)
            if year:
                audio.tags["TDRC"] = TDRC(encoding=3, text=year)
            if cover_bytes:
                audio.tags.delall("APIC")
                audio.tags.add(
                    APIC(
                        encoding=3,
                        mime=cover_mime,
                        type=3,
                        desc="Cover",
                        data=cover_bytes,
                    )
                )
            audio.save(v2_version=3)

        elif fmt == "m4a":
            audio = MP4(str(file_path))
            if title:
                audio["\xa9nam"] = [title]
            if artist:
                audio["\xa9ART"] = [artist]
            if album:
                audio["\xa9alb"] = [album]
            if year:
                audio["\xa9day"] = [year]
            if cover_bytes:
                img_fmt = MP4Cover.FORMAT_PNG if cover_mime == "image/png" else MP4Cover.FORMAT_JPEG
                audio["covr"] = [MP4Cover(cover_bytes, imageformat=img_fmt)]
            audio.save()

        elif fmt == "flac":
            audio = FLAC(str(file_path))
            if title:
                audio["title"] = title
            if artist:
                audio["artist"] = artist
            if album:
                audio["album"] = album
            if year:
                audio["date"] = year
            if cover_bytes:
                pic = Picture()
                pic.type = 3
                pic.mime = cover_mime
                pic.desc = "Cover"
                pic.data = cover_bytes
                audio.clear_pictures()
                audio.add_picture(pic)
            audio.save()
    except Exception:
        # Non-fatal: still return the valid audio file even if tagging fails
        pass


@dataclass
class ConversionJob:
    job_id: str
    url: str
    fmt: str = "mp3"
    bitrate: str = "320"
    title: str = ""
    artist: str = ""
    album: str = "YouTube Audio"
    year: str = ""
    thumbnail: str = ""
    embed_art: bool = True
    start_time: Optional[float] = None
    end_time: Optional[float] = None
    status: str = "queued"  # queued | fetching | downloading | converting | tagging | done | error
    progress: float = 0.0
    message: str = "Queued..."
    speed: str = ""
    eta: str = ""
    error: Optional[str] = None
    output_path: Optional[Path] = None
    download_filename: str = ""
    file_size: int = 0
    duration: int = 0
    created_at: float = field(default_factory=time.time)
    finished_at: Optional[float] = None

    def to_dict(self) -> dict:
        return {
            "job_id": self.job_id,
            "url": self.url,
            "format": self.fmt,
            "bitrate": self.bitrate,
            "title": self.title,
            "artist": self.artist,
            "thumbnail": self.thumbnail,
            "status": self.status,
            "progress": round(self.progress, 1),
            "message": self.message,
            "speed": self.speed,
            "eta": self.eta,
            "error": self.error,
            "filename": self.download_filename,
            "file_size": self.file_size,
            "duration": self.duration,
            "ready": self.status == "done" and self.output_path is not None and self.output_path.is_file(),
            "download_url": f"/api/download/{self.job_id}" if self.status == "done" else None,
            "stream_url": f"/api/stream/{self.job_id}" if self.status == "done" else None,
            "created_at": self.created_at,
            "finished_at": self.finished_at,
        }


class JobManager:
    def __init__(self):
        self._jobs: Dict[str, ConversionJob] = {}
        self._lock = threading.Lock()
        self._cleanup_thread = threading.Thread(target=self._cleanup_loop, daemon=True)
        self._cleanup_thread.start()

    def create_job(
        self,
        url: str,
        fmt: str = "mp3",
        bitrate: str = "320",
        title: str = "",
        artist: str = "",
        album: str = "YouTube Audio",
        embed_art: bool = True,
        start_time: Optional[float] = None,
        end_time: Optional[float] = None,
    ) -> ConversionJob:
        clean_url = validate_youtube_url(url)
        fmt = fmt.lower()
        if fmt not in ALLOWED_FORMATS:
            raise ValueError(f"Unsupported format: {fmt}")
        bitrate = str(bitrate)
        if bitrate not in ALLOWED_BITRATES:
            bitrate = "320"
        if start_time is not None and start_time < 0:
            start_time = 0.0
        if end_time is not None and start_time is not None and end_time <= start_time:
            raise ValueError("End time must be greater than start time.")

        job_id = uuid.uuid4().hex[:12]
        job = ConversionJob(
            job_id=job_id,
            url=clean_url,
            fmt=fmt,
            bitrate=bitrate,
            title=title.strip()[:160],
            artist=artist.strip()[:120],
            album=album.strip()[:120] or "YouTube Audio",
            embed_art=bool(embed_art),
            start_time=start_time,
            end_time=end_time,
        )
        with self._lock:
            self._jobs[job_id] = job

        thread = threading.Thread(target=self._run_job, args=(job,), daemon=True)
        thread.start()
        return job

    def get_job(self, job_id: str) -> Optional[ConversionJob]:
        with self._lock:
            return self._jobs.get(job_id)

    def _run_job(self, job: ConversionJob) -> None:
        job_dir = TEMP_DIR / job.job_id
        job_dir.mkdir(parents=True, exist_ok=True)

        try:
            job.status = "fetching"
            job.progress = 5.0
            job.message = "Fetching video stream..."

            def progress_hook(d: dict):
                st = d.get("status")
                if st == "downloading":
                    job.status = "downloading"
                    total = d.get("total_bytes") or d.get("total_bytes_estimate") or 0
                    downloaded = d.get("downloaded_bytes") or 0
                    if total > 0:
                        pct = (downloaded / total) * 65.0
                        job.progress = min(72.0, 8.0 + pct)
                    else:
                        job.progress = min(65.0, job.progress + 1.5)
                    speed = d.get("speed")
                    if speed:
                        if speed >= 1024 * 1024:
                            job.speed = f"{speed / (1024 * 1024):.1f} MB/s"
                        else:
                            job.speed = f"{speed / 1024:.0f} KB/s"
                    eta = d.get("eta")
                    job.eta = f"{int(eta)}s" if eta is not None else ""
                    job.message = "Downloading audio stream..."
                elif st == "finished":
                    job.status = "converting"
                    job.progress = 76.0
                    job.speed = ""
                    job.eta = ""
                    job.message = f"Converting to {job.fmt.upper()} with FFmpeg..."

            opts = _base_ydl_opts()
            opts.update(
                {
                    "format": "bestaudio/best",
                    "noplaylist": True,
                    "outtmpl": str(job_dir / "source.%(ext)s"),
                    "progress_hooks": [progress_hook],
                }
            )

            info, working_opts = _extract_info_with_fallback(job.url, opts, download=False)
            if info.get("_type") == "playlist" and info.get("entries"):
                info = info["entries"][0]

            duration = int(info.get("duration") or 0)
            if duration > MAX_DURATION_SECONDS:
                raise ValueError(
                    f"Video duration ({format_duration(duration)}) exceeds limit "
                    f"({format_duration(MAX_DURATION_SECONDS)})."
                )
            if not job.title:
                job.title = info.get("title") or "YouTube Audio"
            if not job.artist:
                job.artist = info.get("channel") or info.get("uploader") or "Unknown Artist"
            upload_date = info.get("upload_date") or ""
            job.year = upload_date[:4] if len(upload_date) >= 4 else ""
            job.thumbnail = pick_best_thumbnail(info)
            job.duration = duration

            with yt_dlp.YoutubeDL(working_opts) as ydl:
                ydl.download([job.url])

            # Locate downloaded file
            downloaded_files = [p for p in job_dir.iterdir() if p.is_file() and p.name.startswith("source.")]
            if not downloaded_files:
                raise RuntimeError("Audio stream download failed. Please try again.")
            src_file = downloaded_files[0]

            # Convert with FFmpeg (with optional trim)
            job.status = "converting"
            job.progress = 80.0
            job.message = f"Encoding {job.fmt.upper()}" + (
                f" at {job.bitrate} kbps..." if job.fmt in ("mp3", "m4a", "opus") else "..."
            )

            out_ext = ALLOWED_FORMATS[job.fmt]["ext"]
            out_file = job_dir / f"output.{out_ext}"

            cmd = ["ffmpeg", "-y", "-hide_banner", "-loglevel", "error"]
            if job.start_time is not None and job.start_time > 0:
                cmd += ["-ss", f"{job.start_time:.2f}"]
            cmd += ["-i", str(src_file)]
            if job.end_time is not None:
                if job.start_time is not None and job.start_time > 0:
                    clip_len = job.end_time - job.start_time
                    cmd += ["-t", f"{clip_len:.2f}"]
                else:
                    cmd += ["-to", f"{job.end_time:.2f}"]
            cmd += ["-vn"]

            if job.fmt == "mp3":
                cmd += ["-codec:a", "libmp3lame", "-b:a", f"{job.bitrate}k", "-ar", "44100", "-ac", "2"]
            elif job.fmt == "m4a":
                cmd += ["-codec:a", "aac", "-b:a", f"{job.bitrate}k", "-movflags", "+faststart"]
            elif job.fmt == "opus":
                op_br = min(int(job.bitrate), 192)
                cmd += ["-codec:a", "libopus", "-b:a", f"{op_br}k", "-vbr", "on"]
            elif job.fmt == "wav":
                cmd += ["-codec:a", "pcm_s16le", "-ar", "44100", "-ac", "2"]
            elif job.fmt == "flac":
                cmd += ["-codec:a", "flac", "-compression_level", "5"]

            cmd.append(str(out_file))

            res = subprocess.run(cmd, capture_output=True, text=True, timeout=300)
            if res.returncode != 0 or not out_file.is_file():
                err_detail = (res.stderr or "").strip()[:300]
                raise RuntimeError(f"FFmpeg conversion failed. {err_detail}")

            # Remove raw source file to save space
            src_file.unlink(missing_ok=True)

            # Embed ID3 / cover art metadata
            job.status = "tagging"
            job.progress = 93.0
            job.message = "Embedding metadata & cover art..."
            _embed_metadata(
                file_path=out_file,
                fmt=job.fmt,
                title=job.title,
                artist=job.artist,
                album=job.album,
                year=job.year,
                thumbnail_url=job.thumbnail,
                embed_art=job.embed_art,
            )

            safe_title = sanitize_filename(job.title)
            trim_suffix = ""
            if (job.start_time and job.start_time > 0) or job.end_time is not None:
                s_lbl = format_duration(job.start_time or 0).replace(":", "-")
                e_lbl = format_duration(job.end_time or job.duration).replace(":", "-")
                trim_suffix = f" [clip {s_lbl}-{e_lbl}]"
            job.download_filename = f"{safe_title}{trim_suffix}.{out_ext}"
            job.output_path = out_file
            job.file_size = out_file.stat().st_size
            job.progress = 100.0
            job.status = "done"
            job.message = "Ready to download!"
            job.finished_at = time.time()

        except Exception as exc:
            job.status = "error"
            job.error = _friendly_error(str(exc))
            job.message = "Conversion failed"
            job.finished_at = time.time()
            shutil.rmtree(job_dir, ignore_errors=True)

    def _cleanup_loop(self) -> None:
        while True:
            time.sleep(120)
            now = time.time()
            expired_ids: List[str] = []
            with self._lock:
                for jid, job in self._jobs.items():
                    ts = job.finished_at or job.created_at
                    if job.status in ("done", "error") and (now - ts) > FILE_TTL_SECONDS:
                        expired_ids.append(jid)
                for jid in expired_ids:
                    self._jobs.pop(jid, None)
                    shutil.rmtree(TEMP_DIR / jid, ignore_errors=True)


def _friendly_error(raw: str) -> str:
    low = raw.lower()
    if "failed to extract any player response" in low:
        return (
            "YouTube blocked player extraction from this server's datacenter IP (common on free cloud hosts like Render). "
            "Redeploy with the latest Dockerfile or add a YT_DLP_COOKIES_B64 environment variable on Render."
        )
    if "sign in to confirm" in low or "not a bot" in low:
        return (
            "YouTube temporarily requested bot verification for this server IP. "
            "Try again shortly or configure YT_DLP_COOKIES_B64 on your host."
        )
    if "private video" in low:
        return "This video is private and cannot be accessed."
    if "video unavailable" in low or "has been removed" in low:
        return "This video is unavailable or has been removed."
    if "age" in low and "restrict" in low:
        return "This video is age-restricted and requires authentication cookies."
    if "copyright" in low:
        return "This video is unavailable due to copyright restrictions."
    if "live event" in low or "is live" in low:
        return "Active livestreams cannot be converted until the stream ends."
    if "only youtube" in low:
        return raw
    return raw.strip()[:260] or "Something went wrong while processing this video."


job_manager = JobManager()
