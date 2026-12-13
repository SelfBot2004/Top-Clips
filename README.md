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
uvicorn app:app --host 127.0.0.1 --port 8000
```

Open http://127.0.0.1:8000 on the same computer. Do not expose this development server to the LAN or public internet.

## YouTube API
Create an API key in Google Cloud Console, enable YouTube Data API v3, and set YOUTUBE_API_KEY in .env. Search results are references and links only; the app does not download video files.

## Render QA and delivery checklist

- [x] Accept rights-confirmed MP4/MOV/M4V/WEBM inputs; return valid, complete 1080 × 1920 H.264 MP4 for the original generated test fixture.
- [x] Run one FFmpeg job at a time per server process without occupying the asynchronous event loop. Treat watermark input as literal text. Reject empty uploads, cap render input at 50 MiB, and remove temporary files on failure.
- [ ] Test the mobile browser's file picker → preview → render → Download flow for authorised local footage; check slow uplink, interruption, landscape, and write errors.
- [ ] Catch YouTube metadata timeouts, malformed data, throttling and quota exhaustion without leaking API keys; test with offline provider doubles before live testing.
- [ ] Add deliberate trimming or a duration policy, visible busy feedback, and a local export cleanup/retention policy with no silent loss.
- [ ] Before any non-local deployment: authentication, streaming request-size limits before multipart parsing, rate limits, HTTPS, resource-isolated rendering, upload validation/scanning, and authenticated expiring export links. The current in-worker cap is not a network ingress limit. Keep API keys private and never commit .env.

Run the endpoint suite with FFmpeg, FFprobe and DejaVu fonts in PATH, and install the test client with `pip install httpx==0.28.1`, then `python -m unittest discover -v -s tests`. This suite uses generated footage and never calls YouTube.
