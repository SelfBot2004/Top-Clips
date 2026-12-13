#!/usr/bin/env bash
set -euo pipefail
project="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)"
python="${PYTHON_BIN:-python3}"
browser="${CHROMIUM_PATH:-$(command -v google-chrome || command -v chromium || true)}"
if [[ -z "$browser" || ! -x "$browser" ]]; then
  echo "An installed Chromium or Google Chrome binary is required." >&2
  exit 1
fi
scratch="$(mktemp -d)"
pid=""
cleanup() {
  if [[ -n "$pid" ]]; then
    kill "$pid" 2>/dev/null || true
    wait "$pid" 2>/dev/null || true
  fi
  rm -rf -- "$scratch"
}
trap cleanup EXIT
cp -- "$project/app.py" "$scratch/app.py"
cp -R -- "$project/static" "$scratch/static"
cd "$scratch"
export PYTHONDONTWRITEBYTECODE=1
unset YOUTUBE_API_KEY
ffmpeg -hide_banner -loglevel error -nostdin -f lavfi -i color=c=blue:s=160x90:r=12:d=0.5 -c:v libx264 -pix_fmt yuv420p fixture.mp4
"$python" -B - <<'PY' >server.log 2>&1 &
import socket
import uvicorn
sock = socket.socket()
sock.bind(("127.0.0.1", 0))
print(sock.getsockname()[1], flush=True)
sock.listen(64)
uvicorn.Server(uvicorn.Config("app:app", access_log=False)).run(sockets=[sock])
PY
pid=$!
ready=""
for _ in {1..50}; do
  if [[ -s server.log ]]; then
    port="$(head -n1 server.log)"
    if [[ "$port" =~ ^[0-9]+$ ]] && curl --noproxy 127.0.0.1 --max-time 1 -fsS "http://127.0.0.1:$port/" >/dev/null 2>&1; then
      ready="yes"
      break
    fi
  fi
  sleep .2
done
[[ "$ready" = yes ]] || { echo "Loopback test server failed to start." >&2; exit 1; }
CLIP_ORIGIN="http://127.0.0.1:$port" CHROMIUM_PATH="$browser" node "$project/tests/mobile_render_smoke.cjs"
