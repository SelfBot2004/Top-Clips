import os
import shutil
import subprocess
from tempfile import TemporaryDirectory
from threading import BoundedSemaphore
import uuid
from pathlib import Path
from typing import Optional

import requests
from dotenv import load_dotenv
from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

load_dotenv()
BASE = Path(__file__).parent
UPLOADS, EXPORTS = BASE / "uploads", BASE / "exports"
UPLOADS.mkdir(exist_ok=True)
EXPORTS.mkdir(exist_ok=True)
MAX_UPLOAD_BYTES = 50 * 1024 * 1024
COPY_CHUNK_BYTES = 1024 * 1024
RENDER_SLOTS = BoundedSemaphore(1)

SHOW_QUERIES = {
    "Young Sheldon": "Young Sheldon official clips",
    "The Big Bang Theory": "The Big Bang Theory official clips",
    "Brooklyn Nine-Nine": "Brooklyn Nine-Nine official clips",
    "Family Guy": "Family Guy official clips",
    "The Simpsons": "The Simpsons official clips",
    "The Blacklist": "The Blacklist Raymond Reddington official clips",
}

app = FastAPI(title="Top Clips")
app.mount("/static", StaticFiles(directory=BASE / "static"), name="static")


@app.get("/")
def home():
    return FileResponse(BASE / "static" / "index.html")


@app.get("/api/search")
def search(show: str, q: str = ""):
    if show not in SHOW_QUERIES:
        raise HTTPException(400, "Unknown show")
    api_key = os.getenv("YOUTUBE_API_KEY", "").strip()
    if not api_key:
        raise HTTPException(503, "Add YOUTUBE_API_KEY to .env to enable YouTube search.")
    query = " ".join(part for part in (SHOW_QUERIES[show], q.strip()) if part)
    response = requests.get(
        "https://www.googleapis.com/youtube/v3/search",
        params={"part": "snippet", "type": "video", "maxResults": 12, "q": query, "key": api_key},
        timeout=20,
    )
    if response.status_code != 200:
        raise HTTPException(response.status_code, "YouTube search failed; check API key and quota.")
    results = []
    for item in response.json().get("items", []):
        video_id = item.get("id", {}).get("videoId")
        if not video_id:
            continue
        snippet = item.get("snippet", {})
        results.append({
            "id": video_id,
            "title": snippet.get("title", "Untitled"),
            "channel": snippet.get("channelTitle", ""),
            "thumbnail": snippet.get("thumbnails", {}).get("medium", {}).get("url", ""),
            "url": f"https://www.youtube.com/watch?v={video_id}",
            "rights_note": "Reference only. Verify permission before reuse."
        })
    return {"results": results}


@app.post("/api/render")
def render_video(
    file: UploadFile = File(...),
    page_name: str = Form("Top Clips"),
    confirm_rights: Optional[str] = Form(None),
):
    if confirm_rights != "yes":
        raise HTTPException(400, "Confirm that you own or are authorised to edit this footage.")
    suffix = Path(file.filename or "").suffix.lower()
    if suffix not in {".mp4", ".mov", ".m4v", ".webm"}:
        raise HTTPException(400, "Upload MP4, MOV, M4V or WEBM video.")
    if not shutil.which("ffmpeg"):
        raise HTTPException(500, "FFmpeg is not installed on the server.")

    if file.size is not None and file.size > MAX_UPLOAD_BYTES:
        raise HTTPException(413, "Video exceeds the 50 MiB render limit.")
    if not RENDER_SLOTS.acquire(blocking=False):
        raise HTTPException(503, "A render is already running. Try again shortly.",
                            headers={"Retry-After": "5"})
    job_id = uuid.uuid4().hex

    try:
        with TemporaryDirectory(prefix="render-", dir=UPLOADS) as workspace:
            job = Path(workspace)
            source = job / f"input{suffix}"
            count = 0
            with source.open("wb") as target:
                while chunk := file.file.read(COPY_CHUNK_BYTES):
                    count += len(chunk)
                    if count > MAX_UPLOAD_BYTES:
                        raise HTTPException(413, "Video exceeds the 50 MiB render limit.")
                    target.write(chunk)
            if not count:
                raise HTTPException(400, "The uploaded video is empty.")

            # Keep all user text out of the filter grammar, including expansion syntax.
            label = " ".join((page_name or "").split())[:40] or "Top Clips"
            (job / "label.txt").write_text(label, encoding="utf-8")
            font_path = "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"
            font_arg = f":fontfile='{font_path}'" if Path(font_path).exists() else ""
            video_filter = (
                "scale=1080:1920:force_original_aspect_ratio=increase,"
                "crop=1080:1920,"
                f"drawtext=textfile=label.txt:expansion=none{font_arg}:fontcolor=white@0.35:"
                "fontsize=34:x=w-tw-48:y=48:shadowcolor=black@0.18:shadowx=1:shadowy=1"
            )
            command = [
                "ffmpeg", "-nostdin", "-y", "-format_whitelist", "mov,matroska,webm",
                "-i", source.name, "-map", "0:v:0", "-map", "0:a:0?",
                "-filter_threads", "1", "-vf", video_filter,
                "-c:v", "libx264", "-preset", "veryfast", "-crf", "21", "-pix_fmt", "yuv420p",
                "-threads", "2", "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart",
                "output.mp4",
            ]
            result = subprocess.run(command, cwd=job, stdout=subprocess.DEVNULL,
                                    stderr=subprocess.DEVNULL, timeout=900)
            output = job / "output.mp4"
            if result.returncode != 0 or not output.is_file() or not output.stat().st_size:
                raise HTTPException(422, "Rendering failed. Check that the uploaded video is valid.")
            output.replace(EXPORTS / f"{job_id}.mp4")
    except subprocess.TimeoutExpired:
        raise HTTPException(504, "Render timed out.")
    except OSError:
        raise HTTPException(500, "The render could not be saved. Check server storage and FFmpeg.")
    finally:
        RENDER_SLOTS.release()
    return {"download_url": f"/api/download/{job_id}", "filename": "top-clips-export.mp4"}


@app.get("/api/download/{job_id}")
def download_video(job_id: str):
    if len(job_id) != 32 or not job_id.isalnum():
        raise HTTPException(404, "Export not found")
    output = EXPORTS / f"{job_id}.mp4"
    if not output.exists():
        raise HTTPException(404, "Export not found")
    return FileResponse(output, media_type="video/mp4", filename="top-clips-export.mp4")
