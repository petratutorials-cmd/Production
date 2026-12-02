# Enable required GCP APIs on an existing project (do not create duplicate projects — spec §4).
variable "project_id" { type = string }
variable "apis" {
  type = list(string)
  default = [
    "run.googleapis.com", "sqladmin.googleapis.com", "storage.googleapis.com",
    "secretmanager.googleapis.com", "cloudkms.googleapis.com",
    "artifactregistry.googleapis.com", "compute.googleapis.com",
    "servicenetworking.googleapis.com", "logging.googleapis.com", "monitoring.googleapis.com",
  ]
}
resource "google_project_service" "this" {
  for_each           = toset(var.apis)
  project            = var.project_id
  service            = each.value
  disable_on_destroy = false
}
