#!/bin/bash
# CI only. Keep the synthetic configuration out of the downloadable debug APK.
set -eu
build=${GRADLE:-./gradlew}
if output=$("$build" :app:preReleaseBuild 2>&1); then
    echo "Unconfigured release unexpectedly accepted"
    exit 1
fi
grep -F 'Missing pibzu.* release properties' <<< "$output" || { echo "$output"; exit 1; }

fixture=(
    -Ppibzu.host=pibzu.test
    -Ppibzu.api=https://api.pibzu.test/
    -Ppibzu.webClientId=123-test.apps.googleusercontent.com
    -Ppibzu.firebaseAppId=1:123:android:abcd
    -Ppibzu.firebaseApiKey=fixture
    -Ppibzu.firebaseProject=pibzu-test
)
if output=$("$build" :app:verifyReleaseConfig "${fixture[@]}" -Ppibzu.policy=http://pibzu.test/privacy 2>&1); then
    echo "Insecure policy unexpectedly accepted"
    exit 1
fi
grep -F 'Invalid HTTPS URL for pibzu.policy' <<< "$output" || { echo "$output"; exit 1; }
"$build" testReleaseUnitTest :app:verifyReleaseBundle "${fixture[@]}" -Ppibzu.policy=https://pibzu.test/privacy
python3 test-upload.py
