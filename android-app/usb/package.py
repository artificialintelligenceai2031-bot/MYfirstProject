"""Check the signed test APK and assemble the narrowly scoped USB kit."""
import json
import os
from pathlib import Path
import shutil
import subprocess
import zipfile

android = Path(__file__).resolve().parents[1]
root = android.parent
apk = android / "app/build/outputs/apk/debug/app-debug.apk"
tools = Path(os.environ["ANDROID_HOME"]) / "build-tools/35.0.0"
subprocess.run([tools / "apksigner", "verify", apk], check=True)
manifest = subprocess.check_output([tools / "aapt", "dump", "badging", apk], text=True)
if "package: name='com.pibzu.app.usb'" not in manifest or "android.permission.INTERNET" not in manifest:
    raise ValueError("Wrong application or missing Internet permission")
with zipfile.ZipFile(apk) as archive:
    if "assets/lessons.json" in archive.namelist():
        raise ValueError("Unexpected offline assets")
    dex = [archive.read(name) for name in archive.namelist() if name.endswith(".dex")]
    for literal in (b"http://127.0.0.1:8115/", b"demo-pibzu-usb"):
        if not any(literal in data for data in dex):
            raise ValueError("Missing test configuration")

kit = android / "app/build/usb-kit"
kit.mkdir(exist_ok=True)
shutil.copyfile(apk, kit / "PIBZU-USB.apk")
for name in ["START.md", "start.py"]:
    shutil.copyfile(android / "usb" / name, kit / name)
files = ["android-app/usb/" + f for f in ("server.py", "session.py", "firebase.json")]
files += ["backend/" + f for f in ("main.py", "access.py", "storage.py", "catalog.py", "admin.py",
                                 "creator.py", "family.py", "models.py", "media.py", "requirements.txt")]
files += ["content/videos.json"]
for clip in json.loads((root / "content/videos.json").read_text()):
    for field in ("video_url", "thumbnail_url", "subtitle_url"):
        filename = clip[field]
        if Path(filename).name != filename or Path(filename).suffix not in {".mp4", ".jpg", ".vtt"}:
            raise ValueError("Unexpected bundled media")
        files.append("content/" + filename)
for name in files:
    (kit / name).parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(root / name, kit / name)
expected = set(files + ["PIBZU-USB.apk", "START.md", "start.py"])
if {p.relative_to(kit).as_posix() for p in kit.rglob("*") if p.is_file()} != expected:
    raise ValueError("Unexpected files. Use a clean build directory.")
print("Verified USB APK signature, ID, local endpoint, permissions and kit contents")
