"""Authenticate with Google's verifiers. No login by client-provided role, email or user ID."""
import hashlib
import json
import os
import re
import threading
import time
from dataclasses import dataclass, field
from typing import Annotated

from fastapi import Depends, HTTPException, Query, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from models import Config
from storage import Unit, check, key, now, unit, valid_id

auth_scheme = HTTPBearer(auto_error=False)
firebase_lock = threading.Lock()


FAMILY_NOTICE = "family-2"


def viewing_market(db, request, child):
    """Only the restricted API load balancer may supply the viewer region in production."""
    countries = os.getenv("PIBZU_EDGE_COUNTRIES", "")
    cloud = os.getenv("K_SERVICE") or os.getenv("PIBZU_PUBLIC_URL") or (
        os.getenv("PIBZU_FIRESTORE") == "1" and not os.getenv("FIRESTORE_EMULATOR_HOST"))
    if not cloud and not countries:
        return  # Local development and isolated emulator.
    values = request.headers.getlist("X-Pibzu-Region")
    code = values[0] if len(values) == 1 else ""
    message = "Viewing unavailable in this region"
    check(re.fullmatch("[A-Z]{2}", code) and code not in {"XX", "ZZ"}
          and code in countries.split(","), message, 451)
    row = db.get("country_settings", code) or {}
    allowed = row.get("active") is True and row.get("family_epoch") if child else row.get("guest_enabled") is True
    check(allowed, message, 451)


def creator_market(db, country):
    market = db.get("country_settings", country) if country else None
    return market.get("creator_epoch") if market and market.get("creator_enabled") is True else None


def approved_creator(db, row):
    if not row or row.get("status") != "APPROVED":
        return False
    epoch = creator_market(db, row.get("country"))
    return bool(epoch and row.get("creator_epoch") == epoch)


def family_access(db, account):
    """Derive effective access from the current verification, market and notice."""
    grant = account.get("guardian_grant")
    country = account.get("guardian_country")
    verified = bool(account.get("adult_verified") and grant and country
                    and account.get("guardian_until", 0) > time.time())
    market = (db.get("country_settings", country) or {}) if verified else {}
    epoch = market.get("family_epoch") if market.get("active") is True else None
    scope = f"{grant}.{epoch}" if epoch else None
    record = db.get("parental_consents", account["id"]) or {}
    recorded = record.get("accepted") is True
    current = bool(scope and recorded and record.get("version") == FAMILY_NOTICE
                   and record.get("scope") == scope)
    return {"guardian_verified": verified, "family_enabled": bool(scope),
            "consent_version": FAMILY_NOTICE, "consent_scope": scope,
            "consent_recorded": recorded, "consent": current}


@dataclass
class Principal:
    uid: str = ""
    roles: set[str] = field(default_factory=set)
    verified_claim: bool = False
    auth_time: int = 0

    @property
    def admin(self):
        return bool(self.roles & {"admin", "super_admin"})

    @property
    def reviewer(self):
        return self.admin or "moderator" in self.roles

    @property
    def automation(self):
        return "automation" in self.roles

    def require(self):
        check(self.uid, "Please sign in", 401)
        return self.uid

    def recent(self):
        self.require()
        check(time.time() - self.auth_time < 300, "Please sign in with Google again", 401)

    def check_active(self, db):
        check(not db.get("deletion_requests", self.uid), "Account deletion pending")

    def user(self, db):
        self.require()
        check(not self.automation)
        self.check_active(db)
        row = db.get("users", self.uid)
        if row is None:
            row = db.put("users", {"created_at": now(), "adult_verified": False}, self.uid)
        if self.verified_claim and not row["adult_verified"]:
            row = db.put("users", {**row, "adult_verified": True})
        return row

    def adult(self, db):
        check(self.user(db)["adult_verified"], "Independent adult verification required")

    def parent(self, db, write=False):
        if write:
            self.recent()
        check(family_access(db, self.user(db))["consent"], "Current family approval required")

    def creator(self, db):
        self.require()
        if self.automation:
            check(settings(db)["automation_enabled"], "Automation disabled")
            return {"name": "Pibzu Studio"}
        self.adult(db)
        row = db.get("creators", self.uid)
        check(approved_creator(db, row), "Current creator and country approval required")
        return row


def approved_apps():
    ids = os.getenv("PIBZU_APP_CHECK_IDS", "").split(",")
    if not all(re.fullmatch(r"1:[0-9]+:(android|web):[0-9a-fA-F]+", value) for value in ids):
        raise ValueError("Configure PIBZU_APP_CHECK_IDS with approved Firebase application IDs")
    return frozenset(ids)


def identity(request: Request, credentials: HTTPAuthorizationCredentials | None = Depends(auth_scheme)):
    if not credentials:
        check("authorization" not in request.headers, "Bearer token required", 401)
        return Principal()
    check(len(request.headers.getlist("authorization")) == 1, "One bearer token required", 401)
    token = credentials.credentials
    email = os.getenv("PIBZU_AUTOMATION_EMAIL")
    audience = os.getenv("PIBZU_AUTOMATION_AUDIENCE")
    scheduler = os.getenv("PIBZU_SCHEDULER_EMAIL")
    if (email or scheduler) and audience:
        from google.auth.transport.requests import Request as GoogleRequest
        from google.oauth2.id_token import verify_oauth2_token
        try:
            claims = verify_oauth2_token(token, GoogleRequest(), audience=audience)
        except Exception:
            claims = {}
        if claims:
            # A verified Google OIDC token must match a configured service identity.
            subject = claims.get("sub")
            address = claims.get("email")
            check(address and address in (email, scheduler) and claims.get("email_verified") is True
                  and isinstance(subject, str) and subject.isascii() and subject.isdecimal()
                  and len(subject) <= 64, "Invalid service identity", 401)
            due = (request.method == "POST" and
                   request.scope["route"].name == "publish_due")
            if scheduler:
                check(scheduler != email, "Service identities must be distinct", 403)
                check((address == scheduler) == due, "Service action denied", 403)
            return Principal("service-" + subject, {"automation"})
    failure = "Unable to verify Google sign-in or application"
    proof = None
    if os.getenv("PIBZU_APP_CHECK") == "1":
        proofs = request.headers.getlist("X-Firebase-AppCheck")
        check(len(proofs) == 1 and proofs[0].strip(), failure, 401)
        proof = proofs[0]
    import firebase_admin
    from firebase_admin import app_check, auth
    try:
        with firebase_lock:
            try:
                firebase_admin.get_app()
            except ValueError:
                firebase_admin.initialize_app()
        claims = auth.verify_id_token(token, check_revoked=True)
        if proof is not None:
            attestation = app_check.verify_token(proof)
            if attestation.get("app_id") not in approved_apps():
                raise ValueError("Unapproved application")
    except Exception:
        raise HTTPException(401, failure) from None

    firebase = claims.get("firebase")
    check(isinstance(firebase, dict) and firebase.get("sign_in_provider") == "google.com"
          and claims.get("email_verified") is True, "Verified Google account required", 401)
    uid = claims.get("uid")
    auth_time = claims.get("auth_time")
    roles = claims.get("roles", [])
    check(valid_id(uid) and type(auth_time) is int and 0 <= auth_time <= time.time() + 60
          and isinstance(roles, list) and all(isinstance(role, str) for role in roles), failure, 401)
    return Principal(uid, set(roles) & {"admin", "super_admin", "moderator"},
                     claims.get("adult_verified") is True, auth_time)


def database():
    with unit() as db:
        yield db


DB = Annotated[Unit, Depends(database, scope="function")]
User = Annotated[Principal, Depends(identity)]


class Page:
    def __init__(self, offset: int = Query(0, ge=0), limit: int = Query(50, ge=1, le=100)):
        self.offset = offset
        self.limit = limit

    def __call__(self, items, transform=lambda x: x):
        return {"items": [transform(x) for x in items[self.offset:self.offset+self.limit]], "total": len(items)}


Paging = Annotated[Page, Depends()]


def settings(db):
    row = db.get("app_settings", "config")
    return {**Config().model_dump(), **{k: v for k, v in (row or {}).items() if k != "id"}}


def intended_id(db, request, uid, payload):
    """Bind a retried creation to the same ID, reject reuse with different input."""
    token = request.headers.get("Idempotency-Key")
    if not token:
        return key()
    check(len(token) <= 128, "Invalid idempotency key", 422)
    digest = hashlib.sha256(json.dumps([uid, request.url.path, token]).encode()).hexdigest()
    fingerprint = hashlib.sha256(payload.model_dump_json().encode()).hexdigest()
    record = db.get("request_keys", digest)
    if record:
        check(not record.get("deleted"), "Deleted resource. Start a new request.", 409)
        check(record["hash"] == fingerprint, "Idempotency key already used", 409)
        return record["target"]
    target = key()
    db.put("request_keys", {"owner": uid, "target": target, "hash": fingerprint, "created_at": now()}, digest)
    return target


def base_url(request):
    return (os.getenv("PIBZU_PUBLIC_URL") or str(request.base_url)).rstrip("/") + "/api/v1"
