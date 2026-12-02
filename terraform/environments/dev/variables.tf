variable "project_id" { type = string }

variable "region" {
  type    = string
  default = "us-central1"
}

variable "name_prefix" {
  type    = string
  default = "chatterbox-dev"
}

# null => Cloud SQL public IP reached via the Cloud SQL Auth Proxy (dev). Set a VPC self-link for prod.
variable "network" {
  type    = string
  default = null
}

variable "db_tier" {
  type    = string
  default = "db-g1-small"
}

# Dev instances are destroyable; flip to true for staging/prod.
variable "deletion_protection" {
  type    = bool
  default = false
}

# Cloud Run is only deployed once a real image is in Artifact Registry.
variable "deploy_api" {
  type    = bool
  default = false
}

variable "api_image" {
  type    = string
  default = ""
}

# Monitoring: email for alert notifications, and a public host for the uptime check (empty = skip).
variable "alert_email" {
  type    = string
  default = ""
}

variable "uptime_host" {
  type    = string
  default = ""
}
