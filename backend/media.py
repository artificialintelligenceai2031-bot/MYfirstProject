"""Private immutable media storage, validation, review and adaptive playback.

Only call serve() after authorizing the viewer against current publication state.
An object name is never an access token. Originals are never served to clients.
"""
from __future__ import annotations

import hashlib
import hmac
import io
import json
import math
import os
import re
import shutil
import subprocess
import tempfile
import time
import uuid
from contextlib import ExitStack
from functools import lru_cache
from pathlib import Path
from typing import BinaryIO

import httpx
from fastapi import HTTPException
from starlette.responses import StreamingResponse

MIB = 1024 * 1024
EXTENSIONS = {
    ".mp4": "video", ".mov": "video", ".webm": "video",
    ".jpeg": "thumbnail", ".jpg": "thumbnail", ".png": "thumbnail",
    ".vtt": "subtitle",
}
MIMES = {
    ".mp4": "video/mp4", ".jpg": "image/jpeg",
    ".vtt": "text/vtt", ".m3u8": "application/vnd.apple.mpegurl",
    ".ts": "video/mp2t",
}
OUTPUT_NAME = re.compile(
    r"(?:video\.mp4|thumb\.jpg|subtitles\.vtt|index\.m3u8|r\d{1,4}(?:\.m3u8|_\d{5,8}\.ts))"
)
PRIVATE = {"Cache-Control": "private, no-store", "X-Content-Type-Options": "nosniff"}


def validate_file(filename: str, size: int, max_upload_mb: int) -> str:
    kind = EXTENSIONS.get(Path(filename).suffix.lower())
    if not kind:
        raise HTTPException(415, "Choose MP4, MOV, WebM, JPEG, PNG or WebVTT.")
    cap = min(max_upload_mb, {"thumbnail": 8, "subtitle": 1}.get(kind, max_upload_mb))
    if size <= 0 or size > cap * MIB:
        raise HTTPException(413, f"Upload a non-empty file up to {cap} MB.")
    return kind


def _id(value: str) -> str:
    if not isinstance(value, str) or not re.fullmatch(r"[a-zA-Z0-9_-]{1,150}", value):
        raise HTTPException(404, "Media not found.")
    return value


def _local(key: str) -> Path:
    return Path(os.getenv("PIBZU_MEDIA_DIR", "data/media")) / key


@lru_cache(maxsize=1)
def _cloud(name: str):
    from google.cloud import storage
    return storage.Client().bucket(name)


def _bucket():
    name = os.getenv("PIBZU_MEDIA_BUCKET")
    return _cloud(name) if name else None


def _parts(prefix: str) -> list[tuple[str, int]]:
    bucket = _bucket()
    if bucket:
        return [(b.name, b.size) for b in bucket.list_blobs(prefix=prefix + "/")]
    folder = _local(prefix)
    if not folder.is_dir():
        return []
    return sorted(
        (prefix + "/" + f.name, f.stat().st_size)
        for f in folder.iterdir() if not f.name.startswith(".") and f.is_file()
    )


def _remove(prefix: str):
    bucket = _bucket()
    if bucket:
        from google.api_core.exceptions import NotFound
        for blob in bucket.list_blobs(prefix=prefix + "/"):
            try:
                blob.delete(if_generation_match=blob.generation)
            except NotFound:
                pass
    elif _local(prefix).exists():
        shutil.rmtree(_local(prefix))


def _read(key: str) -> tuple[BinaryIO, int]:
    bucket = _bucket()
    if bucket:
        blob = bucket.get_blob(key)
        if blob:
            return blob.open("rb", chunk_size=MIB), blob.size
    else:
        try:
            file = _local(key).open("rb")
            return file, os.fstat(file.fileno()).st_size
        except FileNotFoundError:
            pass
    raise HTTPException(404, "Media not found.")


def _copy(key: str, target: BinaryIO):
    source, _ = _read(key)
    with source:
        shutil.copyfileobj(source, target, MIB)


def _create(key: str, data: BinaryIO) -> bool:
    """Atomic create-only semantics even across separate app instances."""
    data.seek(0)
    bucket = _bucket()
    if bucket:
        from google.api_core.exceptions import PreconditionFailed
        blob = bucket.blob(key)
        blob.cache_control = "private,no-store"
        try:
            blob.upload_from_file(data, if_generation_match=0, checksum="auto")
            return True
        except PreconditionFailed:
            return False
    path = _local(key)
    path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    with tempfile.NamedTemporaryFile(dir=path.parent, prefix=".") as tmp:
        shutil.copyfileobj(data, tmp, MIB)
        tmp.flush()
        try:
            os.link(tmp.name, path)
            return True
        except FileExistsError:
            return False


def _same(key: str, data: BinaryIO, offset: int, length: int):
    existing, _ = _read(key)
    with existing:
        existing.seek(offset)
        data.seek(0)
        while length:
            block = data.read(min(MIB, length))
            if not block or existing.read(len(block)) != block:
                raise HTTPException(409, "This range already contains different bytes.")
            length -= len(block)


def put_chunk(upload_id: str, data: bytes | BinaryIO, size: int, content_range: str | None = None) -> dict:
    """Sequential ranges. Retrying the same bytes is safe after a network loss."""
    upload_id = _id(upload_id)
    stream = io.BytesIO(data) if isinstance(data, bytes) else data
    length = stream.seek(0, os.SEEK_END)
    start, end, total = 0, length - 1, size
    if content_range is not None:
        match = re.fullmatch(r"bytes (\d{1,18})-(\d{1,18})/(\d{1,18})", content_range)
        if not match:
            raise HTTPException(400, "Expected Content-Range: bytes start-end/size.")
        start, end, total = map(int, match.groups())
    if not length or total != size or end >= size or end - start + 1 != length:
        raise HTTPException(400, "Bytes do not match the declared upload.")
    if end + 1 < size and length < max(1, size // 4096):
        raise HTTPException(400, "Choose larger chunks for this file.")
    prefix = f"pending/{upload_id}"
    original = f"originals/{upload_id}/source"
    if _parts(f"originals/{upload_id}"):
        _same(original, stream, start, length)
        return {"received": size, "complete": True}
    parts = _parts(prefix)
    offset = sum(n for _, n in parts)
    key = f"{prefix}/{start:018d}"
    if start > offset or (start < offset and (key, length) not in parts):
        raise HTTPException(409, f"Resume at byte {offset}.")
    if not _create(key, stream):
        _same(key, stream, 0, length)
    received = max(offset, end + 1)
    if received == size:
        with tempfile.TemporaryFile() as out:
            for name, n in _parts(prefix):
                if int(name.rsplit("/", 1)[1]) != out.tell():
                    raise HTTPException(409, "Missing part. Restart the upload.")
                _copy(name, out)
            if out.tell() != size:
                raise HTTPException(409, "Incomplete upload. Please retry.")
            _create(original, out)
        _remove(prefix)
    return {"received": received, "complete": received == size}


def purge_upload(upload_id: str):
    for prefix in ("pending", "originals"):
        _remove(f"{prefix}/{_id(upload_id)}")


def discard_revision(uid: str, revision: str):
    _remove(f"processed/{_id(uid)}/{_id(revision)}")


def purge(video: dict):
    """Remove all transcodes, including any older revisions, for one video."""
    _remove(f"processed/{_id(video['id'])}")


def _range(length: int, value: str) -> tuple[int, int]:
    match = re.fullmatch(r"bytes=(\d{0,18})-(\d{0,18})", value)
    if match:
        start, end = match.groups()
        if start:
            lo = int(start)
            hi = min(length - 1, int(end)) if end else length - 1
        elif end:
            lo, hi = max(0, length - int(end)), length - 1
        else:
            lo, hi = 0, -1
        if 0 <= lo <= hi:
            return lo, hi
    raise HTTPException(416, "Invalid byte range.", headers={"Content-Range": f"bytes */{length}"})


def serve(video: dict, filename: str, range_header: str | None = None) -> StreamingResponse:
    if not OUTPUT_NAME.fullmatch(filename) or not video.get("asset_key"):
        raise HTTPException(404, "Media not found.")
    key = f"processed/{_id(video['id'])}/{_id(video['asset_key'])}/{filename}"
    file, size = _read(key)
    headers = {**PRIVATE, "Accept-Ranges": "bytes"}
    lo, hi = 0, size - 1
    if range_header:
        try:
            lo, hi = _range(size, range_header)
            file.seek(lo)
        except Exception:
            file.close()
            raise
        headers["Content-Range"] = f"bytes {lo}-{hi}/{size}"
    headers["Content-Length"] = str(hi - lo + 1)

    def body():
        with file:
            remaining = hi - lo + 1
            while remaining:
                chunk = file.read(min(remaining, 128 * 1024))
                if not chunk:
                    break
                remaining -= len(chunk)
                yield chunk

    return StreamingResponse(
        body(), headers=headers, status_code=206 if range_header else 200,
        media_type=MIMES[Path(filename).suffix],
    )


CHECKS = (
    "malware", "animation_evidence", "frames", "speech_to_text", "ocr",
    "inappropriate_content", "violence", "real_people", "dangerous_activity",
    "copyright", "facts", "age",
)
REVIEW_FIELDS = (
    "title", "description", "category", "language", "age_group", "objective",
    "ai_tool", "script_source", "music_rights", "voice_rights", "evidence",
    "copyright", "ai_generated", "grade", "subject", "chapter", "curriculum",
    "difficulty", "sources", "quiz",
)


def review_json(payload):
    # Duplicate names can hide an earlier failed check in a signed response.
    def unique(pairs):
        record = dict(pairs)
        if len(record) != len(pairs):
            raise ValueError("Duplicate review field")
        return record
    return json.loads(payload, object_pairs_hook=unique)


def _signature(secret: bytes, context: bytes, stamp: str, payload: bytes) -> str:
    return hmac.digest(secret, b".".join((context, stamp.encode(), payload)), "sha256").hex()


def _review(video: dict, inputs: dict[str, Path]) -> bool | None:
    """Send only creator-provided material for automated screening before decoding."""
    url = os.getenv("PIBZU_REVIEW_URL", "")
    secret = os.getenv("PIBZU_REVIEW_SECRET", "").encode()
    if not url.startswith("https://") or len(secret) < 32:
        return None
    with ExitStack() as stack:
        files = {key: stack.enter_context(path.open("rb")) for key, path in inputs.items()}
        manifest = {
            "nonce": uuid.uuid4().hex,
            "checks": CHECKS,
            "metadata": {k: video[k] for k in REVIEW_FIELDS if k in video},
            "sha256": {k: hashlib.file_digest(f, "sha256").hexdigest() for k, f in files.items()},
        }
        for f in files.values():
            f.seek(0)
        payload = json.dumps(manifest, sort_keys=True, separators=(",", ":")).encode()
        stamp = str(int(time.time()))
        headers = {
            "X-Pibzu-Time": stamp,
            "X-Pibzu-Signature": _signature(secret, b"review", stamp, payload),
        }
        headers["X-Pibzu-Proof"] = _signature(
            secret, b"admit", stamp, headers["X-Pibzu-Signature"].encode()
        )
        audience = os.getenv("PIBZU_REVIEW_AUDIENCE")
        if audience:
            from google.auth.transport.requests import Request
            from google.oauth2.id_token import fetch_id_token
            try:
                headers["Authorization"] = "Bearer " + fetch_id_token(Request(), audience)
            except Exception:
                return None
        try:
            with httpx.stream(
                "POST", url, headers=headers, timeout=240,
                files={"manifest": ("review.json", payload, "application/json"), **files},
            ) as response:
                if response.status_code != 200:
                    return None
                body = b""
                for block in response.iter_bytes(8192):
                    body += block
                    if len(body) > 16384:
                        return None
                if not hmac.compare_digest(
                    _signature(secret, b"verdict", stamp, body),
                    response.headers.get("X-Pibzu-Signature", ""),
                ):
                    return None
                result = review_json(body)
                if result.get("nonce") != manifest["nonce"]:
                    return None
                checks = result["checks"]
                if any(checks.get(k) is False for k in CHECKS):
                    return False
                if set(checks) != set(CHECKS):
                    return None
                return True if all(checks[k] is True for k in CHECKS) else None
        except (httpx.HTTPError, ValueError, KeyError, AttributeError, TypeError, RecursionError):
            return None


INVALID = "Unsupported, corrupt or unplayable media."
DEMUX = ["-protocol_whitelist", "file", "-format_whitelist", "mov,matroska,webm"]
FFMPEG = ["ffmpeg", "-nostdin", "-loglevel", "error", "-xerror", "-threads", "2", "-filter_threads", "1"]


def _run(args: list[str], timeout: int = 90) -> bytes:
    # Only generated absolute paths reach FFmpeg. Do not inherit cloud secrets.
    try:
        return subprocess.run(
            args, check=True, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
            timeout=timeout, env={"PATH": os.defpath + os.pathsep + "/usr/local/bin"},
        ).stdout
    except subprocess.CalledProcessError:
        raise HTTPException(422, INVALID) from None
    except subprocess.TimeoutExpired:
        raise HTTPException(422, "Media is too complex to process.") from None
    except FileNotFoundError:
        raise HTTPException(503, "Media processing is unavailable.") from None


def _probe(path: Path, max_seconds: int) -> tuple[float, int, int]:
    data = _run([
        "ffprobe", "-v", "error", *DEMUX, "-show_entries",
        "format=duration:stream=codec_type,codec_name,width,height",
        "-of", "json", str(path),
    ], timeout=20)
    try:
        meta = json.loads(data)
        duration = float(meta["format"]["duration"])
        tracks = [t for t in meta["streams"] if t["codec_type"] == "video"]
        if len(tracks) != 1:
            raise ValueError
        track = tracks[0]
        width, height = track["width"], track["height"]
        if min(width, height) < 16 or max(width, height) > 4096 or not 0 < duration < math.inf:
            raise ValueError
        if track["codec_name"] not in {"h264", "hevc", "mpeg4", "vp8", "vp9", "av1", "prores"}:
            raise ValueError
    except (KeyError, ValueError, TypeError):
        raise HTTPException(422, INVALID) from None
    if duration > max_seconds + 0.05:
        raise HTTPException(422, f"Choose a video up to {max_seconds} seconds.")
    return duration, width, height


def _subtitles(path: Path, out: Path):
    """Accept plain text WebVTT cues only. Do not preserve CSS, links or tags."""
    try:
        text = path.read_text(encoding="utf-8-sig").strip()
    except UnicodeError:
        raise HTTPException(422, "Use UTF-8 WebVTT captions.") from None
    stamp = r"(?:\d{2,}:)?[0-5]\d:[0-5]\d\.\d{3}"
    cue = rf"(?:\d+\n)?{stamp} --> {stamp}\n[^<>\x00]+"
    blocks = re.split(r"\n{2,}", text)
    if (
        blocks[0] != "WEBVTT" or len(blocks) < 2
        or any(not re.fullmatch(cue, b) for b in blocks[1:])
        or re.search(r"(?:https?://|www\.|@)", text, re.I)
    ):
        raise HTTPException(422, "Upload plain WebVTT captions without styling or links.")
    out.write_text(text + "\n", encoding="utf-8")


def _thumbnail(source: Path | None, video: Path, out: Path):
    if source:
        with source.open("rb") as f:
            start = f.read(8)
        if start.startswith(b"\xff\xd8\xff"):
            fmt = "mjpeg"
        elif start == b"\x89PNG\r\n\x1a\n":
            fmt = "png_pipe"
        else:
            raise HTTPException(422, "Upload a valid JPEG or PNG thumbnail.")
        opts = ["-protocol_whitelist", "file", "-f", fmt, "-max_pixels", "16777216"]
    else:
        opts = DEMUX
    _run([
        *FFMPEG, *opts, "-i", str(source or video), "-frames:v", "1", "-vf",
        "scale=720:720:force_original_aspect_ratio=decrease", "-q:v", "3",
        "-map_metadata", "-1", "-update", "1", str(out),
    ], timeout=20)
    if not out.is_file():
        raise HTTPException(422, INVALID)


def _encoder(short_edge: int, kbps: int) -> list[str]:
    # FFmpeg has already applied any rotation from phone videos at this stage.
    scale = (
        f"scale=w='if(gt(iw,ih),-2,{short_edge})':"
        f"h='if(gt(iw,ih),{short_edge},-2)':flags=lanczos,setsar=1"
    )
    return [
        "-vf", f"fps=30,{scale}", "-c:v", "libx264", "-threads", "2",
        "-preset", "veryfast", "-pix_fmt", "yuv420p", "-crf", "22",
        "-maxrate", f"{kbps}k", "-bufsize", f"{2 * kbps}k",
        "-g", "120", "-keyint_min", "120", "-sc_threshold", "0",
        "-force_key_frames", "expr:gte(t,n_forced*4)",
    ]


def _transcode(source: Path, output: Path, settings: dict) -> int:
    cap = settings["max_duration_seconds"]
    seconds, width, height = _probe(source, cap)
    top = min(min(width, height) // 2 * 2, settings.get("video_quality", 720))
    rates = {360: 650, 480: 1100, 720: 2300, 1080: 4600}
    levels = [edge for edge in rates if edge < top] + [top]
    rates[top] = rates[next(edge for edge in rates if edge >= top)]
    timeout = int(seconds * 3 + 60)
    mp4 = output / "video.mp4"
    _run([
        *FFMPEG, *DEMUX, "-i", str(source), "-map", "0:v:0", "-map", "0:a:0?",
        *_encoder(top, rates[top]), "-c:a", "aac", "-ac", "2", "-b:a", "96k",
        "-map_metadata", "-1", "-map_chapters", "-1", "-movflags", "+faststart",
        "-t", str(cap + 1), str(mp4),
    ], timeout)
    seconds, width, height = _probe(mp4, cap)
    master = ["#EXTM3U", "#EXT-X-VERSION:6", "#EXT-X-INDEPENDENT-SEGMENTS"]
    for edge in levels:
        stem = f"r{edge}"
        encoding = ["-c:v", "copy"] if edge == top else _encoder(edge, rates[edge])
        _run([
            *FFMPEG, *DEMUX, "-i", str(mp4), *encoding, "-c:a", "copy",
            "-f", "hls", "-hls_time", "4", "-hls_playlist_type", "vod",
            "-hls_flags", "independent_segments", "-hls_segment_filename",
            str(output / f"{stem}_%05d.ts"), str(output / f"{stem}.m3u8"),
        ], timeout)
        w, h = [round(x * edge / top / 2) * 2 for x in (width, height)]
        bandwidth = (rates[edge] + 128) * 1200
        master.extend([f"#EXT-X-STREAM-INF:BANDWIDTH={bandwidth},RESOLUTION={w}x{h}", f"{stem}.m3u8"])
    (output / "index.m3u8").write_text("\n".join(master) + "\n")
    return max(1, int(seconds + 0.5))


def process(video: dict, settings: dict) -> dict:
    """Create a new immutable revision. Never publish or bypass a human decision."""
    video_id = _id(video["id"])
    waiting = {
        "status": "AI_REVIEW", "duration_seconds": 0, "asset_key": None,
        "reason": "Automated safety checks are pending.",
    }
    with tempfile.TemporaryDirectory(prefix="pibzu-") as work:
        root = Path(work)
        inputs = {}
        for field, name in (("upload_id", "video"), ("thumbnail_id", "thumbnail"), ("subtitle_id", "subtitle")):
            if video.get(field):
                path = root / name
                with path.open("wb") as target:
                    _copy(f"originals/{_id(video[field])}/source", target)
                inputs[name] = path
        verdict = _review(video, inputs)
        if verdict is False:
            return {**waiting, "status": "QUARANTINED", "reason": "Safety review flagged this upload."}
        # A local developer may preview an unreviewed upload. Cloud deployments
        # never decode bytes until their scanning provider has positively cleared it.
        if verdict is None and (_bucket() or os.getenv("PIBZU_REVIEW_URL") or os.getenv("K_SERVICE")):
            return waiting
        output = root / "rendered"
        output.mkdir()
        if "subtitle" in inputs:
            _subtitles(inputs["subtitle"], output / "subtitles.vtt")
        duration = _transcode(inputs["video"], output, settings)
        _thumbnail(inputs.get("thumbnail"), output / "video.mp4", output / "thumb.jpg")
        revision = uuid.uuid4().hex
        prefix = f"processed/{video_id}/{revision}"
        try:
            for file in output.iterdir():
                if not OUTPUT_NAME.fullmatch(file.name):
                    raise HTTPException(500, "Unexpected media output.")
                with file.open("rb") as f:
                    if not _create(f"{prefix}/{file.name}", f):
                        raise HTTPException(409, "Media revision conflict.")
        except Exception:
            _remove(prefix)
            raise
        return {
            "status": "HUMAN_REVIEW" if verdict else "AI_REVIEW",
            "duration_seconds": duration, "asset_key": revision,
            "reason": "" if verdict else waiting["reason"],
        }
