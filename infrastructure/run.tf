locals {
  api_config = {
    PIBZU_EDGE_COUNTRIES      = contains(keys(var.edge_hosts), "api") ? join(",", sort(tolist(var.viewer_countries))) : ""
    GOOGLE_CLOUD_PROJECT      = var.project_id
    PIBZU_PUBLIC_URL          = var.api_url
    PIBZU_ORIGINS             = join(",", sort(tolist(var.origins)))
    PIBZU_REVIEW_URL          = local.reviewers == 1 ? "${google_cloud_run_v2_service.review[0].uri}/inspect" : var.review_url
    PIBZU_REVIEW_AUDIENCE     = local.reviewers == 1 ? google_cloud_run_v2_service.review[0].uri : ""
    PIBZU_MEDIA_BUCKET        = google_storage_bucket.media.name
    PIBZU_FIRESTORE           = "1"
    PIBZU_AUTOMATION_EMAIL    = google_service_account.identity["automation"].email
    PIBZU_SCHEDULER_EMAIL     = var.schedule_due ? google_service_account.scheduler[0].email : ""
    PIBZU_AUTOMATION_AUDIENCE = var.api_url
    PIBZU_APP_CHECK_IDS       = join(",", sort(tolist(var.app_check_ids)))
    PIBZU_APP_CHECK           = var.app_check ? "1" : "0"
  }
}
resource "google_cloud_run_v2_service" "app" {
  for_each            = var.images
  name                = "pibzu-${each.key}"
  location            = var.region
  ingress             = contains(keys(var.edge_hosts), each.key) ? "INGRESS_TRAFFIC_INTERNAL_LOAD_BALANCER" : "INGRESS_TRAFFIC_ALL"
  deletion_protection = true
  template {
    service_account                  = google_service_account.identity[each.key == "api" ? "api" : "studio"].email
    timeout                          = "900s"
    max_instance_request_concurrency = each.key == "api" ? 4 : 40
    scaling {
      min_instance_count = 0
      max_instance_count = 5
    }
    containers {
      image = each.value
      ports { container_port = 8080 }
      resources {
        limits   = { cpu = "2", memory = each.key == "api" ? "4Gi" : "1Gi" }
        cpu_idle = true
      }
      dynamic "env" {
        for_each = each.key == "api" ? local.api_config : {}
        content {
          name  = env.key
          value = env.value
        }
      }
      dynamic "env" {
        for_each = each.key == "api" && local.has_review ? [1] : []
        content {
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
  }
  depends_on = [google_project_service.enabled, google_project_iam_member.api_data, google_storage_bucket_iam_member.api_media, google_secret_manager_secret_iam_member.api, google_firestore_database.app]
  lifecycle {
    precondition {
      condition     = each.key != "api" || !var.app_check || length(var.app_check_ids) > 0
      error_message = "List approved Firebase App IDs before enabling App Check."
    }
    precondition {
      condition     = each.key != "api" || var.api_url != ""
      error_message = "Configure api_url before deploying the API."
    }
  }
}

resource "google_cloud_run_v2_service_iam_member" "automation" {
  count    = local.api_enabled ? 1 : 0
  location = var.region
  name     = google_cloud_run_v2_service.app["api"].name
  role     = "roles/run.invoker"
  member   = "serviceAccount:${google_service_account.identity["automation"].email}"
}

# Run IAM and Pibzu each validate tokens. Use a separate bridge for private Run
# (X-Serverless-Authorization), or the explicitly approved API load balancer.
resource "google_service_account" "scheduler" {
  count      = var.schedule_due ? 1 : 0
  account_id = "pibzu-scheduler"
  depends_on = [google_project_service.enabled]
}

resource "google_cloud_scheduler_job" "publish" {
  count     = var.schedule_due ? 1 : 0
  name      = "pibzu-publish-due"
  region    = var.region
  schedule  = "*/5 * * * *"
  time_zone = "Etc/UTC"
  http_target {
    http_method = "POST"
    uri         = "${var.api_url}/api/v1/automation/publish-due"
    headers     = { "Content-Type" = "application/json" }
    body        = base64encode("{}")
    oidc_token {
      service_account_email = google_service_account.scheduler[0].email
      audience              = var.api_url
    }
  }
  lifecycle {
    precondition {
      condition     = var.public_launch_approved && lookup(var.edge_hosts, "api", "") != "" && var.api_url == "https://${lookup(var.edge_hosts, "api", "")}"
      error_message = "The scheduler needs an approved API edge host and matching canonical URL."
    }
  }
  depends_on = [google_cloud_run_v2_service.app]
}
output "urls" { value = { for key, svc in google_cloud_run_v2_service.app : key => svc.uri } }
