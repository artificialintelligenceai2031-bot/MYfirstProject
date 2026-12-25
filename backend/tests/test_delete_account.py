from types import SimpleNamespace

import pytest

import delete_account as worker
import media
import storage


@pytest.fixture
def pending(tmp_path, monkeypatch):
    monkeypatch.setenv("PIBZU_DB", str(tmp_path / "test.sqlite"))
    monkeypatch.setenv("PIBZU_MEDIA_DIR", str(tmp_path / "assets"))
    monkeypatch.setenv("GOOGLE_CLOUD_PROJECT", "test-project")
    monkeypatch.delenv("PIBZU_MEDIA_BUCKET", raising=False)
    monkeypatch.delenv("PIBZU_FIRESTORE", raising=False)
    with storage.unit() as db:
        db.put("deletion_requests", {"status": "PENDING", "created_at": storage.now()}, "u")
        db.put("videos", {"creator_id": "u", "status": "REMOVED"}, "v")
        db.put("videos", {"creator_id": "other", "status": "PUBLISHED"}, "w")
        db.put("video_assets", {"owner": "u"}, "a")
        for owner in ("u","other"):
            db.put("child_profiles", {"owner":owner}, "child-"+owner)
            db.put("screen_time", {"totals":{"phone":60}}, "child-"+owner)
        db.put("request_keys", {"owner": "u"}, "k")
        db.put("reports", {"video_id": "v"}, "s")
        for i in range(204):
            db.put("bookmarks", {"video_id": "v", "profile_id": str(i)})
        db.put("bookmarks", {"video_id": "w", "profile_id": "other"})
    media.put_chunk("a", b"video", 5)
    media.put_chunk("other", b"safe", 4)
    clip = media._local("processed/v/rev/video.mp4")
    clip.parent.mkdir(parents=True)
    clip.write_bytes(b"encode")
    calls = []
    monkeypatch.setattr(worker.firebase_admin, "initialize_app", lambda **kwargs: SimpleNamespace())
    monkeypatch.setattr(worker.firebase_admin, "delete_app", lambda app: None)
    monkeypatch.setattr(worker.auth, "get_user", lambda uid, app: calls.append("check"))
    monkeypatch.setattr(worker.auth, "delete_user", lambda uid, app: calls.append("deleted"))
    return calls


ARGS = ["--uid", "u", "--project", "test-project", "--execute"]


def test_dry_run_and_required_authority(pending):
    assert worker.main(["--uid", "u"]) == 0
    assert worker.main(["--uid", "u", "--execute"]) == 2
    assert worker.main(["--uid", "other", "--project", "test-project", "--execute"]) == 2
    assert worker.main(["--uid", "u", "--project", "other-project", "--execute"]) == 2
    with pytest.raises(SystemExit):
        worker.main(["--execute"])
    assert not pending
    assert media._parts("originals/a")
    with storage.unit() as db:
        assert db.get("videos", "v")
        assert db.get("deletion_requests", "u")
        assert db.get("screen_time", "child-u")


def test_cleanup_and_isolation(pending):
    assert worker.main(ARGS) == 0
    assert pending == ["check", "deleted"]
    assert not media._parts("originals/a")
    assert not media._parts("processed/v/rev")
    assert media._parts("originals/other")
    with storage.unit() as db:
        assert not db.get("videos", "v") and db.get("videos", "w")
        assert not db.get("deletion_requests", "u")
        assert not db.get("request_keys", "k")
        for table in ("child_profiles","screen_time"):
            assert not db.get(table, "child-u") and db.get(table, "child-other")
        assert len(db.rows("bookmarks")) == 1
        assert db.get("reports", "s")
        assert db.rows("audit_logs")[0]["action"] == "account.deleted"
    assert worker.main(ARGS) == 2


def test_retry_after_firebase_interruption(pending, monkeypatch):
    with monkeypatch.context() as patch:
        def fail(uid, app):
            raise RuntimeError
        patch.setattr(worker.auth, "delete_user", fail)
        assert worker.main(ARGS) == 1
    with storage.unit() as db:
        assert db.get("deletion_requests", "u")["status"] == "PENDING"
    assert worker.main(ARGS) == 0
    assert pending == ["check", "check", "deleted"]
