import ipaddress
import os
import re
import socket
import tempfile
import time
from pathlib import Path
from urllib.parse import urlparse

import yt_dlp
from fastapi import FastAPI, Header, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from pydantic import BaseModel, Field
from starlette.background import BackgroundTask
from starlette.concurrency import run_in_threadpool

APP_NAME = "SOMRAT ALL-IN-ONE VIDEO DOWNLOADER API"
API_KEY = os.getenv("API_KEY", "")
MAX_DOWNLOAD_MB = int(os.getenv("MAX_DOWNLOAD_MB", "500"))
DOWNLOAD_TIMEOUT_SECONDS = int(os.getenv("DOWNLOAD_TIMEOUT_SECONDS", "300"))
ALLOWED_ORIGINS = [x.strip() for x in os.getenv("ALLOWED_ORIGINS", "*").split(",") if x.strip()]

app = FastAPI(title=APP_NAME, version="1.0.0", description="Metadata and media download API for permitted public URLs.")
app.add_middleware(
    CORSMiddleware,
    allow_origins=ALLOWED_ORIGINS if ALLOWED_ORIGINS != ["*"] else ["*"],
    allow_credentials=False,
    allow_methods=["GET", "POST", "OPTIONS"],
    allow_headers=["Content-Type", "x-api-key"],
)

# Lightweight per-process protection. Use a shared rate limiter for multi-instance deployments.
_hits = {}
WINDOW_SECONDS = 60
MAX_REQUESTS_PER_WINDOW = 30

class DownloadRequest(BaseModel):
    url: str = Field(min_length=8, max_length=4096)
    format: str = Field(default="best", pattern="^(best|audio)$")

def clean_url(raw: str) -> str:
    value = raw.strip()
    parsed = urlparse(value)
    if parsed.scheme not in ("http", "https") or not parsed.hostname:
        raise HTTPException(400, "A valid public http/https URL is required.")
    host = parsed.hostname.lower().rstrip(".")
    if host in {"localhost", "localhost.localdomain"} or host.endswith(".local"):
        raise HTTPException(400, "Local URLs are not allowed.")
    try:
        ip = ipaddress.ip_address(host)
        if not ip.is_global:
            raise HTTPException(400, "Private or non-public IP addresses are not allowed.")
    except ValueError:
        # Resolve host and reject private/reserved destinations to reduce SSRF risk.
        try:
            addresses = socket.getaddrinfo(host, parsed.port or (443 if parsed.scheme == "https" else 80), type=socket.SOCK_STREAM)
            if not addresses:
                raise HTTPException(400, "Host could not be resolved.")
            for item in addresses:
                addr = ipaddress.ip_address(item[4][0])
                if not addr.is_global:
                    raise HTTPException(400, "Private or non-public destinations are not allowed.")
        except socket.gaierror:
            raise HTTPException(400, "Host could not be resolved.")
    return value

def require_key(provided: str | None):
    if not API_KEY:
        raise HTTPException(503, "API is not configured: API_KEY is missing.")
    if not provided or not __import__("hmac").compare_digest(provided, API_KEY):
        raise HTTPException(401, "Invalid or missing API key.")

def rate_limit(request: Request):
    client = request.client.host if request.client else "unknown"
    now = time.time()
    bucket = [t for t in _hits.get(client, []) if now - t < WINDOW_SECONDS]
    if len(bucket) >= MAX_REQUESTS_PER_WINDOW:
        raise HTTPException(429, "Rate limit exceeded. Try again later.")
    bucket.append(now)
    _hits[client] = bucket

def ydl_options():
    return {
        "quiet": True,
        "no_warnings": True,
        "noplaylist": True,
        "socket_timeout": 20,
        "retries": 2,
        "fragment_retries": 2,
        "extractor_retries": 1,
        "ignoreerrors": False,
    }

def extract_info(url: str):
    with yt_dlp.YoutubeDL(ydl_options()) as ydl:
        info = ydl.extract_info(url, download=False)
    if not info:
        raise ValueError("No media information was returned.")
    formats = []
    for f in info.get("formats") or []:
        if not f.get("url"):
            continue
        formats.append({
            "format_id": f.get("format_id"),
            "ext": f.get("ext"),
            "resolution": f.get("resolution"),
            "height": f.get("height"),
            "width": f.get("width"),
            "filesize": f.get("filesize") or f.get("filesize_approx"),
            "vcodec": f.get("vcodec"),
            "acodec": f.get("acodec"),
            "format_note": f.get("format_note"),
        })
    return {
        "id": info.get("id"),
        "title": info.get("title"),
        "uploader": info.get("uploader") or info.get("channel"),
        "duration": info.get("duration"),
        "thumbnail": info.get("thumbnail"),
        "webpage_url": info.get("webpage_url"),
        "extractor": info.get("extractor_key") or info.get("extractor"),
        "description": (info.get("description") or "")[:3000],
        "formats": formats[:100],
    }

def download_media(url: str, media_format: str):
    temp_dir = tempfile.mkdtemp(prefix="somrat-dl-")
    output = str(Path(temp_dir) / "%(title).120B-%(id)s.%(ext)s")
    opts = ydl_options()
    opts.update({
        "outtmpl": output,
        "noplaylist": True,
        "max_filesize": MAX_DOWNLOAD_MB * 1024 * 1024,
        "overwrites": True,
    })
    if media_format == "audio":
        opts.update({"format": "bestaudio/best", "postprocessors": [{
            "key": "FFmpegExtractAudio", "preferredcodec": "mp3", "preferredquality": "192"
        }]})
    else:
        opts.update({"format": "best[ext=mp4]/best"})
        opts["merge_output_format"] = "mp4"
    with yt_dlp.YoutubeDL(opts) as ydl:
        ydl.download([url])
    files = [p for p in Path(temp_dir).iterdir() if p.is_file()]
    if not files:
        raise ValueError("Download did not produce a file.")
    path = max(files, key=lambda p: p.stat().st_size)
    if path.stat().st_size > MAX_DOWNLOAD_MB * 1024 * 1024:
        path.unlink(missing_ok=True)
        raise ValueError(f"File exceeds the {MAX_DOWNLOAD_MB} MB limit.")
    return temp_dir, path

@app.get("/")
def root():
    return {"name": APP_NAME, "version": "1.0.0", "docs": "/docs", "health": "/health"}

@app.get("/health")
def health():
    return {"ok": True, "service": APP_NAME, "version": "1.0.0"}

@app.get("/api/info")
async def info(request: Request, url: str, x_api_key: str | None = Header(default=None)):
    require_key(x_api_key)
    rate_limit(request)
    safe = clean_url(url)
    try:
        data = await run_in_threadpool(extract_info, safe)
        return {"success": True, "data": data}
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(422, f"Could not extract media information: {str(exc)[:400]}")

@app.post("/api/download")
async def download(body: DownloadRequest, request: Request, x_api_key: str | None = Header(default=None)):
    require_key(x_api_key)
    rate_limit(request)
    safe = clean_url(body.url)
    temp_dir = None
    try:
        temp_dir, path = await run_in_threadpool(download_media, safe, body.format)
        media_type = "audio/mpeg" if body.format == "audio" else ("video/mp4" if path.suffix.lower() == ".mp4" else "application/octet-stream")
        return FileResponse(
            path=str(path),
            media_type=media_type,
            filename=path.name,
            background=BackgroundTask(lambda: __import__("shutil").rmtree(temp_dir, ignore_errors=True)),
        )
    except HTTPException:
        raise
    except Exception as exc:
        if temp_dir:
            __import__("shutil").rmtree(temp_dir, ignore_errors=True)
        raise HTTPException(422, f"Download failed: {str(exc)[:400]}")

@app.exception_handler(Exception)
async def unhandled_error(request: Request, exc: Exception):
    return JSONResponse(status_code=500, content={"success": False, "error": "Internal server error."})
