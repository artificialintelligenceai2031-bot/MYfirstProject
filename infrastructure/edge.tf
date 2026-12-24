locals {
  edge = length(var.edge_hosts) > 0 ? 1 : 0
}
resource "google_cloud_run_v2_service_iam_member" "public_edge" {
  for_each = var.edge_hosts
  name     = google_cloud_run_v2_service.app[each.key].name
  location = var.region
  role     = "roles/run.invoker"
  member   = "allUsers"
  lifecycle {
    precondition {
      condition     = var.public_launch_approved && var.app_check && local.has_review && (each.key != "api" || (length(var.viewer_countries) > 0 && var.api_url == "https://${each.value}"))
      error_message = "Public exposure requires explicit owner signoff, App Check, a review endpoint and matching API host with reviewed viewer countries."
    }
  }
}

resource "google_compute_region_network_endpoint_group" "run" {
  for_each              = var.edge_hosts
  name                  = "pibzu-${each.key}"
  region                = var.region
  network_endpoint_type = "SERVERLESS"
  cloud_run { service = google_cloud_run_v2_service.app[each.key].name }
}

resource "google_compute_security_policy" "edge" {
  count = local.edge
  name  = "pibzu-edge"
  rule {
    action   = "allow"
    priority = 2147483647
    match {
      versioned_expr = "SRC_IPS_V1"
      config { src_ip_ranges = ["*"] }
    }
  }
  rule {
    # Reject caller-provided region headers before the load balancer adds its own.
    priority = 900
    action   = "deny(403)"
    match {
      expr { expression = "has(request.headers['x-pibzu-region'])" }
    }
  }
  rule {
    priority = 1000
    action   = "throttle"
    match {
      versioned_expr = "SRC_IPS_V1"
      config { src_ip_ranges = ["*"] }
    }
    rate_limit_options {
      conform_action = "allow"
      exceed_action  = "deny(429)"
      enforce_on_key = "IP"
      rate_limit_threshold {
        count        = 1200
        interval_sec = 60
      }
    }
  }
  depends_on = [google_project_service.enabled]
}

resource "google_compute_backend_service" "edge" {
  for_each              = var.edge_hosts
  name                  = "pibzu-${each.key}"
  load_balancing_scheme = "EXTERNAL_MANAGED"
  protocol              = "HTTP"
  security_policy       = google_compute_security_policy.edge[0].id
  backend { group = google_compute_region_network_endpoint_group.run[each.key].id }
  # Bypass cache for all API and media requests to preserve moderation revocation.
  custom_request_headers = each.key == "api" ? ["X-Pibzu-Region:{client_region}"] : []
  enable_cdn             = each.key != "api"
  dynamic "cdn_policy" {
    for_each = each.key != "api" ? [1] : []
    content {
      cache_mode = "USE_ORIGIN_HEADERS"
      cache_key_policy {
        include_host         = true
        include_protocol     = true
        include_query_string = true
      }
      negative_caching  = false
      serve_while_stale = 0
    }
  }
}

resource "google_compute_url_map" "edge" {
  count           = local.edge
  name            = "pibzu-edge"
  default_service = google_compute_backend_service.edge[sort(keys(var.edge_hosts))[0]].id
  dynamic "host_rule" {
    for_each = var.edge_hosts
    content {
      hosts        = [host_rule.value]
      path_matcher = host_rule.key
    }
  }
  dynamic "path_matcher" {
    for_each = var.edge_hosts
    content {
      name            = path_matcher.key
      default_service = google_compute_backend_service.edge[path_matcher.key].id
    }
  }
}

resource "google_compute_managed_ssl_certificate" "edge" {
  count = local.edge
  name  = "pibzu-${substr(sha256(jsonencode(var.edge_hosts)), 0, 12)}"
  managed { domains = values(var.edge_hosts) }
  lifecycle { create_before_destroy = true }
  depends_on = [google_project_service.enabled]
}
resource "google_compute_target_https_proxy" "edge" {
  count            = local.edge
  name             = "pibzu-edge"
  url_map          = google_compute_url_map.edge[0].id
  ssl_certificates = [google_compute_managed_ssl_certificate.edge[0].id]
}
resource "google_compute_global_address" "edge" {
  count      = local.edge
  name       = "pibzu-edge"
  depends_on = [google_project_service.enabled]
}
resource "google_compute_global_forwarding_rule" "https" {
  count                 = local.edge
  name                  = "pibzu-https"
  ip_address            = google_compute_global_address.edge[0].address
  target                = google_compute_target_https_proxy.edge[0].id
  port_range            = "443"
  load_balancing_scheme = "EXTERNAL_MANAGED"
}

output "edge_ip" { value = one(google_compute_global_address.edge[*].address) }
