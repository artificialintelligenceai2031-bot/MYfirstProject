"""Entry point shipped at the root of the extracted test kit."""
import os
from pathlib import Path
import shutil
import subprocess
import sys
import venv

root = Path(__file__).resolve().parent
if sys.version_info < (3, 11):
    raise SystemExit("Use Python 3.12 or newer.")
if not all(shutil.which(name) for name in ("node", "npm", "adb")):
    raise SystemExit("Install Node.js and Android Platform Tools. Add them to PATH.")
if os.getenv("GOOGLE_APPLICATION_CREDENTIALS") or os.getenv("K_SERVICE"):
    raise SystemExit("Use a local computer without cloud credentials.")
if input("Install local test tools and PIBZU USB Test on the USB phone? Type yes to proceed: ").strip() != "yes":
    raise SystemExit("Cancelled.")
local = root / ".tools"
env = local / "python"
venv.create(env, with_pip=True)
bin_dir = env / ("Scripts" if os.name == "nt" else "bin")
python = bin_dir / ("python.exe" if os.name == "nt" else "python")
subprocess.run([python, "-m", "pip", "install", "-r", root / "backend/requirements.txt", "tzdata"], check=True)
firebase = local / "node_modules/firebase-tools/lib/bin/firebase.js"
if not firebase.exists():
    subprocess.run([shutil.which("npm"), "install", "--ignore-scripts", "--no-audit", "--no-fund",
                    "--prefix", local, "firebase-tools@14.27.0"], check=True)
os.environ.update(PATH=str(bin_dir) + os.pathsep + os.environ["PATH"], CI="1",
                  FIREBASE_CLI_DISABLE_UPDATE_CHECK="1")
subprocess.run(["node", firebase, "emulators:exec", "--only", "auth", "--project", "demo-pibzu-usb",
                "python session.py"], cwd=root / "android-app/usb", check=True)
