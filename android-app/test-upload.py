"""Exercise the AAB verifier on the CI fixture with a disposable test signer."""
from pathlib import Path
import hashlib
import os
import secrets
import shutil
import subprocess
import tempfile
import zipfile


def check_upload():
    bundle = Path("app/build/outputs/bundle/release/app-release.aab")
    with tempfile.TemporaryDirectory() as folder:
        tmp = Path(folder)
        store = tmp / "fixture.p12"
        signed = tmp / "fixture.aab"
        env = dict(os.environ, PIBZU_TEST_PASSWORD=secrets.token_hex(24))
        options = ["-keystore", store, "-storepass:env", "PIBZU_TEST_PASSWORD"]
        subprocess.run(["keytool", "-genkeypair", *options, "-alias", "ci", "-keyalg", "RSA",
                        "-keysize", "2048", "-validity", "2", "-dname", "CN=PIBZU CI fixture"],
                       env=env, check=True)
        cert = subprocess.check_output(["keytool", "-exportcert", *options, "-alias", "ci"], env=env)
        fingerprint = hashlib.sha256(cert).hexdigest()
        subprocess.run(["jarsigner", *options, "-signedjar", signed, bundle, "ci"], env=env, check=True)
        subprocess.run(["javac", "-d", tmp, "VerifyUpload.java"], check=True)
        verify = ["java", "-cp", tmp, "VerifyUpload", bundle]
        subprocess.run([*verify, signed, fingerprint], check=True)

        def reject(candidate, pin, reason):
            result = subprocess.run([*verify, candidate, pin], capture_output=True, text=True)
            if result.returncode == 0 or reason not in result.stderr:
                raise RuntimeError("Expected rejection for " + reason)

        reject(bundle, fingerprint, "Missing or multiple signers")
        reject(signed, "0" * 64, "Unapproved upload certificate")
        changed = tmp / "changed.aab"
        shutil.copyfile(signed, changed)
        with zipfile.ZipFile(changed, "a") as archive:
            archive.writestr("base/assets/extra", b"unexpected")
        reject(changed, fingerprint, "Bundle files changed")


if __name__ == "__main__":
    check_upload()
