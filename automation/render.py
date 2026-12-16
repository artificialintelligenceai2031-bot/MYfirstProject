"""Combine eight-second generated animation and licensed synthetic narration."""
import json
import subprocess
from pathlib import Path

from providers import Plan, RULES, Animator, Speaker, thumbnail


def ffmpeg(*args):
    subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-y", *args], check=True, timeout=180)


def render(folder: Path, script: Plan, locale: str, animator: Animator, voice: Speaker):
    narration = folder / "voice.mp3"
    narration.write_bytes(voice.voice(script.narration, locale))
    duration = float(json.loads(subprocess.check_output(["ffprobe", "-v", "error", "-show_entries",
                     "format=duration", "-of", "json", narration], timeout=20))["format"]["duration"])
    if not 0 < duration <= 8:
        raise ValueError("Narration must fit one scene")
    source = folder / "scene.mp4"
    scene = RULES + script.scene
    source.write_bytes(animator.video(scene))
    # Strip provider-generated sound/music, metadata and extra streams.
    ffmpeg("-i", source, "-i", narration, "-map", "0:v:0", "-map", "1:a:0", "-map_metadata", "-1",
           "-t", "8", "-af", "apad", "-c:v", "libx264", "-pix_fmt", "yuv420p",
           "-c:a", "aac", "-movflags", "+faststart", folder / "video.mp4")
    image = thumbnail(scene)
    if image:
        still = folder / "still.png"
        still.write_bytes(image)
        ffmpeg("-i", still, "-frames:v", "1", folder / "poster.jpg")
    else:
        ffmpeg("-ss", "2", "-i", source, "-frames:v", "1", folder / "poster.jpg")
    (folder / "captions.vtt").write_text(
        f"WEBVTT\n\n00:00:00.000 --> 00:00:08.000\n{script.narration}\n", encoding="utf-8")
