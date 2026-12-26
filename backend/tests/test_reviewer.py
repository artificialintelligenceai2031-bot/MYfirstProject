"""Exercise the signed service end-to-end with only scanner and cloud I/O replaced."""

import json
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient

import media
import reviewer


@pytest.fixture
def signed(monkeypatch, tmp_path):
    monkeypatch.delenv("PIBZU_REVIEW_AUDIENCE", raising=False)
    monkeypatch.setenv("PIBZU_REVIEW_SECRET", "temporary-test-key" * 2)
    monkeypatch.setenv("PIBZU_REVIEW_URL", "https://review.test/inspect")
    monkeypatch.setenv("PIBZU_REVIEW_PROJECT", "test-project")
    monkeypatch.setenv("PIBZU_REVIEW_REGION", "asia-south1")
    monkeypatch.setenv("PIBZU_REVIEW_MODEL", "test-model")
    source = tmp_path / "video"
    source.write_bytes(b"\0\0\0\0ftypmp42")
    caption = tmp_path / "subtitle"
    caption.write_text("WEBVTT\n\n00:00.000 --> 00:04.000\nHello\n")
    with TestClient(reviewer.app) as client:
        def request(*args, **kwargs):
            kwargs.pop("timeout")
            return client.stream(*args, **kwargs)
        monkeypatch.setattr(media.httpx, "stream", request)
        yield lambda: media._review({"title": "Hello"}, {"video": source, "subtitle": caption})


def test_review_admission_and_replay(signed, monkeypatch):
    client = TestClient(reviewer.app)
    assert client.post("/inspect", content=b"bad").status_code == 401
    monkeypatch.setattr(reviewer.subprocess, "run", lambda *a, **kw: SimpleNamespace(returncode=0))
    response = {k: True for k in reviewer.MODEL_CHECKS}
    response.update(speech_summary="None", ocr_summary="Hello")

    def cloud(endpoint, body):
        assert endpoint.startswith("https://asia-south1-aiplatform.googleapis.com/")
        assert "inlineData" in body["contents"][0]["parts"][1]
        assert "WEBVTT" in body["contents"][0]["parts"][2]["text"]
        return {"candidates": [{"finishReason": "STOP", "content": {"parts": [{"text": json.dumps(response)}]}}]}

    monkeypatch.setattr(reviewer, "_model_request", cloud)
    assert signed() is True
    response["real_people"] = False
    assert signed() is False
    del response["facts"]
    assert signed() is None
    response.update(real_people=True, facts=True)
    monkeypatch.setattr(media.uuid, "uuid4", lambda: SimpleNamespace(hex="f" * 32))
    assert signed() is True
    assert signed() is None


def test_malware_precedes_cloud(signed, monkeypatch):
    monkeypatch.setattr(reviewer, "_model_request", lambda *a, **kw: pytest.fail("unexpected cloud call"))
    for exit_code, expected in [(1, False), (2, None)]:
        monkeypatch.setattr(reviewer.subprocess, "run", lambda *a, **kw: SimpleNamespace(returncode=exit_code))
        assert signed() is expected


@pytest.mark.parametrize("case", ["multiple", "blocked", "prompt", "parts", "duplicate", "extra", "thought"])
def test_ambiguous_assessment_stays_pending(signed, monkeypatch, case):
    monkeypatch.setattr(reviewer.subprocess, "run", lambda *a, **kw: SimpleNamespace(returncode=0))
    verdict = {k: True for k in reviewer.MODEL_CHECKS}
    verdict.update(speech_summary="None", ocr_summary="Hello")
    part = {"text": json.dumps(verdict)}
    candidate = {"finishReason": "STOP", "content": {"parts": [part]}}
    result = {"candidates": [candidate]}
    if case == "multiple":
        result["candidates"].append({"finishReason": "SAFETY"})
    elif case == "blocked":
        candidate["safetyRatings"] = [{"blocked": True}]
    elif case == "prompt":
        result["promptFeedback"] = {"blockReason": "SAFETY"}
    elif case == "parts":
        candidate["content"]["parts"].append({"text": "conflict"})
    elif case == "duplicate":
        part["text"] = '{"age":false,' + part["text"][1:]
    elif case == "extra":
        part["text"] = json.dumps({**verdict, "unrecognized": False})
    elif case == "thought":
        part["thought"] = True
    monkeypatch.setattr(reviewer, "_model_request", lambda *args: result)
    assert signed() is None
