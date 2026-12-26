mock_provider "google" {}

variables {
  project_id    = "pibzu-validation"
  app_check_ids = ["1:111:web:1234", "1:111:android:abcd"]
}

run "bootstrap" {
  command = plan
  assert {
    condition     = length(google_service_account.scheduler) == 0 && length(google_cloud_scheduler_job.publish) == 0
    error_message = "Scheduling must be opt-in."
  }
  assert {
    condition     = length(google_cloud_run_v2_service.app) == 0 && length(google_cloud_run_v2_service_iam_member.public_edge) == 0
    error_message = "Bootstrap may not expose a service."
  }
  assert {
    condition     = google_storage_bucket.media.public_access_prevention == "enforced" && google_firestore_database.app.delete_protection_state == "DELETE_PROTECTION_ENABLED"
    error_message = "Private storage and deletion protection are required."
  }
}

run "private" {
  command = plan
  variables {
    images  = { api = "us-central1-docker.pkg.dev/pibzu-validation/pibzu/api@sha256:aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa" }
    api_url = "https://api.invalid"
  }
  assert {
    condition     = length(google_cloud_run_v2_service.app) == 1 && length(google_cloud_run_v2_service_iam_member.public_edge) == 0
    error_message = "API deploys privately by default."
  }
}

run "reject_unapproved_exposure" {
  command = plan
  variables {
    images           = { api = "us-central1-docker.pkg.dev/pibzu-validation/pibzu/api@sha256:aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa" }
    api_url          = "https://api.invalid"
    viewer_countries = ["US", "IN"]
    edge_hosts       = { api = "api.invalid" }
  }
  expect_failures = [google_cloud_run_v2_service_iam_member.public_edge["api"]]
}

run "approved_edge" {
  command = plan
  variables {
    images                 = { api = "us-central1-docker.pkg.dev/pibzu-validation/pibzu/api@sha256:aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa", creator = "us-central1-docker.pkg.dev/pibzu-validation/pibzu/creator@sha256:aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa" }
    api_url                = "https://api.invalid"
    viewer_countries       = ["US", "IN"]
    edge_hosts             = { api = "api.invalid", creator = "studio.invalid" }
    review_url             = "https://review.invalid"
    app_check              = true
    public_launch_approved = true
    schedule_due           = true
    alert_email            = "operations@example.invalid"
    billing_account        = "000000-000000-000000"
  }
  assert {
    condition     = local.api_config.PIBZU_APP_CHECK_IDS == "1:111:android:abcd,1:111:web:1234"
    error_message = "Supply the approved Firebase App IDs to FastAPI."
  }
  assert {
    condition     = google_service_account.scheduler[0].account_id != google_service_account.identity["automation"].account_id && google_cloud_scheduler_job.publish[0].http_target[0].oidc_token[0].audience == var.api_url
    error_message = "Use a dedicated scheduler identity and the canonical API audience."
  }
  assert {
    condition     = local.api_config.PIBZU_EDGE_COUNTRIES == "IN,US" && contains(google_compute_backend_service.edge["api"].custom_request_headers, "X-Pibzu-Region:{client_region}") && anytrue([for r in google_compute_security_policy.edge[0].rule : r.priority == 900 && r.action == "deny(403)"])
    error_message = "The API must receive only edge-supplied viewer regions and a reviewed country list."
  }
  assert {
    condition     = !google_compute_backend_service.edge["api"].enable_cdn && google_compute_backend_service.edge["creator"].enable_cdn
    error_message = "Never cache private API media at the edge."
  }
}

run "managed_reviewer" {
  command = plan
  variables {
    images       = { api = "us-central1-docker.pkg.dev/pibzu-validation/pibzu/api@sha256:aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa" }
    api_url      = "https://api.invalid"
    review_image = "us-central1-docker.pkg.dev/pibzu-validation/pibzu/review@sha256:bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb"
    review_model = "candidate-review-model"
  }
  assert {
    condition     = length(google_cloud_run_v2_service.review) == 1 && google_storage_bucket.staging[0].public_access_prevention == "enforced"
    error_message = "Stage private review files only in the isolated bucket."
  }
}

run "reject_edge_without_app_check" {
  command = plan
  variables {
    images                 = { api = "us-central1-docker.pkg.dev/pibzu-validation/pibzu/api@sha256:aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa" }
    api_url                = "https://api.invalid"
    viewer_countries       = ["US", "IN"]
    edge_hosts             = { api = "api.invalid" }
    review_url             = "https://review.invalid"
    public_launch_approved = true
  }
  expect_failures = [google_cloud_run_v2_service_iam_member.public_edge["api"]]
}

run "reject_edge_without_reviewer" {
  command = plan
  variables {
    images                 = { api = "us-central1-docker.pkg.dev/pibzu-validation/pibzu/api@sha256:aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa" }
    api_url                = "https://api.invalid"
    viewer_countries       = ["US", "IN"]
    edge_hosts             = { api = "api.invalid" }
    app_check              = true
    public_launch_approved = true
  }
  expect_failures = [google_cloud_run_v2_service_iam_member.public_edge["api"]]
}

run "reject_private_scheduler" {
  command = plan
  variables {
    images       = { api = "us-central1-docker.pkg.dev/pibzu-validation/pibzu/api@sha256:aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa" }
    api_url      = "https://api.invalid"
    schedule_due = true
  }
  expect_failures = [google_cloud_scheduler_job.publish[0]]
}

run "reject_unknown_region" {
  command = plan
  variables { viewer_countries = ["ZZ"] }
  expect_failures = [var.viewer_countries]
}

run "reject_edge_without_viewer_markets" {
  command = plan
  variables {
    images                 = { api = "us-central1-docker.pkg.dev/pibzu-validation/pibzu/api@sha256:aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa" }
    api_url                = "https://api.invalid"
    edge_hosts             = { api = "api.invalid" }
    review_url             = "https://review.invalid"
    app_check              = true
    public_launch_approved = true
  }
  expect_failures = [google_cloud_run_v2_service_iam_member.public_edge["api"]]
}

run "reject_missing_app_ids" {
  command = plan
  variables {
    images        = { api = "us-central1-docker.pkg.dev/pibzu-validation/pibzu/api@sha256:aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa" }
    api_url       = "https://api.invalid"
    app_check     = true
    app_check_ids = []
  }
  expect_failures = [google_cloud_run_v2_service.app["api"]]
}

run "reject_wildcard_app_ids" {
  command = plan
  variables { app_check_ids = ["1:111:web:*"] }
  expect_failures = [var.app_check_ids]
}
