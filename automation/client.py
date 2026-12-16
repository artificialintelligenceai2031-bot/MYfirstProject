"""Only the automation paths and creator upload sequence are reachable here."""
import hashlib
import os
from pathlib import Path
from urllib.parse import urlsplit

import requests
from google.auth.transport.requests import Request
from google.oauth2.id_token import fetch_id_token


class Pibzu:
    def __init__(self):
        origin = os.environ["PIBZU_PUBLIC_URL"].rstrip("/")
        if not origin.startswith("https://") or urlsplit(origin).path:
            raise ValueError("An HTTPS origin is required")
        self.origin = origin
        self.base = origin + "/api/v1"

    def call(self, path, body=None, key=None, *, chunk=None, content_range=None):
        method = "PUT" if chunk is not None else "POST" if body is not None else "GET"
        if not path.startswith("/") or ".." in path or "://" in path:
            raise ValueError("Invalid API path")
        headers = {"Authorization": "Bearer " + fetch_id_token(Request(), self.origin)}
        if key:
            headers["Idempotency-Key"] = hashlib.sha256(key.encode()).hexdigest()
        if chunk is not None:
            headers.update({"Content-Range": content_range, "Content-Type": "application/octet-stream"})
        result = requests.request(method, self.base + path, headers=headers, json=body,
                                  data=chunk, timeout=(10, 900), allow_redirects=False)
        if result.status_code >= 300:
            raise ValueError(f"Backend status {result.status_code}")
        return result.json()

    def upload(self, file: Path):
        size = file.stat().st_size
        record = self.call("/videos/upload-url", {"filename": file.name, "size": size})
        url = record["upload_url"]
        if not url.startswith(self.base + "/"):
            raise ValueError("Upload host mismatch")
        with file.open("rb") as stream:
            while block := stream.read(4 * 1024 * 1024):
                end = stream.tell()
                result = self.call(url[len(self.base):], chunk=block,
                                   content_range=f"bytes {end-len(block)}-{end-1}/{size}")
                if result["received"] != end or result["complete"] != (end == size):
                    raise ValueError("Incomplete upload")
        return record["upload_id"]
