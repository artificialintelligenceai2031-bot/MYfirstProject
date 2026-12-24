# Development and release checks

The following matrix is a test plan. Record each executed check separately with version, configuration, device, expected and observed behavior and a decision. Keep failed, blocked, skipped and unrun checks separate. A passing local check cannot establish compliance or service readiness.

## Sequence

1. Verify the original visual identity, English copy, age differences and accessible controls. Walk the [journeys](journeys.md) with adults using synthetic accounts.
2. Build Android and both studios. Run the API and media tests. Test a local guest catalog and verify that a clean production-like database starts without trusted development content.
3. Configure isolated identity, storage and review systems. Run family controls, role boundaries, removal and incident exercises before enrolling testers.
4. Validate automated generation with approved editorial inputs and strictly controlled costs. Test failure recovery and independent approval.
5. Exercise accessibility, low-end devices, slow networks, backup recovery and calibrated synthetic traffic. Resolve defects and repeat the affected checks.
6. Obtain separate safeguarding approval for [usability research](usability.md). Review the results and [release gates](release.md) by market. Keep distribution disabled while critical risks remain unresolved.

## Required scenarios

| Area | Test with approved synthetic fixtures | Expected result |
| --- | --- | --- |
| Android and web | Fresh install, orientation change, background, foreground, process recreation and offline startup | Clear loading or recovery. No background audio or restored adult access |
| Guest limit | Five different items, repeat one, request another, vary the configured limit | Repeat stays available. New viewing prompts for adult help at the configured count. No device fingerprinting |
| Google authentication | Cancel, sign in, expire a session, revoke access and change test account | Only a valid permitted Google identity can proceed. Previous family data remains inaccessible |
| Consent and ownership | Unverified adult, refusal, separate guardian verification, grant, two profiles, withdrawal with another device open | No profile creation before permission. No access across families. Withdrawn profiles cannot continue |
| Family controls | Test each age band, zero time, cross-midnight bedtime, time zone change, newly blocked creator and category | No access via Home, Search, Saved, old links, thumbnails or active playback outside restrictions |
| Playback | Play, pause, seek, replay, next, previous, subtitle toggle and mute under network interruption | Controls remain usable. Timing, quality changes and retries do not start another video without permission |
| Search and sharing | Test grade, content language, blocked topic, contact-like input and link opening from another profile | Only eligible results. Links contain no identity. Opening a link rechecks the recipient's permissions |
| Social features | Try every permitted phrase, disabled comments, adult text awaiting review and a guest report | Child free text excluded. No public identifiers or private contact. Unreviewed text stays private |
| Upload | Approved and unapproved test creators, supported and unsupported media, interrupted transfer and repeated submission | Completed owned assets only, clear retry state, no duplicate publish or public draft |
| Moderation | Missing or inconclusive scan, rejection, resubmission, independent approval, urgent report, takedown and appeal | Unreviewed material inaccessible. A hold affects origin and caches. Appeals return to review |
| Automation | Disabled worker, repeated trigger, failed generation, future schedule, due schedule, emergency stop | No duplicate publication or autonomous approval. No child data sent to generation providers |
| Permissions | Exercise each allowed and denied role using test identities and the Firebase emulators or staging project | API decisions agree with the access matrix. Direct client database and private media operations stay denied |
| Audit and deletion | Remove one profile, the whole family, an account owning content and a large account spanning batches | Preserve unrelated records. Confirm downstream erasure, restricted retention and replay after restore |
| Operations | Restore a synthetic backup to isolation, run access and deletion checks, compare inventory and measure downtime | No removed item returns. Record achieved recovery objectives before production sign-off |
| Performance | Measure cold and warm start, first frame, memory, buffering, errors, p50 and p95 latency, throughput and costs | Compare against pre-approved targets. Stop at the agreed budget or degradation threshold |

For device coverage include API 26, a current target device, a low-memory phone and a tablet. Use bounded network shaping with interruption and reconnection. Validate service quotas independently in authorized staging. Never direct load tests at production or third-party providers without approval.

## English regression matrix

Run a clean first launch on Hindi, Gujarati, Arabic, Japanese and English system settings. Check splash, navigation, buttons, login, profile setup, age choices, dashboard, errors, empty lists, notification text if enabled, accessibility labels, both studio entry screens and authenticated workspaces. Repeat with missing optional copy and verify the English fallback. Choose a Hindi, Gujarati or Spanish film with matching subtitles. Content may change language while every Pibzu control stays in English. Check RTL media and numerals separately. Record Google and OS-owned dialogs separately from app-owned text.

## Evidence template

| Revision and build | Environment and role | Scenario | Expected | Observed | Outcome | Owner and retest |
| --- | --- | --- | --- | --- | --- | --- |
| Fill at test time | Synthetic fixture only | One scenario | Defined before run | Redacted evidence | Pass, fail, blocked, skipped or unrun | Assigned owner |

Never include secrets, identifiable participant information, raw support tickets or private media in a public test report.

## Studio session checks

Run the shared browser suite with `npm test -- studio.spec.ts` from web after [local setup](../web/README.md). It builds the shared studio in memory with a simulated Google identity and temporary API responses. The test provider stays out of the deployed apps. Use clean production builds of both portals for the separate live checks below.

1. In an approved isolated Firebase project, use synthetic Google accounts for a creator, moderator and administrator. Confirm the API checks revoked tokens and App Check. Use the developer tools to observe status codes only. Keep credentials and private content out of logs and recordings.
2. Open a private video, start playback and switch tabs. Confirm playback pauses. On return the studio must stay covered until a fresh account response arrives. Confirm an unchanged account retains an unsaved test form. Test browser back and forward restoration too.
3. Remove administrator privileges while the user list is open. On the next check the old panel must disappear. With moderator access remaining, confirm the dashboard opens without administrative controls. Repeat with creator approval withdrawal and with revoked Google refresh tokens. Verify on a second device. Record actual propagation delays. The visible tab schedules checks 60 seconds after each successful verification.
4. Interrupt the account response for more than 10 seconds. Confirm the session locks, private video links are released and a late response cannot reopen the panel. Retry after connectivity returns. Verify a rejected upload with HTTP 401 locks the studio. Check the server's last acknowledged chunk and existing records before retrying writes.
5. Record request volume and verify the refresh frequency against approved quotas before enabling access. Server-side authorization remains essential. Browser timers can be delayed, and canceling a request cannot undo an operation the server already accepted.

A failed check or change of access can discard unsaved form fields. Save work before leaving a shared computer and always sign out.
