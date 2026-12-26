# pibzu · Little Videos. Big Wonders.

Android-first animated learning platform in development. Start with [the project checkpoint](PROGRESS.md). Internal evaluation only. Public use by children requires independent content review, safety, privacy and release sign-off.

<img src="design-assets/mobile-feed.png" alt="Full-screen mobile web feed with Pibu on a Moon mission" width="292">

[Desktop browser layout](design-assets/viewer.png)

## Before enabling viewing or uploads

Follow the [country access and recovery guide](documentation/markets.md). Cloud viewing starts closed. Guest, family and creator access have separate approvals. Existing creators and their previously approved lessons need fresh review when migrating. Keep the local preview private.

Deploy both studios with the API. Older pending approvals and schedules need [fresh review](backend/MEDIA.md#review-versions-and-interrupted-processing) before release. Include [private video and caption files](database/README.md#include-private-media-in-an-offline-drill) in offline restore drills.

## Playback limits and incident response

Deploy the matching API, viewers and Admin Studio. Child media requests enforce synchronized time limits. Urgent reports require two reviewers to close. Follow the [safeguarding checks](documentation/safeguarding.md#respond-to-reports) before enabling public access.

## Local guest experience

Use Python 3.12, FFmpeg with ffprobe, and Node 24. From the repository root in two terminals:

```sh
cd backend
python3 -m venv .venv
. .venv/bin/activate
python -m pip install -r requirements.txt
python -m pytest -q
uvicorn main:app --port 8100 --no-access-log
```

```sh
cd web
npm ci
npm run dev
```

Open localhost port 3000. FastAPI serves interactive documentation at port 8100 under /docs. The viewer proxies /api to the local service. The development API initializes SQLite and six original English lessons from content/videos.json. Use a fresh database with PIBZU_TRUSTED_CATALOG=0 to exclude them. Docker disables import by default. The local seed is for evaluation only.

## Android

Install JDK 17, Android SDK 36 and build tools 35.0.0. Set ANDROID_HOME and run the following from android-app.

```sh
./gradlew testDebugUnitTest assembleDebug
./gradlew installDebug
```

Use the standard emulator with the API running on the host. The test APK is app/build/outputs/apk/debug/app-debug.apk. For a USB device use adb reverse tcp:8100 tcp:8100 and override -Ppibzu.debugApi=http://127.0.0.1:8100/ with an appropriate debug network policy. For release set pibzu.api to the HTTPS backend root and pibzu.host to the verified domain before running ./gradlew bundleRelease. Configure signing separately. Run `./gradlew :app:verifyReleaseConfig` to check the required properties listed below before building. Missing settings block release builds.

### Connected Android USB test for adults

Download the **PIBZU-USB-Test** artifact from a successful GitHub Actions run, extract it on a computer and follow [START.md](android-app/usb/START.md). This dedicated test APK connects to FastAPI over USB. The kit includes the API source and six lessons. The launcher uses Python, Node.js, adb and the official local Firebase Auth emulator. It never deploys a service. The APK by itself requires the companion server.

The separate `com.pibzu.app.usb` package runs on a test phone with a screen lock. It uses one synthetic family with an expiring fixture for adult and guardian verification. The tester grants consent in the app. Use invented data only. The normal API refuses to start with an Auth emulator configured. Standard Android and release builds retain Google sign-in and never compile the USB identity.

For a local integration check, install the backend requirements and firebase-tools 14.27.0, then run the following from `android-app/usb` with the Android build environment active.

```sh
firebase emulators:exec --only auth --project demo-pibzu-usb "python session.py --check"
python package.py
```

The output is `android-app/app/build/usb-kit`. The independent offline demo remains available for testing without a computer.

### Offline Android demo for adult testing

From android-app run `./build-demo.sh` with Python 3 and the Android build tools above. The script creates and checks `app/build/PIBZU-Demo.apk`. GitHub Actions also provides a PIBZU-Offline-Demo ZIP. Extract the APK and open it on Android 8 or newer. The separate demo app plays five bundled lessons without a backend. Explore topics, search the local catalog, try Daily Discovery and save lessons for the current session. Profile offers high contrast, reduced motion and subtitles. Test swiping, auto replay, captions and quizzes in airplane mode. This guest-only build has no internet permission, family accounts, parental controls or reporting. Use it for adult evaluation only.

## Family access for internal testing

Deploy matching API, Admin Studio, web and Android builds. The previous adult flag and 2026-01 consents no longer unlock child profiles. No countries are enabled by this change. An independent administrator must review the country entry and record a time-limited guardian decision before the parent can accept the current notice. Existing profile data stays in place. Use synthetic accounts only and follow the [family access procedure](documentation/safeguarding.md#operate-family-access).

## Authenticated areas

Create a dedicated Firebase test project with Google sign-in and register the clients, OAuth origins and Android signing fingerprints. Supply server credentials via Application Default Credentials outside Git. Set Gradle properties with the pibzu. prefix for webClientId, firebaseAppId, firebaseApiKey, firebaseProject and policy. For web set VITE_FIREBASE_API_KEY, VITE_FIREBASE_PROJECT_ID, VITE_FIREBASE_AUTH_DOMAIN and VITE_FIREBASE_APP_ID in web/.env.local. The production clients require actual credentials. Adult verification, role grants and guardian consent are separate steps. Use synthetic test accounts only.

Android releases use Firebase App Check with Play Integrity for signed-in API and same-origin media requests. Guest calls stay anonymous. Debug builds skip attestation unless you set `-Ppibzu.debugAppCheck=true`. See the [release checks](documentation/release.md) before enabling server enforcement.

For each of creator-portal and admin-portal, copy its .env.example to .env.local, configure Firebase and API access, then run npm ci and npm run dev there. Both use studio-ui. Reinstall both local package copies after changing the shared source and follow the [studio session checks](documentation/quality.md#studio-session-checks). See [media processing](backend/MEDIA.md) before attempting uploads.

## Resources

- [Architecture](documentation/architecture.md), [journeys](documentation/journeys.md), [quality checks](documentation/quality.md) and [release planning](documentation/release.md)
- [Draft policies](legal/README.md), [safeguarding](documentation/safeguarding.md) and [usability study plan](documentation/usability.md)
- infrastructure contains Terraform and automation contains n8n workflows and Python workers. Review IAM, moderation services, costs, and operator responsibilities before provisioning anything.
- content/source contains vector scene code and scripts. To regenerate locally install piper-tts 1.9.2 and numpy, run python voice.py with the path to the Piper en_US-ljspeech-medium ONNX model and adjacent JSON, then npm ci and npm run render in that directory. The narration model uses the [public domain LJ Speech dataset](https://keithito.com/LJ-Speech-Dataset/). The accompaniment is synthesized in voice.py.

See [Database access and local emulator tests](database/README.md) for Firestore setup, query limitations and recovery guidance.

See [API examples and Postman setup](api-docs/README.md) for the read-only guest checks and role-specific requests.

See the [private staging guide](infrastructure/README.md) and [interactive monthly cost planner](infrastructure/costs.html) before considering deployment.
