# Pibzu development checkpoint

The supplied usage screenshot showed 97% left in the five-hour window and 83% weekly at the start of the resumed session. No live usage monitor was available. Stopping at a tested checkpoint to conserve usage.

## Completed and verified

- Recovered the initial Android, FastAPI, web, studio, media, automation and infrastructure work. Published the source to main at 6c98d7c.
- Completed the responsive viewer styling. Verified the production web build and checked real local MP4 playback, a Moon quiz response and navigation to the whale lesson at phone width in Chromium.
- Built the Android debug APK. Four policy tests and two Robolectric Compose tests passed. The cloud computer has a read-only home directory. For the rerun, the test JVM used a writable user.home and Maven Central at repo.maven.apache.org via a temporary Gradle init script. No assertions were skipped.
- Backend pytest passed 19 tests with one TestClient deprecation warning. No live cloud resources or billed services were provisioned.

## Resume here

1. Fetch main and check GitHub Actions for the latest revision. Verify both Next.js studio builds and tests, including Firebase Google auth in an isolated test project. Review configuration and role assignment before using real accounts.
2. Follow README.md and test playback, five distinct guest videos, reporting, parental consent, time limits and profile switching on an emulator and a low-memory device. The APK has only been built locally. No physical-device test or release signing yet.
3. Exercise a private upload through the scanner, review, approval, HLS playback and emergency removal. Validate Firestore rules, indexes, audit coverage, deletion and backup/restore. Complete database documentation, Postman export, deployment and cost guidance. Validate automation against sandbox providers before enabling it.
4. Resolve cross-device restrictions, guardian verification, country controls, child safety review, licensing, accessibility and supervised usability checks before release. Review all policy drafts. The six bundled development lessons require human sign-off before any public use.

This is an initial development build. Google login, live moderation, cloud integration, store submission and public access have not been validated end to end. See documentation/quality.md and documentation/release.md.
