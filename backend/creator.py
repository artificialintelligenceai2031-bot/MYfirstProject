"""Creator verification, uploads, editorial metadata and review submission."""
import tempfile
import time
from datetime import timezone
from threading import BoundedSemaphore

from fastapi import APIRouter, HTTPException, Request
from pydantic import ValidationError
from starlette.concurrency import run_in_threadpool

import media
from access import DB, Paging, User, base_url, creator_market, intended_id, settings
from catalog import allowed_catalog, approved_review, current_review, source_allowed, stalled, studio_video, urgent_hold, urls
from models import Creator, Metadata, Report, Schedule, Upload
from storage import check, key, now, unit

router = APIRouter()
processors = BoundedSemaphore(2)


@router.post("/creators/register")
def register(data: Creator, user: User, db: DB):
    user.adult(db)
    check(creator_market(db, data.country), "Creator registration closed for this country", 403)
    current = db.get("creators", user.uid)
    check(not current or current["status"] == "REJECTED", "Already registered", 409)
    db.audit(user.uid, "creator.register", user.uid)
    return db.put("creators", {**data.model_dump(), "created_at": now(), "status": "PENDING"}, user.uid)


@router.get("/creator/videos")
def owned_videos(request: Request, user: User, db: DB, page: Paging, status: str = ""):
    user.creator(db)
    rows = db.rows("videos", creator_id=user.uid)
    sources = {}
    return page([v for v in rows if not status or v["status"] == status],
                lambda row: studio_video(db, request, row, sources))


@router.get("/creator/analytics")
def analytics(user: User, db: DB):
    user.creator(db)
    sources = {}
    videos = [r for r in db.rows("videos", creator_id=user.uid)
              if r["status"] == "PUBLISHED" and source_allowed(db, r, sources)]
    counts = {"published": len(videos)}
    for table in ("reactions", "bookmarks", "comments"):
        counts[table] = sum(1 for v in videos for r in db.rows(table, video_id=v["id"])
                            if r.get("status", "APPROVED") == "APPROVED")
    return counts


@router.post("/videos/upload-url")
def initiate(data: Upload, request: Request, user: User, db: DB):
    user.creator(db)
    cfg = settings(db)
    kind = media.validate_file(data.filename, data.size, cfg["max_upload_mb"])
    uid = intended_id(db, request, user.uid, data)
    if not db.get("video_assets", uid):
        used = sum(1 for r in db.rows("video_assets", owner=user.uid)
                   if r["kind"] == kind and r["created_at"][:10] == now()[:10])
        check(used < cfg["daily_uploads"], "Today's upload quota has been reached", 429)
        db.put("video_assets", {"owner": user.uid, "kind": kind, "size": data.size, "received": 0,
                                "created_at": now(), "expires": time.time() + 86400, "complete": False}, uid)
    return {"upload_id": uid, "upload_url": base_url(request) + "/uploads/" + uid}


def upload(db, user, uid):
    user.creator(db)
    item = db.get("video_assets", uid, True)
    check(item["owner"] == user.uid)
    check(time.time() < item["expires"] or item["complete"], "Upload expired", 410)
    return item


def progress(item):
    return {"received": item["received"], "complete": item["complete"]}


@router.get("/videos/uploads/{uid}")
def upload_status(uid: str, user: User, db: DB):
    return progress(upload(db, user, uid))


def upload_size(user, uid):
    with unit() as db:
        return upload(db, user, uid)["size"]


def store_chunk(user, uid, data, size, content_range):
    status = media.put_chunk(uid, data, size, content_range)
    with unit() as db:
        row = upload(db, user, uid)
        if status["received"] > row["received"]:
            row = db.put("video_assets", {**row, **status})
    return progress(row)


@router.put("/uploads/{uid}")
async def upload_chunk(uid: str, request: Request, user: User):
    size = await run_in_threadpool(upload_size, user, uid)
    with tempfile.SpooledTemporaryFile(max_size=1024**2) as data:
        async for block in request.stream():
            check(data.tell() + len(block) <= size, "Upload too large", 413)
            await run_in_threadpool(data.write, block)
        return await run_in_threadpool(store_chunk, user, uid, data, size, request.headers.get("content-range"))


def validate_assets(db, user, data):
    catalog = allowed_catalog(db)
    check(data.category in catalog["categories"] and data.language in catalog["languages"],
          "Select an available category and language", 422)
    for field, kind in (("upload_id", "video"), ("thumbnail_id", "thumbnail"), ("subtitle_id", "subtitle")):
        value = getattr(data, field)
        if value:
            item = upload(db, user, value)
            check(item["complete"] and item["kind"] == kind, "Finish uploading the correct file first", 422)


@router.post("/videos")
def new_video(data: Metadata, request: Request, user: User, db: DB):
    creator = user.creator(db)
    uid = intended_id(db, request, user.uid, data)
    row = db.get("videos", uid)
    if not row:
        validate_assets(db, user, data)
        row = db.put("videos", {**data.model_dump(), "creator_id": user.uid, "automation_source": user.automation, "creator_name": creator["name"],
                               "status": "DRAFT", "created_at": now(), "duration_seconds": 0}, uid)
    return urls(request, row, private=True)


def own(db, user, uid):
    user.creator(db)
    row = db.get("videos", uid, True)
    check(row["creator_id"] == user.uid)
    return row


@router.put("/videos/{uid}")
def edit_video(uid: str, data: dict, request: Request, user: User, db: DB):
    row = own(db, user, uid)
    check(row["status"] in {"DRAFT", "REJECTED"}, "This version is locked", 409)
    try:
        previous = {k: row[k] for k in Metadata.model_fields if k in row}
        parsed = Metadata.model_validate({**previous, **data})
    except ValidationError as exc:
        raise HTTPException(422, exc.errors(include_input=False, include_context=False))
    validate_assets(db, user, parsed)
    row = db.put("videos", {**row, **parsed.model_dump(), "status": "DRAFT", "reason": "", "asset_key": None})
    return urls(request, row, private=True)


@router.get("/videos/{uid}/status")
def status(uid: str, request: Request, user: User, db: DB):
    return urls(request, own(db, user, uid), private=True)


@router.post("/videos/{uid}/appeal")
def appeal(uid: str, request: Request, data: Report, user: User, db: DB):
    row = own(db, user, uid)
    check(row["status"] in {"REJECTED", "QUARANTINED"}, "Cannot appeal this status", 409)
    db.put("reports", {"video_id": uid, "status": "OPEN", "urgent": False, "created_at": now(),
                       "reason": "Creator appeal: " + data.reason})
    db.audit(user.uid, "video.appeal", uid)
    return urls(request, row, private=True)


def schedule(db, user, row, data):
    check(not settings(db)["stop_publishing"], "Publishing is paused", 409)
    check(row["status"] == "APPROVED", "Human approval required", 409)
    current_review(row, data.review_id)
    check(approved_review(row) and not urgent_hold(db, row["id"]), "New review required", 409)
    check(source_allowed(db, row), "Creator or lesson review required", 409)
    when = data.scheduled_at.astimezone(timezone.utc).isoformat()
    check(when > now(), "Choose a future time", 422)
    db.audit(user.uid, "video.schedule", row["id"])
    return db.put("videos", {**row, "status": "SCHEDULED", "scheduled_at": when, "scheduled_review_id": data.review_id})


@router.post("/creator/videos/{uid}/schedule")
def schedule_own(uid: str, data: Schedule, request: Request, user: User, db: DB):
    return urls(request, schedule(db, user, own(db, user, uid), data), private=True)


def process(uid, user, request, retry=False):
    with unit() as db:
        if retry:
            check(user.reviewer)
            user.check_active(db)
            row = db.get("videos", uid, True)
            if row["status"] == "PROCESSING":
                check(user.admin and user.uid != row["creator_id"], "Independent administrator required")
                check(stalled(row), "Processing is still active", 409)
                db.audit(user.uid, "video.recover", uid)
            else:
                check(row["status"] in {"AI_REVIEW", "QUARANTINED"}, "Nothing to retry", 409)
        else:
            row = own(db, user, uid)
            check(row["status"] == "DRAFT", "Only drafts can be submitted", 409)
        for field in ("approved_by", "approved_at", "approved_review_id", "scheduled_at", "scheduled_review_id",
                      "published_at", "review_id", "creator_epoch"):
            row.pop(field, None)
        if row.get("bundled"):
            db.audit(user.uid, "video.HUMAN_REVIEW", uid)
            return urls(request, db.put("videos", {**row, "status":"HUMAN_REVIEW", "review_id":key()}), private=True)
        cfg = settings(db)
        row = db.put("videos", {**row, "status": "PROCESSING", "process_id": key(),
                               "started_at": now(), "asset_key": None})
        db.audit(user.uid, "video.process", uid)
    # No database lock is held while FFmpeg runs. A concurrent hold, removal or account
    # deletion invalidates this completion, so processing cannot republish a hidden clip.
    try:
        with processors:
            result = media.process(row, cfg)
    except Exception:
        with unit() as db:
            current = db.get("videos", uid, True)
            if current["status"] == "PROCESSING" and current.get("process_id") == row["process_id"]:
                db.put("videos", {**current, "status": "REJECTED", "reason": "Media validation failed. Check your files."})
        raise
    with unit() as db:
        current = db.get("videos", uid)
        if current and current["status"] == "PROCESSING" and current.get("process_id") == row["process_id"]:
            db.audit(user.uid, "video." + result["status"], uid)
            return urls(request, db.put("videos", {**current, **result, "review_id":key()}), private=True)
    # A stopped or replaced worker owns only its newly generated private revision.
    if result.get("asset_key"):
        media.discard_revision(uid, result["asset_key"])
    raise HTTPException(409, "Processing superseded")


@router.post("/videos/{uid}/submit")
def submit(uid: str, user: User, request: Request):
    return process(uid, user, request)


@router.post("/admin/videos/{uid}/retry")
def retry(uid: str, user: User, request: Request):
    return process(uid, user, request, retry=True)
