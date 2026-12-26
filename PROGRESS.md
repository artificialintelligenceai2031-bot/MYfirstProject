# Pibzu development checkpoint

The supplied usage screenshot showed 97% left in the five-hour window and 83% weekly at the start of the resumed session. No live usage monitor was available. Stopping at a tested checkpoint to conserve usage.

## Completed and verified

- Recovered the initial Android, FastAPI, web, studio, media, automation and infrastructure work. Published the source to main at 6c98d7c.
- Completed the responsive viewer styling. Verified the production web build and checked real local MP4 playback, a Moon quiz response and navigation to the whale lesson at phone width in Chromium.
- Built the Android debug APK. Four policy tests and two Robolectric Compose tests passed. The cloud computer has a read-only home directory. For the rerun, the test JVM used a writable user.home and Maven Central at repo.maven.apache.org via a temporary Gradle init script. No assertions were skipped.
- Backend pytest passed 19 tests with one TestClient deprecation warning. No live cloud resources or billed services were provisioned.

## Studio and guest safety checkpoint

Live credit data was unavailable. No new paid services were configured.

- Fetched main. Fixed the missing Trivy release and Android SDK tool path in GitHub Actions at 58c8561. See [the verification run](https://github.com/artificialintelligenceai2031-bot/MYfirstProject/actions/runs/49771779716).
- Both Next.js production builds passed. Five Creator Studio tests and five new Admin Studio tests passed. The previous empty admin suite now checks admin roles, separation of review and publication, design allowlists and scheduling.
- Added two browser checks against a temporary API and SQLite catalog. Verified five guest plays, replay, shared link gating, urgent report removal and denial of the original media URL. Both passed twice consecutively with a phone viewport and Hindi browser locale. See [web setup](web/README.md).
- No Firebase studio project configuration was supplied. Real Google login and role grants remain untested. No Android emulator or physical device was available for this checkpoint.

## Firestore checkpoint

- Confirmed all seven jobs passed for 58c8561, including the Android build and [debug APK artifact](https://github.com/artificialintelligenceai2031-bot/MYfirstProject/actions/runs/49771779716/artifacts/16985751719). The artifact expires after seven days and targets the local emulator API.
- Reproduced and fixed a startup failure where an empty Firestore transaction selected the SQLite code path. Checked reads, queries and writes against Google's local emulator.
- Added deny-all client rules and a [repeatable database check](database/README.md) in CI. Default backend run passed 19 tests with five emulator-only cases skipped. The separate emulator run passed all 12 cases (seven API and five rules tests). No live resources were changed. Current credit balance was unavailable.

## API and mobile search checkpoint

- GitHub Actions passed for 40e8b82 and 8b11d33. No live credit reading or paid services were used.
- Kept the existing design and fixed the narrow Explore search field. Verified the search prompt, results and language filter in Chromium. All three browser tests and the web production build passed.
- Generated [Postman requests](api-docs/README.md) for all 53 operations. Newman ran eight public reads with 13 assertions and skipped all Family requests by default. The official schema download returned HTTP 403. Verified against FastAPI route definitions and request models instead. No authenticated requests were sent to live services.
- Backend pytest passed 21 tests with five opt-in emulator tests skipped in this run.

## Swipe playback checkpoint

- An intentional swipe to a different lesson now requests playback in either direction in the web and Android feeds. Mute carries over. Opening the feed and tapping Next retain their previous behavior. A restrictive browser may start playback muted.
- Web production build and all four Playwright cases passed. Chromium touch tests checked playback time, previous clip pause, both directions, retained mute and the guest gate. Android debug build and seven JVM tests passed including swipe decision tests. Native playback still needs physical-device verification. No paid services used.

## Private staging preparation

- The full GitHub workflow passed for 561ac8b. Live credit data was unavailable. No live infrastructure changes or paid services were initiated.
- Added a [private deployment guide](infrastructure/README.md), bootstrap example and interactive calculator. The calculator uses editable illustrative prices because official Google pricing pages returned HTTP 403. Verify current unit rates and measure real load before budgeting.
- Terraform validation and eight mock plans passed. Added rejection cases for a missing App Check gate, missing reviewer and private scheduler. The mobile planner test checks totals, rate changes and invalid inputs.

## Android App Check and release checks

- Verified GitHub Actions passed for 1ff5f8a. Added Play Integrity for signed-in Android release requests and optional debug attestation. Guest requests remain anonymous.
- Release builds check required properties, HTTPS endpoints, link host and ID formats. CI uses separate synthetic settings for the release bundle and keeps synthetic settings out of the debug APK.
- Local checks passed for nine debug tests, six release tests, debug APK assembly, both negative configuration cases and a synthetic release bundle. Live attestation remains unverified.

## Backend authentication checks

- The API rejects ambiguous bearer credentials, missing or duplicate required App Check headers, and malformed user claims with HTTP 401. Guest catalog access remains available.
- Added 13 route tests using simulated Firebase verifier results. The local backend suite passed 34 tests with five emulator-only skips. All 25 API and rules tests passed against the Firestore emulator, including those five.

## Scheduled publication permissions

- GitHub checks passed for 46e9d9c. Added a dedicated scheduler identity when scheduling is enabled. The worker retains the trigger only when the dedicated scheduler is absent. See infrastructure/README.md for the n8n configuration.
- Passed 41 local backend tests, 32 Firestore emulator tests including the five skipped locally, seven worker tests and eight Terraform mock plans. Google identity responses were simulated. No live cloud changes.

## Media access and emergency removal

- GitHub checks passed for 8502d8d. Restricted private creator previews and rejected empty or duplicate profile headers. After an urgent hold only independent reviewers can access processed media. Removal blocks new API requests for every role. Previously buffered bytes cannot be recalled.
- The generated clip test checks saved URLs for MP4, poster, captions, HLS playlists and segments before publication, after publication, with a parental block, under a safety hold and after removal. It uses a simulated scanner verdict.
- Passed 42 backend tests and 33 Firestore emulator tests, including the five emulator-only tests skipped in the first run. These suites overlap.

## Web profile controls during playback

- GitHub checks passed for 6f59f97. The web viewer refreshes the selected profile every 15 seconds while visible outside the parent area and on focus. Failed checks or an eight-second timeout stop playback. A changed profile resets the player and feed. GET /profiles/{uid} requires parental consent and ownership.
- Viewing time includes fractional seconds across clips. Totals remain browser-local. Cross-device limits, live Firebase accounts and physical Android playback require separate validation.
- Web build and nine Chromium tests passed, including simulated family sessions with local media. The backend passed 42 tests, with five emulator-only skips. The overlapping Firestore run passed 33 including those five.

## Android profile controls during playback

- GitHub checks passed for 8cb89ca. Android now verifies the selected child profile on entering a child screen, on resume and 15 seconds after each successful check. Profile changes reset the feed and player. Denied checks and eight-second timeouts close child content until retry or parent intervention.
- Twelve Android debug tests passed, including simulated consent loss, retry, timeout and lifecycle transitions. Debug APK assembly, APK signature verification and Android resource checks passed. The tests use a stand-in for playing content. Actual ExoPlayer interruption on a phone and Firebase sessions still need staging.

## Android screen-time accuracy

- GitHub checks passed for 320faa5. Android now measures elapsed playback with a monotonic clock and stores milliseconds per profile and local day. Pausing, buffering, switching clips and disposing the player close the current interval. Room upgrades existing second totals in place.
- All 16 debug tests passed, including 240 short plays, pauses, midnight splitting and an upgrade from a version 1 database. Debug assembly and signature verification passed. No attached device or installed emulator was available. Check real ExoPlayer callbacks on a phone before beta. Daily totals remain device-local.
- Keep public access disabled until all clients pass isolated Firebase tests, including Play-distributed Android builds.

## Replay and feed navigation

- Web and Android now loop the current lesson and use vertical swipes for navigation. Removed the feed step buttons and Android automatic advance setting. Initial playback now starts automatically on feed entry. Web also supports mouse dragging and focused play-button arrow keys.
- All ten browser tests and sixteen Android debug tests passed. Production web preview verified with a loop and swipes in both directions. Android APK built, physical playback remains unverified.

- Default playback verified in the port 3000 preview, including muted startup when sound is blocked. Eleven browser tests and sixteen Android debug tests passed. Android playback still needs a physical device.

## Android playback integration

- GitHub checks passed for b0b27ea. Android discards late players and suppresses playback when a quiz or menu opens during loading.
- All 19 debug tests passed. Three new Robolectric tests use Media3 players without a media source to verify play and release order on pager swipes, consent withdrawal, late loads and panel interruption. APK assembly and signature verification passed. Hardware decoding and live sign-in remain untested.

## Playback recovery

- GitHub checks passed for c35696f. Web playback now retries temporary failures after one and three seconds, restores the last known position, and offers manual retry. Profile downloads are cancelled on disposal and explicit access denials skip automatic retries. Native browser media errors may omit HTTP status. Android Media3 retries temporary load errors with the same delays and respects non-retryable errors.
- The web build, 15 browser tests, Android debug assembly and 21 Android tests passed. Simulated a mid-clip error in the private preview and observed playback resume near six seconds. Physical device and real network testing remain pending.
- Next independent task is validating playback and caption recovery for adaptive HLS streams under interrupted segment delivery.

## Adaptive playback and caption recovery on the web

- GitHub Actions passed for 5bdc646. Fixed relative HLS manifest loading and capped automatic quality selection to the player size. MP4 fallback restores the last playback position. Explicit HLS access denials stop automatic fallback.
- Captions load on demand with a ten-second request timeout and up to two retries after one and three seconds. Video retries retain the caption choice within the current lesson. Leaving the lesson cancels pending caption work.
- Production web build and all 17 Chromium tests passed. Local FFmpeg fixtures exercised two HLS quality levels, a segment HTTP 503, MP4 fallback and active captions. Separate tests covered a caption HTTP 503 and video restart. Browser tests use simulated failures and stubbed family login.
- Estimated readiness is 66% complete and 34% remaining. This is a planning estimate. Next, verify Android Media3 quality switching and caption recovery under network loss, then test sustained bandwidth drops and reconnection on physical devices. No paid services were enabled.

## Android adaptive playback and caption recovery

- GitHub Actions passed for 4ccd2e4. Android applies caption and quality preferences before preparation and on settings changes. Data saver respects lower configured limits. Temporary segment HTTP failures can select an alternate rendition. Explicit denials and removals stop automatic quality fallback.
- Manual retry goes through the existing access checks and rebuilds the lesson with its WebVTT track at the saved playback position. Added Media3 tests for quality fallback, caption retry limits and restoring the media item and settings.
- Local debug APK assembly, signature verification, 11 plain JVM tests, Android resource checks and all six caption checks passed. All test sources compiled. The local proxy blocked Robolectric's native runtime download, so check the Android job on GitHub for the full suite.
- Estimated readiness is 67% complete and 33% remaining. Next, validate actual HLS switching, timed caption display and network reconnection on an Android device. Simulated failures and player configuration tests do not verify decoding. No paid services activated.

## Offline phone evaluation

- All seven GitHub jobs passed for c7ae35a. Added a separate debug-only PIBZU Demo for adult evaluation on Android 8 or later. Five local guest lessons reuse the vertical feed, captions, mute, quizzes and replay. This package cannot connect to the internet or use accounts, parental profiles, reporting or online moderation. Never use it as a child deployment.
- Built locally and verified APK signature, separate package ID, absence of internet permission and all 15 bundled media files against the originals. The regular debug and release builds keep their server-backed behavior. CI uploads the demo separately for seven days.
- Readiness remains an estimated 67% complete and 33% remaining. Test installation, offline playback, caption timing, both swipe directions and quiz interruption on a real phone. Streaming interruptions still require a connected test build.

## Web playback after access changes

- GitHub Actions passed for 02ffc6a. Reproduced a denied HLS segment failing to stop promptly on a two-quality stream. The player now pauses and stops automatic quality changes, MP4 fallback and pending caption retries on HTTP 401, 403, 404 or 410, even when HLS treats the failure as recoverable. An explicit retry starts a fresh request.
- Avoided redundant caption downloads from immediately discarded player mounts. The web production build and all 21 local Chromium tests passed, including temporary network recovery, four access and removal cases, parental restrictions, swipe navigation and replay. Added the browser suite to the existing GitHub web job.
- Planning estimate remains 67% complete and 33% remaining. These checks use simulated HTTP responses. Physical Android verification and real end-to-end moderation and consent testing are still pending. No paid services were activated.

## Independent incident review and emergency removal

- GitHub checks passed for 42798b1. Fixed two reproduced gaps. Creators with moderation privileges could resolve reports on their own videos, and a rescan could restore private creator access during an urgent hold. Resolution now requires another reviewer and retries avoid duplicate audit entries. Administrators handle retained reports after video metadata deletion.
- Exercised a resumable upload, signed in-process reviewer requests and verdicts, failed and successful scans, human review, publication, profile blocking, urgent quarantine, rescan and final removal. Checked access to MP4, captions, thumbnails, HLS playlists and segments. Tests used real FFmpeg, simulated identities, scanner and model responses, and temporary storage. No paid services activated.
- Local backend suite passed 43 tests with five emulator-only skips. The separate Firestore emulator suite passed all 34 API and rules checks. Both runs reported a TestClient deprecation warning.
- Planning estimate is 68% complete and 32% remaining. Verify the real scanner and moderation provider in isolated staging before any public use. Physical-device evaluation, real identity checks and release sign-off remain pending.

## Full-screen portrait feed

- Replaced the framed Android player in both builds with an edge-to-edge pager. Portrait playback fills the display with a centered crop. Landscape keeps the whole picture. Gradients, white branding, compact overlay controls, a quiz button and an inset-aware caption layer keep the lesson in focus. Connected navigation overlays the video. Autoplay, loop, guest gating and parental checks remain in place.
- Updated the mobile browser feed and added a screenshot to the README. The production web build and all 22 Chromium checks passed, including full viewport coverage and control access at 320×568, 390×844 and 430×932. Verified the offline APK signature, package ID, network restriction and five sets of lesson files. No paid services used.
- Readiness remains an estimated 68% complete and 32% remaining. Check the APK on physical phones for cropping, captions, camera cutouts, gesture navigation and rotation. The screenshot shows the web viewer. The offline app is for adult evaluation only.

## First frame during swipes

- All GitHub checks passed for 01a3e01. Kept the approved full-screen layout. Android now carries the adjacent lesson’s artwork into playback until Media3 renders the first frame. Old player callbacks are ignored. The browser keeps a matching cover through startup and uses the first frame callback or the loaded data event on older browsers. Loading indicators wait 300 ms on both platforms.
- Verified the offline APK signature, permissions and media, compiled Android tests and built the production web viewer. The 22 existing Chromium cases passed. The new delayed-video test passed after correcting its input to simulate an upward swipe. Added an Android timing check for short waits and page changes.
- Readiness remains an estimated 68% complete and 32% remaining. Check actual frame transitions and memory use during rapid swipes on a physical phone. No paid services enabled.

## Deletion and shared-device privacy

- GitHub checks passed for 9b8159a. Replaying a deleted profile's original creation key now returns HTTP 409. Pending account deletion keeps its original timestamp and blocks staff access to moderation, rescans and private previews.
- The first deletion receipt scopes Android and web screen-time cleanup to the deleted family. Other accounts retain their limits. Android ignores late playback samples for erased profiles. The receipt's profile IDs are omitted from the pending record. See documentation/safeguarding.md for interrupted responses and other devices.
- Passed 47 backend tests with five emulator-only skips, plus 38 Firestore emulator checks. The web production build, targeted Chromium deletion test, Android debug assembly and Android test compilation passed. The Python suite reported a TestClient deprecation warning. Used synthetic accounts and temporary storage. No live accounts were deleted or paid services activated.
- Planning estimate is 69% complete and 31% remaining. Verify real Firebase revocation, external erasure and backup restoration in isolated staging. Physical-device and cross-device checks remain pending.

## Local recovery checkpoint

- Added a read-only SQLite snapshot comparison and recovery instructions in database/README.md. The drill restores temporary backups and checks every stored record against an independent reference without logging family data.
- Synthetic API tests rejected stale copies after withdrawal of consent, profile deletion, quarantine, video removal and a pending account deletion. Fresh copies matched. Missing, corrupt, empty, identical-path and malformed inputs failed closed.
- Local backend suite passed 49 tests with five Firestore emulator skips and one TestClient deprecation warning. No live data or paid resources used. The estimate remains 69% complete and 31% remaining until staging can validate recovery across Firestore, identity and media.

## Web child session checkpoint

- The viewer waits for profile verification on entry. Hiding the tab cancels pending checks. Returning to the tab or leaving the parent area keeps child content hidden until a fresh check succeeds. A denial or eight-second timeout removes playback. A successful check with unchanged settings preserves the paused player.
- Production web build passed. All 27 Chromium tests passed, including delayed verification, withdrawal with a quiz open, timeout after parent access, full-screen scrolling, adaptive playback and caption recovery. The tests used simulated account responses and local media.
- Estimate remains 69% complete and 31% remaining. Follow documentation/safeguarding.md for a two-device staging check. Foreground sessions still poll every 15 seconds and daily totals are device-local.

## Shared daily viewing limit checkpoint

- Android and web now exchange cumulative local milliseconds at the existing child verification interval. The API authenticates ownership and consent, checks the configured calendar day, and returns the total from other sources. Retries and out-of-order updates cannot add the same interval twice. Profile and account erasure remove the server record. No video identifiers are sent with time reports.
- Updated the Postman collection, parent notices, privacy drafts and staging procedure. Use the matching backend and clients together. Verify notice versioning and authorization before enabling this with real families.
- Passed 51 backend tests and 41 Firestore emulator checks, the web production build, 28 Chromium tests and a focused repeat with 30 seconds each from two sources. Local Android debug assembly and test compilation passed. The Maven mirror returned HTTP 403 for Robolectric's native runtime during local test execution. Check the Android job on GitHub.
- Planning estimate is 70% complete and 30% remaining. Validate two physical devices, simultaneous playback, late or missing final reports, clock changes and offline recovery. The shared limit is approximate between reports. Review the last retained day for inactive profiles and measure database costs before rollout.

## Final viewing interval checkpoint

- Android attempts a final cumulative report when leaving a resumed child session. The web player counts the last partial second before tab suspension and sends a keepalive request on hide, page exit or entry into parent controls. Final responses cannot grant access or replace newer restrictions.
- Web build and all 12 Chromium parent tests passed, including duplicate lifecycle events, a failed send followed by same-day recovery and entry into parent controls. Android debug assembly and unit test compilation passed locally. The Android lifecycle test checks that leaving the resumed state triggers one exit callback.
- Estimate remains 70% complete and 30% remaining. Test forced termination, concurrent playback and poor connectivity on two physical devices. A final upload is best effort. The next successful same-day check from that device recovers its stored total.

## Recovery of acknowledged viewing time

- The API now returns the highest accepted daily total for the reporting source separately from other devices. Android and web restore a stale counter while keeping newer local playback. A delayed browser response cannot recreate a deleted counter or overwrite a different daily source.
- A Chromium drill with the real local API, temporary SQLite and synthetic identity combined 35 seconds and 25 seconds from two browser contexts. Reopening the first source with two seconds restored its acknowledged 35 seconds and kept playback paused at the shared one-minute limit.
- Passed 51 backend tests, 41 Firestore emulator checks, 13 Chromium parent tests, the production web build, Android debug assembly and unit test compilation. Updated the API reference. The estimate remains 70% complete and 30% remaining.
- Recovery requires a same-day server record. Time lost before local persistence or a successful report cannot be recovered from the server. Test physical Android force-stop, concurrent playback and real sign-in before release.

## Emergency removal during buffered playback

- Online Android and web players recheck the current lesson about every 15 seconds. They stop on denial, a network error or an eight-second timeout. The offline demo remains disconnected. Single-lesson API checks now read the selected language and category directly to avoid scanning both collections on every check and media segment.
- A two-tab Chromium test confirmed that an urgent report in one tab stops playback in the other and clears its buffered frames. A stalled check requires manual retry. The local private upload drill exercised FFmpeg, review, approval, publication, HLS segment access, urgent hold and removal with synthetic identities and simulated scanner and model responses.
- Passed 52 backend tests, 42 Firestore emulator checks, all 32 Chromium tests, web production build, Android debug assembly and Android unit test compilation. No live provider or paid service was enabled.
- Planning estimate is 71% complete and 29% remaining. Verify actual scanner and model integration, cloud media delivery, physical Android playback and time to stop under network loss before release. Polling cannot recall delivered frames immediately. Measure the additional reads under load.

## Family access API checkpoint

- Separated adult status from a time-limited guardian decision by an independent administrator. Family profiles require a currently enabled country, current verification and the family-2 notice accepted for that approval. Revocation, withdrawal and reopening a country invalidate stale grants.
- Passed 57 backend tests with six emulator-only skips. The tests cover missing and expired approvals, stale submissions, country closure, withdrawal, media access and guest isolation. The service records verification decisions only. Human verification remains external.

## Guardian review and family clients checkpoint

- Admin Studio now records and revokes time-limited guardian decisions after external review. Country entries default to closed for new family markets. Six studio tests and the production build passed.
- The Android and web parent dashboards distinguish guardian review, country availability and notice renewal. Consent is tied to the review the parent saw. Android debug assembly and test compilation passed, including checks for an unsupported notice or missing scope.

## Family access and consent recovery checkpoint

- Confirmed that blocked families can withdraw earlier permission and request erasure. A country closure blocks child routes while preserving family records. Renaming an enabled country retains approval. Reopening it, repeating verification or withdrawing consent invalidates older submissions.
- Passed 59 backend tests with eight emulator-only skips, 51 Firestore emulator tests with one SQLite-only skip, six Admin Studio tests and all 36 Chromium viewer tests. The web and studio production builds, Android debug assembly and Android test compilation passed. The private preview on port 3000 returned the six development lessons. No real markets or paid services were enabled.
- Planning estimate is **75% complete and 25% remaining**. This is a judgment based on the added guardian review workflow, family country enforcement, versioned consent renewal and recovery controls. It is not an independent audit or permission to launch. No external verifier, live Google identity, real family data or physical phone was used.
- Roll out the API and clients together. Old adult-only approvals and 2026-01 consent no longer unlock existing child profiles. See documentation/safeguarding.md for independent review and migration. No countries are open by default. Keep public distribution disabled until launch reviews are complete.

## Guest and creator enforcement checkpoint

- Added independent guest and creator approvals alongside family controls. Cloud viewer requests require a configured region. Reports and family withdrawal remain available. Closing a creator country hides its lessons and pauses scheduled releases. Reopening requires fresh creator and lesson decisions.
- The first API run passed 62 tests with eight emulator-only skips, including direct media links, independent viewer permissions and creator reapproval. No country has been enabled.

## Viewer and studio controls checkpoint

- Added separate country switches in Admin Studio, paused creator access with a reapproval path, and a regional denial screen with retry and parent access. The API edge template rejects caller-supplied region headers and requires an explicitly reviewed country list.
- All 10 mock Terraform plans and seven Admin Studio tests passed. The initial Android debug build and web build passed. The phone-width Chromium test verified that a blocked guest can still open settings and can retry playback when access returns. Live routing is still unverified.

## Release access and recovery checkpoint

- Added visible holds in both studios and excluded held releases from creator publication counts. Verified that a new individual lesson review restores only that item. HTTP 451 now stops adaptive streaming without switching quality or falling back to MP4. Documented migration, rollback and live staging checks in [country access and recovery](documentation/markets.md).
- Local verification included 62 API tests, 54 Firestore emulator cases, seven Admin Studio tests, five Creator Studio tests, 37 browser checks and a separate denied-stream test. The web and studio builds, Android debug assembly, unit test compilation, caption checks and 10 mock infrastructure plans passed. The refreshed private preview returned six lessons on port 3000.
- **80% complete and 20% remaining** is the current planning estimate. The increase reflects guest viewing restrictions, creator eligibility, enforcement on publication and media, recovery controls and client testing. There is no independent launch assessment. No paid service, live deployment or country activation was performed.

## Automation integration follow-up

- GitHub Actions exposed an outdated feed assumption in the automation test on ece5f5e. The integration fixture now exercises both a missing region and a permitted guest in its temporary SQLite database. It verifies that a submitted lesson remains absent from the feed and unavailable by direct link. All seven automation tests passed locally. Production controls are unchanged.

## Studio session protection checkpoint

- Both studios request fresh Google claims and check the account on entry, on return, on refresh and every minute while visible. Hidden tabs pause previews. A successful return to the same privilege level preserves the form. A role change resets the panel. A different identity, unauthorized response or failed account check closes private content and cancels outstanding client requests.
- Five Chromium tests against the shared studio and a simulated identity provider passed. They cover recovery, role removal, a rejected upload, a delayed response, identity mismatch and cleanup of a real local video preview. Eleven server identity tests passed with mocked verification. No external Firebase project was configured.
- Unsaved work can be lost when access changes or verification times out. Confirm outstanding operations on the server before retrying. The shared package version changed to prevent reuse of cached earlier code.

## Studio build verification

- Seven Admin Studio tests and six Creator Studio tests passed. Both production builds contain the new session checks. Verified a canceled session cannot send a queued write while credentials are pending. The loopback preview on port 3000 returned the six bundled lessons.
- Planning estimate is **81% complete and 19% remaining** after the studio safeguards and regression coverage. Live Google sign-in, revocation propagation, device testing and public launch approvals remain outstanding. No paid services or live deployments were activated.

## Server-enforced playback breaks

- Added the profile time zone and the synchronized daily total to the checks on every child-profile media request. Web and Android also honor the server break decision on sync. Reporting, parent controls and time synchronization remain available. Guest mode has its own limits.
- Four focused API cases and a phone-width Chromium test passed. Coverage includes byte ranges, HLS variants and segments, captions, exact rest boundaries, two reporting devices and a new local day. Previously delivered bytes and unreported time still depend on the client.

## Incident containment and recovery

- Open reports now prioritize urgent unacknowledged cases before pagination. Staff can acknowledge and escalate a routine case. Escalation holds the lesson in the same database transaction. An independent second reviewer must close urgent cases with a confirmed outcome. Stale revisions are rejected. Case closure leaves the lesson offline until the normal review and release steps succeed.
- A retried report with the same request key cannot quarantine an already reviewed lesson a second time. The API suite passed 65 tests with eight emulator-only skips. Android debug assembly and test compilation passed. Updated Postman examples for the new decision contract.

## Staff response controls

- Added an Admin Studio case timeline, receipt and escalation controls, lesson status, independent reviewer prompts and status-specific closure actions. Escalation is internal. External notification remains a staff responsibility.
- Eight Admin Studio tests and its production build passed. Firestore emulator checks passed 57 cases with one SQLite-only skip.

## Safety report delivery and recovery

- Web and connected Android clients retry a transient delivery failure once with the same request ID. A permission denial does not trigger a retry. The Android feed drops the reported player on confirmed urgent delivery. The separate offline demo cannot submit reports.
- Passed 24 Chromium guest and family tests and six studio browser tests using simulated sign-in. The lost-response case exercised the real local report endpoint. Confirmed the reviewer handoff and reviewed the two-person escalation rule. The web build and Android debug build and test compilation passed. The private port 3000 preview returned six development lessons.
- **85% complete and 15% remaining** is a planning estimate based on server-side playback enforcement, incident containment, independent review and report recovery. Production sign-off still depends on external checks. No live identity provider, real moderation provider, physical phone or public deployment was used. No paid service was enabled.

## Feed continuation checkpoint

- The API now accepts the final lesson ID of the preceding page as an optional anchor. It applies current visibility and family filters first. A missing or withdrawn anchor restarts the eligible result set. Android tracks the server position separately from any shared lesson and drops duplicate IDs.
- The backend suite passed 66 tests with eight emulator-only skips, including removal before and at the page boundary. Android debug assembly and test compilation passed. Updated the Postman collection.

## Continuous mobile scrolling

- Web viewers fetch the next page of lesson metadata near the end of the list. A slow swipe waits for the page, repeated gestures share one request and leaving the feed cancels the pending navigation. A failed page can be retried with a new swipe. Shared links and overlapping pages no longer inflate the feed offset. Guest limits are checked before opening a late result.
- The production web build and 14 targeted Chromium tests passed, including four new page-boundary cases. The private preview on port 3000 returned the correct continuation from the local catalog. Full-screen playback, automatic replay and swipe controls remain in place.
- **86% complete and 14% remaining** is the revised development estimate for the tested feed changes. The API still evaluates the eligible catalog before slicing pages. Measure database reads and long-session memory on representative catalogs and physical phones before launch. No paid services were enabled.

## Release safety and interrupted processing

- Each completed scan issues a fresh review ID. The API checks the version on staff previews of videos, posters and captions and on approval, scheduling and immediate publication. Due releases skip stale and held lessons while processing valid siblings.
- An independent administrator can retry a processing job after 30 minutes. Late workers discard their own output if superseded. Local API tests covered stale forms, held schedules, recovery permissions and competing workers.

## Studio review controls

- The two studios send the inspected review ID with release actions. A new scan resets the administrator checklist even when the workflow status stays the same. Older pending reviews require quarantine and a fresh scan.
- Seven Chromium studio tests passed, including a mid-review refresh and confirmation that the outgoing approval uses the new ID. Nine admin permission and policy tests passed.

## Media recovery and family privacy

- Added paired, read-only media checks to the local SQLite recovery drill. Tests exercised equal-size corruption, missing files on both sides, wrong upload sizes, broken playlists, links, partial uploads and real FFmpeg output. The deletion worker now removes residual screen-time data in the same transaction as each remaining child profile. Tests protected another family's records and verified dry-run behavior.
- Local checks passed with 69 backend tests and 8 skips, 60 Firestore emulator tests and 1 skip, 15 portal tests, both production studio builds and 7 Chromium studio tests. The private port 3000 preview returned six lessons and partial MP4 content. No paid service was activated.
- **90% complete and 10% remaining** is a development planning estimate based on the release controls, processing recovery, restore checks and privacy cleanup. It is not a launch certification. Device, live infrastructure, independent child-safety and store release checks remain open.

## USB testing build and local authentication

- Added a separate Android debug application ID and source set for an adult-only USB test family. The standard Google sign-in flow stays in the normal debug and release builds. The USB client uses a synthetic Google profile with the local Firebase Auth emulator. It still requires device unlock, current consent, a verified fixture and active settings.
- Built the signed debug APK locally. The Android Retrofit integration test passed against a running FastAPI server and Auth emulator, including token refresh, consent withdrawal, bookmarks, blocked categories, captions and screen-time enforcement. This is a JVM test with synthetic data. Physical Android and production Google login remain open.

## Connected Android test kit

- Packaged the USB APK with the FastAPI source, six development lessons and a computer launcher. The launcher installs the separate test package, forwards only port 8115 to loopback and removes the mapping on normal exit. The web preview remains private on 3000. The normal API blocks accidental use of the Auth emulator.
- Two connected tests passed locally. Robolectric exercised the Android Firebase SDK for sign-in, reauthentication and sign-out. Retrofit exercised the live local family and media endpoints. The signed test APK passed package and permission checks. The extracted server served MP4, poster and subtitle ranges for all six lessons. The backend passed 70 tests with 8 emulator-only skips, and the normal Android debug tests and build passed.
- **95% development complete and 5% remaining** is a planning estimate for implementation through the connected test kit. USB installation on physical hardware, live Google sign-in, App Check, external verification, production infrastructure, independent safety review and release gates remain unverified. The kit requires a computer and synthetic data. No paid services were activated.

## Registered Firebase clients

- Authenticated calls with App Check enabled now require a verified proof from an explicitly approved Android or web App ID. Invalid settings stop startup. Terraform checks the list before deploying an API with enforcement enabled.
- Six targeted API checks and twelve mock Terraform plans passed. Configure all approved clients before rollout. Live Play Integrity and web attestation remain unverified.

## Moderation response checks

- The reviewer holds blocked prompts, conflicting candidates, ambiguous verdicts and duplicate check names for investigation. The API never promotes an incomplete or unexpected check set. Coverage includes contradictory age verdicts and blocked assessments.
- Local backend suite passed 82 tests with 8 Firestore-only skips. No external model, live scanner or paid service was called.

## Offline phone navigation

- Brought the existing full-height feed, topic browser, search, Learn, Saved and profile settings together in the standalone Android demo. Searches stay local. Saves last for the current session. Guest limits remain in effect and the demo explains which services require a connected build.
- Two catalog tests and the Robolectric navigation test passed. Verified the demo APK signature, distinct application ID, absence of Internet permission and all five MP4, thumbnail and caption sets. No physical phone was available.

## Android release controls and remaining work

- Added checks on the compiled Play bundle for package identity, SDK versions, permission drift, backup, network policy, App Links and unwanted demo assets. Added a JDK tool to compare an externally signed bundle with the exact reviewed unsigned build and an independently supplied upload certificate fingerprint.
- The release build passed using synthetic settings. A disposable test certificate verified all 789 signed payload files locally. The test rejected an unsigned copy, a mismatched certificate and added content. No production key was created, no account was enrolled and nothing was submitted to Play.
- The overall estimate remains **95% complete and 5% remaining**. A more precise percentage would overstate the available evidence. The owner confirmed there is no Firebase or signing setup. Live authentication and moderation, physical device checks, independent safeguarding, legal and content approvals, hosting and store release are still open. No paid service was enabled.

## Resume here

1. Fetch main and check GitHub Actions for the latest revision. Coordinate the API and studio rollout, rescan unversioned pending lessons, and rehearse the paired database and media restore offline. Use an isolated Firebase project to verify Google sign-in and token revocation for both studios. Follow the [studio session checks](documentation/quality.md#studio-session-checks) with synthetic accounts before using real accounts.
2. Run the [USB test kit](android-app/usb/START.md) on a physical test phone. Verify setup, reconnect, lock, teardown and a fresh server session. Follow README.md and test playback, five distinct guest videos, reporting, parental consent, time limits and profile switching on an emulator and a low-memory device. The offline demo covers five bundled clips. The connected app still needs physical-device tests and release signing.
3. Repeat the local upload and emergency removal drill with approved live scanner and moderation services in isolated staging. Rehearse escalation and a two-person handoff with trained staff. Validate Firestore rules, indexes, audit coverage, deletion and backup/restore. Verify deployment assumptions and actual pricing. Validate automation against sandbox providers before enabling it.
4. Validate the shared timer and the new family access workflow with external verification in staging. Confirm the scope of guardian authority per child, validate trusted region injection, origin isolation, creator migration and guest controls in staging, and complete child safety review, licensing, accessibility and supervised usability checks before release. Review all policy drafts. The six bundled development lessons require human sign-off before any public use.

This is an initial development build. Google login, live moderation, cloud integration, store submission and public access have not been validated end to end. See documentation/quality.md and documentation/release.md.
