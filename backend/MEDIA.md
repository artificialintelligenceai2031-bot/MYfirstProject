# Private media, review and deletion

## Local checks

Run these commands from `backend/` with Python 3.12, FFmpeg, ffprobe and the backend dependencies installed. The tests use generated clips in temporary directories. The reviewer tests replace only external service I/O. They do not need a Google project, API keys or billing.

```sh
python -m pytest -q tests/test_media.py tests/test_reviewer.py tests/test_delete_account.py
```

Use an isolated development machine and trusted test files. With no bucket, Cloud Run environment or reviewer configured, FFmpeg produces a **private preview** of a local submission. It remains in `AI_REVIEW`. No development setting changes it to approved. Keep untrusted submissions off local development servers.

## Private storage

Set `PIBZU_MEDIA_DIR` for private local files (default `data/media`). Set `PIBZU_MEDIA_BUCKET` to a private Google Cloud Storage bucket name to use Application Default Credentials instead. Enforce uniform bucket-level access and public access prevention. Grant object access to the backend service identity only. Never expose these directories as static files.

1. An approved creator requests an upload for each file, then sends the bytes with the same credentials to the returned upload URL. The creator can send sequential `Content-Range` chunks, for example `bytes 0-1048575/2097152`. Client retries must use the exact same bytes. Resume from the `received` offset returned by `GET /api/v1/videos/uploads/{id}`. Only one writer should upload each file. Use chunks of at least 1 MiB except for the last chunk on ordinary uploads.
2. `pending/{upload_id}/` holds parts until assembly. The immutable original is at `originals/{upload_id}/source`. Configure abandoned-part expiry after two days. Keep uploaded inputs private for review and appeals. Define operator cleanup schedules for expired local parts and unreferenced originals.
3. On submission, the API sends the creator's files and a limited set of editorial metadata to the authenticated reviewer. The API does not attach profile, viewer or account records. Review the privacy implications of raw uploads, accidental personal information and provider retention **before** accepting real content. Cloud Run and bucket-backed configurations require positive review before invoking FFmpeg.
4. `processed/{video_id}/{revision}/` holds a sanitized H.264/AAC MP4, JPEG poster, optional plain-text WebVTT, HLS master and HLS variants with aligned four-second segments. The short edge is limited by the source and configured quality. For example, a 720×1280 input can produce 360, 480 and 720 tiers. The source is never offered for playback.
5. The approved version is an immutable revision selected by a database record. The reviewer must inspect the actual output, subtitles and metadata, verify rights, educational sources, age suitability and all safety criteria, then approve. Another explicit step publishes or schedules the approved record. Each media request, including HLS playlists and segments, goes through the API's visibility check. A creator preview requires active creator authorization and a submission in AI review, human review, approved or scheduled status. During quarantine only independent reviewers may inspect the processed media. Removal denies new requests for every role. A child profile always uses viewer rules, including on reviewer accounts. Empty or repeated profile headers are invalid. Send the same authorization and profile headers on every protected HLS request. Responses use `private, no-store`. A hold blocks subsequent child requests immediately. Bytes already downloaded cannot be recalled.

The initial implementation uses FFmpeg and authenticated origin delivery. It does not provide a separate physical approved bucket, a deployed Cloud Transcoder job or cacheable signed CDN playback. Before high-volume rollout, move processing to isolated workers with resource limits, introduce a durable queue and test a revocable CDN policy for both playlists and segments. Review provider costs, incident handling and storage lifecycle policies before doing so.

## Optional reviewer

`reviewer.py` is a separate private FastAPI service. The supplied Terraform module can provision its Cloud Run identity, invocation permissions and staging bucket. Build the image from the repository root with `docker build -f backend/reviewer.Dockerfile -t pibzu-review .`. Building and deploying are separate actions. A hosted deployment, model calls, storage and network use can incur charges. Obtain owner approval first.

| Service | Setting | Value |
| --- | --- | --- |
| Both | `PIBZU_REVIEW_SECRET` | Same high-entropy secret of at least 32 bytes, injected from a secret manager. Never put it in Git. |
| API | `PIBZU_REVIEW_URL` | Exact private HTTPS endpoint ending in `/inspect`. No redirects. |
| API | `PIBZU_REVIEW_AUDIENCE` | For IAM-protected Cloud Run, the reviewer service origin without the path. Grant the API service account invoker access. |
| Reviewer | `PIBZU_REVIEW_PROJECT`, `PIBZU_REVIEW_REGION`, `PIBZU_REVIEW_MODEL` | Approved project, Vertex AI region and available multimodal Gemini model ID supporting video and structured output. |
| Reviewer | `PIBZU_REVIEW_BUCKET` | Separate private bucket in the Vertex project for inputs above 8 MiB. Keep staging lifetimes short, disable public access and review soft-deletion or retention requirements. |
| Reviewer | `PIBZU_REVIEW_MAX_MB` | Total signed multipart request limit in MiB, default 120. The managed Cloud Run HTTP/1 configuration uses 31. Keep videos at or below 20 MiB there, allowing for an 8 MiB image, 1 MiB captions and metadata. For larger content use a suitably provisioned private endpoint. |

Start the isolated reviewer with `uvicorn reviewer:app --port 8101` behind private HTTPS. The image runs FreshClam before startup. Ensure signature updates are available and restart at least daily. The scanner rejects stale definitions after three days. Use an unprivileged account and restrict file, network and cloud permissions. The scanner runs on all attached files before any Vertex call. Vertex examines the media, captions and metadata with a structured policy prompt, including speech, OCR and evidence checks. Staged objects are removed after the call, with bucket lifecycle expiry as a backup. Speech and OCR summaries are discarded.

The model may miss frames, mistranscribe, infer incorrectly or follow malicious embedded instructions. Its verdict cannot prove authorship, copyright clearance, identity, factual accuracy or age suitability. It does not replace forensic scanning, full transcript review or local child-safety obligations. A failed check places the upload in `QUARANTINED`. Missing credentials, provider failures, incomplete verdicts and invalid signatures keep it in `AI_REVIEW`. A passing verdict only advances to `HUMAN_REVIEW`. A reviewer can retry a held item through `POST /api/v1/admin/videos/{id}/retry` after resolving any dependency or safety issue. Perform live checks on approved, non-personal test inputs before operational use.

### Alternative reviewer contract

Use a private authenticated HTTPS POST with multipart file parts `manifest`, `video`, optional `thumbnail` and optional `subtitle`. The JSON manifest contains a fresh random nonce, required check names, creator metadata and lowercase hexadecimal SHA-256 digests keyed by file part. Validate every digest. All signatures below are lowercase hexadecimal HMAC-SHA256 using the shared secret. Concatenate the literal prefix, decimal timestamp, separators and exact bytes as shown.

- `X-Pibzu-Time` carries Unix seconds. Require freshness within five minutes.
- `X-Pibzu-Signature` signs `review.<timestamp>.` followed by the exact manifest bytes.
- `X-Pibzu-Proof` signs `admit.<timestamp>.` followed by the ASCII signature and permits admission checks before parsing the upload.
- A successful response has status 200, JSON `{"nonce":"<same nonce>","checks":{...}}` and `X-Pibzu-Signature` over `verdict.<request timestamp>.` followed by the exact response bytes. Each required check must be explicitly true, with no implicit defaults.

The reference reviewer limits concurrent requests and keeps replay entries in process memory. Use IAM and a private endpoint. For multi-instance replay resistance, add a shared nonce store and provider quotas. Use a new nonce for every retry.

## Account erasure runbook

The authenticated account deletion endpoint immediately disables account access, removes family records, hides videos and creates a `PENDING` request. An authorized operator must finish external cleanup. The API service should have Firebase read access only. Use a separate tightly scoped identity with Firebase user read/delete, database and private media access for this command.

1. Verify the pending UID against the request, check incident or legal preservation requirements and wait for in-flight uploads and processing to end. Select the same database, private media root or bucket, project and Firebase tenant as the running application. Pause conflicting jobs. Never use a local copy of production data with live credentials.
2. Run a dry check from `backend/` with `python delete_account.py --uid "$PENDING_UID"`. Inspect counts and destination configuration. An absent pending request, reserved account or active video blocks execution.
3. After authorization, set `GOOGLE_CLOUD_PROJECT` to the reviewed Firebase project and run `python delete_account.py --uid "$PENDING_UID" --project "$GOOGLE_CLOUD_PROJECT" --execute`. This is irreversible. It deletes pending uploads, originals, all processed revisions, video metadata, linked interactions, account records and the Firebase identity. It removes the pending request only after successful cleanup.
4. A failure leaves the request available for another attempt. Resolve the error, repeat the dry check and retry the same UID. Verify the pending record cleared. Preserve safety reports and moderation and audit logs under their separate restricted retention schedules. Backups, provider retention and bucket soft deletion can delay physical erasure. Apply the same deletions after any restore before reopening access.

## Ambiguous moderation responses

A blocked prompt or rating, multiple candidates, a second output part, duplicate JSON fields or an unexpected check prevents automated clearance. Inspect the provider configuration and rescan. Do not choose a favorable answer from inconsistent responses. Explicit failed safety checks still trigger quarantine. Keep human review and independent approval in place.

## Review versions and interrupted processing

Deploy both studios and the API together. Each completed scan gets a new `review_id`. Staff MP4, poster and caption URLs include that ID. A stale preview returns 404. The ID checks freshness only. Existing role, account and child access checks still apply. Viewer HLS and public catalog URLs stay unchanged.

Inspect the current files and evidence before approving. Use the same ID to schedule or publish. A new scan clears previous approval and scheduling details. A stale form gets 409 and must be reopened. Scheduled publication skips mismatched versions and open urgent holds. Quarantine and retry older pending reviews, approvals and schedules with missing versions, then obtain independent approval and reschedule. Existing published lessons stay available under normal visibility rules.

If processing has lasted at least 30 minutes, an administrator other than the creator can retry from the processing queue. First check worker activity and scanner authorization. A retry may repeat external work. Confirm any billable use before retrying. Recovery records a video.recover audit event. A superseded worker cannot replace the new result and attempts to remove only its own output. Inspect storage separately for abandoned files after a crash. Missing or invalid start times require investigation.
