variable "project_id" {
  type = string
}
variable "region" {
  type    = string
  default = "us-central1"
}
variable "images" {
  description = "Use immutable Artifact Registry image digests. Start with an empty map to bootstrap infrastructure."
  type        = map(string)
  default     = {}
  validation {
    condition     = alltrue([for k, v in var.images : contains(["api", "creator", "admin"], k) && can(regex("@sha256:[0-9a-f]{64}$", v))])
    error_message = "Expected api, creator or admin Cloud Run image by digest."
  }
}
variable "api_url" {
  description = "Canonical HTTPS URL without trailing slash (required when deploying api)."
  type        = string
  default     = ""
  validation {
    condition     = var.api_url == "" || can(regex("^https://[a-z0-9.-]+$", var.api_url))
    error_message = "Use a bare HTTPS origin."
  }
}
variable "origins" {
  description = "Exact HTTPS origins for studio and viewer CORS."
  type        = set(string)
  default     = []
  validation {
    condition     = alltrue([for url in var.origins : can(regex("^https://[a-z0-9.-]+$", url))])
    error_message = "Wildcards and non-HTTPS origins are forbidden."
  }
}
variable "review_url" {
  type    = string
  default = ""
  validation {
    condition     = var.review_url == "" || startswith(var.review_url, "https://")
    error_message = "Use an HTTPS endpoint."
  }
}
variable "app_check" {
  description = "Activate after provisioning and testing App Check on every client."
  type        = bool
  default     = false
}
variable "app_check_ids" {
  description = "Exact Firebase App IDs for approved Android, viewer and studio clients."
  type        = set(string)
  default     = []
  validation {
    condition     = alltrue([for id in var.app_check_ids : can(regex("^1:[0-9]+:(android|web):[0-9A-Fa-f]+$", id))])
    error_message = "Use Firebase Android or web App IDs, without wildcards."
  }
}
variable "schedule_due" {
  description = "Invoke publish-due for approved, previously scheduled content only."
  type        = bool
  default     = false
}
variable "edge_hosts" {
  description = "Opt-in load balancer hosts for individually reviewed Cloud Run services. Opens these services to public traffic through the load balancer."
  type        = map(string)
  default     = {}
  validation {
    condition     = length(distinct(values(var.edge_hosts))) == length(var.edge_hosts) && alltrue([for h in values(var.edge_hosts) : can(regex("^[a-z0-9.-]+$", h))])
    error_message = "Use distinct DNS names."
  }
}
variable "public_launch_approved" {
  description = "Set only after security, safety, compliance and owner signoff."
  type        = bool
  default     = false
}
variable "alert_email" {
  type    = string
  default = ""
}
variable "billing_account" {
  type    = string
  default = ""
}
variable "budget_usd" {
  type    = number
  default = 200
}

variable "viewer_countries" {
  type        = set(string)
  default     = []
  description = "Reviewed viewer regions allowed at the API edge. Admin approval is also required."
  validation {
    condition     = alltrue([for code in var.viewer_countries : can(regex("^[A-Z]{2}$", code)) && !contains(["XX", "ZZ"], code)])
    error_message = "Use uppercase two-letter country codes and exclude unknown regions."
  }
}
