import sqlite3
from contextlib import closing

from check_restore import main
from storage import unit


def test_snapshot_validation(monkeypatch, tmp_path, capsys):
    reference = tmp_path / "reference.sqlite"
    candidate = tmp_path / "private-name.sqlite"
    monkeypatch.delenv("PIBZU_FIRESTORE", raising=False)
    monkeypatch.setenv("PIBZU_DB", str(reference))
    with unit() as db:
        db.put("parental_consents", {"accepted": False}, "guardian")
    args = [str(reference), str(candidate)]
    assert main(args) == 1
    assert not candidate.exists()
    assert main([str(reference)] * 2) == 1
    candidate.write_bytes(b"corrupt database")
    assert main(args) == 1
    candidate.write_bytes(reference.read_bytes())
    with closing(sqlite3.connect(candidate, isolation_level=None)) as db:
        db.execute("UPDATE docs SET body = json_set(body, '$.accepted', json('true'))")
        assert main(args) == 1
        db.execute("DELETE FROM docs")
        assert main(args) == 1
        assert main(args[::-1]) == 1
        reference.write_bytes(candidate.read_bytes())
        assert main(args) == 1
        db.execute("INSERT INTO docs VALUES ('users','guardian','{}')")
        reference.write_bytes(candidate.read_bytes())
        assert main(args) == 1
    assert "private-name" not in capsys.readouterr().out


def test_media_restore(monkeypatch, tmp_path, capsys):
    import shutil

    snapshot = tmp_path / "source.sqlite"
    copy = tmp_path / "copy.sqlite"
    monkeypatch.delenv("PIBZU_FIRESTORE", raising=False)
    monkeypatch.setenv("PIBZU_DB", str(snapshot))
    with unit() as db:
        db.put("video_assets", {"size":4,"complete":True}, "upload")
        db.put("video_assets", {"size":8,"received":4,"complete":False}, "partial")
        db.put("videos", {"status":"PUBLISHED","upload_id":"upload","subtitle_id":"text",
                          "asset_key":"revision"}, "private-clip")
    shutil.copyfile(snapshot, copy)
    source, target = tmp_path/"media", tmp_path/"restored"
    base = "processed/private-clip/revision/"
    objects = {
        "originals/upload/source": b"clip", "originals/text/source": b"WEBVTT",
        "pending/partial/000000000000000000": b"part",
        base+"video.mp4": b"clip", base+"thumb.jpg": b"poster", base+"subtitles.vtt": b"WEBVTT",
        base+"index.m3u8": b"#EXTM3U\n#EXT-X-STREAM-INF:BANDWIDTH=1\nr360.m3u8\n",
        base+"r360.m3u8": b"#EXTM3U\n#EXTINF:4,\nr360_00000.ts\n#EXT-X-ENDLIST\n",
        base+"r360_00000.ts": b"segment",
    }
    for name, content in objects.items():
        (source/name).parent.mkdir(parents=True, exist_ok=True)
        (source/name).write_bytes(content)
    shutil.copytree(source, target)
    args = [str(snapshot), str(copy), "--reference-media", str(source), "--restored-media", str(target)]
    assert main(args) == 0
    assert main(args[:-2]) == main(args[:-1]+[str(source)]) == 1
    extra = target/"extra"
    extra.write_bytes(b"extra")
    assert main(args) == 1
    extra.unlink()
    for name, content in objects.items():
        (target/name).write_bytes(b"x"*len(content))
        assert main(args) == 1
        (target/name).unlink()
        (source/name).unlink()
        assert main(args) == 1
        (source/name).write_bytes(content)
        (target/name).write_bytes(content)
    for name, invalid in [
        ("originals/upload/source", b"cut"),
        ("pending/partial/000000000000000000", b"cut"),
        (base+"index.m3u8", objects[base+"index.m3u8"].replace(b"r360", b"../r360")),
        (base+"r360.m3u8", objects[base+"r360.m3u8"].split(b"#EXT-X-ENDLIST")[0]),
        (base+"r360.m3u8", objects[base+"r360.m3u8"]+b'#EXT-X-KEY:URI="https://invalid"\n#EXT-X-ENDLIST'),
    ]:
        for root in (source, target):
            (root/name).write_bytes(invalid)
        assert main(args) == 1
        for root in (source, target):
            (root/name).write_bytes(objects[name])
    assert main(args) == 0
    original = source/base/"video.mp4"
    restored = target/base/"video.mp4"
    restored.unlink()
    restored.symlink_to(original)
    assert main(args) == 1
    restored.unlink()
    restored.hardlink_to(original)
    assert main(args) == 1
    assert "private-clip" not in capsys.readouterr().out
