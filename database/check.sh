#!/usr/bin/env bash
# Run from the checkout with Python dependencies active and JDK 21 installed.
set -euo pipefail
cd "$(dirname "$0")/.."
work=$(mktemp -d)
pid=
cleanup() {
  if [[ -n "$pid" ]]; then
    kill "$pid" 2>/dev/null || true
    wait "$pid" 2>/dev/null || true
  fi
  rm -rf -- "$work"
}
trap cleanup EXIT

if curl --noproxy '*' --silent --max-time 2 http://127.0.0.1:8191/ >/dev/null; then
  echo 'Port 8191 is in use. Stop the other emulator before running this check.' >&2
  exit 1
fi
# Published by Google in channels/rapid/components-v520.0.0.json.
archive=google-cloud-sdk-cloud-firestore-emulator-20240913204132.tar.gz
sha=8b4dbc1cb4a0d1217f8283a3057d4ba704fcbe11ba7f2b12dc1c13edb87e2e22
if [[ -n "${FIRESTORE_ARCHIVE:-}" ]]; then
  cp "$FIRESTORE_ARCHIVE" "$work/$archive"
else
  curl --fail --silent --show-error --retry 2 \
    "https://dl.google.com/dl/cloudsdk/channels/rapid/components/$archive" -o "$work/$archive"
fi
echo "$sha  $work/$archive" | sha256sum --check -
tar -xzf "$work/$archive" -C "$work"
java -cp "$work/platform/cloud-firestore-emulator/cloud-firestore-emulator.jar" \
  com.google.cloud.datastore.emulator.firestore.CloudFirestore \
  --host 127.0.0.1 --port 8191 --project_id demo-pibzu \
  --rules database/firestore.rules >"$work/emulator.log" 2>&1 &
pid=$!
for i in {1..40}; do
  if ! kill -0 "$pid" 2>/dev/null; then break; fi
  if curl --noproxy '*' --silent --fail --max-time 1 http://127.0.0.1:8191/ >/dev/null; then
    cd backend
    PIBZU_TEST_FIRESTORE=1 python -m pytest -q tests/test_api.py tests/test_firestore_rules.py
    exit
  fi
  sleep 1
done
cat "$work/emulator.log" >&2
exit 1
