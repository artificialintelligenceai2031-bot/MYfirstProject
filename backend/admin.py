"""Explicit allowlists isolate studio resources. No generic document-write endpoints."""
import re
from datetime import datetime, timezone
from typing import Annotated, Literal

from fastapi import APIRouter, Body, Depends, Request

from access import DB, Paging, User, approved_creator, creator_market, intended_id, settings
from catalog import allowed_catalog, approved_review, current_review, source_allowed, studio_video, urgent_hold, urls
from creator import schedule
from models import VideoDecision, Catalog, Config, Decision, GuardianReview, IncidentResolution, IncidentUpdate, Job, JobStatus, Schedule
from storage import check, key, now


def active_staff(user: User, db: DB):
    # Firebase role claims may remain valid while external deletion is pending.
    if user.reviewer:
        user.check_active(db)


router = APIRouter(dependencies=[Depends(active_staff)])
CatalogName = Literal["categories", "languages", "curriculums", "country_settings"]
Resource = Literal[CatalogName, "videos", "creators", "users", "reports", "comments", "automation_jobs",
                   "audit_logs", "teachers", "deletion_requests", "moderation_logs"]


@router.get("/admin/{collection}")
def records(collection: Resource, request: Request, user: User, db: DB, page: Paging, status: str = ""):
    user.require()
    check(user.admin or (user.reviewer and collection in {"videos","reports","comments","categories","languages"}))
    rows = db.rows(collection, **({"status": status} if status else {}))
    if collection == "reports":
        # Put the oldest unacknowledged urgent reports first, before pagination.
        rows.sort(key=lambda r: (r["status"] != "OPEN", not r["urgent"],
                                 bool(r.get("acknowledged_at")), r.get("created_at", ""), r["id"]))
        def summary(row):
            video = db.get("videos", row["video_id"])
            return {**row, "revision": row.get("revision", 0),
                    "video_status": video["status"] if video else "DELETED",
                    "independent": video["creator_id"] != user.uid if video else user.admin}
        return page(rows, summary)
    if collection == "videos":
        sources = {}
        return page(rows, lambda row: studio_video(db, request, row, sources))
    if collection in {"creators", "teachers"}:
        return page(rows, lambda row: {**row, "access_active": approved_creator(db, row)})
    if collection == "comments":
        return page(rows, lambda row: {k:v for k,v in row.items() if k not in ("profile_id","author")})
    return page(rows)


@router.put("/admin/settings")
def configure(data: Config, user: User, db: DB):
    check(user.admin)
    merged = {**settings(db), **data.model_dump(exclude_unset=True)}
    db.put("app_settings", merged, "config")
    db.audit(user.uid, "settings.update", ",".join(sorted(data.model_fields_set)))
    return merged


@router.put("/admin/{collection}/{uid}")
def catalog_update(collection: CatalogName, uid: str, data: Catalog, user: User, db: DB):
    check(user.admin)
    check(len(uid) <= 120 and uid == uid.strip(), "Invalid catalog ID", 422)
    row = data.model_dump(include={"name", "active"})
    if collection != "country_settings":
        check(not ({"guest_enabled", "creator_enabled"} & data.model_fields_set), "Country options only", 422)
    else:
        check(re.fullmatch("[A-Z]{2}", uid) and uid not in {"XX","ZZ"} and "active" in data.model_fields_set,
              "Choose a two-letter country code and explicit status", 422)
        old = db.get(collection, uid) or {}
        for channel in ("guest_enabled", "creator_enabled"):
            previous = old.get(channel) is True
            row[channel] = getattr(data, channel) if channel in data.model_fields_set else previous
            if row[channel] != previous:
                db.audit(user.uid, channel + (".open" if row[channel] else ".close"), uid)
        if row["creator_enabled"]:
            row["creator_epoch"] = old.get("creator_epoch") or key()
        # Reopening a country must not reactivate old consent. Renaming it is harmless.
        if data.active:
            row["family_epoch"] = old.get("family_epoch") or key()
        if bool(old.get("family_epoch")) != data.active:
            db.audit(user.uid, "family.country.open" if data.active else "family.country.close", uid)
    db.audit(user.uid, collection+".update", uid)
    return db.put(collection, row, uid)


@router.post("/admin/users/{uid}/verify")
def verify(uid: str, user: User, db: DB):
    check(user.admin and user.uid != uid, "Independent verifier required")
    row = db.get("users", uid, True)
    db.audit(user.uid, "adult.verify", uid)
    return db.put("users", {**row, "adult_verified": True, "verified_at": now(), "verified_by": user.uid})


@router.put("/admin/users/{uid}/guardian")
def guardian_review(uid: str, data: GuardianReview, user: User, db: DB):
    check(user.admin and user.uid != uid, "Independent verifier required")
    row = db.get("users", uid, True)
    check(not db.get("deletion_requests", uid), "Account deletion pending")
    for field in ("guardian_country", "guardian_grant", "guardian_until"):
        row.pop(field, None)
    if data.verified:
        check(row["adult_verified"], "Verify the adult first", 409)
        market = db.get("country_settings", data.country) or {}
        check(market.get("active") is True and market.get("family_epoch"), "Family access closed", 409)
        check(data.expires_at > datetime.now(timezone.utc), "Choose a future expiry", 422)
        row.update(guardian_country=data.country, guardian_until=data.expires_at.timestamp(),
                   guardian_grant=key())
    db.audit(user.uid, "guardian.verify" if data.verified else "guardian.revoke", uid)
    db.put("users", row)
    return {"verified": data.verified}


DecisionBody = Annotated[Decision, Body()]


def reason(action, data):
    check(action != "reject" or data.reason, "Please give a rejection reason", 422)
    return data.reason


@router.post("/admin/creators/{uid}/{action}")
def creator_decision(uid: str, action: Literal["approve","reject"], user: User, db: DB,
                     data: DecisionBody = Decision()):
    check(user.admin and user.uid != uid, "Independent reviewer required")
    row = db.get("creators", uid, True)
    approved = action == "approve"
    if approved:
        check(db.get("users", uid, True)["adult_verified"], "Verify the adult first", 409)
        epoch = creator_market(db, row["country"])
        check(epoch, "Creator country is closed", 409)
        row["creator_epoch"] = epoch
    updated = db.put("creators", {**row, "status": "APPROVED" if approved else "REJECTED",
                                  "reason": reason(action, data)})
    if row["teacher"] and approved:
        db.put("teachers", updated)
    elif not approved:
        db.delete("teachers", uid)
        for video in db.rows("videos", creator_id=uid):
            if video["status"] not in {"REMOVED","REJECTED","DRAFT"}:
                db.put("videos", {**video, "status": "QUARANTINED", "reason": "Creator review required"})
    db.audit(user.uid, "creator."+action, uid)
    return updated


@router.post("/admin/comments/{uid}/{action}")
def comment_decision(uid: str, action: Literal["approve","reject"], user: User, db: DB):
    check(user.reviewer)
    row = db.get("comments", uid, True)
    check(action == "reject" or row["author"] != user.uid, "Independent review required")
    db.audit(user.uid, "comment."+action, uid)
    return db.put("comments", {**row, "status": "APPROVED" if action == "approve" else "REJECTED"})


def incident(db, user, uid):
    check(user.reviewer)
    row = db.get("reports", uid, True)
    video = db.get("videos", row["video_id"])
    if video is None:
        check(user.admin, "Administrator review required for deleted content")
    else:
        check(video["creator_id"] != user.uid, "Independent incident review required")
    return row, video


def current_incident(row, data):
    check(row["status"] == "OPEN" and row.get("revision", 0) == data.revision,
          "This report changed. Refresh before continuing.", 409)


@router.post("/admin/reports/{uid}/resolve")
def resolve(uid: str, data: IncidentResolution, user: User, db: DB):
    row, video = incident(db, user, uid)
    check(data.confirmed, "Confirm investigation and required follow-up", 422)
    if (row.get("resolved_by") == user.uid and row.get("outcome") == data.outcome
            and row["status"] == "RESOLVED" and row["revision"] == data.revision + 1):
        return row
    current_incident(row, data)
    check(row.get("acknowledged_by"), "Acknowledge the report first", 409)
    if row["urgent"]:
        check(user.uid != (row.get("escalated_by") or row["acknowledged_by"]),
              "Another reviewer must close an urgent incident")
        check(not video or video["status"] not in {"PUBLISHED", "SCHEDULED", "APPROVED"},
              "Contain the lesson before closing this report", 409)
    removed = not video or video["status"] == "REMOVED"
    check(removed == (data.outcome == "REMOVED"), "Outcome must match the lesson status", 409)
    db.audit(user.uid, "report.resolve", uid)
    return db.put("reports", {**row, "status": "RESOLVED", "resolved_by": user.uid,
                              "resolved_at": now(), "outcome": data.outcome, "revision": data.revision + 1})


@router.post("/admin/reports/{uid}/{action}")
def triage(uid: str, action: Literal["acknowledge", "escalate"], data: IncidentUpdate, user: User, db: DB):
    row, video = incident(db, user, uid)
    current_incident(row, data)
    stamp = now()
    if action == "escalate":
        check(not row["urgent"], "Already urgent", 409)
        row.update(urgent=True, escalated_at=stamp, escalated_by=user.uid)
        if video and video["status"] not in {"REMOVED", "REJECTED", "QUARANTINED"}:
            db.put("videos", {**video, "status":"QUARANTINED", "reason":"Safety review required"})
            db.audit(user.uid, "safety.hold", video["id"])
        db.audit(user.uid, "report.escalate", uid)
    else:
        check(not row.get("acknowledged_by"), "Already acknowledged", 409)
    if not row.get("acknowledged_by"):
        row.update(acknowledged_by=user.uid, acknowledged_at=stamp)
        db.audit(user.uid, "report.acknowledge", uid)
    return db.put("reports", {**row, "revision":data.revision + 1})


@router.post("/admin/videos/{uid}/schedule")
def schedule_video(uid: str, data: Schedule, request: Request, user: User, db: DB):
    check(user.admin)
    return urls(request, schedule(db, user, db.get("videos", uid, True), data), private=True)


def publish(db, user, row):
    check(not settings(db)["stop_publishing"], "Publishing is paused", 409)
    check(approved_review(row), "Independent review of this version required", 409)
    allowed = allowed_catalog(db)
    check(row["category"] in allowed["categories"] and row["language"] in allowed["languages"],
          "Category or language inactive", 409)
    db.audit(user.uid, "video.publish", row["id"])
    return db.put("videos", {**row, "status":"PUBLISHED", "published_at":now()})


def moderate(uid, request, user, db, action, data):
    check(user.reviewer)
    row = db.get("videos", uid, True)
    status = row["status"]
    check(status != "REMOVED", "Video removed", 409)
    if action == "publish":
        check(user.admin)
        check(status == "APPROVED", "Approval required", 409)
        current_review(row, data.review_id)
        check(not urgent_hold(db, uid), "Safety review required", 409)
        check(source_allowed(db, row), "Current creator and lesson approval required", 409)
        return urls(request, publish(db, user, row), private=True)
    if action == "approve":
        check(user.uid != row["creator_id"], "Independent human review required")
        check(status == "HUMAN_REVIEW" and (row.get("asset_key") or row.get("bundled")),
              "Complete automated review first", 409)
        current_review(row, data.review_id)
        if not row.get("bundled") and not row.get("automation_source"):
            creator = db.get("creators", row["creator_id"])
            check(approved_creator(db, creator), "Creator approval required", 409)
            row["creator_epoch"] = creator["creator_epoch"]
        check(not urgent_hold(db, uid),
              "Resolve open safety incidents before approval", 409)
        row.update(approved_by=user.uid, approved_at=now(), approved_review_id=data.review_id)
    if action == "remove":
        check(user.admin)
    states = {"approve":"APPROVED", "reject":"REJECTED", "quarantine":"QUARANTINED", "remove":"REMOVED"}
    row.update(status=states[action], reason=reason(action, data))
    db.put("moderation_logs", {"actor":user.uid,"video_id":uid,"status":row["status"], "review_id":row.get("review_id"),
                               "reason":row["reason"],"created_at":now()})
    db.audit(user.uid, "video."+action, uid)
    return urls(request, db.put("videos", row), private=True)


@router.post("/admin/videos/{uid}/approve")
def approve(uid: str, request: Request, user: User, db: DB, data: VideoDecision = VideoDecision()):
    return moderate(uid, request, user, db, "approve", data)


@router.post("/admin/videos/{uid}/reject")
def reject(uid: str, request: Request, user: User, db: DB, data: Decision):
    return moderate(uid, request, user, db, "reject", data)


@router.post("/admin/videos/{uid}/{action}")
def change(uid: str, action: Literal["publish","quarantine","remove"], request: Request, user: User, db: DB,
           data: VideoDecision = VideoDecision()):
    return moderate(uid, request, user, db, action, data)


def automation(user, db):
    user.require()
    check(user.admin or user.automation)
    check(settings(db)["automation_enabled"], "Automation disabled")


@router.post("/automation/jobs")
def job(data: Job, request: Request, user: User, db: DB):
    automation(user, db)
    uid = intended_id(db, request, user.uid, data)
    if existing := db.get("automation_jobs", uid):
        return existing
    db.audit(user.uid, "job.create", uid)
    return db.put("automation_jobs", {**data.model_dump(), "created_at": now(),
                                      "status":"QUEUED", "owner":user.uid}, uid)


@router.get("/automation/jobs/{uid}")
def job_status(uid: str, user: User, db: DB):
    automation(user, db)
    return db.get("automation_jobs", uid, True)


@router.post("/automation/jobs/{uid}/status")
def job_update(uid: str, data: JobStatus, user: User, db: DB):
    automation(user, db)
    row = db.get("automation_jobs", uid, True)
    if row["status"] == "SUBMITTED":
        check(data.status == "SUBMITTED" and row["video_id"] == data.video_id, "Job already submitted", 409)
        return row
    if data.status == "SUBMITTED":
        check(data.video_id, "Video required", 422)
        video = db.get("videos", data.video_id, True)
        check(video["creator_id"] == user.uid and video["status"] not in {"DRAFT","REJECTED","QUARANTINED","REMOVED"},
              "A submitted video is required", 409)
    db.audit(user.uid, "job."+data.status, uid)
    return db.put("automation_jobs", {**row, **data.model_dump(), "updated_at": now()})


@router.get("/automation/alerts")
def alerts(kind: Literal["safety","failure"], user: User, db: DB, page: Paging):
    check(user.admin or user.automation)
    if kind == "safety":
        records = [r for r in db.rows("reports", status="OPEN") if r["urgent"]]
    else:
        records = db.rows("automation_jobs", status="FAILED")
    return page(records, lambda item: {"id":item["id"]})


@router.post("/automation/publish-due", name="publish_due")
def publish_due(user: User, db: DB):
    automation(user, db)
    check(not settings(db)["stop_publishing"], "Publishing is paused", 409)
    due = [r for r in db.rows("videos", status="SCHEDULED") if r["scheduled_at"] <= now()]
    published = []
    sources = {}
    for row in sorted(due, key=lambda v: v["scheduled_at"]):
        if len(published) >= 100:
            break
        if (not approved_review(row) or row.get("scheduled_review_id") != row["review_id"]
                or not source_allowed(db, row, sources) or urgent_hold(db, row["id"])):
            continue
        publish(db, user, row)
        published.append(row["id"])
    return {"published":published, "remaining":len(due)-len(published)}


@router.get("/admin/videos/{uid}")
def review_video(uid: str, request: Request, user: User, db: DB):
    check(user.reviewer)
    return studio_video(db, request, db.get("videos", uid, True))


@router.get("/admin/stats/usage")
def usage(user: User, db: DB):
    check(user.admin)
    assets = db.rows("video_assets")
    return {"asset_bytes": sum(item["received"] for item in assets), "uploads": len(assets),
            "jobs": len(db.rows("automation_jobs")), "videos": len(db.rows("videos"))}
