#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
python3 - <<'PY'
import json, shutil
from pathlib import Path

source = Path("../content")
dest = Path("app/build/generated/phoneDemo/assets")
if dest.exists():
    shutil.rmtree(dest)
dest.mkdir(parents=True)
catalog = {v["id"]: v for v in json.loads((source / "videos.json").read_text())}
lessons = []
for name in ("moon", "whale", "rainbow", "bee", "balloons"):
    clip = catalog[name]
    for field, ext in (("video_url","mp4"), ("thumbnail_url","jpg"), ("subtitle_url","vtt")):
        filename = f"{name}.{ext}"
        if clip[field] != filename:
            raise ValueError(filename)
        shutil.copyfile(source / filename, dest / filename)
        clip[field] = "file:///android_asset/" + filename
    clip.update(hls_url=None, saved=False, creator_id="demo", creator_name="PIBZU")
    lessons.append(clip)
(dest / "lessons.json").write_text(json.dumps(lessons))
PY
./gradlew -Ppibzu.phoneDemo=true assembleDebug "$@"
cp app/build/outputs/apk/debug/app-debug.apk app/build/PIBZU-Demo.apk
python3 check-demo.py
