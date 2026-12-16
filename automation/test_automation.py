import json
import os
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

from fastapi.testclient import TestClient
from pydantic import ValidationError

import worker
from generate_workflows import FLOWS, make
from providers import Plan, plan
from render import render


class Jobs(unittest.TestCase):
    def setUp(self):
        self.client = TestClient(worker.app)
        self.token = os.urandom(32).hex()
        self.auth = {"Authorization": "Bearer " + self.token}
        context = patch.dict(os.environ, {"WORKER_TOKEN": self.token})
        self.addCleanup(context.stop)
        context.start()

    def test_no_untrusted_inputs(self):
        self.assertEqual(self.client.post("/publish-due").status_code, 401)
        self.assertEqual(self.client.post("/run/bulk", headers=self.auth,
                                         json={"entry": "../files", "revision": 1}).status_code, 422)
        self.assertEqual(self.client.post("/run/science", headers=self.auth,
                                         json={"entry": "test", "revision": 1, "prompt": "free text"}).status_code, 422)
        self.assertEqual(self.client.post("/run/admin", headers=self.auth,
                                         json={"entry": "test", "revision": 1}).status_code, 404)
        self.assertEqual(self.client.post("/admin/videos/v/approve", headers=self.auth).status_code, 404)

    def test_unsigned_catalog_rejected(self):
        with self.assertRaises(ValidationError):
            worker.Editorial.model_validate(json.loads(Path("catalog.example.json").read_text())["orbits"])

    def test_verifier_must_agree(self):
        writer, verifier = Mock(), Mock()
        writer.json.return_value = {"title": "Sky", "description": "Blue", "scene": "Clouds pass", "narration": "Look!"}
        verifier.json.return_value = {"safe": True, "accurate": False, "matches_language": True, "original": True}
        with self.assertRaises(ValidationError):
            plan({}, writer, verifier)

    def test_nine_inactive_workflows(self):
        self.assertEqual(len(FLOWS), 9)
        for filename, spec in FLOWS.items():
            data = json.loads(Path("workflows", filename + ".json").read_text())
            self.assertFalse(data["active"])
            self.assertEqual(data, make(*spec))

    def test_bulk_replay_no_second_video(self):
        with tempfile.TemporaryDirectory() as folder, patch.object(worker, "Pibzu") as client:
            base = Path(folder)
            box = base / "inbox" / "comet-r1"
            box.mkdir(parents=True)
            meta = dict(title="Comet", age_group="6-8", objective="Look up", language="en",
                        copyright=True, ai_generated=True)
            (box / "metadata.json").write_text(json.dumps(meta))
            (box / "video.mp4").write_bytes(b"test payload")
            api = client.return_value
            api.upload.return_value = "asset"
            calls = []
            def call(path, *args):
                calls.append(path)
                return {"id": "video" if path == "/videos" else "abc",
                        "status": "DRAFT" if path.endswith("/status") else "QUEUED"}
            api.call.side_effect = call
            with patch.object(worker, "STATE", base / "state"), patch.object(worker, "INBOX", box.parent):
                for _ in range(2):
                    reply = self.client.post("/run/bulk", headers=self.auth, json={"entry": "comet", "revision": 1})
                    self.assertEqual(reply.json()["status"], "SUBMITTED")
            self.assertEqual(calls.count("/videos"), 1)
            self.assertEqual(calls.count("/videos/video/submit"), 1)
            self.assertFalse(any("/admin/" in path for path in calls))

    @patch.dict(os.environ, {"THUMBNAIL": "frame"})
    def test_ffmpeg_composition(self):
        with tempfile.TemporaryDirectory() as folder:
            base = Path(folder)
            voice, animation = Mock(), Mock()
            for path, source in [("sound.mp3", "sine=frequency=330:duration=2"),
                                ("sample.mp4", "testsrc2=duration=8:size=90x160:rate=12")]:
                subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", source, base / path], check=True)
            voice.voice.return_value = (base / "sound.mp3").read_bytes()
            animation.video.return_value = (base / "sample.mp4").read_bytes()
            render(base, Plan(title="Test", description="Test", scene="Moving pattern", narration="Hello!"),
                   "en-US", animation, voice)
            streams = json.loads(subprocess.check_output([
                "ffprobe", "-v", "error", "-show_streams", "-of", "json", base / "video.mp4"]))["streams"]
            self.assertEqual([s["codec_name"] for s in streams], ["h264", "aac"])
            self.assertTrue((base / "poster.jpg").stat().st_size > 0)
            self.assertIn("Hello!", (base / "captions.vtt").read_text())
