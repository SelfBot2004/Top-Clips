# Top Clips

A mobile-friendly clip research and editing workspace for **Top Clips**.

## Shows
- Young Sheldon
- The Big Bang Theory
- Brooklyn Nine-Nine
- Family Guy
- The Simpsons
- The Blacklist

## Features
- Search YouTube for public source references using the YouTube Data API.
- Organise source URLs and rights notes.
- Upload footage you own or are licensed/authorised to edit.
- Export vertical 9:16 MP4 with a subtle **Top Clips** watermark (top-right, 35% opacity).
- Require a rights confirmation before rendering.

## Copyright
This app does not download videos from YouTube, bypass DRM, remove watermarks, or disguise copyrighted material to evade Content ID. Publicly viewable footage is not automatically reusable. Cropping, mirroring, speed changes, captions and a watermark do not grant permission or guarantee protection from claims or strikes. Use footage you own, have licensed, or have explicit permission to use. Commentary, criticism and other exceptions are fact-specific and are not guaranteed.

## Run locally
Requires Python 3.10+ and FFmpeg installed and available on PATH.

```bash
python -m venv .venv
# Windows: .venv\\Scripts\\activate
# macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
# Set YOUTUBE_API_KEY in .env for live YouTube search.
uvicorn app:app --host 0.0.0.0 --port 8000
```

Open http://localhost:8000

## YouTube API
Create an API key in Google Cloud Console, enable YouTube Data API v3, and set YOUTUBE_API_KEY in .env. Search results are references and links only; the app does not download video files.

## Deployment
This is a development starter, not production-hardened. Before public deployment add authentication, upload size limits, rate limiting, persistent storage, malware scanning, HTTPS and a managed render queue. Keep API keys private and never commit .env.
