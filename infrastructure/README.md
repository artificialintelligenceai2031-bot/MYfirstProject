# Pibzu staging and hosting guide

Start with an isolated private staging project, synthetic accounts and original test media. This guide does not grant deployment or spending approval. No live infrastructure is needed to validate the code or model costs.

## Configure App Check before traffic

Register each Android, web viewer and studio client in the intended Firebase project. Collect the exact App IDs from project settings. Keep unapproved test clients out of the production list, even when the Firebase project is shared. Configure `app_check_ids` with the reviewed set before enabling `app_check`. The API reads the comma-separated `PIBZU_APP_CHECK_IDS` with `PIBZU_APP_CHECK=1`. Missing IDs stop an enabled API from starting. Deploy the list with all supported clients at once. Remove retired registrations after users have migrated.

With staging accounts verify a signed-in request from each registered app, rejection of another same-project app and rejection of an expired or revoked login. Guest playback and automation service identities have separate policies. Exercise actual Play Integrity and web attestation before public exposure.

## Monthly planning estimates

Download [the interactive calculator](costs.html) and open it locally in a browser. It has no external dependencies. Change viewer counts, traffic, compute, moderation time and unit prices. Save the inputs separately if needed, as reloading resets them.

| Scenario | Daily viewers | Plays/month | Uploads/month | Video sent | Cloud and tools | Including people |
|---|---:|---:|---:|---:|---:|---:|
| Pilot | 100 | 15,000 | 30 | 56.25 GB | $18.68 | $148.68 |
| Growing | 1,000 | 150,000 | 300 | 562.5 GB | $110.01 | $510.01 |
| Large | 10,000 | 1,500,000 | 3,000 | 5,625 GB | $1,023.32 | $4,123.32 |

**These are illustrative USD scenarios.** Live Google pricing could not be verified. Each viewer plays five 20-second videos per day at 1.5 Mbps for 30 days. The model includes three human review minutes per upload at $20/hour, $100/month in legal and operating overhead and one minute of AI moderation per upload. AI generation, n8n hosting, billable logs, optional studio CDN and managed transcoding start at zero. Enter nonzero volumes or fees if enabled. The default API uses FFmpeg and sends media directly. Double the delivered bitrate and the estimated transfer line doubles.

Before accepting a budget, replace placeholders with current prices in the chosen region, destination mix, negotiated discounts, provider quotes and measured request volumes. Check [Cloud Run](https://cloud.google.com/run/pricing), [Firestore](https://cloud.google.com/firestore/pricing), [Storage](https://cloud.google.com/storage/pricing), [network](https://cloud.google.com/vpc/network-pricing), [CDN](https://cloud.google.com/cdn/pricing), [Transcoder](https://cloud.google.com/transcoder/pricing), [Vertex AI](https://cloud.google.com/vertex-ai/generative-ai/pricing) and [observability](https://cloud.google.com/stackdriver/pricing). Include any load balancer, Armor, registry, support, DNS, secret, storage operation and scheduling costs in the other infrastructure allowance. Catalog scans may drive reads far above the default. Validate by measuring a small trial before extrapolating.

## Offline readiness checks

From the repository root with Terraform 1.11.4 and the locked Google provider:

```sh
terraform -chdir=infrastructure fmt -recursive -check
terraform -chdir=infrastructure init -backend=false -lockfile=readonly
terraform -chdir=infrastructure validate
terraform -chdir=infrastructure test
```

The tests use a mock provider, including hypothetical public configurations. They create no Google resources. Run [database checks](../database/README.md) separately. Run the cost planner regression with the [web test setup](../web/README.md) and `npm test -- costs.spec.ts` from web. The emulator and browser fixtures require local dependencies.

## Private staging after owner approval

1. Record the budget owner, spending envelope, region and approved services. Use a new Google Cloud project with a globally unique ID ending in `-staging`, billing enabled and no existing default Firestore database. Confirm data residency and organization policies. Bootstrap Service Usage and a separate private, versioned Terraform state bucket first. Limit state and plan access to operators. Use short-lived credentials and Application Default Credentials on the operator workstation. Use a separate deployer from the runtime accounts.
2. In infrastructure, copy [the example](staging.tfvars.example) to staging.tfvars. Replace the project ID and region. Supply the billing account ID and monitoring email locally for notifications. Review the Google APIs in core.tf. Enabling APIs and provisioning storage, Firestore backups and services may incur charges even without users. The budget resource is absent when billing_account is empty. Its 50%, 80% and 100% thresholds notify billing recipients. alert_email is a separate Monitoring channel. **Alerts do not stop spending.**
3. Initialize the remote backend and inspect a saved plan. STATE_BUCKET and PROJECT below must refer to the approved state bucket and staging project. Verify the account and project independently before applying. Never commit plans, secrets or state.

```sh
cd infrastructure
terraform init -reconfigure -backend-config="bucket=$STATE_BUCKET" -backend-config="prefix=pibzu/$PROJECT"
terraform plan -var-file=staging.tfvars -out=private.tfplan
terraform show private.tfplan
```

Only after reviewing costs, IAM, resource names, no replacements, no public invokers and no edge hosts, an authorized operator may run `terraform apply private.tfplan`. Repeat the plan and approval cycle for every change. The initial empty image map creates shared resources without deploying the app. The Terraform outputs registry, bucket and automation_email identify destinations.

4. Enable Firebase on that same project. Enable Google sign-in, register approved test origins, OAuth clients, Android package and signing fingerprints. Verify [client-deny rules](../database/README.md) on the intended database. Grant only approved staff custom claims from a trusted administrative environment. Test independent adult verification and consent separately. Do not put server keys in client builds.
5. Build Linux amd64 images from the repository root. Set TAG to the reviewed Git commit and REGISTRY to the registry output. Authenticate Docker to the regional Artifact Registry host with the approved build identity. Example for the API:

```sh
docker build --platform linux/amd64 -f backend/Dockerfile -t "$REGISTRY/api:$TAG" .
docker push "$REGISTRY/api:$TAG"
gcloud artifacts docker images describe "$REGISTRY/api:$TAG" --project="$PROJECT" --format='value(image_summary.digest)'
```

Scan images and record each digest and source revision. For the reviewer use backend/reviewer.Dockerfile. For admin and creator use the respective portal Dockerfiles with repository root context and each NEXT_PUBLIC variable in the corresponding .env.example supplied as a build argument. NEXT_PUBLIC_API_URL ends in /api/v1. Public build settings are visible to users. Never pass secrets as Docker build arguments. The standalone viewer, n8n, identity-aware proxy and Android distribution are separate from this Terraform stack.

6. Configure images.api as the full registry image reference including @sha256 and its 64 hex characters. For a first private smoke test use an approved, reserved HTTPS origin as api_url. If the eventual service URL is unknown, use https://api.invalid temporarily with no real clients, then replace it with the intended origin from `terraform output urls` and replan before testing media. Set origins to exact HTTPS origins of the approved clients. Leave edge_hosts empty, schedule_due false and public_launch_approved false. With no reviewer configured, cloud submissions cannot pass review.
7. Before enabling review, provision an enabled secret version in pibzu-review-hmac with at least 32 bytes of random secret material via a secure channel. Do not print the secret or include it in Terraform state. Select either review_image plus an approved regional review_model or a trusted HTTPS review_url. Review provider retention, signature verification, ClamAV freshness and [media limits](../backend/MEDIA.md). The managed reviewer sets a 31 MB limit. Keep submissions below it including all inputs and transport overhead. Test rejection, scanner outage and replay handling. Rotate secrets by coordinating both services and testing new revisions.
8. For private smoke testing use an authorized invoker and the Cloud Run service URL. Confirm anonymous requests fail. From the operator workstation, `gcloud run services proxy pibzu-api --project="$PROJECT" --region="$REGION" --port=8198` supports a local health check with `curl -fsS http://127.0.0.1:8198/healthz`. A healthy process alone is insufficient. For full clients, configure a trusted authenticated gateway that supplies the Run ID token in X-Serverless-Authorization, preserves the Firebase bearer in Authorization, and protects every media and HLS request. A Firebase ID token alone cannot invoke an IAM-private service. Do not grant allUsers as a shortcut.

Viewer requests stay closed on the private service. An approved API edge requires a nonempty viewer_countries set and independent Admin Studio approvals. Verify region injection and test that no client or internal route can supply a trusted header. See [market staging checks](../documentation/markets.md). Include extra Firestore reads for country and creator checks in cost measurements.

## Promotion and rollback

The [manual workflow](../.github/workflows/staging.yml) updates an existing private API only. Configure the protected GitHub staging environment with required reviewers, main branch only, STAGING_PROJECT, STAGING_REGION, STAGING_IDENTITY_PROVIDER and STAGING_DEPLOYER. Restrict workload identity federation to this repository, branch and environment. Give the deployer access to read the intended artifact, inspect service IAM, update this service and act as its runtime identity. Avoid broad IAM administration. Record the previous image digest. Dispatch the reviewed digest from main, check the ready revision and actual traffic, and repeat the smoke tests. Reconcile the digest in the operator's Terraform inputs to prevent rollback on the next apply.

On failure suspend publication and scheduled jobs, preserve audit records and restore the previous reviewed image with the same process. Verify data compatibility before reverting. Re-test quarantined URLs and consent revocation. For data recovery follow the isolated [restore procedure](../database/README.md). Do not destroy the stack to roll back a revision.

## Evidence required before opening access

- [ ] Confirm no project-level public invocation grants, private media buckets and least-privilege service accounts. Verify alerts reach an operator and document an emergency spend response.
- [ ] Test Google login, revoked and expired tokens, cross-family isolation, parental controls and App Check for every client. Android App Check integration is pending. Current backend enforcement applies to authenticated requests. Keep the public edge off.
- [ ] Upload synthetic media, interrupt and resume it, then verify real scanner results, independent human approval, scheduled publication and immediate removal from feed, manifests and segments.
- [ ] Validate device playback, time restrictions, access controls and API costs under realistic traffic. Measure usage with and without swiping. Test backup restoration and replay pending deletions.
- [ ] Obtain documented child safety, legal, content rights, security and owner approvals. Review [release gates](../documentation/release.md) separately. A passing CI run does not grant permission to launch.

## Scheduled publication

Leave `schedule_due` off for private testing. When enabled on an approved API edge, Terraform provisions a dedicated `pibzu-scheduler` account and sets `PIBZU_SCHEDULER_EMAIL` on the API. The scheduler sends a Google OIDC token with the canonical API origin as its audience. Keep its email distinct from `PIBZU_AUTOMATION_EMAIL` and restrict who can mint tokens for either account.

With a dedicated scheduler, disable the n8n publish-due trigger. The API denies that action to the generation worker and limits the scheduler to POST /api/v1/automation/publish-due. Without a configured scheduler the worker retains its existing publishing trigger. Both modes require automation to be enabled, publishing to be unpaused, and an independently approved video whose scheduled time has arrived.

Before enabling periodic calls, test both identities with synthetic videos in isolation. Verify a paused run returns 409, a second successful call publishes no duplicates, and the audit entry identifies the expected service account. Confirm the scheduler cannot create a job or approve a video.
