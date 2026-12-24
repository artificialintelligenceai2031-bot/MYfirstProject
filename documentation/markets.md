# Country access and recovery

Keep all production markets closed until legal, safety, licensing, privacy, cost and operational reviews are signed off. Use synthetic accounts and test media only. Deploy the API, clients and both studios together. A rollback to an older API can bypass these checks, so close traffic before reverting.

## Approve each audience independently

In Admin Studio, edit the existing **Countries** entry by its uppercase two-letter country code. Check every switch before saving. New entries start closed. Use the edit form for existing entries because entering the same ID in the add form replaces its settings.

| Control | What it allows | What reopening requires |
| --- | --- | --- |
| Guests | Viewer with no selected child profile, including a signed-in adult | Current edge and guest approvals |
| Families | Child viewing in that region, with separate checks on the guardian’s verified home country | Fresh consent if the home country closed, plus current guardian approval |
| Creators | Applications and eligible lessons from independently verified creators in that country | Fresh creator approval and individual review of previously approved lessons |

A creator's country is verified during review. The network region applies to viewers. Neither establishes title-by-title distribution rights. Clear each lesson for all permitted audiences before publication. Bundled and service-created lessons have separate review processes and still require viewer permission.

## Verify the network boundary

1. Local SQLite and isolated emulator development retain the guest demo. On Cloud Run, with a canonical public URL, or with live Firestore, viewer access requires both an approved country list and a trusted region. The Terraform default is an empty list. Private health checks work while viewer requests return HTTP 451.
2. The proposed API load balancer supplies X-Pibzu-Region from client_region. Cloud Armor should reject client-supplied copies before injection. The API accepts exactly one uppercase region in PIBZU_EDGE_COUNTRIES. It cannot authenticate a header on its own. Never expose a direct origin or allow untrusted internal callers, forwarded headers or alternate gateways to bypass this boundary. Keep API caching disabled.
3. In separately authorized staging, verify injection order, direct origin denial, duplicate and forged headers, unknown regions, VPNs, roaming and false positives. Stop rollout if any route accepts a supplied region or normal clients cannot play. IP-based country estimates can be wrong. Record results without storing viewer addresses in the review log.
4. Test guest-only and family-only access separately. Recheck the feed, shared links, bookmarks, thumbnails, captions, byte ranges, playlists and segments after closure. Confirm a regional denial stops playback retries and withdrawal, deletion and urgent reporting on eligible lessons remain reachable. Previously delivered bytes cannot be recalled. Test cached players and periodic checks on devices.

## Restore creator access safely

After closure, confirm that creator uploads are blocked and old lessons disappear. Check that unrelated scheduled releases continue. Review the audit log. The workflow status is retained so an administrator can still investigate the item.

After reopening, independently verify the adult, country, licenses and any teaching credentials. Reapprove the creator. For each paused approved, scheduled or published lesson, quarantine it with a reason, retry scanning, resolve any safety reports and repeat independent human review. Publish or schedule only after approval. Older records without current approvals follow the same process. Never copy approval identifiers between records. Confirm other paused lessons remain unavailable.
