"""Check the repository's plain-text English WebVTT files against bundled films."""

import json
import re
import subprocess
from pathlib import Path

CONTENT = Path(__file__).resolve().parents[1] / "content"


def timestamp(value):
    if not re.fullmatch(r"\d{2}:[0-5]\d:[0-5]\d\.\d{3}", value):
        raise ValueError(f"Invalid cue time {value!r}")
    h, m, s = value.split(":")
    return 3600 * int(h) + 60 * int(m) + float(s)


def asset(relative):
    file = (CONTENT / relative).resolve()
    if file.parent != CONTENT or not file.is_file():
        raise ValueError("Expected bundled file in content/")
    return file


def check(clip):
    info = json.loads(subprocess.check_output([
        "ffprobe", "-loglevel", "error", "-show_entries", "format=duration:stream=codec_type",
        "-of", "json", str(asset(clip["video_url"]))
    ]))
    duration = float(info["format"]["duration"])
    if abs(duration - clip["duration_seconds"]) > 0.1:
        raise ValueError("Incorrect catalog duration")
    if not {"audio", "video"}.issubset(s["codec_type"] for s in info["streams"]):
        raise ValueError("Expected both audio and video")
    header, *cues = asset(clip["subtitle_url"]).read_text(encoding="utf-8-sig").strip().split("\n\n")
    if header != "WEBVTT" or not cues:
        raise ValueError("Expected WEBVTT with captions")

    previous = 0.0
    fastest = 0.0
    for i, cue in enumerate(cues, start=1):
        timing, *lines = cue.splitlines()
        start, end = map(timestamp, timing.split(" --> "))
        if not previous <= start < end <= duration + 0.05:
            raise ValueError(f"Cue {i} overlaps or exceeds film duration")
        if not 1 <= len(lines) <= 2 or not all(0 < len(line.strip()) <= 42 for line in lines):
            raise ValueError(f"Cue {i} should have one or two short lines")
        fastest = max(fastest, len(" ".join(lines)) / (end - start))
        previous = end
    if fastest > 12:
        raise ValueError("Review caption reading speed above 12 characters per second")
    print(f"{clip['id']} — {len(cues)} cues, peak {fastest:.2f} characters per second")


def main():
    clips = json.loads((CONTENT / "videos.json").read_text(encoding="utf-8"))
    english = [c for c in clips if c["language"] == "en"]
    if not english:
        raise ValueError("No English films were checked")
    for clip in english:
        check(clip)


if __name__ == "__main__":
    main()
