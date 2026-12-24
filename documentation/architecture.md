# How Pibzu works

## Components and trust boundaries

```mermaid
flowchart LR
  A[Android Compose] --> API[FastAPI /api/v1]
  W[Web viewer] --> API
  C[Creator Studio] --> API
  M[Admin Studio] --> API
  G[Google and Firebase] -->|Identity verification| API
  N[n8n] --> B[Private automation worker]
  B -->|Editorial material only| AI[Approved production providers]
  B -->|Service identity| API
  API --> D[(SQLite or Firestore)]
  API --> F[(Private media)]
  API --> R[Private screening service]
  R --> S[Malware scan and content review]
  API -->|Eligible video only| P[MP4 or HLS playback]
```

The diagram shows supported integrations. Google services, providers, staff decisions and deployment require separate setup. The Android client uses Compose UI, a family view model, Retrofit and a repository for API access. Media3 plays clips. DataStore remembers local preferences, including guest viewing state. Room keeps local viewing totals, with cleanup scheduled through WorkManager. The web viewer is a separate client. Two Next.js applications share studio components, while the backend authorizes every protected operation.

## Decisions at the API

| Request | What to check | Source |
| --- | --- | --- |
| Public configuration, catalog and guest feed | Maintenance, active language and category, publication, all-ages eligibility | [main.py](../backend/main.py), [catalog.py](../backend/catalog.py) |
| Family request | Firebase Google identity, recent adult authentication where required, unexpired guardian review, enabled family market, consent for the current notice and approval, profile ownership and settings | [access.py](../backend/access.py), [family.py](../backend/family.py) |
| Creator submission | Adult and creator approval or permitted automation identity, asset ownership, complete files, rights, declared production evidence | [creator.py](../backend/creator.py), [models.py](../backend/models.py) |
| Private processing | Media validation, review proof, verdict, immutable media revision, limits and timeouts | [media.py](../backend/media.py), [reviewer.py](../backend/reviewer.py) |
| Moderation and publication | Reviewer authority, separate human approval, eligibility, status, stop switch, decision history | [admin.py](../backend/admin.py) |
| Account erasure | Authorized request, target inventory, retained safety records, operator completion with correct Firebase project | [delete_account.py](../backend/delete_account.py) |

The API base is `/api/v1`. Use generated OpenAPI for field types and required inputs. List endpoints return `items` and `total` with offset and limit. Continue until the requested list is complete. Page size and guest viewing limits are independent of catalog capacity. Use a stable idempotency key for retryable creates that support it. For an uncertain transition, read the current status before retrying. Never retry a parental choice, publication or erasure blindly.

A child profile ID selects an authorized profile. It conveys no identity on its own. Adult identity comes from Firebase's verified token. A server-issued role or stored adult decision is a separate trust assertion. Limit role provisioning to authorized operators. Credential freshness alone does not establish that a parent controls an unlocked device. Verify local protections and server permissions separately before any deployment.

## Records and delivery

[Storage](../backend/storage.py) provides a request-scoped transaction over JSON documents locally or through Firestore. A profile belongs to one adult account. Reactions and bookmarks relate a profile to a video. Public responses omit family settings and internal review material. Subject, course, age and language metadata belong to content. Keep identity, operational logs, creator evidence and user-facing records separate. See [database configuration](../database/) for the schema and rules. The server's privileged SDK needs least-privilege IAM even if client rules deny access.

A creator requests an upload identifier, sends bytes to the authenticated API and attaches completed assets to a draft. Processing checks the file and calls a private review endpoint when configured. The optional reviewer checks request proofs, scans creator media and requests a structured assessment. A model judgment still needs qualified human review. Local FFmpeg processing can prepare a private preview without the reviewer. Missing review evidence keeps an upload out of the approval path.

```mermaid
flowchart TD
  U[Private upload] --> D[Draft]
  D --> P[Processing]
  P -->|Pending checks| A[AI review]
  A -->|Operator retries| P
  P -->|Screening cleared| H[Human review]
  P -->|Flagged| Q[Quarantine]
  H -->|Rejected| R[Rejection]
  R -->|Correction| D
  H -->|Independent approval| V[Approved]
  V -->|Authorized publication| L[Published]
  V -->|Future time| S[Scheduled]
  S -->|Due and still eligible| L
  L -->|Urgent report| Q
  Q -->|Reassessment| P
  L --> X[Removed]
```

The default local catalog is a development exception. It imports bundled films as published for offline development of the service. Set `PIBZU_TRUSTED_CATALOG=0` before initializing a production-like database and never promote a local database. Disabling import does not retract previously imported records. Require actual review for every first-party film before distribution.

The current media path serves requests through the API. Original bytes and processed output stay separate. Uploaded clips can have an adaptive HLS master, child playlists and segments, plus MP4 fallback. Bundled films use MP4 directly. Do not put an unrestricted CDN in front of these routes. A future edge deployment must retain audience checks, revocation and restricted origin access for every resource. Test old links and cache invalidation before changing delivery.

## Automation

The [worker](../automation/worker.py) accepts an editorial entry and revision. Approved production inputs and source references live outside the family data path. Provider adapters plan, check, animate and narrate a lesson. A render and its metadata enter the same private upload and review process. A completed generation job does not mean the video is approved. Due publication acts only on eligible schedules. Keep paid generation off until the owner approves billing, rights and data processing. Review the [automation module](../automation/) before enabling workflows.

## Before increasing traffic

Local guest and time counters apply per client. The API uses process-local rate limits and some application-side filtering and pagination. These choices have no measured capacity guarantee. Move large queries to indexed, cursor-based reads, use durable processing jobs and distributed quotas and test Firestore contention, processing timeouts, deletion fan-out and cache invalidation with synthetic workloads. Follow the [infrastructure guide](../infrastructure/) for the deployment plan.
