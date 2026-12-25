from datetime import datetime, timedelta, timezone
import json
import os
from pathlib import Path
from urllib.parse import urlencode

from fastapi import Request

from access import Principal, approved_creator, base_url, settings, viewing_market
from storage import check, unit

CONTENT = Path(__file__).resolve().parents[1] / "content"
def bundled_order():
    manifest = CONTENT / "videos.json"
    return {clip["id"]:i for i,clip in enumerate(json.loads(manifest.read_text()))} if manifest.exists() else {}

CATEGORIES = "AI Cartoons|Moral Stories|Fairy Tales|Panchatantra|Science|Mathematics|Space|Animals|Birds|Environment|History|Geography|General Knowledge|English|Languages|Robotics|Coding|Artificial Intelligence|Computers|Art and Craft|Music|Good Habits|Personal Hygiene|Emotional Learning|Life Skills|Road Safety|Internet Safety|Financial Literacy|Career Guidance|Puzzles|Creative Activities".split("|")
LANGUAGES = dict(zip("en hi gu mr ta te bn kn ml pa es fr de ar ja ko pt".split(),
                     "English Hindi Gujarati Marathi Tamil Telugu Bengali Kannada Malayalam Punjabi Spanish French German Arabic Japanese Korean Portuguese".split(), strict=True))
CURRICULUMS = "NCERT|CBSE|ICSE|Gujarat Board|Maharashtra Board|Other Indian State Boards|International Curricula|General Global Education".split("|")
DEFAULTS = {"categories": dict(zip(CATEGORIES, CATEGORIES)), "languages": LANGUAGES,
            "curriculums": dict(zip(CURRICULUMS, CURRICULUMS)), "country_settings": {}}
PUBLIC_KEYS = set("id title description category language duration_seconds objective quiz age_group creator_id creator_name grade status subject chapter curriculum difficulty".split())


def initialize():
    """Load original bundled clips only on local installations, or explicit operator approval."""
    manifest = CONTENT / "videos.json"
    include = os.getenv("PIBZU_TRUSTED_CATALOG", "0" if os.getenv("PIBZU_FIRESTORE") == "1" else "1")
    with unit() as db:
        if not db.get("app_settings", "initialized"):
            for table, values in DEFAULTS.items():
                for uid, name in values.items():
                    if not db.get(table, uid):
                        db.put(table, {"name": name, "active": True}, uid)
            db.put("app_settings", {"version": 1}, "initialized")
        if include == "1" and manifest.exists():
            for clip in json.loads(manifest.read_text()):
                if not db.get("videos", clip["id"]):
                    row = {"age_group": "all", "grade": None, "subtitle_url": None, "quiz": None,
                           **clip, "creator_id": "pibzu", "creator_name": "Pibzu", "status": "PUBLISHED",
                           "bundled": True, "created_at": "2026-01-01T00:00:00+00:00"}
                    db.put("videos", row)


def owned_profile(db, user: Principal, uid, write=False):
    user.parent(db, write)
    profile = db.get("child_profiles", uid, required=True)
    check(profile["owner"] == user.uid, "Profile unavailable", 404)
    return profile


def active_profile(db, request: Request, user, required=True, *, reporting=False):
    profiles = request.headers.getlist("X-Profile-Id")
    if not reporting:
        viewing_market(db, request, bool(profiles))
    if not profiles:
        check(not required, "Please choose a child profile", 422)
        return None
    check(len(profiles) == 1 and profiles[0].strip(), "Choose one profile", 422)
    return owned_profile(db, user, profiles[0])


def allowed_catalog(db):
    return {table: {r["id"] for r in db.rows(table, active=True)} for table in ("categories", "languages")}


def source_allowed(db, video, cache=None):
    if video.get("bundled") or video.get("automation_source"):
        return True
    uid = video["creator_id"]
    if cache is None:
        cache = {}
    if uid not in cache:
        creator = db.get("creators", uid)
        cache[uid] = creator["creator_epoch"] if approved_creator(db, creator) else None
    return bool(cache[uid] and video.get("creator_epoch") == cache[uid])


def stalled(row):
    if row.get("status") != "PROCESSING":
        return False
    try:
        started = datetime.fromisoformat(row["started_at"])
        return datetime.now(timezone.utc) - started >= timedelta(minutes=30)
    except (KeyError, ValueError, TypeError):
        return False


def current_review(row, review_id):
    check(review_id and review_id == row.get("review_id"),
          "This review has changed. Refresh and inspect the current lesson.", 409)


def approved_review(row):
    return bool(row.get("review_id") and row["review_id"] == row.get("approved_review_id")
                and row.get("approved_by") and row["approved_by"] != row["creator_id"]
                and (row.get("asset_key") or row.get("bundled")))


def studio_video(db, request, row, sources=None):
    result = urls(request, row, private=True)
    if row["status"] in {"APPROVED", "SCHEDULED", "PUBLISHED"}:
        result["approval_paused"] = not source_allowed(db, row, sources)
    if row["status"] in {"APPROVED", "SCHEDULED"} and not approved_review(row):
        result["approval_paused"] = True
    if row["status"] == "SCHEDULED" and row.get("scheduled_review_id") != row.get("review_id"):
        result["approval_paused"] = True
    if row["status"] == "PROCESSING":
        result["stalled"] = stalled(row)
    return result


def eligible(video, allowed, profile=None):
    if not video or video["status"] != "PUBLISHED":
        return False
    if video["language"] not in allowed["languages"] or video["category"] not in allowed["categories"]:
        return False
    if profile:
        prefs = profile["settings"]
        return (video["age_group"] in ("all", profile["age_group"])
                and video["category"] not in prefs["blocked_categories"]
                and video["creator_id"] not in prefs["blocked_creators"])
    return video["age_group"] == "all"


def urgent_hold(db, uid):
    return any(r["urgent"] and r["status"] == "OPEN" for r in db.rows("reports", video_id=uid))


def require_visible(db, uid, profile=None):
    check(not settings(db)["maintenance"], "We'll be back soon", 503)
    row = db.get("videos", uid)
    check(row and row["status"] == "PUBLISHED", "Video unavailable", 404)
    # Periodic player checks and HLS segments only need this video's two labels.
    allowed = {}
    for table, label in (("languages", row["language"]), ("categories", row["category"])):
        entry = db.get(table, label)
        allowed[table] = {label} if entry and entry.get("active") is True else set()
    check(eligible(row, allowed, profile) and source_allowed(db, row), "Video unavailable", 404)
    return row


def urls(request, row, private=False, saved=False):
    if private:
        result = {k: v for k, v in row.items() if k not in {"asset_key", "process_id"}}
    else:
        result = {k: v for k, v in row.items() if k in PUBLIC_KEYS}
        result["saved"] = saved
    prefix = base_url(request) + "/media/" + row["id"] + "/"
    if row.get("bundled"):
        for k in ("video_url", "thumbnail_url", "subtitle_url"):
            result[k] = prefix + row[k] if row.get(k) else None
    else:
        result.update(video_url=prefix+"video.mp4" if row.get("asset_key") else None,
                      hls_url=prefix+"index.m3u8" if row.get("asset_key") else None,
                      thumbnail_url=prefix+"thumb.jpg" if row.get("asset_key") else None,
                      subtitle_url=prefix+"subtitles.vtt" if row.get("subtitle_id") and row.get("asset_key") else None)
    if private and row.get("review_id"):
        for field in ("video_url", "thumbnail_url", "subtitle_url"):
            if result.get(field):
                result[field] += "?" + urlencode({"review_id":row["review_id"]})
    return result
