variable "review_image" {
  description = "Optional private Cloud Run ClamAV and Gemini reviewer image digest."
  type        = string
  default     = ""
  validation {
    condition     = var.review_image == "" || can(regex("@sha256:[a-f0-9]{64}$", var.review_image))
    error_message = "Use a pinned digest."
  }
}
variable "review_model" {
  description = "Regional Vertex multimodal model approved by the owner."
  type        = string
  default     = ""
}
locals {
  reviewers  = var.review_image == "" ? 0 : 1
  has_review = local.reviewers == 1 || var.review_url != ""
}

resource "google_storage_bucket" "staging" {
  count                       = local.reviewers
  name                        = "${var.project_id}-pibzu-inspect"
  location                    = var.region
  uniform_bucket_level_access = true
  public_access_prevention    = "enforced"
  soft_delete_policy { retention_duration_seconds = 0 }
  lifecycle_rule {
    action { type = "Delete" }
    condition { age = 1 }
  }
  depends_on = [google_project_service.enabled]
}
resource "google_storage_bucket_iam_member" "staging" {
  count  = local.reviewers
  bucket = google_storage_bucket.staging[0].name
  member = "serviceAccount:${google_service_account.identity["review"].email}"
  role   = "roles/storage.objectAdmin"
}
resource "google_project_iam_member" "model" {
  count   = local.reviewers
  member  = "serviceAccount:${google_service_account.identity["review"].email}"
  role    = "roles/aiplatform.user"
  project = var.project_id
}
resource "google_secret_manager_secret_iam_member" "review" {
  count     = local.reviewers
  secret_id = google_secret_manager_secret.review.id
  member    = "serviceAccount:${google_service_account.identity["review"].email}"
  role      = "roles/secretmanager.secretAccessor"
}
resource "google_cloud_run_v2_service" "review" {
  count               = local.reviewers
  name                = "pibzu-review"
  location            = var.region
  deletion_protection = true
  template {
    service_account                  = google_service_account.identity["review"].email
    timeout                          = "300s"
    max_instance_request_concurrency = 1
    scaling {
      min_instance_count = 0
      max_instance_count = 2
    }
    containers {
      image = var.review_image
      ports { container_port = 8101 }
      resources {
        limits = { cpu = "2", memory = "4Gi" }
      }
      dynamic "env" {
        for_each = {
          PIBZU_REVIEW_PROJECT = var.project_id
          PIBZU_REVIEW_REGION  = var.region
          PIBZU_REVIEW_MODEL   = var.review_model
          PIBZU_REVIEW_BUCKET  = google_storage_bucket.staging[0].name
          PIBZU_REVIEW_MAX_MB  = "31"
        }
        content {
          name  = env.key
          value = env.value
        }
      }
      env {
        name = "PIBZU_REVIEW_SECRET"
        value_source {
          secret_key_ref {
            secret  = google_secret_manager_secret.review.secret_id
            version = "latest"
          }
        }
      }
    }
  }
  lifecycle {
    precondition {
      condition     = var.review_url == "" && var.review_model != ""
      error_message = "Configure a model and leave review_url empty for the managed reviewer."
    }
  }
  depends_on = [google_project_iam_member.model, google_storage_bucket_iam_member.staging, google_secret_manager_secret_iam_member.review]
}
resource "google_cloud_run_v2_service_iam_member" "inspect" {
  count    = local.reviewers
  name     = google_cloud_run_v2_service.review[0].name
  location = var.region
  member   = "serviceAccount:${google_service_account.identity["api"].email}"
  role     = "roles/run.invoker"
}
