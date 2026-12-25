# Pibzu API v1

Import [Pibzu.postman_collection.json](Pibzu.postman_collection.json) into Postman. The collection expands the 57 FastAPI operations into 62 requests by separating decisions such as approve and reject. The API also serves Swagger UI at /docs and its schema at /openapi.json.

## Continuing a feed or search

Start with the original filters and a limit. For subsequent requests, send the last returned lesson ID as `after` and the response's `next_offset` as `offset`. Keep the profile and filters unchanged. Stop on an empty page or when `next_offset` reaches `total`. With an older API, advance by the count of raw items received. A separately fetched shared lesson never counts toward that position.

The API resolves `after` against the currently eligible results. If the lesson disappeared, pagination restarts at the beginning. Deduplicate by lesson ID across pages. Items inserted before a valid anchor appear on a fresh feed. Refresh from the beginning when changing profiles or filters.

## Read-only smoke test

Start the [local API](../README.md) with its six bundled lessons. Leave baseUrl at http://127.0.0.1:8100 without an API suffix or trailing slash. Run only **Guest reads**. It exercises health, English settings, catalog lists, search, feed, a lesson and a thumbnail. From the repository root with Newman 6 installed:

```sh
newman run api-docs/Pibzu.postman_collection.json --folder "Guest reads"
```

## Individual requests against disposable test data

Never run the entire collection against a real service. It contains account deletion, consent withdrawal, publication and emergency moderation. Use a current Postman runtime supporting pm.execution.skipRequest. Outside Guest reads the collection skips requests unless the selected environment has allowStudioRequests set to yes. Remove this flag after each testing session. This convenience guard does not replace server authorization.

- Use a private, unsynced environment. Keep tokens out of collection exports and version control. Only target loopback or a trusted HTTPS API. Set firebaseToken to a short-lived Firebase ID token from a Google sign-in. If App Check is enforced, enable X-Firebase-AppCheck and set appCheck. For Automation use serviceToken with a Google identity token for the configured service account and audience.
- **Family** starts with GET me. Independent adult verification, recent Google authentication and explicit parental consent are required for management. The consent example withdraws permission. Review before sending. Set profileId from the created profile. Child profile requests include X-Profile-Id. For personalized reads, override guest authentication and enable that header. Report submits a guest safety report.
- **Guardian review** requires a different administrator. Explicitly activate an approved test country with PUT admin/country_settings/IN and a JSON body containing name and active. PUT admin/users/{uid}/guardian accepts verified set to true, the approved country code and a future expires_at with time zone. The collection example revokes authority. Replacing a verification invalidates prior consent.
- **Consent renewal** uses GET me. Check guardian_verified and family_enabled. After presenting the matching family-2 notice, submit accepted set to true with version set to the displayed version and scope copied from consent_scope. On conflict refresh the account and request a new choice. Withdrawal sends only accepted set to false. The consent_recorded flag distinguishes an earlier acceptance from current access.
- **Playback breaks** return break_required on a current-day time sync. A true value pauses the child player. Child-profile media requests return HTTP 403 during a rest period or after the reported limit. A wrong-day sync still needs a date and zone refresh.
- **Shared daily limit** uses `POST /profiles/{uid}/screen-time`. Set the example day to the current date in the child's configured time zone. Send cumulative local milliseconds under a random 32-character lowercase hexadecimal source ID unique to the profile, device and day. The response includes the highest accepted value for this source in `own_ms` and the sum from all other sources in `other_ms`. Keep the greater of the local and acknowledged values, then add the other sources only when checking the limit. Never include their time in the next report. A day mismatch returns null totals and leaves the stored record intact.
- **Country settings** use active for families, guest_enabled for guest viewing and creator_enabled for creators. Send explicit booleans. The latter two default to false on creation and retain their current values if omitted on update. Only the trusted edge may supply the viewer region. HTTP 451 stops playback until explicit retry. Studio lists expose approval_paused for held releases. See [market checks](../documentation/markets.md).
- **Creator** requires an enabled creator country in addition to an independently verified adult and approved creator registration to upload. Review all rights and AI declarations before use. Request an upload ticket with the actual filename and size. Copy upload_id into uploadId. In PUT uploads choose the local file as binary data. For a partial transfer send only the selected bytes and enable Content-Range with contentRange such as bytes 0-31/2848851. Check progress before continuing. POST videos creates a draft. Set draftId from its id and submit for review.
- **Administration** requires the appropriate moderator or admin role. Choose collection and entryId for catalog changes. Set creatorId, userId, reportId or commentId from the relevant list for each decision. A video needs completed scanning and independent approval before publication. Copy review_id from the inspected lesson into reviewId for approval, scheduling and publication. Refresh and inspect the current files again after a 409 conflict. Set scheduledAt to a future ISO timestamp with time zone. Never use the example values as evidence of verification.
- **Incident review** starts with GET admin/reports?status=OPEN. Send the current integer revision to POST admin/reports/{uid}/acknowledge or /escalate. Escalation places an immediate hold. To resolve, send the latest revision, confirmed set to true after investigation and outcome CLEARED or REMOVED matching the lesson. A second reviewer must close urgent cases. A stale decision returns 409. The exported example deliberately leaves confirmation false. Deploy the API with the updated Admin Studio because older empty resolution requests are rejected.
- **Automation** requires enabled automation and the configured service identity. Set jobId from the creation response. Publishing due items can release approved videos, so use an isolated project.
- Enable Idempotency-Key on supported creates with a fresh requestKey. Reuse it only for the same operation and payload. Review conflicts before retrying. Enable optional query fields as needed.

## Maintain the export

Activate the backend virtual environment and run from the repository root:

```sh
python backend/postman.py
python backend/postman.py --check
(cd backend && python -m pytest -q tests/test_postman.py)
```

The tests check export freshness, route coverage, request models and public examples. They do not exercise live Google credentials or approve any content.
