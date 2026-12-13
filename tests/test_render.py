"""Endpoint checks with an original generated fixture; no accounts or provider calls."""
import json
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from fastapi.testclient import TestClient

import app


class RenderTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.uploads, self.exports = self.root / "uploads", self.root / "exports"
        self.uploads.mkdir()
        self.exports.mkdir()
        context = patch.multiple(app, UPLOADS=self.uploads, EXPORTS=self.exports)
        context.start()
        self.addCleanup(context.stop)
        self.client = TestClient(app.app)
        self.addCleanup(self.client.close)

    def request(self, content, rights="yes", label="Top Clips", name="clip.mp4"):
        return self.client.post("/api/render", data={"confirm_rights": rights, "page_name": label},
                                files={"file": (name, content, "video/mp4")})

    def assert_clean(self):
        self.assertEqual(list(self.uploads.iterdir()), [])
        self.assertEqual(list(self.exports.iterdir()), [])

    def test_rights_are_required(self):
        self.assertEqual(self.request(b"anything", rights="no").status_code, 400)
        self.assert_clean()

    def test_bad_extension(self):
        self.assertEqual(self.request(b"anything", name="clip.txt").status_code, 400)
        self.assert_clean()

    def test_limited_upload(self):
        with patch.object(app, "MAX_UPLOAD_BYTES", 8):
            self.assertEqual(self.request(b"x" * 9).status_code, 413)
        self.assert_clean()

    def test_empty(self):
        self.assertEqual(self.request(b"").status_code, 400)
        self.assert_clean()

    def test_busy(self):
        app.RENDER_SLOTS.acquire()
        try:
            response = self.request(b"anything")
            self.assertEqual(response.status_code, 503)
            self.assertEqual(response.headers["Retry-After"], "5")
        finally:
            app.RENDER_SLOTS.release()
        self.assert_clean()

    def test_timeout_removes_partial_and_releases_slot(self):
        def timeout(*args, **kw):
            (kw["cwd"] / "output.mp4").write_bytes(b"incomplete")
            raise subprocess.TimeoutExpired("fixture", 1)
        with patch.object(app.subprocess, "run", side_effect=timeout):
            self.assertEqual(self.request(b"something").status_code, 504)
        self.assertTrue(app.RENDER_SLOTS.acquire(blocking=False))
        app.RENDER_SLOTS.release()
        self.assert_clean()

    @unittest.skipUnless(shutil.which("ffmpeg") and shutil.which("ffprobe"), "FFmpeg tools required")
    def test_render_and_download_literal_watermark(self):
        fixture = self.root / "fixture.mp4"
        subprocess.run(["ffmpeg", "-nostdin", "-f", "lavfi", "-i",
                        "color=c=blue:s=160x90:r=12:d=0.5", "-c:v", "libx264",
                        "-pix_fmt", "yuv420p", str(fixture)], check=True, capture_output=True, timeout=30)
        response = self.request(fixture.read_bytes(), label="Olly's [%{pts}], £: TEST!")
        self.assertEqual(response.status_code, 200, response.text)
        download = self.client.get(response.json()["download_url"])
        self.assertEqual(download.status_code, 200)
        completed = list(self.exports.glob("*.mp4"))
        self.assertEqual(len(completed), 1)
        self.assertEqual(download.content, completed[0].read_bytes())
        probe = subprocess.check_output(
            ["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries",
             "stream=codec_name,width,height,pix_fmt", "-of", "json", str(completed[0])], timeout=15)
        self.assertEqual(json.loads(probe)["streams"], [
            {"codec_name": "h264", "width": 1080, "height": 1920, "pix_fmt": "yuv420p"}
        ])
        self.assertEqual(list(self.uploads.iterdir()), [])

    @unittest.skipUnless(shutil.which("ffmpeg"), "FFmpeg required")
    def test_corrupt_upload_has_no_export(self):
        self.assertEqual(self.request(b"this is not a video").status_code, 422)
        self.assert_clean()


if __name__ == "__main__":
    unittest.main()
