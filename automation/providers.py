"""Small, replaceable provider adapters. Only pass editorial catalogue content."""
import base64
import json
import os
import re
import time
from typing import Literal, Protocol

import google.auth
import requests
from google.auth.transport.requests import Request
from pydantic import BaseModel, ConfigDict, Field


class Plan(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    title: str = Field(min_length=1, max_length=120)
    description: str = Field(min_length=1, max_length=500)
    scene: str = Field(min_length=5, max_length=700)
    narration: str = Field(min_length=1, max_length=180, pattern=r"^[^<>\n\r]+$")


class Check(BaseModel):
    safe: Literal[True]
    accurate: Literal[True]
    matches_language: Literal[True]
    original: Literal[True]


class Writer(Protocol):
    def json(self, prompt: str) -> dict: ...


class Animator(Protocol):
    def video(self, scene: str) -> bytes: ...


class Speaker(Protocol):
    def voice(self, text: str, locale: str) -> bytes: ...


def post(url, headers, **fields):
    result = requests.post(url, headers=headers, timeout=(10, 180),
                           allow_redirects=False, **fields)
    result.raise_for_status()
    if result.is_redirect:
        raise ValueError("Unexpected redirect")
    return result


def google_auth():
    credentials, _ = google.auth.default(scopes=["https://www.googleapis.com/auth/cloud-platform"])
    credentials.refresh(Request())
    return {"Authorization": f"Bearer {credentials.token}"}


def vertex(path, payload):
    project = os.environ["GOOGLE_CLOUD_PROJECT"]
    region = os.getenv("VERTEX_REGION", "us-central1")
    if not re.fullmatch(r"[a-z]+-[a-z]+\d+", region):
        raise ValueError("Regional Vertex endpoint required")
    url = (f"https://{region}-aiplatform.googleapis.com/v1/projects/{project}"
           f"/locations/{region}/publishers/google/models/{path}")
    return post(url, google_auth(), json=payload).json()


def openai_auth():
    return {"Authorization": "Bearer " + os.environ["OPENAI_API_KEY"]}


class Gemini:
    def json(self, prompt):
        out = vertex(os.environ["GEMINI_MODEL"] + ":generateContent", {
            "contents": [{"role": "user", "parts": [{"text": prompt}]}],
            "generationConfig": {"responseMimeType": "application/json", "temperature": 0.2},
        })
        choice = out["candidates"][0]
        if choice["finishReason"] != "STOP":
            raise ValueError("Incomplete generation")
        return json.loads(choice["content"]["parts"][0]["text"])


class ChatGPT:
    def json(self, prompt):
        data = post("https://api.openai.com/v1/chat/completions", openai_auth(), json={
            "model": os.environ["OPENAI_MODEL"],
            "messages": [{"role": "user", "content": prompt}],
            "response_format": {"type": "json_object"},
        }).json()
        choice = data["choices"][0]
        if choice["finish_reason"] != "stop":
            raise ValueError("Incomplete generation")
        return json.loads(choice["message"]["content"])


class Veo:
    def video(self, scene):
        model = os.environ["VEO_MODEL"]
        result = vertex(model + ":predictLongRunning", {
            "instances": [{"prompt": scene}],
            "parameters": {"sampleCount": 1, "aspectRatio": "9:16",
                           "durationSeconds": 8, "personGeneration": "dont_allow",
                           "generateAudio": False},
        })
        for _ in range(72):
            time.sleep(10)
            operation = vertex(model + ":fetchPredictOperation", {"operationName": result["name"]})
            if operation.get("done"):
                return base64.b64decode(operation["response"]["videos"][0]["bytesBase64Encoded"], validate=True)
        raise TimeoutError("Video operation timed out")


class OpenAIVideo:
    def video(self, scene):
        url = "https://api.openai.com/v1/videos"
        headers = openai_auth()
        job = post(url, headers, files={name: (None, value) for name, value in {
            "prompt": scene, "model": os.environ["OPENAI_VIDEO_MODEL"],
            "seconds": "8", "size": "720x1280",
        }.items()}).json()
        for _ in range(72):
            time.sleep(10)
            endpoint = f"{url}/{job['id']}"
            result = requests.get(endpoint, headers=headers, timeout=30)
            result.raise_for_status()
            state = result.json()["status"]
            if state == "failed":
                raise ValueError("Video provider refused or failed")
            if state == "completed":
                video = requests.get(endpoint + "/content", headers=headers, timeout=90)
                video.raise_for_status()
                return video.content
        raise TimeoutError("Video operation timed out")


class GoogleTTS:
    def voice(self, text, locale):
        data = post("https://texttospeech.googleapis.com/v1/text:synthesize", google_auth(), json={
            "input": {"text": text}, "voice": {"languageCode": locale},
            "audioConfig": {"audioEncoding": "MP3"},
        }).json()
        return base64.b64decode(data["audioContent"], validate=True)


class ElevenLabs:
    def voice(self, text, locale):
        voice_id = os.environ["ELEVENLABS_VOICE_ID"]
        if not re.fullmatch(r"[a-zA-Z0-9_-]+", voice_id):
            raise ValueError("Invalid voice identifier")
        return post(f"https://api.elevenlabs.io/v1/text-to-speech/{voice_id}",
                    {"xi-api-key": os.environ["ELEVENLABS_API_KEY"]}, json={
                        "model_id": os.environ["ELEVENLABS_MODEL"],
                        "language_code": locale.split("-")[0], "text": text,
                    }).content


def thumbnail(scene):
    mode = os.getenv("THUMBNAIL", "frame")
    if mode == "frame":
        return None
    if mode == "imagen":
        result = vertex(os.environ["IMAGEN_MODEL"] + ":predict", {
            "instances": [{"prompt": scene}],
            "parameters": {"sampleCount": 1, "aspectRatio": "9:16",
                           "personGeneration": "dont_allow"},
        })
        raw = result["predictions"][0]["bytesBase64Encoded"]
    elif mode == "openai":
        result = post("https://api.openai.com/v1/images/generations", openai_auth(), json={
            "model": os.environ["OPENAI_IMAGE_MODEL"], "prompt": scene,
            "n": 1, "size": "1024x1536",
        }).json()
        raw = result["data"][0]["b64_json"]
    else:
        raise ValueError("Unknown thumbnail provider")
    return base64.b64decode(raw, validate=True)


RULES = ("Original gentle stylized animation for children. Depict only objects, plants or "
         "animals. Never portray people, brands, public figures or existing characters. "
         "No on-screen text, unsafe actions, private details, advertising or flashing lights. ")


def plan(brief: dict, writer: Writer, verifier: Writer) -> Plan:
    script = writer.json(RULES + (
        "Return one JSON object with exactly title, description, scene and narration strings. "
        "Describe the 8-second scene in English, including a clear movement. Title, description "
        "and a single short spoken sentence of up to 12 words must use the requested language. "
        "Use only the approved facts. Editorial brief follows as JSON data. "
    ) + json.dumps(brief))
    candidate = Plan.model_validate(script)
    result = verifier.json(RULES + (
        "Independently scrutinize this candidate against the brief, age and supplied facts. "
        "Reject unsupported claims and copyright risk. Return JSON with safe, accurate, "
        "matches_language, original booleans. Use false whenever uncertain. "
    ) + json.dumps({"brief": brief, "candidate": candidate.model_dump()}))
    Check.model_validate(result)
    return candidate


WRITERS = {"gemini": Gemini, "openai": ChatGPT}
ANIMATORS = {"veo": Veo, "openai": OpenAIVideo}
SPEAKERS = {"google": GoogleTTS, "elevenlabs": ElevenLabs}
