"""Operator-only, retryable completion of a single pending account deletion."""

import argparse
import os
import sys
from pathlib import Path

import firebase_admin
from firebase_admin import auth

import media
import storage


class Refused(Exception):
    """Precondition failed. The caller can correct this without losing the request."""


def _guard(db, uid, expected=None):
    request = db.get("deletion_requests", uid)
    if not request or request.get("status") != "PENDING" or not request.get("created_at"):
        raise Refused("No pending deletion for this UID.")
    if expected and request["created_at"] != expected:
        raise Refused("The request changed. Review it again before continuing.")
    return request["created_at"]


def _plan(uid):
    if not storage.valid_id(uid) or len(uid) > 128 or uid == "pibzu":
        raise Refused("Invalid or reserved UID.")
    if os.getenv("PIBZU_FIRESTORE") != "1":
        if not Path(os.getenv("PIBZU_DB", "data/pibzu.sqlite")).is_file():
            raise Refused("Select the existing account database first.")
    with storage.unit() as db:
        request = _guard(db, uid)
        videos = db.rows("videos", creator_id=uid)
        if any(v["status"] != "REMOVED" or v.get("bundled") or v.get("automation_source") for v in videos):
            raise Refused("Unexpected active or reserved media. Stop and inspect the account.")
        assets = db.rows("video_assets", owner=uid)
        profiles = db.rows("child_profiles", owner=uid)
    print(f"Pending account has {len(videos)} videos, {len(assets)} uploads and {len(profiles)} profiles.")
    return request, videos, assets, profiles


def _firebase(project, uid):
    if not project or project != os.getenv("GOOGLE_CLOUD_PROJECT"):
        raise Refused("--project must match GOOGLE_CLOUD_PROJECT.")
    if os.getenv("PIBZU_FIRESTORE") == "1":
        if storage.firestore().project != project or not os.getenv("PIBZU_MEDIA_BUCKET"):
            raise Refused("Confirm the Firestore project and configure the private media bucket.")
    app = firebase_admin.initialize_app(options={"projectId": project}, name="account-deletion")
    try:
        auth.get_user(uid, app=app)
    except auth.UserNotFoundError:
        pass  # A previous attempt may have succeeded just before the last DB commit.
    return app


def _erase_rows(uid, request, table, **filters):
    # Bound transaction writes. A failed commit can be retried against the same request.
    while True:
        with storage.unit() as db:
            _guard(db, uid, request)
            rows = db.rows(table, **filters)[:200]
            for row in rows:
                if table == "child_profiles":
                    db.delete("screen_time", row["id"])
                db.delete(table, row["id"])
        if len(rows) < 200:
            return


def complete(uid, project=None, execute=False):
    request, videos, assets, profiles = _plan(uid)
    if not execute:
        print("Dry run. No objects, records or authentication accounts were deleted.")
        return
    app = _firebase(project, uid)
    try:
        # Keep the inventory until every object is gone. Missing objects are safe on retry.
        for video in videos:
            media.purge(video)
        for asset in assets:
            media.purge_upload(asset["id"])
        for table in ("reactions", "bookmarks", "comments"):
            for row in videos:
                _erase_rows(uid, request, table, video_id=row["id"])
            for profile in profiles:
                _erase_rows(uid, request, table, profile_id=profile["id"])
        for table in ("child_profiles", "video_assets", "automation_jobs", "request_keys"):
            _erase_rows(uid, request, table, owner=uid)
        _erase_rows(uid, request, "comments", author=uid)
        _erase_rows(uid, request, "videos", creator_id=uid)
        with storage.unit() as db:
            _guard(db, uid, request)
            for table in ("users", "parental_consents", "creators", "teachers"):
                db.delete(table, uid)
        try:
            auth.delete_user(uid, app=app)
        except auth.UserNotFoundError:
            pass
        with storage.unit() as db:
            _guard(db, uid, request)
            db.delete("deletion_requests", uid)
            db.audit("deletion-worker", "account.deleted", storage.key())
        print("Account deletion completed. Safety reports and audit records retain their own schedules.")
    finally:
        firebase_admin.delete_app(app)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--uid", required=True, help="One pending Firebase user ID")
    parser.add_argument("--project", help="Firebase project ID, required to execute")
    parser.add_argument("--execute", action="store_true", help="Permanently remove the requested account")
    args = parser.parse_args(argv)
    try:
        complete(args.uid, args.project, args.execute)
    except Refused as exc:
        print(f"Refused: {exc}", file=sys.stderr)
        return 2
    except Exception as exc:
        print(f"Stopped ({type(exc).__name__}). Recheck the pending request and retry.", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
