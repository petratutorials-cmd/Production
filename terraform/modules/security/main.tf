# KMS keyring/key (encryption) + Secret Manager secrets (app credentials). Keep the two separate.
variable "project_id" {
  type = string
}
variable "region" {
  type = string
}
variable "secrets" {
  type    = list(string)
  default = ["openai-api-key", "cohere-api-key", "db-password"]
}

resource "google_kms_key_ring" "ring" {
  name     = "chatterbox"
  project  = var.project_id
  location = var.region
}

resource "google_kms_crypto_key" "key" {
  name            = "chatterbox-data"
  key_ring        = google_kms_key_ring.ring.id
  rotation_period = "7776000s" # 90 days
}

resource "google_secret_manager_secret" "s" {
  for_each  = toset(var.secrets)
  project   = var.project_id
  secret_id = each.value
  replication {
    auto {}
  }
}

output "kms_key" {
  value = google_kms_crypto_key.key.id
}

# IDs of the empty secrets; app credentials are added as versions out of band (or by the DB module).
output "secret_ids" {
  value = { for k, s in google_secret_manager_secret.s : k => s.id }
}
output "db_password_secret_id" {
  value = google_secret_manager_secret.s["db-password"].id
}
