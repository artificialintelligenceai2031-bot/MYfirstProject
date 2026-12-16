locals {
  services = toset([
    "artifactregistry", "compute", "run", "firestore", "storage", "secretmanager",
    "transcoder", "cloudtasks", "pubsub", "cloudscheduler", "logging", "monitoring",
    "firebase", "identitytoolkit", "firebaseappcheck", "iam", "iamcredentials",
    "billingbudgets", "aiplatform", "texttospeech", "speech"
  ])
  api_enabled = contains(keys(var.images), "api")
}

resource "google_project_service" "enabled" {
  for_each           = local.services
  service            = "${each.value}.googleapis.com"
  disable_on_destroy = false
}

resource "google_service_account" "identity" {
  for_each   = toset(["api", "studio", "automation", "review"])
  account_id = "pibzu-${each.value}"
  depends_on = [google_project_service.enabled]
}

resource "google_artifact_registry_repository" "images" {
  location      = var.region
  repository_id = "pibzu"
  format        = "DOCKER"
  depends_on    = [google_project_service.enabled]
}

resource "google_firestore_database" "app" {
  name                              = "(default)"
  location_id                       = var.region
  type                              = "FIRESTORE_NATIVE"
  point_in_time_recovery_enablement = "POINT_IN_TIME_RECOVERY_ENABLED"
  delete_protection_state           = "DELETE_PROTECTION_ENABLED"
  depends_on                        = [google_project_service.enabled]
  lifecycle { prevent_destroy = true }
}

resource "google_firestore_backup_schedule" "daily" {
  database  = google_firestore_database.app.name
  retention = "604800s"
  daily_recurrence {}
}

resource "google_project_iam_member" "api_data" {
  for_each = toset(["roles/datastore.user", "roles/firebaseauth.viewer"])
  role     = each.key
  member   = "serviceAccount:${google_service_account.identity["api"].email}"
  project  = var.project_id
}

resource "google_storage_bucket" "media" {
  name                        = "${var.project_id}-pibzu-media"
  location                    = var.region
  uniform_bucket_level_access = true
  public_access_prevention    = "enforced"
  force_destroy               = false
  soft_delete_policy { retention_duration_seconds = 604800 }
  lifecycle_rule {
    action { type = "Delete" }
    condition {
      age            = 2
      matches_prefix = ["pending/"]
    }
  }
  lifecycle { prevent_destroy = true }
  depends_on = [google_project_service.enabled]
}

resource "google_storage_bucket_iam_member" "api_media" {
  bucket = google_storage_bucket.media.name
  role   = "roles/storage.objectAdmin"
  member = "serviceAccount:${google_service_account.identity["api"].email}"
}

resource "google_secret_manager_secret" "review" {
  secret_id = "pibzu-review-hmac"
  replication {
    auto {}
  }
  depends_on = [google_project_service.enabled]
}
resource "google_secret_manager_secret_iam_member" "api" {
  secret_id = google_secret_manager_secret.review.id
  member    = "serviceAccount:${google_service_account.identity["api"].email}"
  role      = "roles/secretmanager.secretAccessor"
}

resource "google_pubsub_topic" "events" {
  name                       = "pibzu-media-events"
  message_retention_duration = "86400s"
  depends_on                 = [google_project_service.enabled]
}
resource "google_cloud_tasks_queue" "reviews" {
  name     = "pibzu-reviews"
  location = var.region
  rate_limits {
    max_concurrent_dispatches = 2
    max_dispatches_per_second = 1
  }
  retry_config {
    max_attempts  = 5
    min_backoff   = "10s"
    max_backoff   = "600s"
    max_doublings = 4
  }
  depends_on = [google_project_service.enabled]
}

output "registry" { value = "${var.region}-docker.pkg.dev/${var.project_id}/${google_artifact_registry_repository.images.repository_id}" }
output "automation_email" { value = google_service_account.identity["automation"].email }
output "bucket" { value = google_storage_bucket.media.name }
