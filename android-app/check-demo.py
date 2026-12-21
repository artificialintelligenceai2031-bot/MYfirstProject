"""Verify the signed, network-free guest APK and its bundled media."""
import json
import os
from pathlib import Path
import subprocess
import zipfile

apk = Path("app/build/PIBZU-Demo.apk")
tools = Path(os.environ["ANDROID_HOME"]) / "build-tools/35.0.0"
subprocess.run([tools / "apksigner", "verify", apk], check=True)
manifest = subprocess.check_output([tools / "aapt", "dump", "badging", apk], text=True)
if "package: name='com.pibzu.app.demo'" not in manifest or "android.permission.INTERNET" in manifest:
    raise ValueError("Unexpected app ID or network permission")
with zipfile.ZipFile(apk) as archive:
    lessons = json.loads(archive.read("assets/lessons.json"))
    if len(lessons) != 5 or len({v["id"] for v in lessons}) != 5:
        raise ValueError("Expected five different guest lessons")
    for lesson in lessons:
        for field, ext in (("video_url", "mp4"), ("thumbnail_url", "jpg"), ("subtitle_url", "vtt")):
            name = f"{lesson['id']}.{ext}"
            if lesson[field] != "file:///android_asset/" + name:
                raise ValueError(name)
            if archive.read("assets/" + name) != (Path("../content") / name).read_bytes():
                raise ValueError(name)
print("Verified offline APK signature, app ID, permissions and five sets of lesson files")
