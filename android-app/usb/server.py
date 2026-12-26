"""USB-only synthetic test fixture. Never import into a deployed application."""
import json
import os
from pathlib import Path
import sys
import tempfile
import time
from urllib.parse import urlencode

import httpx
import uvicorn
from fastapi import Request, Response

PROJECT = "demo-pibzu-usb"
AUTH = "127.0.0.1:9099"
LOGIN = "/identitytoolkit.googleapis.com/v1/accounts:signInWithIdp"
IDENTITY = {"sub": "pibzu-usb-parent", "email": "parent@example.invalid", "email_verified": True}


def configure(directory):
    if os.getenv("K_SERVICE") or os.getenv("GOOGLE_APPLICATION_CREDENTIALS"):
        raise RuntimeError("Use a workstation without cloud credentials.")
    for name in list(os.environ):
        if name.startswith(("PIBZU_", "FIREBASE_", "GOOGLE_")):
            del os.environ[name]
    os.environ.update(GOOGLE_CLOUD_PROJECT=PROJECT, FIREBASE_AUTH_EMULATOR_HOST=AUTH,
                      PIBZU_DB=str(directory / "usb.sqlite"), PIBZU_MEDIA_DIR=str(directory / "media"),
                      PIBZU_TRUSTED_CATALOG="1", NO_PROXY="127.0.0.1,localhost", no_proxy="127.0.0.1,localhost")


def prepare():
    import firebase_admin
    from firebase_admin import auth
    from storage import key, unit

    firebase_admin.initialize_app(options={"projectId": PROJECT})
    with httpx.Client(base_url="http://" + AUTH, trust_env=False) as client:
        response = client.post(LOGIN, params={"key": PROJECT}, json={
            "requestUri": "http://localhost", "returnSecureToken": True,
            "postBody": urlencode({"providerId": "google.com", "id_token": json.dumps(IDENTITY)})})
        claims = auth.verify_id_token(response.raise_for_status().json()["idToken"], check_revoked=True)
    if claims.get("email") != IDENTITY["email"] or claims["firebase"]["sign_in_provider"] != "google.com":
        raise RuntimeError("Unexpected test identity")
    # Only populate disposable local fixtures. Consent must still be granted in the app.
    with unit() as db:
        db.put("country_settings", {"name": "India", "active": True, "family_epoch": key()}, "IN")
        db.put("users", {"adult_verified": True, "guardian_country": "IN", "guardian_grant": key(),
                         "guardian_until": time.time() + 86400}, claims["uid"])


def serve():
    sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "backend"))
    from main import app
    from starlette.middleware.trustedhost import TrustedHostMiddleware

    app.add_middleware(TrustedHostMiddleware, allowed_hosts=["127.0.0.1"])
    app.state.isolated_auth_test = True
    prepare()

    # Only relay SDK sign-in, lookup and refresh. Never forward the emulator's admin port.
    async def relay(request: Request):
        async with httpx.AsyncClient(trust_env=False) as client:
            result = await client.post("http://" + AUTH + request.url.path, params={"key": PROJECT},
                                       content=await request.body(),
                                       headers={"Content-Type": request.headers.get("content-type", "application/json")})
        return Response(result.content, result.status_code, media_type="application/json")

    for path in (LOGIN, "/identitytoolkit.googleapis.com/v1/accounts:lookup",
                 "/www.googleapis.com/identitytoolkit/v3/relyingparty/verifyAssertion",
                 "/www.googleapis.com/identitytoolkit/v3/relyingparty/getAccountInfo",
                 "/securetoken.googleapis.com/v1/token"):
        app.add_api_route(path, relay, methods=["POST"], include_in_schema=False)
    uvicorn.run(app, host="127.0.0.1", port=8115, access_log=False, proxy_headers=False)


if __name__ == "__main__":
    with tempfile.TemporaryDirectory(prefix="pibzu-usb-") as root:
        configure(Path(root))
        serve()
