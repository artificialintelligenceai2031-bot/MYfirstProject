"""Keep shipped Postman requests in sync with paths, bodies and guest access."""
import json
import re
from urllib.parse import urlsplit

from fastapi.testclient import TestClient
import models

from main import app
from postman import OUTPUT, collection


def test_collection_covers_routes_and_validates_payloads():
    data = json.loads(OUTPUT.read_text())
    assert data == collection()
    variables = {v["key"]: v["value"] or "sample" for v in data["variable"]}
    covered = set()
    paths = app.openapi()["paths"]
    for group in data["item"]:
        for item in group["item"]:
            req = item["request"]
            url = re.sub(r"{{(\w+)}}", lambda m: variables[m[1]], req["url"]["raw"])
            path = urlsplit(url).path
            method = req["method"].lower()
            template = next(t for t, ops in paths.items() if method in ops and
                            re.fullmatch(re.sub(r"{\w+}", "[^/]+", t), path))
            covered.add((template, method))
            operation = paths[template][method]
            if "requestBody" in operation:
                schema = operation["requestBody"]["content"]["application/json"]["schema"]
                body = json.loads(re.sub(r"{{(\w+)}}", lambda m: variables[m[1]], req["body"]["raw"]))
                if "$ref" in schema:
                    getattr(models, schema["$ref"].split("/")[-1]).model_validate(body)
                else:
                    assert set(body) <= models.Metadata.model_fields.keys()
            if group["name"] != "Guest reads":
                assert "skipRequest" in item["event"][0]["script"]["exec"][0]
    assert covered == {(path, method) for path, ops in app.openapi()["paths"].items() for method in ops}


def test_public_examples_use_fresh_database(tmp_path, monkeypatch):
    monkeypatch.setenv("PIBZU_DB", str(tmp_path / "guest.sqlite"))
    monkeypatch.setenv("PIBZU_TRUSTED_CATALOG", "1")
    monkeypatch.delenv("PIBZU_FIRESTORE", raising=False)
    data = collection()
    variables = {v["key"]: v["value"] for v in data["variable"]}
    variables["baseUrl"] = ""
    guest = next(g for g in data["item"] if g["name"] == "Guest reads")
    with TestClient(app) as client:
        for item in guest["item"]:
            req = item["request"]
            assert req["method"] == "GET" and req["auth"]["type"] == "noauth"
            path = re.sub(r"{{(\w+)}}", lambda m: variables[m[1]], req["url"]["raw"])
            assert client.get(path).status_code == 200, path
