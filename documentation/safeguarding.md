# Safeguarding and operator guide

This is a release procedure for trained staff. Until every dependency has been tested, use synthetic profiles in an isolated environment and keep public access off. [Family notices and staff incident policy](../legal/README.md) need local review. All case files belong in restricted systems outside GitHub.

## Verify an adult and guardian

1. Require Google authentication. Record the service user ID in a restricted case. Do not infer age, guardianship or consent from an email domain, a Google login, an occupational title or a declaration.
2. A trained verifier applies the jurisdiction's approved method. Check the minimum required age and the guardian's authority for the covered processing. Provide a secure alternative for access difficulties. Do not collect identity documents by email or place them in app metadata, analytics, chat, logs or this repository.
3. Record only a verification outcome, method reference, dates, scope and assessor in the restricted register. Check it independently against the correct account. An administrator may then record adult verification in Admin Studio. Keep family consent and creator approval separate. A positive adult flag by itself cannot establish guardianship.
4. Show the current notice, purposes, sharing choices and retention terms before the parent decides. Check the choice against the served version. Capture refusal and withdrawal as well as acceptance. Reverify after material changes or concerns. Never display verification evidence to a child.
5. Check the person can decline freely and continue as a guest where allowed. On withdrawal, restrict profile use immediately across active sessions and follow the erasure procedure. Report inconsistent access under the [incident policy](../legal/incident-response.md).

The service needs an independent verification process and protected records. An administrator clicking a button does not conduct that process. A recent sign-in check has a time window. Before launch, test a device handed to a child immediately after the adult signs in and require a fresh, adult-only interaction at the parent boundary.

## Operate family access

Use only synthetic accounts in isolated staging until the external verifier, legal notice and launch territory have been approved. Keep identity evidence out of Pibzu. The software records a decision by an administrator. It cannot establish legal authority on its own.

1. In Admin Studio, open **Countries**. Review the two-letter code and display name. Explicitly enable family access for a reviewed test market. Missing, inactive and pre-migration entries without a current approval stay closed. Renaming an active country keeps its existing approval.
2. Have the test adult sign in once to establish the account. In **Users**, a different administrator records the completed adult verification, then opens **Review guardian authority**. Confirm the covered family, verified country and expiry against the restricted register. The form accepts local time and sends an absolute timestamp. A moderator or the subject of the review cannot make this decision.
3. Return to the parent area and check access. Present the current notice and let the adult decide. Only a recent sign-in can record a choice. An outdated client must update before granting permission. Previous profiles return only after the new approval and consent checks succeed.
4. Test revocation from **Users** while another device is playing. Verify that profile, feed, media, bookmark and time-report requests are denied. A foreground client may take until its next check to discard cached material. Confirm withdrawal and account deletion remain available with a recent sign-in.
5. Close and reopen the test country. Confirm that an old consent request fails and the adult must review the notice again. Repeat after renewing an expired guardian decision. Confirm each action in **Audit Logs**. Roll back an affected market by disabling it and keeping older clients and APIs out of service.

The country is assigned to the family through the independent review. Cloud viewing also checks an estimated network region. Follow the [country checks](markets.md) for travel, guest viewing and creator access before launch. A family approval covers the verified account. Review whether each intended market also requires individual child records.

## Check child access after switching devices

In isolated staging, start a child video on the web and hide the tab. Withdraw consent on a second device, then return to the tab on a slow connection. Confirm the video stays hidden and paused while the request runs. A denial or an eight-second timeout should remove the player and leave the parent area accessible. Repeat with a quiz open and after visiting the parent area. With consent intact, confirm that newly blocked categories disappear.

A continuously visible viewer polls every 15 seconds. Record the actual delay before access stops. Polling cannot guarantee instant revocation.

For the shared timer, select one synthetic profile on Android and web and set a one-minute limit. Play for 35 seconds on Android and wait for a successful sync. Confirm the web player reaches a break after the remaining allowance. Reverse the order, repeat with simultaneous playback, drop a response, cross midnight in the profile time zone and verify a sibling keeps a separate allowance. Verify deletion removes the server record and local source key.

The server checks each child-profile media request against the current time in the profile zone and the reported daily total. Bedtime starts at the configured minute and ends at wake time. An equal start and end disable the rest window. Zero daily minutes blocks playback. Confirm that cached MP4 ranges, thumbnails, captions and HLS requests fail during a break and that reporting and parent controls still work. Recheck with a deliberately inaccurate device clock. A shared total can lag playback. Guest requests have separate controls and carry no child identity.

The clients add the last reported time from other devices to their local count. Each active device contributes its own viewing time. Concurrent sessions may exceed the limit between checks. Leaving an Android child session, hiding a browser tab or opening web parent controls triggers a final report when time has advanced. Test by leaving after five seconds and checking from another device before the next periodic report. Repeat with a failed upload and confirm the next successful check on the original device recovers the same total. Forced termination or a network outage can still leave the last interval unreported until that device reconnects on the same day. These counters depend on participating clients and accurate clocks. Validate consent for this processing, update the notice version and obtain renewed authorization where required before any live rollout.

## Review a submission

Review private media in the authorized review environment. Verify that the reviewed file, thumbnail, captions, quiz and metadata correspond to the exact version due to be published. Record an evidence reference and reviewer for each checkpoint.

| Checkpoint | Evidence to examine | Hold when |
| --- | --- | --- |
| Eligibility | Independent adult verification, active creator approval, policy acceptance, applicable country | Any approval expired, missing or suspended |
| Technical | Decodable format, actual size, duration, malware result, clean metadata, safe volume, flash review | Scanner unavailable, unsafe, incomplete or unable to interpret |
| Provenance | Toolchain, production evidence, script source, character, voice, music and distribution rights | Real people or children, impersonation, prohibited material or unclear rights |
| Automated assessment | Frame and scene analysis, OCR, transcript, text and audio checks covering every language | A check failed, is missing, or needs specialist review |
| Human assessment | Full playback with audio, title, thumbnail, subtitle accuracy, hidden text, external contact cues, [policy](../legal/ai-content.md) | Unsafe, deceptive, inaccessible or inconsistent with the declarations |
| Learning | Objective, primary sources, grade and age band, local curriculum, difficulty, quiz and explanation | Misleading diagram, unresolved claim, unavailable qualified reviewer or unsafe activity |
| Distribution | Matching reviewed version, permitted audience and territories, current approval, no active stop or complaint | Asset changed, rights lapsed, open severe report or incomplete evidence |

A technical scan, automation job or status value alone cannot satisfy review. Review all renditions and translations. Require an authorized human decision before publishing, including for first-party content. If the system cannot enforce these conditions, keep publishing disabled. Rejection reasons should be specific and respectful without disclosing sensitive evidence. Handle an [appeal](../legal/moderation.md) independently.

## Respond to reports

Assign the incident to a reviewer who did not create the video. An urgent report blocks the creator’s preview even after a successful rescan. Independent reviewers can still inspect the material until removal. If account deletion has already erased the video record, an administrator must handle the retained report. Closing an incident does not republish the video.

In Admin Studio, open **Reports**. Refresh the queue at handoff. The oldest unacknowledged urgent reports come first. Use the case ID in the restricted register. Keep personal details and evidence out of public trackers.

1. Acknowledge receipt. To raise a routine case to urgent, choose **Escalate and hold**. This also records receipt if needed. The hold and escalation take effect together. Immediately contact the designated safety lead separately. No external message is sent by these controls.
2. Record the investigation in the restricted register. An urgent case requires a different closer from the person who escalated it, or from the person who acknowledged it if it arrived urgent. The lesson creator cannot perform these decisions. Removed content must remain removed.
3. Confirm the outcome against the current lesson status. If the case changed, refresh and read it again. Confirm required external follow-up before closing. Verify that every urgent case on the lesson has been resolved before attempting new human approval. Inspect the audit entries and confirm the lesson has not returned automatically.

In staging, start a short lesson on a second device, let the player buffer it fully, then file an urgent report on the first device. Check that playback stops, the last frame disappears and retry cannot recover the held lesson. Repeat with a child profile and verify the same behavior for MP4 and HLS. Record the time to stop and check the player can still move to a different approved lesson.

Online Android and web players recheck the active lesson about every 15 seconds and stop on a denial, network error or eight-second timeout. The check uses the current profile when one is selected. This delay and background scheduling mean a hold cannot instantly recall already delivered frames. The separate offline demo has no live moderation connection. Measure API traffic and database reads under load before release.

Acknowledge the concern and classify risk. Immediately restrict credible high-risk material, alert the trained lead and follow the [incident runbook](../legal/incident-response.md). Confirm feed, search, bookmarks, shared links, subtitles, thumbnails, media origin, manifests, segments and caches all respect the restriction. Check logged-out and signed-in access. Preserve required evidence under restricted custody. Never ask a child to repeat an upsetting experience or send a copy of suspect material. Record the decision, appeal route and follow-up before resolving the report.

## Close an account or profile

Authenticate and verify authority. Confirm whether the request covers a profile, consent, the whole account or specific data. Confirm other profiles survive a single-profile deletion. Verify current data, reports, logs, generated assets, pending jobs, derived media and cached copies against the retention register. Also check local state on sign-out, device change and app restart.

After a profile deletion, replaying its original creation request with the same idempotency key must return HTTP 409. An intentional new profile needs a new key. Check that bookmarks and viewing limits still apply to siblings. Keep the deletion marker free of the deleted profile ID and payload fingerprint.

The first successful account deletion response includes the deleted profile IDs for local screen-time cleanup. Verify that a different family's totals remain on the same device. Pending deletion requests keep their original timestamp and omit the list of profile IDs. If the first response was lost, clients can only clear profiles they still know about. Check other devices and browser sessions separately. Never log the response body. Confirm that a staff member with a pending deletion can no longer use studio functions or access held media.

For a full account, the API request begins a process. The operator must review deletion requests, remove remaining media and related files, invalidate any delivery caches, revoke sessions, complete Firebase identity deletion, reconcile processors and restrict any lawful exceptions. Avoid accepting a deletion receipt as proof of completed erasure. Track deadlines, instruct restore operators to reapply deletion records and verify absence with a second person before closing the case. Document any lawful hold, scope and expiry, then send confirmation through a verified adult channel.
