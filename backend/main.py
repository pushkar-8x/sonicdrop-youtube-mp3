import asyncio
import json
from typing import Optional
from urllib.parse import quote, urlparse

import httpx
from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse, Response, StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from backend.config import ALLOWED_FORMATS, STATIC_DIR
from backend.converter import (
    _friendly_error,
    fetch_metadata,
    job_manager,
    sanitize_filename,
)

app = FastAPI(title="SonicDrop — YouTube to MP3 Studio", version="1.0.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)


class InfoRequest(BaseModel):
    url: str = Field(..., min_length=5, max_length=500)


class ConvertRequest(BaseModel):
    url: str = Field(..., min_length=5, max_length=500)
    format: str = Field(default="mp3")
    bitrate: str = Field(default="320")
    title: str = Field(default="")
    artist: str = Field(default="")
    album: str = Field(default="YouTube Audio")
    embed_art: bool = Field(default=True)
    start_time: Optional[float] = Field(default=None, ge=0)
    end_time: Optional[float] = Field(default=None, ge=0)


@app.get("/api/health")
def health():
    return {"status": "ok", "service": "SonicDrop"}


@app.post("/api/info")
async def get_info(payload: InfoRequest):
    try:
        data = await asyncio.to_thread(fetch_metadata, payload.url)
        return data
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    except Exception as exc:
        raise HTTPException(status_code=422, detail=_friendly_error(str(exc)))


@app.post("/api/convert")
async def start_conversion(payload: ConvertRequest):
    try:
        job = job_manager.create_job(
            url=payload.url,
            fmt=payload.format,
            bitrate=payload.bitrate,
            title=payload.title,
            artist=payload.artist,
            album=payload.album,
            embed_art=payload.embed_art,
            start_time=payload.start_time,
            end_time=payload.end_time,
        )
        return job.to_dict()
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    except Exception as exc:
        raise HTTPException(status_code=500, detail=_friendly_error(str(exc)))


@app.get("/api/status/{job_id}")
def get_status(job_id: str):
    job = job_manager.get_job(job_id)
    if not job:
        raise HTTPException(status_code=404, detail="Job not found or expired.")
    return job.to_dict()


@app.get("/api/events/{job_id}")
async def job_events(job_id: str):
    job = job_manager.get_job(job_id)
    if not job:
        raise HTTPException(status_code=404, detail="Job not found or expired.")

    async def event_generator():
        last_payload = ""
        while True:
            current = job_manager.get_job(job_id)
            if not current:
                yield f"data: {json.dumps({'status': 'error', 'error': 'Job expired.'})}\n\n"
                break
            data = current.to_dict()
            serialized = json.dumps(data)
            if serialized != last_payload:
                yield f"data: {serialized}\n\n"
                last_payload = serialized
            if current.status in ("done", "error"):
                break
            await asyncio.sleep(0.35)

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )


@app.get("/api/download/{job_id}")
def download_file(job_id: str):
    job = job_manager.get_job(job_id)
    if not job or not job.output_path or not job.output_path.is_file():
        raise HTTPException(status_code=404, detail="File not found or expired. Please convert again.")
    mime = ALLOWED_FORMATS.get(job.fmt, {}).get("mime", "application/octet-stream")
    ascii_fallback = job.download_filename.encode("ascii", "ignore").decode("ascii") or f"audio.{job.fmt}"
    encoded_name = quote(job.download_filename)
    return FileResponse(
        path=str(job.output_path),
        media_type=mime,
        headers={
            "Content-Disposition": f"attachment; filename=\"{ascii_fallback}\"; filename*=UTF-8''{encoded_name}",
            "Cache-Control": "no-store",
        },
    )


@app.get("/api/stream/{job_id}")
def stream_file(job_id: str):
    job = job_manager.get_job(job_id)
    if not job or not job.output_path or not job.output_path.is_file():
        raise HTTPException(status_code=404, detail="Audio preview not found or expired.")
    mime = ALLOWED_FORMATS.get(job.fmt, {}).get("mime", "audio/mpeg")
    return FileResponse(
        path=str(job.output_path),
        media_type=mime,
        headers={"Accept-Ranges": "bytes"},
    )


@app.get("/api/thumbnail")
async def download_thumbnail(url: str = Query(...), title: str = Query(default="thumbnail")):
    parsed = urlparse(url)
    host = (parsed.hostname or "").lower()
    if not (host.endswith("ytimg.com") or host.endswith("googleusercontent.com") or host.endswith("ggpht.com")):
        raise HTTPException(status_code=400, detail="Invalid thumbnail source.")
    try:
        async with httpx.AsyncClient(timeout=10.0, follow_redirects=True) as client:
            resp = await client.get(url)
            if resp.status_code != 200:
                raise HTTPException(status_code=404, detail="Thumbnail could not be fetched.")
        safe = sanitize_filename(title, 80)
        return Response(
            content=resp.content,
            media_type="image/jpeg",
            headers={
                "Content-Disposition": f"attachment; filename=\"{safe}.jpg\"",
                "Cache-Control": "public, max-age=3600",
            },
        )
    except HTTPException:
        raise
    except Exception:
        raise HTTPException(status_code=500, detail="Failed to download thumbnail.")


if STATIC_DIR.is_dir():
    app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")


@app.get("/")
def serve_index():
    index_file = STATIC_DIR / "index.html"
    if not index_file.is_file():
        return JSONResponse({"message": "SonicDrop API running. Frontend not built yet."})
    return FileResponse(str(index_file))
