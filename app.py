import os
import shutil
import subprocess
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
async def render_video(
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

    job_id = uuid.uuid4().hex
    source, output = UPLOADS / f"{job_id}{suffix}", EXPORTS / f"{job_id}.mp4"
    with source.open("wb") as target:
        shutil.copyfileobj(file.file, target)

    label = (page_name or "Top Clips").strip()[:40]
    label = label.replace("\\", "\\\\").replace(":", "\\:").replace("'", "\\'").replace("%", "\\%")
    font_path = "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"
    font_arg = f":fontfile='{font_path}'" if Path(font_path).exists() else ""
    video_filter = (
        "scale=1080:1920:force_original_aspect_ratio=increase,"
        "crop=1080:1920,"
        f"drawtext=text='{label}'{font_arg}:fontcolor=white@0.35:"
        "fontsize=34:x=w-tw-48:y=48:shadowcolor=black@0.18:shadowx=1:shadowy=1"
    )
    command = [
        "ffmpeg", "-y", "-i", str(source), "-vf", video_filter,
        "-c:v", "libx264", "-preset", "veryfast", "-crf", "21",
        "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart", str(output)
    ]
    try:
        result = subprocess.run(command, capture_output=True, text=True, timeout=900)
    except subprocess.TimeoutExpired:
        source.unlink(missing_ok=True)
        raise HTTPException(504, "Render timed out.")
    source.unlink(missing_ok=True)
    if result.returncode != 0 or not output.exists():
        raise HTTPException(500, "Rendering failed. Check that the uploaded video is valid.")
    return {"download_url": f"/api/download/{job_id}", "filename": "top-clips-export.mp4"}


@app.get("/api/download/{job_id}")
def download_video(job_id: str):
    if len(job_id) != 32 or not job_id.isalnum():
        raise HTTPException(404, "Export not found")
    output = EXPORTS / f"{job_id}.mp4"
    if not output.exists():
        raise HTTPException(404, "Export not found")
    return FileResponse(output, media_type="video/mp4", filename="top-clips-export.mp4")
