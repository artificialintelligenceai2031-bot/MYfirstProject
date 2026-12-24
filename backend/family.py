"""Adult-only management and child-scoped interactions."""
import hashlib
from datetime import datetime
from zoneinfo import ZoneInfo
import re
from typing import Literal

from fastapi import APIRouter, Request

from access import DB, FAMILY_NOTICE, Paging, User, approved_creator, family_access, intended_id, settings
from catalog import active_profile, allowed_catalog, eligible, owned_profile, require_visible, source_allowed, urls
from models import Bookmark, Comment, Consent, Profile, Reaction, Report, ScreenTime, Settings, SettingsUpdate
from storage import check, key, now

router = APIRouter()
CANNED = {"Great Story!", "I Loved This Video!", "Thank You!", "I Learned Something New!",
          "More Videos Like This, Please!", "That Was Fun!"}


@router.get("/me")
def me(user: User, db: DB):
    account = user.user(db)
    creator = db.get("creators", user.uid)
    roles = set(user.roles)
    access = family_access(db, account)
    if access["consent"]:
        roles.add("parent")
    if approved_creator(db, creator):
        roles.add("creator")
        if creator["teacher"]:
            roles.add("teacher")
    return {"uid": user.uid, "roles": sorted(roles), "adult_verified": account["adult_verified"],
            **access, "creator": creator}


@router.post("/consents")
def consent(data: Consent, user: User, db: DB):
    user.recent()
    account = user.user(db)
    if data.accepted:
        access = family_access(db, account)
        check(access["family_enabled"], "Guardian and country approval required")
        check(data.version == FAMILY_NOTICE and data.scope == access["consent_scope"],
              "Review the current family notice again", 409)
    elif account.get("guardian_grant"):
        # Invalidate delayed grants without blocking withdrawal after a policy change.
        db.put("users", {**account, "guardian_grant": key()})
    db.audit(user.uid, "consent.granted" if data.accepted else "consent.revoked", FAMILY_NOTICE)
    return db.put("parental_consents", {"accepted": data.accepted, "version": FAMILY_NOTICE,
                                        "scope": data.scope if data.accepted else None,
                                        "created_at": now()}, user.uid)


def profile_view(row):
    return {k: v for k, v in row.items() if k != "owner"}


@router.get("/profiles")
def profiles(user: User, db: DB, page: Paging):
    user.parent(db)
    return page(db.rows("child_profiles", owner=user.uid), profile_view)


@router.post("/profiles")
def new_profile(data: Profile, request: Request, user: User, db: DB):
    user.parent(db, write=True)
    uid = intended_id(db, request, user.uid, data)
    row = db.get("child_profiles", uid) or db.put("child_profiles", {
        **data.model_dump(), "owner": user.uid, "created_at": now(), "settings": Settings().model_dump()}, uid)
    return profile_view(row)


@router.get("/profiles/{uid}")
def get_profile(uid: str, user: User, db: DB):
    return profile_view(owned_profile(db, user, uid))


def local_clock(profile):
    return datetime.now(ZoneInfo(profile["settings"]["timezone"]))


def break_required(profile, clock, totals):
    settings = profile["settings"]
    start, end = settings["bedtime"], settings["wake_time"]
    current = clock.strftime("%H:%M")
    resting = (current >= start or current < end) if start > end else start <= current < end
    return resting or sum(totals.values()) >= settings["daily_minutes"] * 60_000


def check_playback(db, profile):
    clock = local_clock(profile)
    record = db.get("screen_time", profile["id"])
    totals = record["totals"] if record and record["day"] == clock.date().isoformat() else {}
    check(not break_required(profile, clock, totals), "Time for a break", 403)


@router.post("/profiles/{uid}/screen-time")
def sync_screen_time(uid: str, data: ScreenTime, user: User, db: DB):
    profile = owned_profile(db, user, uid)
    clock = local_clock(profile)
    day = clock.date().isoformat()
    # Return updated settings before asking a client in a different zone to retry.
    if data.day != day:
        return {"profile": profile_view(profile), "day": day, "own_ms": None, "other_ms": None}
    record = db.get("screen_time", uid)
    totals = record["totals"] if record and record["day"] == day else {}
    # The request transaction serializes updates. Retries and late reports cannot
    # double-count playback or decrease a device's contribution.
    if data.elapsed_ms > totals.get(data.source, 0):
        check(data.source in totals or len(totals) < 128, "Too many playback sources", 409)
        totals[data.source] = data.elapsed_ms
        db.put("screen_time", {"day": day, "totals": totals}, uid)
    elif record and record["day"] != day:
        db.delete("screen_time", uid)
    own = totals.get(data.source, 0)
    return {"profile": profile_view(profile), "day": day,
            "break_required": break_required(profile, clock, totals),
            "own_ms": own, "other_ms": sum(totals.values()) - own}


@router.put("/profiles/{uid}")
def update_profile(uid: str, data: Profile, user: User, db: DB):
    row = owned_profile(db, user, uid, write=True)
    return profile_view(db.put("child_profiles", {**row, **data.model_dump()}))


@router.put("/parent/settings")
def update_settings(data: SettingsUpdate, user: User, db: DB):
    row = owned_profile(db, user, data.profile_id, write=True)
    row["settings"].update(data.model_dump(exclude_unset=True, exclude={"profile_id"}))
    db.audit(user.uid, "settings.updated", row["id"])
    return profile_view(db.put("child_profiles", row))


def erase_profile(db, uid):
    for table in ("reactions", "bookmarks", "comments"):
        for row in db.rows(table, profile_id=uid):
            db.delete(table, row["id"])
    # Keep only a replay marker. The original fingerprint and profile ID
    # must not survive deletion or allow a delayed POST to recreate the child.
    for record in db.rows("request_keys", target=uid):
        db.put("request_keys", {"owner": record["owner"], "deleted": True,
                                "created_at": record["created_at"]}, record["id"])
    db.delete("screen_time", uid)
    db.delete("child_profiles", uid)


@router.delete("/profiles/{uid}")
def delete_profile(uid: str, user: User, db: DB):
    user.recent()
    user.user(db)
    check(db.get("child_profiles", uid, True)["owner"] == user.uid)
    erase_profile(db, uid)
    return {"deleted": True}


@router.post("/account/delete")
def delete_account(user: User, db: DB):
    user.recent()
    uid = user.uid
    if existing := db.get("deletion_requests", uid):
        return existing
    profiles = db.rows("child_profiles", owner=uid)
    for profile in profiles:
        erase_profile(db, profile["id"])
    for video in db.rows("videos", creator_id=uid):
        db.put("videos", {**video, "status": "REMOVED"})
    for comment in db.rows("comments", author=uid):
        db.delete("comments", comment["id"])
    for table in ("users", "parental_consents", "creators", "teachers"):
        db.delete(table, uid)
    pending = db.put("deletion_requests", {"created_at": now(), "status": "PENDING"}, uid)
    # Return the cleanup scope to this authenticated device only.
    return {**pending, "deleted_profile_ids": [p["id"] for p in profiles]}


def pair(profile, video_id):
    return hashlib.sha256((profile["id"] + ":" + video_id).encode()).hexdigest()


@router.post("/videos/{uid}/react")
def reaction(uid: str, data: Reaction, user: User, db: DB, request: Request):
    profile = active_profile(db, request, user)
    require_visible(db, uid, profile)
    db.put("reactions", {"profile_id": profile["id"], "video_id": uid,
                         **data.model_dump(), "created_at": now()}, pair(profile, uid))
    return data


@router.post("/videos/{uid}/bookmark")
def bookmark(uid: str, data: Bookmark, user: User, db: DB, request: Request):
    profile = active_profile(db, request, user)
    if data.saved:
        require_visible(db, uid, profile)
        db.put("bookmarks", {"profile_id": profile["id"], "video_id": uid,
                             "created_at": now()}, pair(profile, uid))
    else:
        db.delete("bookmarks", pair(profile, uid))
    return data


@router.get("/bookmarks")
def bookmarks(request: Request, user: User, db: DB, page: Paging):
    profile = active_profile(db, request, user)
    check(not settings(db)["maintenance"], "We'll be back soon", 503)
    allowed = allowed_catalog(db)
    videos = [db.get("videos", r["video_id"]) for r in db.rows("bookmarks", profile_id=profile["id"])]
    sources = {}
    return page([v for v in videos if eligible(v, allowed, profile) and source_allowed(db, v, sources)],
                lambda v: urls(request, v, saved=True))


def comments_allowed(db, uid, profile):
    require_visible(db, uid, profile)
    check(settings(db)["comments_enabled"], "Comments are off")
    if profile:
        check(profile["settings"]["comments"] and profile["age_group"] != "3-5", "Comments are off")


@router.post("/videos/{uid}/comment")
def comment(uid: str, data: Comment, request: Request, user: User, db: DB):
    profile = active_profile(db, request, user, required=False)
    user.adult(db)
    comments_allowed(db, uid, profile)
    canned = data.text in CANNED
    if profile:
        check(canned, "Choose a suggested comment", 422)
    else:
        user.recent()
        check(re.fullmatch(r"[a-zA-Z ,!'?\-]+", data.text) and not re.search(
            r"\b(meet|address|call|contact|follow|school|email|message|phone|visit|kill|hurt|dm|link|www|street|road)\b",
            data.text, re.I), "Please use a suggested comment", 422)
    comment_id = intended_id(db, request, user.uid, data)
    row = db.get("comments", comment_id) or db.put("comments", {"video_id": uid, "text": data.text,
        "author": user.uid, "profile_id": profile["id"] if profile else None,
        "status": "APPROVED" if canned else "PENDING", "created_at": now()}, comment_id)
    return {"id": row["id"], "status": row["status"]}


@router.get("/videos/{uid}/comments")
def comments(uid: str, request: Request, user: User, db: DB, page: Paging):
    profile = active_profile(db, request, user)
    comments_allowed(db, uid, profile)
    return page([r for r in db.rows("comments", video_id=uid) if r["status"] == "APPROVED"],
                lambda r: {"id": r["id"], "text": r["text"]})


@router.post("/videos/{uid}/report")
def report(uid: str, data: Report, request: Request, user: User, db: DB):
    profile = active_profile(db, request, user, required=False, reporting=True)
    report_id = intended_id(db, request, user.uid or "guest", data)
    # A retry after a lost response must neither reopen a case nor quarantine twice.
    if db.get("reports", report_id):
        return {"reported": True}
    row = require_visible(db, uid, profile)
    if data.urgent:
        db.put("videos", {**row, "status": "QUARANTINED", "reason": "Safety review required"})
        db.audit("report", "safety.hold", uid)
    db.put("reports", {**data.model_dump(), "video_id": uid, "status": "OPEN",
                       "revision": 0, "created_at": now()}, report_id)
    return {"reported": True}
