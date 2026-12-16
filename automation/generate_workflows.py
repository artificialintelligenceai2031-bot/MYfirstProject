"""Rebuild portable inactive n8n workflows with no embedded credentials or code."""
import json
from pathlib import Path
from uuid import NAMESPACE_URL, uuid5

FLOWS = {
    "educational-video": ("Educational video generation", "run/education"),
    "moral-story": ("Moral story generation", "run/moral"),
    "science-video": ("Science video generation", "run/science"),
    "multilingual-video": ("Multilingual video generation", "run/multilingual"),
    "bulk-upload": ("Bulk video upload", "run/bulk"),
    "failed-job-retry": ("Failed job retry", "run/retry"),
    "approved-publishing": ("Approved scheduled publishing", "publish-due"),
    "safety-alert": ("Safety alert", "alerts/safety"),
    "failure-alert": ("Automation failure alert", "alerts/failure"),
}


def make(name, path):
    is_job = path.startswith("run/")
    first = "Editorial input" if is_job else "Every five minutes"
    entry = {
        "name": first, "position": [0, 0],
        "type": "n8n-nodes-base." + ("executeWorkflowTrigger" if is_job else "scheduleTrigger"),
        "typeVersion": 1.1 if is_job else 1.2,
        "parameters": ({"workflowInputs": {"values": [
            {"name": "entry", "type": "string"}, {"name": "revision", "type": "number"}]}}
            if is_job else {"rule": {"interval": [{"field": "minutes", "minutesInterval": 5}]}}),
    }
    request = {
        "name": name, "position": [320, 0], "type": "n8n-nodes-base.httpRequest", "typeVersion": 4.2,
        "parameters": {
            "method": "POST", "url": "http://pibzu-worker:8200/" + path,
            "authentication": "genericCredentialType", "genericAuthType": "httpHeaderAuth",
            "sendBody": True, "specifyBody": "json",
            "jsonBody": "={{ { entry: $json.entry, revision: $json.revision } }}" if is_job else "{}",
            "options": {"timeout": 2400000, "batching": {"batch": {"batchSize": 1, "batchInterval": 500}}},
        },
    }
    for node in [entry, request]:
        node["id"] = str(uuid5(NAMESPACE_URL, path + "/" + node["name"]))
    return {
        "name": "Pibzu • " + name, "active": False, "nodes": [entry, request],
        "connections": {first: {"main": [[{"node": name, "type": "main", "index": 0}]]}},
        "settings": {"executionOrder": "v1", "timezone": "UTC", "saveDataSuccessExecution": "none",
                     "saveDataErrorExecution": "none", "saveManualExecutions": False},
    }


if __name__ == "__main__":
    for filename, spec in FLOWS.items():
        (Path("workflows") / (filename + ".json")).write_text(json.dumps(make(*spec), indent=2) + "\n")
