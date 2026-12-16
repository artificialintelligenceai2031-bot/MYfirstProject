# Pibzu policy pack

**English release drafts • internal review only.** These documents describe the proposed service. They do not establish that a control is deployed or that Pibzu complies with any law. Do not use these drafts to obtain consent, enroll children or submit a store listing.

## Family and contributor notices

| Document | Read before |
| --- | --- |
| [Privacy Policy](privacy.md) | Any use, including guest playback |
| [Terms of Service](terms.md) | Signing in as an adult |
| [Child Safety Policy](child-safety.md) | Watching or reporting a video |
| [Parental Consent Policy](parental-consent.md) | Creating a child profile |
| [Data Deletion Policy](data-deletion.md) | Removing data or leaving Pibzu |
| [Community Guidelines](community.md) | Interacting with content |
| [Creator Policy](creator.md) | Applying to publish as a creator or teacher |
| [AI Content Policy](ai-content.md) | Generating, uploading or reviewing media |
| [Copyright Complaint Policy](copyright.md) | Reporting rights concerns |
| [Grievance Policy](grievances.md) | Contacting the operator or requesting redress |
| [Moderation and Appeals Policy](moderation.md) | Challenging a decision |

[Security Incident Response Policy](incident-response.md) is a staff runbook. Keep internal case records and operational contacts outside this public repository.

## Prepare for review

1. Preview the Markdown directly. The person responsible for privacy must replace every bracketed field in the release copy, name the operator, check all links and establish staffed, accessible channels. Inventory outstanding fields from the repository root with `grep -nE '\[[A-Z][A-Z _]+\]' legal/*.md`.
2. Map the deployed clients, network requests, Firebase project, distribution regions, SDKs, processors, backup cycles and deletion jobs to the notices. Reconcile them with Play Data safety and the actual consent flow. Test the published deletion form without the app.
3. Have qualified counsel approve each launch country, age band, lawful basis, consent method, age assurance, translations, retention periods, authority contacts and appeal deadlines. The [country review](../documentation/release.md) links to primary references. Record dated approvals outside version control.
4. Publish accessible, stable HTTPS pages on a verified operator domain. Keep privacy and deletion pages accessible without sign-in or app installation. Use separate channels for ordinary support and restricted incidents. Do not direct children to GitHub or solicit personal data in public issues.
5. Version the final text and the consent receipt together. Preserve a read-only copy of prior notices. Tell families about material changes and request new consent before starting any newly covered processing. Use the strictest available feature restrictions until region-specific settings are verified.
