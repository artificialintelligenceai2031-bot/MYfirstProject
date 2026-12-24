"""Opt-in integration tests against a local emulator with database/firestore.rules."""
import os

import httpx
import pytest

pytestmark = pytest.mark.skipif(
    os.getenv("PIBZU_TEST_FIRESTORE") != "1", reason="Requires local Firestore emulator"
)
ROOT = "http://127.0.0.1:8191/v1/projects/demo-pibzu/databases/(default)/documents"


@pytest.mark.parametrize("collection", [
    "videos", "child_profiles", "screen_time", "country_settings", "parental_consents", "users", "audit_logs", "users/parent/private",
])
def test_clients_cannot_read_or_mutate_documents(collection):
    with httpx.Client(base_url=ROOT + "/", trust_env=False) as client:
        record = collection + "/example"
        for response in (
            client.get(collection),
            client.get(record),
            client.patch(record, json={"fields": {"name": {"stringValue": "example"}}}),
            client.delete(record),
        ):
            assert response.status_code == 403, response.text
            assert response.json()["error"]["status"] == "PERMISSION_DENIED"
