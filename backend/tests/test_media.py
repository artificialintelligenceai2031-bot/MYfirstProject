"""Exercise the actual FFmpeg encoders, local storage, delivery and review contract."""
import asyncio
import hashlib
import json
import subprocess
from email import policy
from email.parser import BytesParser
from pathlib import Path

import httpx
import pytest
from fastapi import HTTPException

import media


@pytest.fixture(autouse=True)
def local_only(tmp_path, monkeypatch):
    monkeypatch.setenv("PIBZU_MEDIA_DIR", str(tmp_path / "media"))
    for name in ["PIBZU_MEDIA_BUCKET", "PIBZU_REVIEW_URL", "PIBZU_REVIEW_SECRET", "PIBZU_REVIEW_AUDIENCE", "K_SERVICE"]:
        monkeypatch.delenv(name, raising=False)


@pytest.fixture(scope="module")
def clip(tmp_path_factory):
    root = tmp_path_factory.mktemp("ffmpeg")
    src = root / "src.mp4"
    subprocess.run([
        "ffmpeg", "-v", "error", "-f", "lavfi", "-i", "color=c=orange:size=480x854:duration=4.5",
        "-f", "lavfi", "-i", "sine=frequency=440:duration=4.5", "-c:v", "libx264",
        "-c:a", "aac", "-threads", "2", str(src),
    ], check=True)
    return src


def content(response):
    async def read():
        return b"".join([part async for part in response.body_iterator])
    return asyncio.run(read())


def test_upload_validation():
    assert media.validate_file("Source.MOV", 1024, 1) == "video"
    assert media.validate_file("upload.webm", 1024, 1) == "video"
    assert media.validate_file("poster.jpg", 1024, 1) == "thumbnail"
    assert media.validate_file("sub.vtt", 1024, 1) == "subtitle"
    for filename, size in [("clip.txt", 1), ("file.mp4", 0), ("poster.png", 12 * media.MIB), ("file.vtt", media.MIB + 1)]:
        with pytest.raises(HTTPException):
            media.validate_file(filename, size, 16)
    with pytest.raises(HTTPException):
        media.put_chunk("../unsafe", b"payload", 7)


def test_resume_and_retry():
    uid = "draft"
    with pytest.raises(HTTPException) as gap:
        media.put_chunk(uid, b"def", 6, "bytes 3-5/6")
    assert gap.value.status_code == 409
    for bad in ["bytes 0-3/6", "bytes 0-2/7", "0-2", "bytes 1-3/*"]:
        with pytest.raises(HTTPException) as err:
            media.put_chunk(uid, b"abc", 6, bad)
        assert err.value.status_code == 400
    for _ in range(2):
        assert media.put_chunk(uid, b"abc", 6, "bytes 0-2/6") == {"received": 3, "complete": False}
    with pytest.raises(HTTPException) as conflict:
        media.put_chunk(uid, b"xyz", 6, "bytes 0-2/6")
    assert conflict.value.status_code == 409
    for _ in range(2):
        assert media.put_chunk(uid, b"def", 6, "bytes 3-5/6") == {"received": 6, "complete": True}
    with pytest.raises(HTTPException):
        media.put_chunk(uid, b"xxx", 6, "bytes 3-5/6")
    assert media._local(f"originals/{uid}/source").read_bytes() == b"abcdef"
    assert not media._parts(f"pending/{uid}")
    media.purge_upload(uid)
    assert not media._parts(f"originals/{uid}")


def test_private_adaptive_output_and_playback(clip):
    with clip.open("rb") as f:
        assert media.put_chunk("a", f, clip.stat().st_size)["complete"]
    captions = b"WEBVTT\n\n00:00.000 --> 00:03.000\nHello!\n"
    media.put_chunk("b", captions, len(captions))
    video = {"id": "clip", "upload_id": "a", "subtitle_id": "b"}
    with pytest.raises(HTTPException) as over:
        media.process(video, {"max_duration_seconds": 2})
    assert over.value.status_code == 422
    video.update(media.process(video, {"max_duration_seconds": 5, "video_quality": 720}))
    assert video["status"] == "AI_REVIEW"
    assert video["duration_seconds"] in (4, 5)
    assert content(media.serve(video, "subtitles.vtt")) == captions
    assert content(media.serve(video, "thumb.jpg")).startswith(b"\xff\xd8\xff")
    master = content(media.serve(video, "index.m3u8")).decode()
    assert "r480.m3u8" in master and "r360.m3u8" in master
    assert "r720.m3u8" not in master
    for edge in (360, 480):
        rendition = content(media.serve(video, f"r{edge}.m3u8")).decode()
        assert "#EXT-X-ENDLIST" in rendition
        segments = [s for s in rendition.splitlines() if s.endswith(".ts")]
        assert len(segments) == 2
        assert all(content(media.serve(video, s)).startswith(b"\x47") for s in segments)
    # Decode both renditions via the real HLS demuxer, including audio.
    from check_restore import check_video, inventory
    check_video(inventory(media._local("")), video)
    manifest = media._local(f"processed/clip/{video['asset_key']}/index.m3u8")
    subprocess.run(["ffmpeg", "-v", "error", "-xerror", "-i", str(manifest),
                    "-map", "0", "-f", "null", "-"], check=True)
    full = media.serve(video, "video.mp4")
    assert full.status_code == 200
    assert "no-store" in full.headers["cache-control"]
    data = content(full)
    for query, expected in [("bytes=1-8", data[1:9]), ("bytes=-8", data[-8:]), ("bytes=9-", data[9:])]:
        response = media.serve(video, "video.mp4", query)
        assert response.status_code == 206
        assert int(response.headers["content-length"]) == len(expected)
        assert content(response) == expected
    for invalid in ["bytes=-", "bytes=-0", "bytes=3-2", f"bytes={len(data)}-", "bytes=1-2,4-8"]:
        with pytest.raises(HTTPException) as err:
            media.serve(video, "video.mp4", invalid)
        assert err.value.status_code == 416
    for blocked in ["../source", "source", "/etc/passwd", "r123/segment.ts"]:
        with pytest.raises(HTTPException):
            media.serve(video, blocked)
    media.purge(video)
    with pytest.raises(HTTPException):
        media.serve(video, "index.m3u8")


def test_signed_review(monkeypatch, clip):
    secret = b"review-test-" * 3
    monkeypatch.setenv("PIBZU_REVIEW_URL", "https://review.example.test/inspect")
    monkeypatch.setenv("PIBZU_REVIEW_SECRET", secret.decode())
    action = "good"

    def handler(request):
        body = request.read()
        parts = BytesParser(policy=policy.default).parsebytes(
            f"Content-Type: {request.headers['content-type']}\r\n\r\n".encode() + body
        )
        fields = {part.get_param("name", header="content-disposition"): part.get_payload(decode=True)
                  for part in parts.iter_parts()}
        stamp = request.headers["X-Pibzu-Time"]
        assert request.headers["X-Pibzu-Signature"] == media._signature(secret, b"review", stamp, fields["manifest"])
        manifest = json.loads(fields["manifest"])
        assert manifest["metadata"] == {"title": "Test"}
        assert fields["video"] == clip.read_bytes()
        assert hashlib.sha256(fields["video"]).hexdigest() == manifest["sha256"]["video"]
        checks = {k: True for k in manifest["checks"]}
        if action == "deny":
            checks["malware"] = False
        elif action == "missing":
            del checks["age"]
        nonce = manifest["nonce"] if action != "replay" else "expired"
        result = json.dumps({"nonce": nonce, "checks": checks}).encode()
        if action == "duplicate":
            result = result.replace(b'"age": true', b'"age": false, "age": true')
        if action == "extra":
            result = result.replace(b'"age": true', b'"unexpected": false, "age": true')
        sig = media._signature(secret, b"verdict", stamp, result)
        return httpx.Response(200, content=result, headers={"X-Pibzu-Signature": "" if action == "forge" else sig})

    media.put_chunk("source", clip.read_bytes(), clip.stat().st_size)
    video = {"id": "test", "upload_id": "source", "title": "Test", "creator_id": "private"}
    config = {"max_duration_seconds": 10, "video_quality": 360}
    with httpx.Client(transport=httpx.MockTransport(handler)) as client:
        monkeypatch.setattr(media.httpx, "stream", client.stream)
        for action in ("missing", "replay", "forge", "deny", "duplicate", "extra"):
            result = media.process(video, config)
            assert result["status"] == ("QUARANTINED" if action == "deny" else "AI_REVIEW")
            assert result["asset_key"] is None
        action = "good"
        result = media.process(video, config)
        assert result["status"] == "HUMAN_REVIEW"
        assert result["asset_key"]


def test_malformed_sources_and_closing_cloud_gate(tmp_path, monkeypatch):
    media.put_chunk("bad", b"not a movie", 11)
    video = {"id": "clip", "upload_id": "bad"}
    with pytest.raises(HTTPException) as bad:
        media.process(video, {"max_duration_seconds": 5})
    assert bad.value.status_code == 422
    src = tmp_path / "subtitle.vtt"
    for text in ["WEBVTT", "WEBVTT\n\n00:00.000 --> 00:01.000\n<bad>", "WEBVTT\n\n00:00.000 --> 00:01.000\nwww.example.org"]:
        src.write_text(text)
        with pytest.raises(HTTPException):
            media._subtitles(src, tmp_path / "out.vtt")
    monkeypatch.setenv("K_SERVICE", "private-service")
    result = media.process(video, {"max_duration_seconds": 5})
    assert result["status"] == "AI_REVIEW" and result["asset_key"] is None


@pytest.mark.parametrize("format", ["png", "jpg"])
def test_thumbnail_upload(tmp_path, format):
    src = tmp_path / f"tn.{format}"
    subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "color=c=blue:s=200x400",
                    "-frames:v", "1", str(src)], check=True)
    dest = tmp_path / "out.jpg"
    media._thumbnail(src, Path("unused"), dest)
    assert dest.read_bytes().startswith(b"\xff\xd8\xff")
