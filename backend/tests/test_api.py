"""Exercise real routes + local persistence. Only verifier outputs are injected in unit tests."""
import json
import os
import subprocess
import uuid
from urllib.parse import urljoin

from datetime import datetime, timedelta, timezone
from time import time

import pytest
from fastapi.testclient import TestClient

import media
import reviewer
import storage
from access import Principal, identity
from main import app, hits
from storage import unit

URL = "http://testserver/api/v1/"


@pytest.fixture
def client(monkeypatch, tmp_path):
    monkeypatch.setenv("PIBZU_DB", str(tmp_path / "test.sqlite"))
    monkeypatch.setenv("PIBZU_TRUSTED_CATALOG", "1")
    monkeypatch.setenv("PIBZU_MEDIA_DIR", str(tmp_path / "store"))
    for name in ("PIBZU_FIRESTORE", "PIBZU_MEDIA_BUCKET", "PIBZU_REVIEW_URL", "K_SERVICE", "PIBZU_PUBLIC_URL", "PIBZU_EDGE_COUNTRIES"):
        monkeypatch.delenv(name, raising=False)
    if os.getenv("PIBZU_TEST_FIRESTORE") == "1":
        # Never use a real project, ADC, or a user-specified endpoint in this suite.
        monkeypatch.setenv("FIRESTORE_EMULATOR_HOST", "127.0.0.1:8191")
        monkeypatch.setenv("GOOGLE_CLOUD_PROJECT", "demo-pibzu-" + uuid.uuid4().hex[:12])
        monkeypatch.setenv("PIBZU_FIRESTORE", "1")
        storage.firestore.cache_clear()
    hits.clear()
    with TestClient(app, base_url=URL) as client:
        yield client
    app.dependency_overrides.clear()
    if os.getenv("PIBZU_TEST_FIRESTORE") == "1":
        storage.firestore().close()
        storage.firestore.cache_clear()


def sign_in(uid, *roles, adult=True, age_seconds=0):
    app.dependency_overrides[identity] = lambda: Principal(uid, set(roles), adult, int(time())-age_seconds)


def review_details():
    return {"verified": True, "country": "IN",
            "expires_at": (datetime.now(timezone.utc) + timedelta(days=1)).isoformat()}


def grant_payload(account):
    return {"accepted": True, "version": account["consent_version"], "scope": account["consent_scope"]}


def authorize_family(client):
    account = client.get("me").json()
    if not account["guardian_verified"]:
        original = app.dependency_overrides[identity]
        try:
            sign_in("family-verifier", "admin")
            assert client.put("admin/country_settings/IN", json={"name":"India","active":True}).status_code == 200
            path = f"admin/users/{account['uid']}/guardian"
            assert client.put(path, json=review_details()).status_code == 200
        finally:
            app.dependency_overrides[identity] = original
    response = client.post("consents", json=grant_payload(client.get("me").json()))
    assert response.status_code == 200
    return response


def test_guest_catalog_and_stream(client):
    data = client.get("feed?limit=2").json()
    assert [r["id"] for r in data["items"]] == ["moon","whale"]
    assert data["total"] >= 2
    video = client.get("videos/moon").json()
    assert video["age_group"] == "all" and "ai_tool" not in video
    assert client.get("search?q=moOn&language=en").json()["items"][0] == video
    response = client.get(video["video_url"], headers={"Range":"bytes=4-7"})
    assert response.status_code == 206 and response.content == b"ftyp"
    assert client.get(video["subtitle_url"]).text.startswith("WEBVTT")
    assert client.get("media/moon/videos.json").status_code == 404
    assert client.get("admin/users").status_code == 401
    assert client.get("me", headers={"Authorization":"Basic invalid"}).status_code == 401
    assert client.get("app-config", headers={"Accept-Language":"fr"}).json()["interface_language"] == "en"


def test_consent_and_parent_access(client):
    sign_in("family", adult=False)
    assert client.get("me").json()["adult_verified"] is False
    assert client.post("consents", json={"accepted": True}).status_code == 403
    assert client.post("admin/users/family/verify", json={}).status_code == 403
    sign_in("independent", "admin")
    assert client.post("admin/users/family/verify", json={}).status_code == 200
    sign_in("family", adult=False)
    assert client.get("profiles").status_code == 403
    assert authorize_family(client).status_code == 200
    payload = {"nickname":"Pibu","age_group":"6-8","avatar":"bee"}
    assert client.post("profiles", json={**payload,"email":"no"}).status_code == 422
    pid = client.post("profiles", json=payload).json()["id"]
    current = client.get(f"profiles/{pid}").json()
    assert current["id"] == pid and "owner" not in current
    sign_in("family", age_seconds=400)
    assert client.delete(f"profiles/{pid}").status_code == 401
    assert client.put("parent/settings",json={"profile_id":pid, "comments":True}).status_code == 401
    sign_in("intruder")
    authorize_family(client)
    assert client.get("feed",headers={"X-Profile-Id":pid}).status_code == 404
    assert client.get(f"profiles/{pid}").status_code == 404
    assert client.put(f"profiles/{pid}",json=payload).status_code == 404
    sign_in("family")
    assert client.post("consents", json={"accepted":False}).status_code == 200
    assert client.get("feed",headers={"X-Profile-Id":pid}).status_code == 403
    assert client.get(f"profiles/{pid}").status_code == 403
    assert client.delete(f"profiles/{pid}").status_code == 200


def test_safe_interactions_blocks_and_erasure(client):
    sign_in("family")
    authorize_family(client)
    pid = client.post("profiles", json={"nickname":"Bird","age_group":"9-12","avatar":"keeper"}).json()["id"]
    client.headers.update({"X-Profile-Id":pid})
    video = client.get("videos/moon").json()
    assert client.post("videos/moon/react", json={"reaction":"Loved It!"}).status_code == 200
    assert client.post("videos/moon/react", json={"reaction":"unreviewed"}).status_code == 422
    for _ in range(2):
        assert client.post("videos/moon/bookmark", json={"saved":True}).status_code == 200
    assert client.get("bookmarks").json()["total"] == 1
    assert client.get("videos/moon").json()["saved"]
    assert client.post("videos/moon/comment",json={"text":"Great Story!"}).status_code == 403
    client.put("parent/settings",json={"profile_id":pid,"comments":True})
    assert client.post("videos/moon/comment",json={"text":"A custom message"}).status_code == 422
    assert client.post("videos/moon/comment",json={"text":"Great Story!"}).status_code == 200
    item = client.get("videos/moon/comments").json()["items"][0]
    assert item["text"] == "Great Story!" and "author" not in item
    client.put("parent/settings",json={"profile_id":pid,"blocked_categories":["Space"]})
    assert client.get("bookmarks").json()["total"] == 0
    assert client.get(video["video_url"]).status_code == 404
    assert client.post("account/delete",json={}).json()["status"] == "PENDING"
    assert client.get("me").status_code == 403
    with unit() as db:
        for table in ("reactions","bookmarks","comments","child_profiles","users","parental_consents"):
            assert not db.rows(table)


def test_written_comments_require_adult_and_review(client):
    sign_in("adult")
    for prohibited in ("Meet me here","a@example.com","555 123 4567","https://example.org"):
        assert client.post("videos/moon/comment",json={"text":prohibited}).status_code == 422
    comment = client.post("videos/moon/comment",json={"text":"Beautiful explanation!"}).json()
    assert comment["status"] == "PENDING"
    sign_in("adult","moderator")
    path = f"admin/comments/{comment['id']}/approve"
    assert client.post(path,json={}).status_code == 403
    sign_in("independent","moderator")
    assert client.post(path,json={}).status_code == 200
    assert client.get("admin/users").status_code == 403


def test_playback_visibility_uses_individual_catalog_records(client, monkeypatch):
    def reject_scan(*args, **kwargs):
        pytest.fail("Single-video checks should not scan collections")

    with monkeypatch.context() as patch:
        patch.setattr(storage.Unit, "rows", reject_scan)
        video = client.get("videos/moon").json()
        assert client.get(video["video_url"]).status_code == 200
    with unit() as db:
        db.put("languages", {"name": "English", "active": False}, "en")
    assert client.get("videos/moon").status_code == 404
    assert client.get(video["video_url"]).status_code == 404


def resolution(revision=1, outcome="CLEARED"):
    return {"confirmed": True, "outcome": outcome, "revision": revision}


def test_configuration_and_alerts(client):
    sign_in("admin","admin")
    assert client.put("admin/settings",json={"interface_language":"fr"}).status_code == 422
    assert client.put("admin/settings",json={"welcome":"Unapproved string"}).status_code == 422
    assert client.put("admin/settings",json={"theme":"mint","guest_limit":7}).status_code == 200
    assert client.get("app-config").json()["guest_limit"] == 7
    assert client.put("admin/categories/Space",json={"name":"Space","active":False}).status_code == 200
    assert client.get("videos/moon").status_code == 404
    app.dependency_overrides.clear()
    video = client.get("videos/whale").json()
    assert client.post("videos/whale/report",json={"reason":"Needs review","urgent":True}).status_code == 200
    assert client.get(video["video_url"]).status_code == 404
    sign_in("admin","admin")
    alert = client.get("automation/alerts?kind=safety").json()["items"][0]
    assert set(alert)=={"id"}
    assert client.post("admin/videos/whale/retry",json={}).json()["status"] == "HUMAN_REVIEW"
    assert client.post("admin/videos/whale/approve",json=review_payload(client,"whale")).status_code == 409
    path = f"admin/reports/{alert['id']}"
    assert client.post(path+"/acknowledge",json={"revision":0}).status_code == 200
    assert client.post(path+"/resolve",json=resolution()).status_code == 403
    sign_in("second","moderator")
    assert client.post(path+"/resolve",json=resolution()).status_code == 200
    sign_in("admin","admin")
    assert client.post("admin/videos/whale/approve",json=review_payload(client,"whale")).status_code == 200
    assert client.post("admin/videos/whale/publish",json=review_payload(client,"whale")).status_code == 200
    assert client.get("admin/audit_logs").json()["total"] >= 6


def test_retained_report_after_video_deletion(client):
    with unit() as db:
        incident = db.put("reports", {"video_id": "deleted", "urgent": True, "status": "OPEN"})
    route = f"admin/reports/{incident['id']}/resolve"
    sign_in("review", "moderator")
    body = resolution(outcome="REMOVED")
    assert client.post(route, json=body).status_code == 403
    sign_in("lead", "admin")
    assert client.post(route.replace("resolve","acknowledge"), json={"revision":0}).status_code == 200
    sign_in("backup", "admin")
    assert client.post(route, json=body).json()["status"] == "RESOLVED"


def test_ambiguous_media_profiles(client):
    video = client.get("videos/moon").json()
    sign_in("review", "moderator")
    for headers in ({"X-Profile-Id": ""}, [("X-Profile-Id", "first"), ("X-Profile-Id", "second")]):
        assert client.get(video["video_url"], headers=headers).status_code == 422
        assert client.get("feed", headers=headers).status_code == 422


def streaming_links(client, video):
    links = [video[key] for key in ("video_url", "thumbnail_url", "subtitle_url", "hls_url")]
    def children(url):
        response = client.get(url)
        assert response.status_code == 200 and response.text.startswith("#EXTM3U")
        return [urljoin(url, line) for line in response.text.splitlines() if line and not line.startswith("#")]

    variants = children(video["hls_url"])
    assert variants
    for variant in variants:
        segments = children(variant)
        assert segments and all(segment.endswith(".ts") for segment in segments)
        links.extend([variant, *segments])
    return links


def check_media(client, links, status, headers=None):
    for link in links:
        response = client.get(link, headers={"Range": "bytes=0-3", **(headers or {})})
        assert response.status_code == status, link
        assert response.headers["cache-control"] == "private, no-store"
        if status == 206:
            assert len(response.content) == 4
        else:
            assert "content-range" not in response.headers


def country(client, *, creator=False, guest=False, family=False, code="IN"):
    return client.put("admin/country_settings/"+code, json={
        "name":code, "active":family, "guest_enabled":guest, "creator_enabled":creator})


def test_creation_private_review_and_publication(client, tmp_path, monkeypatch):
    sign_in("review", "admin")
    assert country(client, creator=True).status_code == 200
    sign_in("author")
    profile = {"country":"IN","name":"Animation Club","copyright":True,"policy":True}
    assert client.post("creators/register", json=profile).json()["status"] == "PENDING"
    source = tmp_path / "sample.mp4"
    subprocess.run(["ffmpeg","-loglevel","error","-f","lavfi","-i","color=c=green:size=180x320:duration=1",
                    "-threads","1","-c:v","libx264",str(source)],check=True)
    raw = source.read_bytes()
    upload = {"filename":"clip.mp4","size":len(raw)}
    assert client.post("videos/upload-url",json=upload).status_code == 403
    sign_in("review","admin")
    assert client.post("admin/creators/author/approve",json={}).status_code == 200
    sign_in("author")
    ticket = client.post("videos/upload-url",json=upload).json()
    path = ticket["upload_url"]
    sign_in("stranger")
    assert client.put(path, content=raw).status_code == 403
    sign_in("author")
    for start, end in [(0,31),(32,len(raw)-1)]:
        res = client.put(path, content=raw[start:end+1],headers={"Content-Range":f"bytes {start}-{end}/{len(raw)}"})
        assert res.json()["received"] == end+1
    assert client.get("videos/uploads/"+ticket["upload_id"]).json()["complete"]
    data = {"title":"Science","description":"Learning","category":"Science","age_group":"all",
            "language":"en","objective":"Learn","upload_id":ticket["upload_id"],"copyright":True,
            "ai_generated":True,"ai_tool":"AI","script_source":"Original","voice_rights":"None",
            "music_rights":"None","evidence":"Production notes"}
    captions = b"WEBVTT\n\n00:00.000 --> 00:00.900\nScience"
    sub = client.post("videos/upload-url", json={"filename": "clip.vtt", "size": len(captions)}).json()
    assert client.put(sub["upload_url"], content=captions).status_code == 200
    data["subtitle_id"] = sub["upload_id"]
    headers = {"Idempotency-Key":"video"}
    route = client.post("videos",json=data,headers=headers).json()
    vid = route["id"]
    url = f"videos/{vid}"
    assert client.post("videos",json=data,headers=headers).json()["id"] == vid
    assert client.post("videos",json={**data,"title":"Changed"},headers=headers).status_code == 409
    assert client.put(url, json={"status":"PUBLISHED"}).status_code == 422
    assert client.get(url).status_code == 404
    response = client.post(url+"/submit",json={}).json()
    assert response["status"] == "AI_REVIEW"
    assert client.get(response["video_url"]).status_code == 200
    assert client.put(url, json={"title":"Changed"}).status_code == 409
    app.dependency_overrides.clear()
    assert client.get(response["video_url"]).status_code == 404
    sign_in("review","admin")
    assert client.post("admin/"+url+"/approve", json={}).status_code == 409
    # Exercise the signed HTTP exchange with the in-process reviewer. Only
    # scanner and model I/O are simulated. FFmpeg still processes the upload.
    monkeypatch.delenv("PIBZU_REVIEW_AUDIENCE", raising=False)
    monkeypatch.setenv("PIBZU_REVIEW_SECRET", "local-test-secret-" * 2)
    monkeypatch.setenv("PIBZU_REVIEW_URL", "https://review.test/inspect")
    monkeypatch.setenv("PIBZU_REVIEW_PROJECT", "test-project")
    monkeypatch.setenv("PIBZU_REVIEW_REGION", "global")
    monkeypatch.setenv("PIBZU_REVIEW_MODEL", "test-model")
    calls = []

    def scan(paths):
        assert paths["video"].read_bytes() == raw
        assert paths["subtitle"].read_bytes() == captions
        calls.append("scan")
        return len(calls) > 1

    def assess(endpoint, body):
        calls.append("model")
        assert any("WEBVTT" in p.get("text", "") for p in body["contents"][0]["parts"])
        result = dict.fromkeys(reviewer.MODEL_CHECKS, True)
        result.update(speech_summary="None", ocr_summary="Science")
        return {"candidates": [{"finishReason": "STOP", "content": {"parts": [{"text": json.dumps(result)}]}}]}

    def rescan():
        with TestClient(reviewer.app) as service, monkeypatch.context() as patch:
            def local_stream(method, url, *, timeout, **kwargs):
                return service.stream(method, url, **kwargs)

            patch.setattr(media.httpx, "stream", local_stream)
            patch.setattr(reviewer, "_clean", scan)
            patch.setattr(reviewer, "_model_request", assess)
            return client.post("admin/"+url+"/retry", json={}).json()

    assert rescan()["status"] == "QUARANTINED"
    assert calls == ["scan"]
    assert client.get(response["video_url"]).status_code == 404
    assert client.post("admin/"+url+"/approve", json={}).status_code == 409
    response = rescan()
    assert calls == ["scan", "scan", "model"]
    assert response["status"] == "HUMAN_REVIEW"
    links = streaming_links(client, response)
    sign_in("author")
    check_media(client, links, 206)
    sign_in("stranger")
    check_media(client, links, 404)
    app.dependency_overrides.clear()
    check_media(client, links, 404)
    sign_in("author","admin")
    assert client.post("admin/"+url+"/approve",json={"review_id":response["review_id"]}).status_code == 403
    sign_in("review","moderator")
    assert client.post("admin/"+url+"/approve",json={"review_id":response["review_id"]}).status_code == 200
    assert client.post("admin/"+url+"/publish",json={"review_id":response["review_id"]}).status_code == 403
    sign_in("review","admin")
    assert client.post("admin/"+url+"/publish",json={"review_id":response["review_id"]}).status_code == 200
    app.dependency_overrides.clear()
    public = client.get(url).json()
    assert "review_id" not in public and "evidence" not in public and "upload_id" not in public and "asset_key" not in public
    check_media(client, links, 206)
    with monkeypatch.context() as patch:
        patch.setenv("PIBZU_EDGE_COUNTRIES", "IN")
        check_media(client, links, 451, {"X-Pibzu-Region":"IN"})
        sign_in("review", "admin")
        assert country(client, creator=True, guest=True).status_code == 200
        app.dependency_overrides.clear()
        check_media(client, links, 206, {"X-Pibzu-Region":"IN"})
    sign_in("review", "admin")
    authorize_family(client)
    pid = client.post("profiles", json={"nickname":"Pibu","age_group":"6-8","avatar":"bee"}).json()["id"]
    profile_headers = {"X-Profile-Id": pid}
    assert client.put("parent/settings", json={"profile_id":pid,"daily_minutes":0}).status_code == 200
    check_media(client, links, 403, profile_headers)
    assert client.put("parent/settings", json={"profile_id":pid,"daily_minutes":30,"bedtime":"07:00"}).status_code == 200
    check_media(client, links, 206, profile_headers)
    assert client.put("parent/settings", json={"profile_id": pid, "blocked_creators": ["author"]}).status_code == 200
    check_media(client, links, 404, profile_headers)

    app.dependency_overrides.clear()
    assert client.post(url+"/report", json={"reason": "Review needed", "urgent": True}).status_code == 200
    assert vid not in {item["id"] for item in client.get("feed").json()["items"]}
    check_media(client, links, 404)
    sign_in("author")
    check_media(client, links, 404)
    sign_in("review", "admin")
    check_media(client, links, 206)
    incident = client.get("admin/reports?status=OPEN").json()["items"][0]
    assert incident["video_id"] == vid and incident["urgent"]
    resolve = f"admin/reports/{incident['id']}/resolve"
    for role in ("moderator", "admin"):
        sign_in("author", role)
        assert client.post(resolve, json=resolution()).status_code == 403
        assert client.post(resolve.replace("resolve","acknowledge"),json={"revision":0}).status_code == 403
    sign_in("review", "admin")
    assert client.post(resolve.replace("resolve","acknowledge"),json={"revision":0}).status_code == 200
    assert client.get("admin/reports?status=OPEN").json()["total"] == 1
    # A fresh scan must not restore the creator's private preview during a hold.
    fresh = rescan()
    assert fresh["status"] == "HUMAN_REVIEW" and fresh["review_id"] != response["review_id"]
    check_media(client, links[:3], 404)
    links = streaming_links(client, fresh)
    assert client.post("admin/"+url+"/approve", json={"review_id":fresh["review_id"]}).status_code == 409
    check_media(client, links, 206)
    sign_in("author", "admin")
    check_media(client, links, 404)
    sign_in("review", "admin")
    assert client.post("admin/"+url+"/remove", json={}).status_code == 200
    sign_in("independent", "moderator")
    assert client.post(resolve,json=resolution()).status_code == 409
    body = resolution(outcome="REMOVED")
    assert client.post(resolve, json=body).json()["status"] == "RESOLVED"
    assert client.post(resolve, json=body).json()["status"] == "RESOLVED"
    with unit() as db:
        events = [e for e in db.rows("audit_logs", action="report.resolve") if e["target"] == incident["id"]]
        assert [e["actor"] for e in events] == ["independent"]
    sign_in("review", "admin")
    assert client.post("admin/"+url+"/retry", json={}).status_code == 409
    check_media(client, links, 404)
    sign_in("author")
    check_media(client, links, 404)
    app.dependency_overrides.clear()
    check_media(client, links, 404)


def test_scheduled_publish_and_automation(client):
    sign_in("service","automation")
    data = {"topic":"Moon","age_group":"6-8","objective":"Explore","language":"en","kind":"science"}
    assert client.post("automation/jobs",json=data).status_code == 403
    sign_in("editor","admin")
    client.put("admin/settings",json={"automation_enabled":True})
    client.post("admin/videos/moon/quarantine",json={})
    client.post("admin/videos/moon/retry",json={})
    schedule = {**review_payload(client,"moon"), "scheduled_at": (datetime.now(timezone.utc)+timedelta(days=1)).isoformat()}
    assert client.post("admin/videos/moon/schedule",json=schedule).status_code == 409
    assert client.post("admin/videos/moon/approve",json=review_payload(client,"moon")).status_code == 200
    assert client.post("admin/videos/moon/schedule",json=schedule).status_code == 200
    assert client.post("automation/publish-due",json={}).json()["published"] == []
    client.put("admin/settings",json={"stop_publishing":True})
    with unit() as db:
        row = db.get("videos","moon")
        db.put("videos",{**row,"scheduled_at":"2025-01-01T00:00:00+00:00"})
    sign_in("service","automation")
    assert client.post("automation/publish-due",json={}).status_code == 409
    assert client.post("admin/videos/moon/approve",json={}).status_code == 403
    headers = {"Idempotency-Key":"job1"}
    uid = client.post("automation/jobs",json=data,headers=headers).json()["id"]
    assert uid == client.post("automation/jobs",json=data,headers=headers).json()["id"]
    assert client.post(f"automation/jobs/{uid}/status",json={"status":"FAILED"}).status_code == 200
    assert client.get("automation/alerts?kind=failure").json()["items"] == [{"id":uid}]
    sign_in("editor","admin")
    client.put("admin/settings",json={"stop_publishing":False})
    sign_in("service","automation")
    assert client.post("automation/publish-due",json={}).json()["published"] == ["moon"]
    assert client.post("automation/publish-due",json={}).json()["published"] == []


@pytest.fixture
def firebase_verifiers(monkeypatch):
    """Keep the real HTTP authentication dependency and avoid any live credentials."""
    from unittest.mock import Mock
    import firebase_admin
    from firebase_admin import app_check, auth

    monkeypatch.delenv("PIBZU_AUTOMATION_EMAIL", raising=False)
    monkeypatch.delenv("PIBZU_SCHEDULER_EMAIL", raising=False)
    monkeypatch.setenv("PIBZU_APP_CHECK", "1")
    monkeypatch.setenv("PIBZU_APP_CHECK_IDS", "1:111:android:abcd,1:111:web:1234")
    monkeypatch.setattr(firebase_admin, "get_app", Mock())
    verify = Mock(return_value={
        "uid": "test-user", "auth_time": int(time()), "email_verified": True,
        "firebase": {"sign_in_provider": "google.com"},
        "roles": ["moderator", "creator", "automation"], "adult_verified": "true",
    })
    attest = Mock(return_value={"app_id": "1:111:android:abcd"})
    monkeypatch.setattr(auth, "verify_id_token", verify)
    monkeypatch.setattr(app_check, "verify_token", attest)
    return verify, attest


SIGNED = {"Authorization": "Bearer test-id", "X-Firebase-AppCheck": "test-proof"}


def test_verified_session_filters_roles(client, firebase_verifiers):
    verify, attest = firebase_verifiers
    response = client.get("me", headers=SIGNED)
    assert response.status_code == 200
    account = response.json()
    assert account["uid"] == "test-user" and account["roles"] == ["moderator"]
    assert account["adult_verified"] is False
    verify.assert_called_once_with("test-id", check_revoked=True)
    attest.assert_called_once_with("test-proof")


def test_guest_and_ambiguous_credentials(client, firebase_verifiers):
    verify, attest = firebase_verifiers
    assert client.get("feed").status_code == 200
    assert client.get("me").status_code == 401
    for headers in [
        {"Authorization": "Basic test"},
        {"Authorization": "Bearer test-id"},
        {**SIGNED, "X-Firebase-AppCheck": " "},
        [*SIGNED.items(), ("X-Firebase-AppCheck", "other")],
        [*SIGNED.items(), ("Authorization", "Bearer other")],
    ]:
        assert client.get("feed", headers=headers).status_code == 401
    verify.assert_not_called()
    attest.assert_not_called()


@pytest.mark.parametrize("revoked", [True, False])
def test_verification_failure_prevents_account_creation(client, firebase_verifiers, revoked):
    verify, attest = firebase_verifiers
    (verify if revoked else attest).side_effect = ValueError("sensitive verifier detail")
    response = client.get("me", headers=SIGNED)
    assert response.status_code == 401 and "sensitive" not in response.text
    verify.assert_called_once_with("test-id", check_revoked=True)
    assert attest.call_count == (0 if revoked else 1)
    with unit() as db:
        assert db.get("users", "test-user") is None


@pytest.mark.parametrize("invalid", [
    {"firebase": None}, {"firebase": {"sign_in_provider": "password"}},
    {"email_verified": "false"}, {"uid": "invalid/id"}, {"auth_time": None},
    {"auth_time": 10**12}, {"roles": "admin"}, {"roles": [{}]},
])
def test_invalid_identity_claims(client, firebase_verifiers, invalid):
    verify, _ = firebase_verifiers
    verify.return_value.update(invalid)
    assert client.get("me", headers=SIGNED).status_code == 401


def test_local_mode_still_checks_revocation(client, firebase_verifiers, monkeypatch):
    verify, attest = firebase_verifiers
    monkeypatch.setenv("PIBZU_APP_CHECK", "0")
    assert client.get("me", headers={"Authorization": "Bearer test-id"}).status_code == 200
    verify.assert_called_once_with("test-id", check_revoked=True)
    attest.assert_not_called()


SCHEDULER = "scheduler@example.invalid"
WORKER = "worker@example.invalid"
SERVICE_HEADERS = {"Authorization": "Bearer service-token"}
DUE = "automation/publish-due"


@pytest.fixture
def service_token(monkeypatch, firebase_verifiers):
    from google.oauth2 import id_token
    from unittest.mock import Mock

    monkeypatch.setenv("PIBZU_AUTOMATION_EMAIL", WORKER)
    monkeypatch.setenv("PIBZU_SCHEDULER_EMAIL", SCHEDULER)
    monkeypatch.setenv("PIBZU_AUTOMATION_AUDIENCE", "https://api.example.invalid")
    verifier = Mock(return_value={"email": SCHEDULER, "email_verified": True, "sub": "12345"})
    monkeypatch.setattr(id_token, "verify_oauth2_token", verifier)
    return verifier


def test_scheduler_permissions_and_publication(client, service_token, firebase_verifiers):
    from unittest.mock import ANY

    client.headers.update(SERVICE_HEADERS)
    assert client.post(DUE, json={}).status_code == 403
    service_token.assert_called_once_with("service-token", ANY, audience="https://api.example.invalid")
    with unit() as db:
        db.put("app_settings", {"automation_enabled": True, "stop_publishing": True}, "config")
        row = db.get("videos", "moon")
        db.put("videos", {**row, "status": "SCHEDULED", "approved_by": "editor",
                          "review_id":"old","approved_review_id":"old","scheduled_review_id":"old",
                          "scheduled_at": "2025-01-01T00:00:00+00:00"})
    assert client.post(DUE, json={}).status_code == 409
    for path in ("me", "profiles", "admin/users", "automation/alerts?kind=safety"):
        assert client.get(path).status_code == 403
    job = {"topic": "Moon", "age_group": "6-8", "objective": "Explore", "language": "en", "kind": "science"}
    assert client.post("automation/jobs", json=job).status_code == 403
    assert client.post("admin/videos/moon/approve", json={}).status_code == 403
    assert client.put("admin/settings", json={"stop_publishing": False}).status_code == 403
    with unit() as db:
        db.put("app_settings", {"automation_enabled": True, "stop_publishing": False}, "config")
    assert client.post(DUE, json={}).json()["published"] == ["moon"]
    assert client.post(DUE, json={}).json()["published"] == []
    with unit() as db:
        assert [r["actor"] for r in db.rows("audit_logs", action="video.publish")] == ["service-12345"]
    service_token.return_value.update(email=WORKER, sub="67890")
    assert client.post(DUE, json={}).status_code == 403
    assert client.post("automation/jobs", json=job).json()["owner"] == "service-67890"
    assert client.post("admin/videos/moon/approve", json={}).status_code == 403
    for verifier in firebase_verifiers:
        verifier.assert_not_called()


@pytest.mark.parametrize("invalid", [
    {"email": "other@example.invalid"}, {"email_verified": "true"},
    {"sub": None}, {"sub": "bad/id"}, {"sub": 12345},
])
def test_reject_invalid_service_claims(client, service_token, invalid, firebase_verifiers):
    service_token.return_value.update(invalid)
    assert client.post(DUE, json={}, headers=SERVICE_HEADERS).status_code == 401
    firebase_verifiers[0].assert_not_called()


def test_scheduler_configuration_and_firebase_fallback(client, service_token, monkeypatch):
    monkeypatch.setenv("PIBZU_SCHEDULER_EMAIL", WORKER)
    service_token.return_value.update(email=WORKER)
    assert client.post(DUE, json={}, headers=SERVICE_HEADERS).status_code == 403
    monkeypatch.delenv("PIBZU_SCHEDULER_EMAIL")
    with unit() as db:
        db.put("app_settings", {"automation_enabled": True, "stop_publishing": False}, "config")
    assert client.post(DUE, json={}, headers=SERVICE_HEADERS).status_code == 200
    service_token.side_effect = ValueError("wrong audience")
    assert client.post(DUE, json={}, headers=SERVICE_HEADERS).status_code == 401
    assert client.get("me", headers=SIGNED).json()["uid"] == "test-user"


def test_deleted_profile_cannot_be_recreated_by_retry(client):
    sign_in("family")
    authorize_family(client)
    payload = {"nickname": "Bird", "age_group": "9-12", "avatar": "keeper"}
    key = {"Idempotency-Key": "first-child"}
    first = client.post("profiles", json=payload, headers=key).json()["id"]
    assert client.post("profiles", json=payload, headers=key).json()["id"] == first
    sibling = client.post("profiles", json={**payload, "nickname": "Sam"}).json()["id"]
    for pid in (first, sibling):
        assert client.post("videos/moon/bookmark", headers={"X-Profile-Id": pid},
                           json={"saved": True}).status_code == 200
    assert client.delete(f"profiles/{first}").status_code == 200
    assert client.post("profiles", json=payload, headers=key).status_code == 409
    assert client.get(f"profiles/{first}").status_code == 404
    assert client.get("feed", headers={"X-Profile-Id": first}).status_code == 404
    assert client.get("bookmarks", headers={"X-Profile-Id": sibling}).json()["total"] == 1
    with unit() as db:
        assert not db.rows("bookmarks", profile_id=first)
        assert not db.rows("request_keys", target=first)


def test_account_deletion_scopes_local_cleanup_and_preserves_request_on_retry(client):
    ids = {}
    for owner in ("family", "other"):
        sign_in(owner)
        authorize_family(client)
        ids[owner] = client.post("profiles", json={
            "nickname": "Bird", "age_group": "9-12", "avatar": "keeper"
        }).json()["id"]
    sign_in("family")
    client.post("consents", json={"accepted": False})
    deletion = client.post("account/delete", json={}).json()
    assert deletion["deleted_profile_ids"] == [ids["family"]]
    retry = client.post("account/delete", json={}).json()
    assert retry["created_at"] == deletion["created_at"]
    with unit() as db:
        assert "deleted_profile_ids" not in db.get("deletion_requests", "family")
    sign_in("other")
    assert client.get(f"profiles/{ids['other']}").status_code == 200


@pytest.mark.parametrize("role", ["moderator", "admin"])
def test_pending_account_loses_staff_access_immediately(client, role):
    sign_in("lead", "admin")
    video = client.get("videos/moon").json()
    assert client.post("admin/videos/moon/quarantine", json={}).status_code == 200
    sign_in("staff", role)
    assert client.get(video["video_url"]).status_code == 200
    assert client.get("admin/reports").status_code == 200
    assert client.post("account/delete", json={}).json()["status"] == "PENDING"
    assert client.get("admin/reports").status_code == 403
    assert client.get(video["video_url"]).status_code == 403
    assert client.post("admin/videos/moon/retry", json={}).status_code == 403
    sign_in("lead", "admin")
    assert client.get("admin/videos/moon").json()["status"] == "QUARANTINED"


@pytest.mark.skipif(os.getenv("PIBZU_TEST_FIRESTORE") == "1", reason="SQLite recovery drill")
def test_restore_drill(client, tmp_path, capsys):
    import sqlite3
    from contextlib import closing
    from check_restore import main

    def backup(source, destination):
        with closing(sqlite3.connect(source)) as db, closing(sqlite3.connect(destination)) as out:
            db.backup(out)

    live = tmp_path / "test.sqlite"
    archive = tmp_path / "backup.sqlite"
    restored = tmp_path / "isolated restore.sqlite"
    args = [str(live), str(restored)]

    def refresh():
        backup(live, archive)
        backup(archive, restored)
        before = [path.read_bytes() for path in (live, restored)]
        assert main(args) == 0
        assert before == [path.read_bytes() for path in (live, restored)]

    sign_in("family")
    assert authorize_family(client).status_code == 200
    payload = {"nickname": "Pibu", "age_group": "6-8", "avatar": "bee"}
    pid = client.post("profiles", json=payload).json()["id"]
    refresh()
    assert client.post("consents", json={"accepted": False}).status_code == 200
    assert main(args) == 1
    refresh()
    assert client.delete(f"profiles/{pid}").status_code == 200
    assert main(args) == 1
    refresh()
    sign_in("lead", "admin")
    assert client.post("admin/videos/moon/quarantine", json={}).status_code == 200
    assert main(args) == 1
    refresh()
    assert client.post("admin/videos/moon/remove", json={}).status_code == 200
    assert main(args) == 1
    refresh()
    sign_in("family")
    assert client.post("account/delete", json={}).json()["status"] == "PENDING"
    assert main(args) == 1
    refresh()
    output = capsys.readouterr().out
    assert all(secret not in output for secret in (pid, "Pibu", "family", "moon"))


@pytest.mark.parametrize("erase", ["profile", "account"])
def test_shared_screen_time(client, erase):
    sign_in("family")
    authorize_family(client)
    profile = client.post("profiles", json={"nickname":"Pia","age_group":"6-8","avatar":"bee"}).json()
    pid = profile["id"]
    path = f"profiles/{pid}/screen-time"
    day = datetime.now(timezone.utc).date().isoformat()

    def sync(source, elapsed, date=day):
        return client.post(path, json={"day": date, "source": source * 32, "elapsed_ms": elapsed})

    initial = sync("a", 1300).json()
    assert isinstance(initial.pop("break_required"), bool)
    assert initial == {"profile": profile, "day": day, "own_ms": 1300, "other_ms": 0}
    assert sync("b", 900).json()["other_ms"] == 1300
    assert sync("a", 1300).json()["other_ms"] == 900
    restored = sync("a", 400).json()
    assert restored["own_ms"] == 1300 and restored["other_ms"] == 900
    assert sync("a", restored["own_ms"]).json() == restored
    assert sync("a", 9000, "2000-01-01").json()["other_ms"] is None
    assert sync("b", 920).json()["other_ms"] == 1300
    for invalid in (-1, 1.5, True, 90_000_001):
        assert sync("a", invalid).status_code == 422
    sign_in("stranger")
    authorize_family(client)
    assert sync("a", 5000).status_code == 404
    sign_in("family")
    client.post("consents", json={"accepted": False})
    assert sync("a", 5000).status_code == 403
    authorize_family(client)
    with unit() as db:
        row = db.get("screen_time", pid)
        assert row["totals"] == {"a"*32: 1300, "b"*32: 920}
        db.put("screen_time", {**row, "day": "2000-01-01"})
    assert sync("b", 1).json()["other_ms"] == 0
    if erase == "profile":
        assert client.delete(f"profiles/{pid}").status_code == 200
    else:
        assert client.post("account/delete", json={}).status_code == 200
    with unit() as db:
        assert db.get("screen_time", pid) is None


def test_independent_guardian_review_and_expiry(client):
    path = "admin/users/guardian/guardian"
    region = "admin/country_settings/IN"
    sign_in("guardian", "admin", adult=False)
    assert not client.get("me").json()["family_enabled"]
    assert client.put(path, json=review_details()).status_code == 403
    sign_in("staff", "moderator")
    assert client.put(path, json=review_details()).status_code == 403
    sign_in("staff", "admin")
    assert client.put(path, json=review_details()).status_code == 409
    assert client.post("admin/users/guardian/verify", json={}).status_code == 200
    assert client.put(path, json=review_details()).status_code == 409
    assert client.put(region, json={"name":"India"}).status_code == 422
    assert client.put(region.lower(), json={"name":"India","active":True}).status_code == 422
    assert client.put(region, json={"name":"India","active":True}).status_code == 200
    for invalid in ({"verified": True}, {**review_details(), "expires_at": "2000-01-01T00:00:00Z"},
                    {**review_details(), "evidence":"private"}, {"verified": "true"}):
        assert client.put(path, json=invalid).status_code == 422
    sign_in("guardian", adult=False)
    assert client.post("consents", json={"accepted": True}).status_code == 403
    authorize_family(client)
    with unit() as db:
        record = db.get("users", "guardian")
        db.put("users", {**record, "guardian_until": 1})
    assert not client.get("me").json()["guardian_verified"]
    assert client.get("profiles").status_code == 403
    assert client.post("account/delete", json={}).status_code == 200


@pytest.mark.parametrize("change", ["country", "guardian", "notice", "withdrawal"])
def test_family_authority_change_closes_all_child_routes(client, change):
    sign_in("family")
    authorize_family(client)
    account = client.get("me").json()
    old = grant_payload(account)
    assert "parent" in account["roles"]
    pid = client.post("profiles", json={"nickname":"Pia","age_group":"6-8","avatar":"bee"}).json()["id"]
    headers = {"X-Profile-Id":pid}
    media_url = client.get("videos/moon", headers=headers).json()["video_url"]
    path = "admin/users/family/guardian"
    region = "admin/country_settings/IN"
    if change == "withdrawal":
        assert client.post("consents", json={"accepted":False}).status_code == 200
    elif change == "notice":
        with unit() as db:
            db.put("parental_consents", {"accepted":True, "version":"2026-01"}, "family")
        old["version"] = "2026-01"
    else:
        sign_in("staff", "admin")
        if change == "country":
            assert client.put(region, json={"name":"India","active":False}).status_code == 200
        else:
            assert client.put(path, json={"verified":False}).status_code == 200
        sign_in("family")
    locked = client.get("me").json()
    assert not locked["consent"] and "parent" not in locked["roles"]
    for endpoint in ["profiles", f"profiles/{pid}", "feed", "videos/moon", media_url, "bookmarks"]:
        assert client.get(endpoint, headers=headers).status_code == 403
    sample = {"day":"2026-01-02","elapsed_ms":120,"source":"a"*32}
    assert client.post(f"profiles/{pid}/screen-time",json=sample).status_code == 403
    assert client.get("feed").status_code == 200
    if change in ("country","guardian"):
        assert client.post("consents", json=old).status_code == 403
        sign_in("staff", "admin")
        if change == "country":
            assert client.put(region, json={"name":"India","active":True}).status_code == 200
        else:
            assert client.put(path, json=review_details()).status_code == 200
        sign_in("family")
    assert client.post("consents", json=old).status_code == 409
    assert client.post("consents", json={"accepted":True}).status_code == 409
    assert client.get("profiles").status_code == 403
    authorize_family(client)
    assert client.get(f"profiles/{pid}").status_code == 200
    with unit() as db:
        assert db.rows("audit_logs", action="guardian.verify")
        if change == "guardian":
            assert db.rows("audit_logs", action="guardian.revoke")[0]["actor"] == "staff"


def test_closed_country_preserves_withdrawal_and_deletion(client):
    sign_in("family")
    authorize_family(client)
    pid = client.post("profiles", json={"nickname":"Pia","age_group":"6-8","avatar":"bee"}).json()["id"]
    sign_in("staff", "admin")
    region = "admin/country_settings/IN"
    assert client.put(region, json={"name":"India renamed","active":True}).status_code == 200
    sign_in("family")
    assert client.get("me").json()["consent"]
    sign_in("staff", "admin")
    assert client.put(region, json={"name":"India","active":False}).status_code == 200
    sign_in("family")
    account = client.get("me").json()
    assert account["consent_recorded"] and not account["family_enabled"]
    assert client.post("consents", json={"accepted":False}).status_code == 200
    assert not client.get("me").json()["consent_recorded"]
    assert client.delete(f"profiles/{pid}").status_code == 200
    assert client.post("account/delete", json={}).status_code == 200


def test_guardian_reapproval_cannot_reuse_earlier_permission(client):
    sign_in("family")
    authorize_family(client)
    original = client.get("me").json()
    sign_in("reviewer", "admin")
    assert client.put("admin/users/family/guardian", json=review_details()).status_code == 200
    sign_in("family")
    fresh = client.get("me").json()
    assert fresh["guardian_verified"] and not fresh["consent"]
    assert client.post("consents", json=grant_payload(original)).status_code == 409
    sign_in("family", age_seconds=400)
    assert client.post("consents", json=grant_payload(fresh)).status_code == 401
    sign_in("family")
    assert client.post("consents", json=grant_payload(fresh)).status_code == 200


def test_closed_guest_market_covers_direct_links_and_preserves_safety(client, monkeypatch):
    moon = client.get("videos/moon").json()
    monkeypatch.setenv("K_SERVICE", "pibzu-api")
    allowed = {"X-Pibzu-Region": "IN"}
    assert client.get("feed", headers=allowed).status_code == 451
    monkeypatch.setenv("PIBZU_EDGE_COUNTRIES", "IN,US")
    sign_in("lead", "admin")
    assert country(client, guest=True).status_code == 200
    assert country(client, guest=True, code="GB").status_code == 200
    app.dependency_overrides.clear()
    for headers in ({}, {"Accept-Language":"en-IN","X-Country":"IN"},
                    {"X-Pibzu-Region":"GB"}, {"X-Pibzu-Region":"in"},
                    {"X-Pibzu-Region":"IN,US"}, {"X-Pibzu-Region":"US"},
                    [("X-Pibzu-Region","IN"),("X-Pibzu-Region","IN")]):
        assert client.get("feed", headers=headers).status_code == 451
    targets = ["feed","search?q=moon","videos/moon",moon["video_url"],moon["subtitle_url"],moon["thumbnail_url"]]
    for path in targets:
        assert client.get(path, headers=allowed).status_code == 200
    sign_in("lead", "admin")
    assert country(client).status_code == 200
    app.dependency_overrides.clear()
    for path in targets:
        response = client.get(path, headers={**allowed, "Range":"bytes=0-4"})
        assert response.status_code == 451 and response.headers["cache-control"] == "private, no-store"
    assert client.post("videos/moon/report", json={"reason":"Safety review","urgent":True}).status_code == 200
    sign_in("adult")
    assert client.get("feed", headers=allowed).status_code == 451
    assert client.post("account/delete", json={}).status_code == 200


def test_independent_family_and_guest_markets(client, monkeypatch):
    sign_in("family")
    authorize_family(client)
    pid = client.post("profiles", json={"nickname":"Pia","age_group":"6-8","avatar":"bee"}).json()["id"]
    monkeypatch.setenv("PIBZU_EDGE_COUNTRIES", "IN,US")
    guest = {"X-Pibzu-Region":"IN"}
    child = {**guest, "X-Profile-Id":pid}
    assert client.get("feed", headers=guest).status_code == 451
    assert client.get("feed", headers=child).status_code == 200
    sign_in("staff", "admin")
    assert country(client, guest=True, code="US").status_code == 200
    assert country(client, guest=True, family=True).status_code == 200
    sign_in("family")
    assert client.get("feed", headers=guest).status_code == 200
    assert client.get("feed", headers=child).status_code == 200
    away = {**child, "X-Pibzu-Region":"US"}
    for target in ("feed","videos/moon","bookmarks","media/moon/moon.mp4"):
        assert client.get(target, headers=away).status_code == 451
    assert client.post("consents",json={"accepted":False}).status_code == 200


def test_creator_market_closure_and_reapproval(client):
    profile = {"country":"IN","name":"Test Studio","copyright":True,"policy":True,"teacher":True}
    sign_in("author")
    assert client.post("creators/register",json=profile).status_code == 403
    sign_in("staff","admin")
    assert country(client, creator=True).status_code == 200
    sign_in("author")
    assert client.post("creators/register",json=profile).status_code == 200
    sign_in("staff","admin")
    approve = "admin/creators/author/approve"
    assert client.post(approve, json={}).status_code == 200
    with unit() as db:
        row = db.get("videos","moon")
        epoch = db.get("creators","author")["creator_epoch"]
        item = {**row,"bundled":False,"creator_id":"author","asset_key":"sample","creator_epoch":epoch,
                "review_id":"old","approved_review_id":"old"}
        db.put("videos", item, "lesson")
        db.put("videos", {**item,"status":"APPROVED","approved_by":"lead"}, "approved")
        for uid,video in (("blocked",item),("ok",row)):
            db.put("videos",{**video,"status":"SCHEDULED","approved_by":"lead",
                             "review_id":"old","approved_review_id":"old","scheduled_review_id":"old",
                             "scheduled_at":"2025-01-01T00:00:00+00:00"},uid)
    assert client.get("videos/lesson").status_code == 200
    assert country(client, guest=True).status_code == 200
    assert client.post(approve, json={}).status_code == 409
    assert client.post("admin/videos/approved/publish",json={"review_id":"old"}).status_code == 409
    assert client.put("admin/settings",json={"automation_enabled":True}).status_code == 200
    due = client.post("automation/publish-due",json={}).json()
    assert due["published"] == ["ok"] and due["remaining"] == 1
    sign_in("author")
    assert "creator" not in client.get("me").json()["roles"]
    assert client.get("creator/analytics").status_code == 403
    assert client.post("videos/upload-url",json={"size":100,"filename":"test.mp4"}).status_code == 403
    app.dependency_overrides.clear()
    assert client.get("videos/lesson").status_code == 404
    assert "lesson" not in [r["id"] for r in client.get("feed").json()["items"]]
    sign_in("staff","admin")
    assert country(client, creator=True).status_code == 200
    sign_in("author")
    assert client.get("creator/videos").status_code == 403
    sign_in("staff","admin")
    assert not client.get("admin/creators").json()["items"][0]["access_active"]
    assert client.post(approve,json={}).status_code == 200
    assert client.get("admin/teachers").json()["items"][0]["access_active"]
    assert client.get("videos/lesson").status_code == 404
    assert client.post("admin/videos/approved/publish",json={"review_id":"old"}).status_code == 409
    assert client.post("automation/publish-due",json={}).json()["published"] == []
    sign_in("author")
    assert {"teacher","creator"} <= set(client.get("me").json()["roles"])
    assert client.get("creator/analytics").json()["published"] == 0
    assert all(v["approval_paused"] for v in client.get("creator/videos").json()["items"])
    # Simulate the scanner returning only this item for a fresh independent review.
    with unit() as db:
        db.put("videos", {**db.get("videos","lesson"), "status":"HUMAN_REVIEW", "review_id":"new"})
    sign_in("staff","admin")
    assert client.get("admin/videos/blocked").json()["approval_paused"]
    assert client.post("admin/videos/lesson/approve",json={"review_id":"new"}).status_code == 200
    assert client.post("admin/videos/lesson/publish",json={"review_id":"new"}).status_code == 200
    assert client.get("videos/lesson").status_code == 200
    assert client.post("automation/publish-due",json={}).json()["published"] == []


def test_server_enforces_rest_and_shared_limit_on_media(client, monkeypatch):
    import family
    from zoneinfo import ZoneInfo
    sign_in("parent")
    authorize_family(client)
    pid = client.post("profiles",json={"nickname":"Pia","age_group":"6-8","avatar":"bee"}).json()["id"]
    headers = {"X-Profile-Id":pid}
    moon = client.get("videos/moon",headers=headers).json()
    links = [moon[k] for k in ("video_url","thumbnail_url","subtitle_url")]
    path = f"profiles/{pid}/screen-time"
    def rules(**values):
        assert client.put("parent/settings",json={"profile_id":pid,**values}).status_code == 200
    def sync(source,ms):
        return client.post(path,json={"source":source*32,"day":"2026-01-02","elapsed_ms":ms}).json()
    rules(timezone="Asia/Kolkata",daily_minutes=1)
    clock = datetime(2026,1,2,1,29,tzinfo=timezone.utc)
    monkeypatch.setattr(family,"local_clock",lambda p:clock.astimezone(ZoneInfo(p["settings"]["timezone"])))
    assert sync("a",0)["break_required"]
    check_media(client,links,403,headers)
    clock += timedelta(minutes=1)
    assert not sync("a",30000)["break_required"]
    check_media(client,links,206,headers)
    assert not sync("b",29999)["break_required"]
    assert sync("b",30000)["break_required"]
    check_media(client,links,403,headers)
    assert client.post("videos/moon/report",headers=headers,json={"reason":"Check lesson"}).status_code == 200
    rules(daily_minutes=2,bedtime="07:00",wake_time="08:00")
    assert sync("b",0)["break_required"]
    clock += timedelta(hours=1)
    check_media(client,links,206,headers)
    rules(daily_minutes=1,bedtime="08:00",wake_time="08:00")
    check_media(client,links,403,headers)
    clock += timedelta(days=1)
    check_media(client,links,206,headers)
    rules(bedtime="20:00",wake_time="07:00")
    clock += timedelta(hours=12)
    check_media(client,links,403,headers)
    assert client.get("profiles/"+pid).status_code == 200


def test_escalation_is_immediate_and_stale_decisions_cannot_restore(client):
    link = client.get("videos/moon").json()["video_url"]
    assert client.post("videos/moon/report",json={"reason":"Check facts"}).status_code == 200
    sign_in("one","moderator")
    report = client.get("admin/reports").json()["items"][0]
    path = "admin/reports/"+report["id"]
    assert report["revision"] == 0 and report["video_status"] == "PUBLISHED"
    assert client.post(path+"/resolve",json=resolution(0)).status_code == 409
    assert client.post(path+"/acknowledge",json={"revision":True}).status_code == 422
    assert client.post(path+"/acknowledge",json={"revision":0}).status_code == 200
    assert client.post(path+"/escalate",json={"revision":0}).status_code == 409
    sign_in("escalator","moderator")
    assert client.post(path+"/escalate",json={"revision":1}).json()["urgent"]
    assert client.post(path+"/resolve",json=resolution(2)).status_code == 403
    app.dependency_overrides.clear()
    assert client.get(link,headers={"Range":"bytes=0-5"}).status_code == 404
    assert client.get("videos/moon").status_code == 404
    assert client.post(path+"/acknowledge",json={"revision":2}).status_code == 403
    sign_in("one","admin")
    assert client.get("automation/alerts?kind=safety").json()["items"] == [{"id":report["id"]}]
    assert client.post(path+"/resolve",json=resolution(1)).status_code == 409
    assert client.post(path+"/resolve",json={**resolution(2),"confirmed":False}).status_code == 422
    assert client.post(path+"/resolve",json=resolution(2,"REMOVED")).status_code == 409
    closed = client.post(path+"/resolve",json=resolution(2)).json()
    assert closed["resolved_by"] == "one" and closed["escalated_by"] == "escalator"
    assert closed["revision"] == 3 and closed["resolved_at"] >= closed["escalated_at"]
    assert client.post(path+"/escalate",json={"revision":3}).status_code == 409
    assert client.get("automation/alerts?kind=safety").json()["total"] == 0
    assert client.get("videos/moon").status_code == 404
    assert client.post("admin/videos/moon/publish",json={}).status_code == 409
    with unit() as db:
        assert {e["action"] for e in db.rows("audit_logs",target=report["id"])} == {
            "report.acknowledge","report.escalate","report.resolve"}


def test_urgent_order_and_replay_after_recovery(client):
    reason = {"reason":"Review needed","urgent":True}
    headers = {"Idempotency-Key":"incident-test"}
    path = "videos/moon/report"
    for _ in range(2):
        assert client.post(path,json=reason,headers=headers).status_code == 200
    assert client.post("videos/whale/report",json=reason).status_code == 200
    assert client.post("videos/bee/report",json={"reason":"Routine"}).status_code == 200
    sign_in("first","moderator")
    queue = "admin/reports?status=OPEN&limit=1"
    rows = client.get(queue).json()
    assert rows["total"] == 3 and rows["items"][0]["video_id"] == "moon"
    case = "admin/reports/"+rows["items"][0]["id"]
    assert client.post(case+"/acknowledge",json={"revision":0}).status_code == 200
    assert client.get(queue).json()["items"][0]["video_id"] == "whale"
    sign_in("second","admin")
    assert client.post(case+"/resolve",json=resolution()).status_code == 200
    for step in ("retry","approve","publish"):
        assert client.post("admin/videos/moon/"+step,json={} if step=="retry" else review_payload(client,"moon")).status_code == 200
    app.dependency_overrides.clear()
    assert client.post(path,json=reason,headers=headers).status_code == 200
    assert client.post(path,json={**reason,"urgent":False},headers=headers).status_code == 409
    assert client.get("videos/moon").status_code == 200
    with unit() as db:
        assert len(db.rows("audit_logs",target="moon",action="safety.hold")) == 1


def test_feed_continuation_rechecks_visibility_after_catalog_changes(client):
    first = client.get("feed?limit=2").json()
    assert first["next_offset"] == 2
    path = "feed?limit=2&offset=2&after=whale"
    assert client.get(path).json() == client.get("feed?limit=2&offset=2").json()
    assert client.post("videos/moon/report",json={"reason":"Review","urgent":True}).status_code == 200
    second = client.get(path).json()
    assert [item["id"] for item in second["items"]] == ["rainbow","bee"]
    assert second["next_offset"] == 3 and second["total"] == 5
    # Lost, hidden and unknown anchors behave alike. No skipped or exposed lessons.
    assert client.post("videos/whale/report",json={"reason":"Review","urgent":True}).status_code == 200
    restart = client.get("feed?limit=2").json()
    assert restart["next_offset"] == 2
    assert client.get(path).json() == restart == client.get("feed?limit=2&after=missing").json()
    assert client.get("search?q=bee&after=whale").json() == client.get("search?q=bee").json()
    assert client.get("feed?after="+"a"*161).status_code == 422
    last = client.get("feed?after=garden").json()
    assert not last["items"] and last["next_offset"] == last["total"]


def review_payload(client, uid):
    response = client.get("admin/videos/"+uid)
    assert response.status_code == 200
    return {"review_id":response.json()["review_id"]}


def test_release_requires_current_review(client):
    sign_in("editor", "admin")
    client.put("admin/settings",json={"automation_enabled":True})
    path = "admin/videos/moon/"
    def rescan():
        assert client.post(path+"quarantine", json={}).status_code == 200
        return client.post(path+"retry", json={}).json()

    first = rescan()
    old = {"review_id":first["review_id"]}
    latest = rescan()
    current = {"review_id":latest["review_id"]}
    assert old != current
    check_media(client, [first["video_url"],latest["video_url"]+"&review_id=x"], 404)
    check_media(client, [latest["video_url"]], 206)
    for stale in ({}, old):
        assert client.post(path+"approve", json=stale).status_code == 409
    assert client.post(path+"approve", json=current).status_code == 200
    assert client.post(path+"publish", json=old).status_code == 409
    future = (datetime.now(timezone.utc)+timedelta(days=1)).isoformat()
    assert client.post(path+"schedule", json={**old,"scheduled_at":future}).status_code == 409
    assert client.post(path+"schedule", json={**current,"scheduled_at":future}).status_code == 200
    with unit() as db:
        row = {**db.get("videos","moon"), "scheduled_at":"2020-01-01T00:00:00+00:00"}
        db.put("videos", {**row,"scheduled_review_id":"stale"})
        db.put("videos", {**row,"approved_review_id":"stale"}, "changed")
        db.put("videos", row, "held")
        db.put("reports", {"video_id":"held","urgent":True,"status":"OPEN"})
        db.put("videos", row, "ready")
    assert client.get(path.rstrip("/")).json()["approval_paused"]
    assert client.post(DUE,json={}).json() == {"published":["ready"],"remaining":3}
    assert not {"approved_by","approved_review_id","scheduled_review_id","scheduled_at"} & rescan().keys()


def test_recover_stopped_worker(client, monkeypatch):
    path = "admin/videos/job"
    def start(when):
        with unit() as db:
            db.put("videos",{**db.get("videos","moon"),"creator_id":"author","bundled":False,
                             "status":"PROCESSING","process_id":"stopped","started_at":when}, "job")

    sign_in("editor","admin")
    for when in (storage.now(), "unknown"):
        start(when)
        assert not client.get(path).json()["stalled"]
        assert client.post(path+"/retry").status_code == 409
    start("2020-01-01T00:00:00+00:00")
    for uid, role in (("author","admin"),("reviewer","moderator")):
        sign_in(uid, role)
        assert client.post(path+"/retry").status_code == 403
    sign_in("editor","admin")
    assert client.get(path).json()["stalled"]
    result = {"status":"HUMAN_REVIEW","asset_key":"fresh"}
    monkeypatch.setattr(media,"process",lambda video,cfg:result)
    assert client.post(path+"/retry").json()["review_id"]
    with unit() as db:
        assert db.rows("audit_logs",action="video.recover")

    def late(video, cfg):
        with unit() as db:
            db.put("videos",{**video,"process_id":"winner"})
        for name in ("current","late"):
            folder = media._local("processed/job/"+name)
            folder.mkdir(parents=True)
            (folder/"video.mp4").write_bytes(b"private")
        return {**result,"asset_key":"late"}

    start("2020-01-01T00:00:00+00:00")
    monkeypatch.setattr(media,"process",late)
    assert client.post(path+"/retry").status_code == 409
    assert not media._local("processed/job/late").exists()
    assert media._local("processed/job/current/video.mp4").exists()
    with unit() as db:
        assert db.get("videos","job")["process_id"] == "winner"


def test_normal_server_refuses_emulator_tokens(monkeypatch):
    monkeypatch.setenv("FIREBASE_AUTH_EMULATOR_HOST", "127.0.0.1:9099")
    with pytest.raises(RuntimeError, match="Firebase Auth emulator"):
        with TestClient(app):
            pass


def test_registered_app_required(client, firebase_verifiers):
    _, attest = firebase_verifiers
    for claims in ({}, {"app_id": None}, {"app_id": ["1:111:web:1234"]},
                   {"app_id": "1:111:web:abcd"}, {"app_id": "1:111:android:abcd0"}):
        attest.return_value = claims
        assert client.get("me", headers=SIGNED).status_code == 401
    with unit() as db:
        assert db.get("users", "test-user") is None
    attest.return_value = {"app_id": "1:111:web:1234"}
    assert client.get("me", headers=SIGNED).status_code == 200


@pytest.mark.parametrize("enabled,ids", [("1",""), ("1","*"), ("1","1:111:web:abcd,"),
                                         ("true","1:111:web:abcd")])
def test_bad_app_check_config_blocks_startup(monkeypatch, enabled, ids):
    monkeypatch.setenv("PIBZU_APP_CHECK", enabled)
    monkeypatch.setenv("PIBZU_APP_CHECK_IDS", ids)
    with pytest.raises(ValueError, match="PIBZU_APP_CHECK"):
        with TestClient(app):
            pass
