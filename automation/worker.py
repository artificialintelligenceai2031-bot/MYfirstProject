"""Private n8n bridge. Accept opaque editorial IDs only, never prompts or file paths."""
import hmac
import json
import logging
import os
import re
from pathlib import Path
from threading import Lock
from typing import Literal

from fastapi import Depends, FastAPI, Header, HTTPException
from pydantic import BaseModel, ConfigDict, Field, model_validator

from client import Pibzu
from providers import ANIMATORS, SPEAKERS, WRITERS, plan
from render import render


def authenticate(authorization: str = Header(default="")):
    expected = os.environ.get("WORKER_TOKEN", "")
    if len(expected) < 32 or not hmac.compare_digest(authorization.encode(), ("Bearer " + expected).encode()):
        raise HTTPException(401, "Missing or invalid bridge credentials")


app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None, dependencies=[Depends(authenticate)])
lock = Lock()
logger = logging.getLogger("pibzu.automation")
KINDS = ("education", "moral", "science", "multilingual", "bulk")
STATE = Path("state")
INBOX = Path("inbox")


class Trigger(BaseModel):
    model_config = ConfigDict(extra="forbid")
    entry: str = Field(pattern=r"^[A-Za-z0-9_-]{1,64}$")
    revision: int = Field(ge=1, le=1000000)


class Editorial(BaseModel):
    model_config = ConfigDict(extra="forbid")
    kind: Literal["education", "moral", "science", "multilingual"]
    revision: int = Field(gt=0)
    topic: str = Field(min_length=1, max_length=120)
    objective: str = Field(min_length=1, max_length=2000)
    age_group: Literal["3-5", "6-8", "9-12", "13-17"]
    locale: str = Field(pattern="^[a-z]{2}-[A-Z]{2}$")
    category: str
    facts: str = Field(min_length=1, max_length=2000)
    sources: str = Field(min_length=1, max_length=2000)
    license_reference: str = Field(min_length=1, max_length=250)
    editorial_approval: Literal[True]
    rights_confirmed: Literal[True]

    @model_validator(mode="after")
    def category_match(self):
        expected = {"science": "Science", "moral": "Moral Stories"}.get(self.kind)
        if expected and expected != self.category:
            raise ValueError("Workflow and category must agree")
        return self


def record(path, body):
    temp = path.with_suffix(".tmp")
    temp.write_text(json.dumps(body), encoding="utf-8")
    temp.replace(path)


def prepare(folder, entry, job_id):
    if os.getenv("ALLOW_PAID_GENERATION") != "yes":
        raise ValueError("Paid generation is disabled")
    writer = os.getenv("WRITER", "gemini")
    verifier = os.getenv("VERIFIER", "gemini")
    animator = os.getenv("ANIMATOR", "veo")
    speaker = os.getenv("SPEAKER", "google")
    brief = entry.model_dump(exclude={"license_reference", "rights_confirmed", "editorial_approval", "revision"})
    candidate = plan(brief, WRITERS[writer](), WRITERS[verifier]())
    render(folder, candidate, entry.locale, ANIMATORS[animator](), SPEAKERS[speaker]())
    record(folder / "plan.json", candidate.model_dump())
    return dict(
        title=candidate.title, description=candidate.description,
        category=entry.category, language=entry.locale.split("-")[0],
        age_group=entry.age_group, objective=entry.objective,
        ai_tool=f"{writer} + {animator} + {speaker}",
        script_source=f"Editorial brief and {writer}, checked by {verifier}",
        sources=entry.sources, music_rights="No music", voice_rights=entry.license_reference,
        evidence=f"Editorial job {job_id} revision {entry.revision}, {entry.license_reference}",
        copyright=entry.rights_confirmed, ai_generated=True)


def submit(api, job_id, folder, data_dir, entry):
    # Preserve both submission payload and assigned ID to recover from uncertain responses.
    payload_file = folder / "payload.json"
    if not payload_file.exists():
        if entry:
            meta_path = folder / "metadata.json"
            if not meta_path.exists():
                record(meta_path, prepare(folder, entry, job_id))
        meta = json.loads((data_dir / "metadata.json").read_text())
        if meta.get("ai_generated") is not True or meta.get("copyright") is not True:
            raise ValueError("Rights and origin declarations required")
        for field, filename in [("upload_id", "video.mp4"), ("thumbnail_id", "poster.jpg"),
                                ("subtitle_id", "captions.vtt")]:
            file = data_dir / filename
            if file.is_symlink() or field in meta:
                raise ValueError("Use local regular files only")
            if file.is_file():
                meta[field] = api.upload(file)
        if "upload_id" not in meta:
            raise ValueError("Missing video")
        record(payload_file, meta)
    video = api.call("/videos", json.loads(payload_file.read_text()), "video:" + job_id)
    video_id = video["id"]
    status = api.call(f"/videos/{video_id}/status")["status"]
    if status == "DRAFT":
        api.call(f"/videos/{video_id}/submit", {}, "submit:" + job_id)
    elif status in ("REJECTED", "QUARANTINED", "REMOVED"):
        raise ValueError("Requires editorial review")
    return video_id


def run(kind, trigger):
    if kind not in KINDS + ("retry",):
        raise HTTPException(404, "Unsupported workflow")
    key = f"{trigger.entry}-r{trigger.revision}"
    folder = STATE / key
    folder.mkdir(mode=0o700, exist_ok=True, parents=True)
    progress = folder / "progress.json"
    api = Pibzu()
    if progress.exists():
        job = json.loads(progress.read_text())
        if job["status"] == "SUBMITTED":
            return job
        if kind != "retry":
            raise HTTPException(409, "Inspect the existing job before retrying")
        kind = job["kind"]
    elif kind == "retry":
        raise HTTPException(404, "Unknown job")

    data_dir = folder
    if kind == "bulk":
        data_dir = INBOX / key
        if data_dir.is_symlink() or (data_dir / "metadata.json").is_symlink():
            raise ValueError("Invalid inbox")
        meta = json.loads((data_dir / "metadata.json").read_text())
        entry = None
        request = {"kind": kind, "topic": meta["title"], **{
            field: meta[field] for field in ("language", "objective", "age_group")}}
    else:
        entry = Editorial.model_validate(json.loads(Path("catalog.json").read_text())[trigger.entry])
        if entry.kind != kind or entry.revision != trigger.revision:
            raise HTTPException(409, "Catalogue revision or kind mismatch")
        request = dict(kind=kind, topic=entry.topic, language=entry.locale.split("-")[0],
                       age_group=entry.age_group, objective=entry.objective)
    job_id = api.call("/automation/jobs", request, "job:" + key)["id"]
    if not re.fullmatch("[a-zA-Z0-9_-]+", job_id):
        raise ValueError("Invalid job identifier")
    path = "/automation/jobs/" + job_id
    incoming = api.call(path)
    if incoming["status"] == "SUBMITTED":
        return {"id": job_id, "status": "SUBMITTED"}
    if incoming["status"] in ("FAILED", "GENERATING") and not progress.exists():
        raise HTTPException(409, "Restore original worker state before a retry")

    job = {"id": job_id, "kind": kind, "status": "GENERATING"}
    record(progress, job)
    try:
        api.call(path + "/status", {"status": "GENERATING"})
        video_id = submit(api, job_id, folder, data_dir, entry)
        api.call(path + "/status", {"status": "SUBMITTED", "video_id": video_id})
        job.update(status="SUBMITTED", video_id=video_id)
        record(progress, job)
    except Exception:
        if api.call(path)["status"] != "SUBMITTED":
            api.call(path + "/status", {"status": "FAILED", "error": "Generation or submission failed"})
            record(progress, {**job, "status": "FAILED"})
        raise
    return job


@app.post("/run/{kind}")
def execute(kind: str, trigger: Trigger):
    if not lock.acquire(blocking=False):
        raise HTTPException(429, "Worker busy")
    try:
        return run(kind, trigger)
    except HTTPException:
        raise
    except Exception as error:
        logger.error("Workflow failed (%s)", type(error).__name__)
        raise HTTPException(502, "Inspect job status before retry") from None
    finally:
        lock.release()


@app.post("/publish-due")
def publish():
    return Pibzu().call("/automation/publish-due", {})


@app.post("/alerts/{kind}")
def alerts(kind: Literal["safety", "failure"]):
    response = Pibzu().call("/automation/alerts?kind=" + kind)
    if response["total"]:
        # Route this structured event to the restricted on-call sink.
        logger.warning("pibzu_alert kind=%s open_count=%d", kind, response["total"])
    return {"kind": kind, "open_count": response["total"]}
