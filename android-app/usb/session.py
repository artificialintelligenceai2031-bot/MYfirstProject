"""Run inside firebase emulators:exec. Expose only the disposable API over USB."""
from pathlib import Path
import os
import shutil
import socket
import subprocess
import sys
import time
import tempfile

import httpx

HERE = Path(__file__).resolve().parent
PORT = "tcp:8115"
PACKAGE = "com.pibzu.app.usb"


def run(*args, **kwargs):
    subprocess.run(args, check=True, **kwargs)


def check_server():
    with httpx.Client(base_url="http://127.0.0.1:8115", trust_env=False) as api:
        feed = api.get("/api/v1/feed").raise_for_status().json()
        if not feed["items"]:
            raise RuntimeError("No test lessons")
        for lesson in feed["items"]:
            for field in ("video_url", "subtitle_url", "thumbnail_url"):
                url = lesson[field]
                if not url.startswith("http://127.0.0.1:8115/api/v1/media/"):
                    raise RuntimeError("Unexpected media origin")
                response = api.get(url, headers={"Range": "bytes=0-3"})
                if response.status_code != 206 or len(response.content) != 4:
                    raise RuntimeError("Missing media")
        for route in ("/emulator/v1/projects/demo-pibzu-usb/accounts", "/identitytoolkit.googleapis.com/v1/accounts:delete"):
            if api.post(route, json={}).status_code != 404:
                raise RuntimeError("Unexpected emulator access")


def phone():
    adb = shutil.which("adb")
    if not adb:
        raise RuntimeError("Install Android Platform Tools and put adb on PATH")
    run(adb, "-d", "get-state")
    run(adb, "-d", "reverse", "--no-rebind", PORT, PORT)
    try:
        run(adb, "-d", "install", "-r", str(HERE.parents[1] / "PIBZU-USB.apk"))
        run(adb, "-d", "shell", "am", "start", "-n", PACKAGE + "/com.pibzu.app.MainActivity")
        input("Keep USB connected. Press Enter here to end the test and erase server data.\n")
    finally:
        subprocess.run([adb, "-d", "reverse", "--remove", PORT])


def main():
    if os.environ.get("FIREBASE_AUTH_EMULATOR_HOST") != "127.0.0.1:9099":
        raise RuntimeError("Start the dedicated local Auth emulator first")
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 8115))
    with tempfile.TemporaryDirectory(prefix="pibzu-usb-") as root:
        run_session(root)


def run_session(root):
    process = subprocess.Popen([sys.executable, "-B", str(HERE / "server.py")], env={**os.environ, "TMPDIR":root, "TEMP":root, "TMP":root})
    try:
        for _ in range(100):
            if process.poll() is not None:
                raise RuntimeError("Local test API stopped")
            try:
                if httpx.get("http://127.0.0.1:8115/healthz", trust_env=False).is_success:
                    break
            except httpx.ConnectError:
                pass
            time.sleep(.15)
        else:
            raise RuntimeError("Test server did not start")
        check_server()
        if sys.argv[1:] == ["--check"]:
            run("./gradlew", "-Ppibzu.usbTest=true", "testDebugUnitTest", "--tests", "*Usb*Test",
                "assembleDebug", cwd=HERE.parent)
        elif sys.argv[1:] == ["--verify-kit"]:
            print("API, lesson files and port isolation verified.")
        elif not sys.argv[1:]:
            phone()
        else:
            raise ValueError("Unexpected options")
    finally:
        process.terminate()
        process.wait(timeout=15)


if __name__ == "__main__":
    main()
