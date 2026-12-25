"""Generate the Postman v2.1 collection from the same API contract as Swagger."""
import argparse
import json
from pathlib import Path

from main import app

ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / "api-docs" / "Pibzu.postman_collection.json"
PUBLIC = {"healthz", "app-config", "feed", "search", "languages", "categories",
          "videos/{uid}", "media/{uid}/{filename}"}
PROFILE = {"bookmarks", "videos/{uid}/react", "videos/{uid}/bookmark",
           "videos/{uid}/comment", "videos/{uid}/comments"}
SCHEMA = "https://schema.getpostman.com/json/collection/v2.1.0/collection.json"

EXAMPLES = {
    "Profile": dict(nickname="Star", avatar="🐳", age_group="6-8", languages=["en"], topics=["Space"]),
    "Consent": dict(accepted=False),
    "GuardianReview": dict(verified=False),
    "ScreenTime": dict(day="2026-01-02", source="a"*32, elapsed_ms=15000),
    "SettingsUpdate": dict(profile_id="{{profileId}}", daily_minutes=30, timezone="UTC"),
    "Reaction": dict(reaction="Loved It!"),
    "Bookmark": dict(saved=True),
    "Comment": dict(text="Great Story!"),
    "Report": dict(reason="Please check this lesson.", urgent=False),
    "Creator": dict(name="Example Studio", country="IN", policy=True, copyright=True),
    "Upload": dict(filename="moon.mp4", size=(ROOT / "content/moon.mp4").stat().st_size),
    "Metadata": dict(upload_id="{{uploadId}}", title="Moonlight", description="Explore reflected light.",
                     category="Space", language="en", age_group="all", objective="Explain moonlight.",
                     ai_tool="AI-assisted vector animation", script_source="Original lesson",
                     music_rights="Original score", voice_rights="Synthesized narration",
                     evidence="content/source/animate.js", copyright=True, ai_generated=True),
    "Patch": dict(title="Moonlight and Earth"),
    "VideoDecision": dict(review_id="{{reviewId}}"),
    "Schedule": dict(review_id="{{reviewId}}", scheduled_at="{{scheduledAt}}"),
    "Config": dict(guest_limit=5),
    "Catalog": dict(name="Space", active=True),
    "IncidentUpdate": dict(revision=0),
    "IncidentResolution": dict(revision=1, outcome="REMOVED", confirmed=False),
    "Decision": dict(reason="Review test decision"),
    "Job": dict(topic="Space", language="en", objective="Explain moonlight.", age_group="all",
                kind="educational-video"),
    "JobStatus": dict(status="GENERATING"),
}


def group(path, method):
    if method == "GET" and path in PUBLIC:
        return "Guest reads"
    if path.startswith("admin/"):
        return "Administration"
    if path.startswith("automation/"):
        return "Automation"
    if path in PROFILE:
        return "Child profile"
    if path.endswith("/report"):
        return "Report"
    if path.startswith(("videos", "uploads", "creator")):
        return "Creator"
    return "Family"


def resource(path, folder):
    section = path.removeprefix("admin/").split("/")[0]
    if "uploads/" in path:
        return "uploadId"
    if section == "{collection}":
        return "entryId"
    if section in ("profiles", "creators", "reports", "comments", "users"):
        return section[:-1] + "Id"
    if folder == "Automation":
        return "jobId"
    return "videoId" if folder in ("Guest reads", "Report", "Child profile") else "draftId"


def make_item(route, method, op, action):
    path = route.removeprefix("/api/v1/").lstrip("/")
    folder = group(path, method)
    name = path.replace("{action}", action)
    endpoint = route.replace("{action}", action).replace("{uid}", "{{" + resource(path, folder) + "}}")
    endpoint = endpoint.replace("{filename}", "{{filename}}").replace("{collection}", "{{collection}}")
    query = []
    for param in op.get("parameters", []):
        if param["in"] != "query":
            continue
        key = param["name"]
        default = param["schema"].get("default")
        value = {"kind": "safety", "q": "moon"}.get(key, "" if default is None else str(default))
        query.append(dict(key=key, value=value, disabled=not param["required"] and key != "q"))
    suffix = "&".join(q["key"] + "=" + q["value"] for q in query if not q["disabled"])
    raw = "{{baseUrl}}" + endpoint + ("?" + suffix if suffix else "")
    url = dict(raw=raw, host=["{{baseUrl}}"], path=endpoint.strip("/").split("/"), query=query)
    headers = []
    req = dict(method=method, url=url, header=headers, description=op["summary"])
    if folder in ("Guest reads", "Report"):
        req["auth"] = {"type": "noauth"}
    else:
        token = "serviceToken" if folder == "Automation" else "firebaseToken"
        req["auth"] = dict(type="bearer", bearer=[dict(key="token", value="{{"+token+"}}", type="string")])
        if folder != "Automation":
            headers.append(dict(key="X-Firebase-AppCheck", value="{{appCheck}}", disabled=True))
    if folder == "Child profile" or path in PUBLIC or folder == "Report":
        if path not in {"healthz", "categories", "languages", "app-config"}:
            headers.append(dict(key="X-Profile-Id", value="{{profileId}}", disabled=folder != "Child profile"))
    if method == "POST" and path in {"profiles", "videos", "videos/upload-url", "automation/jobs",
                                      "videos/{uid}/comment", "videos/{uid}/report"}:
        headers.append(dict(key="Idempotency-Key", value="{{requestKey}}", disabled=True))
    if path == "uploads/{uid}":
        req["body"] = dict(mode="file", file=dict(src=None))
        headers.append(dict(key="Content-Type", value="video/mp4"))
        headers.append(dict(key="Content-Range", value="{{contentRange}}", disabled=True))
    elif method in ("POST", "PUT"):
        data = {}
        if "requestBody" in op:
            schema = op["requestBody"]["content"]["application/json"]["schema"]
            model = schema.get("$ref", "Patch").split("/")[-1]
            data = EXAMPLES["Decision" if action in {"quarantine","remove"} else model]
        headers.append(dict(key="Content-Type", value="application/json"))
        req["body"] = dict(mode="raw", raw=json.dumps(data, ensure_ascii=False, indent=2),
                           options=dict(raw=dict(language="json")))
    item = dict(name=method+" "+name, request=req)
    if folder == "Guest reads":
        tests = ["pm.test('Successful read', () => pm.response.to.have.status(200));"]
        if path in ("search", "feed", "languages", "categories"):
            tests.append("pm.test('List response', () => pm.expect(pm.response.json().items).to.be.an('array'));")
        if path == "app-config":
            tests.append("pm.test('English UI', () => pm.expect(pm.response.json().interface_language).to.equal('en'));")
        item["event"] = [dict(listen="test", script=dict(type="text/javascript", exec=tests))]
    else:
        # Fail closed if an operator accidentally runs the whole collection.
        item["event"] = [dict(listen="prerequest", script=dict(type="text/javascript", exec=[
            "if (pm.environment.get('allowStudioRequests') !== 'yes') { pm.execution.skipRequest(); }"
        ]))]
    return folder, item


def collection():
    groups = {}
    for route, methods in app.openapi()["paths"].items():
        for method, op in methods.items():
            actions = next((p["schema"]["enum"] for p in op.get("parameters", [])
                            if p["name"] == "action"), [""])
            for action in actions:
                folder, item = make_item(route, method.upper(), op, action)
                groups.setdefault(folder, []).append(item)
    values = dict(baseUrl="http://127.0.0.1:8100", videoId="moon", filename="moon.jpg",
                  collection="categories", entryId="Space", scheduledAt="2035-01-01T12:00:00Z",
                  draftId="", reviewId="", profileId="", creatorId="", userId="", commentId="", reportId="",
                  uploadId="", jobId="", contentRange="", requestKey="")
    return dict(info=dict(name="Pibzu API v1", schema=SCHEMA,
                          description="Run Guest reads only. See api-docs/README.md for isolated write tests."),
                variable=[dict(key=k, value=v, type="string") for k,v in values.items()],
                item=[dict(name=k, item=v) for k,v in groups.items()])


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    result = json.dumps(collection(), indent=2, ensure_ascii=False)+"\n"
    if args.check:
        if OUTPUT.read_text() != result:
            raise SystemExit("Regenerate with python backend/postman.py")
    else:
        OUTPUT.write_text(result)
