variable "project_id" { type = string }
variable "region"     { type = string }
resource "google_artifact_registry_repository" "repo" {
  location      = var.region
  repository_id = "chatterbox"
  format        = "DOCKER"
  project       = var.project_id
}
