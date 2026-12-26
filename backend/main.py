import os
import time
from collections import OrderedDict, deque
from contextlib import asynccontextmanager

from fastapi import FastAPI, Query, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse

import admin
import creator
import family
import media
from access import DB, Paging, User, approved_apps, settings, viewing_market
from catalog import CONTENT, bundled_order, active_profile, allowed_catalog, eligible, initialize, require_visible, source_allowed, urgent_hold, urls
from storage import check


@asynccontextmanager
async def lifespan(app):
    # Emulator tokens are valid only in a deliberately isolated test process.
    if os.getenv("FIREBASE_AUTH_EMULATOR_HOST") and not getattr(app.state, "isolated_auth_test", False):
        raise RuntimeError("Firebase Auth emulator is unavailable on the normal API")
    if os.getenv("PIBZU_APP_CHECK", "0") not in ("0", "1"):
        raise ValueError("PIBZU_APP_CHECK must be 0 or 1")
    if os.getenv("PIBZU_APP_CHECK") == "1":
        approved_apps()
    initialize()
    yield


app = FastAPI(title="Pibzu", version="1.0.0", lifespan=lifespan)
prefix = "/api/v1"
origins = ",".join(f"http://{host}:{port}" for port in (3000,3001,3002) for host in ("localhost","127.0.0.1"))
app.add_middleware(CORSMiddleware, allow_origins=os.getenv("PIBZU_ORIGINS", origins).split(","),
                   allow_credentials=False, allow_methods=["GET","POST","PUT","DELETE","OPTIONS"],
                   allow_headers=["Authorization","X-Firebase-AppCheck","X-Profile-Id","Content-Type",
                                  "Content-Range","Range","Idempotency-Key"])
hits = OrderedDict()


@app.middleware("http")
async def controls(request: Request, call_next):
    host = request.client.host if request.client else "unknown"
    current = time.monotonic()
    cap = 1200 if request.method == "GET" or request.url.path.startswith(prefix+"/uploads/") else 120
    bucket = (host, cap)
    visits = hits.setdefault(bucket, deque())
    hits.move_to_end(bucket)
    if len(hits) > 8192:
        hits.popitem(last=False)
    while visits and visits[0] < current-60:
        visits.popleft()
    if len(visits) >= cap:
        return JSONResponse({"detail": "Please wait before trying again"}, 429, {"Retry-After":"60"})
    visits.append(current)
    if request.method in {"POST","PUT"} and not request.url.path.startswith(prefix+"/uploads/"):
        declared = request.headers.get("content-length")
        if declared is None or not declared.isdigit() or int(declared) > 262144:
            return JSONResponse({"detail":"A valid body length up to 256 KiB is required"},413)
    response = await call_next(request)
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["Cache-Control"] = "private, no-store"
    response.headers["Referrer-Policy"] = "no-referrer"
    return response


@app.exception_handler(RequestValidationError)
async def invalid(request, exc):
    return JSONResponse({"detail": [{"loc": e["loc"], "msg": e["msg"]} for e in exc.errors()]}, 422)


@app.get("/healthz")
def health():
    return {"status": "ok"}


@app.get(prefix+"/app-config")
def config(db: DB):
    return settings(db)


@app.get(prefix+"/categories")
def categories(db: DB, page: Paging):
    return page(db.rows("categories", active=True))


@app.get(prefix+"/languages")
def languages(db: DB, page: Paging):
    return page(db.rows("languages", active=True))


@app.get(prefix+"/feed")
@app.get(prefix+"/search")
def feed(request: Request, user: User, db: DB, page: Paging, q: str = Query("", max_length=120),
         category: str = "", topic: str = "", language: str = "", age_group: str = "", grade: int | None = None,
         after: str = Query("", max_length=160)):
    check(not settings(db)["maintenance"], "We'll be back soon", 503)
    profile = active_profile(db, request, user, required=False)
    allowed = allowed_catalog(db)
    saved = set()
    if profile:
        saved = {r["video_id"] for r in db.rows("bookmarks", profile_id=profile["id"])}
    videos = []
    sources = {}
    for row in db.rows("videos", status="PUBLISHED"):
        if not eligible(row, allowed, profile) or not source_allowed(db, row, sources):
            continue
        if (category or topic) and row["category"] != (category or topic):
            continue
        if grade and row.get("grade") != grade or language and row["language"] != language:
            continue
        if age_group and row["age_group"] not in ("all", age_group):
            continue
        if q and q.casefold().strip() not in " ".join(row.get(k) or "" for k in
             ("title","description","category","objective","subject","chapter")).casefold():
            continue
        videos.append(row)
    order = bundled_order()
    videos.sort(key=lambda v: order.get(v["id"], -1))
    if profile:
        videos.sort(key=lambda v: (v["language"] in profile["languages"], v["category"] in profile["topics"],
                                    v.get("grade") == profile.get("grade")), reverse=True)
    if after:
        # Only look up anchors in the current viewer's allowed results. If a
        # lesson vanished, restart and let the client discard already seen IDs.
        page.offset = next((i + 1 for i, row in enumerate(videos) if row["id"] == after), 0)
    result = page(videos, lambda row: urls(request, row, saved=row["id"] in saved))
    result["next_offset"] = page.offset + len(result["items"])
    return result


@app.get(prefix+"/videos/{uid}")
def video(uid: str, request: Request, user: User, db: DB):
    profile = active_profile(db, request, user, required=False)
    row = require_visible(db, uid, profile)
    return urls(request, row, saved=bool(profile and db.get("bookmarks", family.pair(profile, uid))))


@app.get(prefix+"/media/{uid}/{filename}")
def asset(uid: str, filename: str, request: Request, user: User, db: DB):
    row = db.get("videos", uid, True)
    check(row["status"] != "REMOVED", "Video unavailable", 404)
    reviews = request.query_params.getlist("review_id")
    check(not reviews or reviews == [row.get("review_id")], "Preview changed. Refresh the lesson.", 404)
    owner = bool(user.uid) and user.uid == row["creator_id"]
    if "X-Profile-Id" in request.headers:
        profile = active_profile(db, request, user)
        require_visible(db, uid, profile)
        family.check_playback(db, profile)
    elif owner and row["status"] in {"AI_REVIEW", "HUMAN_REVIEW", "APPROVED", "SCHEDULED"}:
        user.creator(db)
        # A rescan can change the workflow state before the incident is closed.
        check(not urgent_hold(db, uid), "Video unavailable", 404)
    elif user.reviewer and not owner:
        user.check_active(db)
    else:
        viewing_market(db, request, False)
        require_visible(db, uid)
    if row.get("bundled"):
        check(filename in (row.get("video_url"), row.get("thumbnail_url"), row.get("subtitle_url")),
              "Not found", 404)
        path = (CONTENT / filename).resolve()
        check(path.is_relative_to(CONTENT) and path.is_file(), "Not found", 404)
        return FileResponse(path)
    check(row.get("asset_key"), "Not found", 404)
    return media.serve(row, filename, request.headers.get("range"))


for module in (family, creator, admin):
    app.include_router(module.router, prefix=prefix)
