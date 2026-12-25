"""Compare two offline PIBZU SQLite snapshots without printing record contents."""
import argparse
import json
import re
import sqlite3
from contextlib import closing
from itertools import zip_longest
from pathlib import Path


def records(db):
    db.execute("PRAGMA query_only=ON")
    db.execute("PRAGMA trusted_schema=OFF")
    db.execute("BEGIN")
    if db.execute("PRAGMA integrity_check").fetchall() != [("ok",)]:
        raise ValueError
    schema = db.execute("SELECT type,name FROM sqlite_master WHERE name NOT LIKE 'sqlite_%'").fetchall()
    if schema != [("table", "docs")]:
        raise ValueError
    columns = [(r[1], r[2], r[3], r[5]) for r in db.execute("PRAGMA table_info(docs)")]
    if columns != [("t", "TEXT", 0, 1), ("id", "TEXT", 0, 2), ("body", "TEXT", 1, 0)]:
        raise ValueError
    for table, uid, body in db.execute("SELECT t,id,body FROM docs ORDER BY t COLLATE BINARY,id COLLATE BINARY"):
        if not all(isinstance(v, str) and v for v in (table, uid, body)):
            raise ValueError
        data = json.loads(body)
        if not isinstance(data, dict) or data.get("id") != uid:
            raise ValueError
        yield table, uid, body


def inventory(root):
    files = {}
    if root.is_symlink() or not root.is_dir():
        raise ValueError

    def visit(directory):
        for path in directory.iterdir():
            if path.is_symlink():
                raise ValueError
            if path.is_dir():
                visit(path)
            elif path.is_file() and path.stat().st_nlink == 1:
                files[path.relative_to(root).as_posix()] = path
            else:
                raise ValueError

    visit(root)
    return files


def compare_media(reference, candidate):
    a, b = reference.resolve(), candidate.resolve()
    if a.is_relative_to(b) or b.is_relative_to(a):
        raise ValueError
    sources, restored = inventory(reference), inventory(candidate)
    if sources.keys() != restored.keys():
        raise ValueError
    for name, source in sources.items():
        target = restored[name]
        if source.samefile(target) or source.stat().st_size != target.stat().st_size:
            raise ValueError
        with source.open("rb") as left, target.open("rb") as right:
            while chunk := left.read(1024 * 1024):
                if chunk != right.read(len(chunk)):
                    raise ValueError
            if right.read(1):
                raise ValueError
    return restored


def required(files, name):
    path = files.get(name)
    if not path or not path.stat().st_size:
        raise ValueError
    return path


def playlist(path, variant=False):
    if path.stat().st_size > 1024 * 1024:
        raise ValueError
    lines = path.read_text(encoding="utf-8").splitlines()
    if not lines or lines[0] != "#EXTM3U" or any("URI=" in line.upper() for line in lines):
        raise ValueError
    entries = [line for line in lines if line and not line.startswith("#")]
    tag = "#EXTINF:" if variant else "#EXT-X-STREAM-INF:"
    if not entries or len(set(entries)) != len(entries) or sum(line.startswith(tag) for line in lines) != len(entries):
        raise ValueError
    if variant and lines[-1] != "#EXT-X-ENDLIST":
        raise ValueError
    return entries


def check_video(files, video):
    if video.get("bundled"):
        return
    for field in ("upload_id", "thumbnail_id", "subtitle_id"):
        if video.get(field):
            required(files, f"originals/{video[field]}/source")
    if not video.get("asset_key"):
        if video.get("status") in {"HUMAN_REVIEW", "APPROVED", "SCHEDULED", "PUBLISHED"}:
            raise ValueError
        return
    base = f"processed/{video['id']}/{video['asset_key']}/"
    required(files, base + "video.mp4")
    required(files, base + "thumb.jpg")
    if video.get("subtitle_id"):
        required(files, base + "subtitles.vtt")
    for name in playlist(required(files, base + "index.m3u8")):
        if not re.fullmatch(r"r[0-9]{1,4}\.m3u8", name):
            raise ValueError
        for index, segment in enumerate(playlist(required(files, base + name), variant=True)):
            if segment != f"{name[:-5]}_{index:05d}.ts":
                raise ValueError
            required(files, base + segment)


def check_upload(files, upload):
    uid = upload["id"]
    size = upload.get("size")
    if type(size) is not int or size <= 0:
        raise ValueError
    if upload.get("complete"):
        if required(files, f"originals/{uid}/source").stat().st_size != size:
            raise ValueError
        return
    received = upload.get("received")
    if type(received) is not int or not 0 <= received < size:
        raise ValueError
    offset = 0
    while offset < received:
        offset += required(files, f"pending/{uid}/{offset:018d}").stat().st_size
    if offset != received:
        raise ValueError


def verify(reference, candidate, reference_media=None, restored_media=None):
    if (reference_media is None) != (restored_media is None):
        raise ValueError
    files = compare_media(reference_media, restored_media) if reference_media else None
    if reference.samefile(candidate):
        raise ValueError
    with closing(sqlite3.connect(reference.resolve().as_uri() + "?mode=ro", uri=True)) as source, \
            closing(sqlite3.connect(candidate.resolve().as_uri() + "?mode=ro", uri=True)) as restored:
        count = 0
        for expected, actual in zip_longest(records(source), records(restored)):
            if expected != actual:
                raise ValueError
            if files is not None:
                table, _, body = actual
                if table == "videos":
                    check_video(files, json.loads(body))
                elif table == "video_assets":
                    check_upload(files, json.loads(body))
            count += 1
        if not count:
            raise ValueError
        return count


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("reference", type=Path)
    parser.add_argument("candidate", type=Path)
    parser.add_argument("--reference-media", type=Path)
    parser.add_argument("--restored-media", type=Path)
    args = parser.parse_args(argv)
    try:
        count = verify(args.reference, args.candidate, args.reference_media, args.restored_media)
    except (OSError, sqlite3.Error, ValueError, RuntimeError):
        print("Restore blocked. Check snapshot validity, paths and changes since backup.")
        return 1
    if args.restored_media:
        print("Private media comparison passed.")
    print(f"Matched {count} records. Verify reference freshness and external systems separately.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
