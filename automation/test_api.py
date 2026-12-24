"""Exercise the real bridge, local FastAPI handlers, SQLite, private storage and FFmpeg."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

from fastapi.testclient import TestClient
import worker

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))
from access import Principal, identity
from main import app
from storage import unit


class EditorialPipeline(unittest.TestCase):
    def test_bulk_to_private_review_only(self):
        with tempfile.TemporaryDirectory() as d:
            base = Path(d)
            box = base / "inbox" / "ocean-r1"
            box.mkdir(parents=True)
            subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i",
                            "testsrc2=duration=2:size=360x640:rate=12", "-c:v", "libx264",
                            "-threads", "2", box / "video.mp4"], check=True)
            (box / "metadata.json").write_text(json.dumps({
                "title": "Test pattern", "description": "Integration test material",
                "category": "Science", "language": "en", "age_group": "6-8",
                "objective": "Identify patterns", "ai_tool": "Test",
                "script_source": "No script", "music_rights": "No music",
                "voice_rights": "No speech", "evidence": "Unit test",
                "copyright": True, "ai_generated": True,
            }))
            with patch.dict(os.environ, {
                "PIBZU_DB": str(base / "api.db"), "PIBZU_FIRESTORE": "0",
                "PIBZU_MEDIA_BUCKET": "", "PIBZU_REVIEW_URL": "",
                "PIBZU_REVIEW_AUDIENCE": "", "PIBZU_MEDIA_DIR": str(base / "uploads"),
                "PIBZU_PUBLIC_URL": "https://api.invalid", "PIBZU_TRUSTED_CATALOG": "0",
                "K_SERVICE": "", "PIBZU_EDGE_COUNTRIES": "IN",
            }), patch.object(worker, "INBOX", box.parent), patch.object(worker, "STATE", base / "state"), \
                    patch.dict(app.dependency_overrides, {identity: lambda: Principal("worker", {"automation"})}), \
                    TestClient(app, base_url="https://api.invalid") as api:
                def dispatch(method, url, **fields):
                    return api.request(method, url, json=fields["json"], content=fields["data"],
                                       headers=fields["headers"], follow_redirects=False)
                with unit() as db:
                    db.put("country_settings", {"guest_enabled": True, "active": False}, "IN")
                    db.put("app_settings", {"automation_enabled": True}, "config")
                with patch("client.requests.request", side_effect=dispatch), \
                        patch("client.fetch_id_token", return_value="test"):
                    job = worker.run("bulk", worker.Trigger(entry="ocean", revision=1))
                    self.assertEqual(job["status"], "SUBMITTED")
                    video = job["video_id"]
                    self.assertEqual(api.get(f"/api/v1/videos/{video}/status").json()["status"], "AI_REVIEW")
                    self.assertEqual(api.post(f"/api/v1/admin/videos/{video}/approve", json={}).status_code, 403)
                    self.assertEqual(worker.publish()["published"], [])
                    app.dependency_overrides[identity] = lambda: Principal()
                    self.assertEqual(api.get("/api/v1/feed").status_code, 451)
                    region = {"X-Pibzu-Region": "IN"}
                    feed = api.get("/api/v1/feed", headers=region)
                    self.assertEqual(feed.status_code, 200)
                    self.assertEqual(feed.json()["total"], 0)
                    self.assertEqual(api.get(f"/api/v1/videos/{video}", headers=region).status_code, 404)
