# Cloud SQL for PostgreSQL + pgvector (spec §8).
# pgvector is NOT an instance flag — it is enabled per-database with `CREATE EXTENSION vector;`
# (see app/database/migrations/001_init.sql), run once after the instance is up.
#
# Networking: when `private_network` is null (dev default) the instance gets a public IP with NO
# authorized networks, so nothing on the internet can reach it directly — you connect through the
# Cloud SQL Auth Proxy (IAM-authenticated, TLS). Set `private_network` to a VPC self-link for
# prod to use a private IP instead (requires Private Service Access peering on that VPC).
variable "project_id" {
  type = string
}
variable "region" {
  type = string
}
variable "name" {
  type = string
}
variable "tier" {
  type    = string
  default = "db-g1-small"
}
variable "private_network" {
  type    = string
  default = null
}
variable "deletion_protection" {
  type    = bool
  default = true
}
variable "db_user" {
  type    = string
  default = "chatterbox"
}
variable "password_secret_id" {
  type        = string
  description = "Secret Manager secret that stores the generated DB password"
}

resource "random_password" "db" {
  length  = 28
  special = false # alphanumeric: no URL-encoding surprises in DATABASE_URL
}

resource "google_sql_database_instance" "pg" {
  name                = var.name
  project             = var.project_id
  region              = var.region
  database_version    = "POSTGRES_16"
  deletion_protection = var.deletion_protection

  settings {
    tier              = var.tier
    availability_type = "ZONAL"
    disk_autoresize   = true

    backup_configuration {
      enabled                        = true
      point_in_time_recovery_enabled = true
      transaction_log_retention_days = 7
    }

    ip_configuration {
      ipv4_enabled    = var.private_network == null
      private_network = var.private_network
    }
  }
}

resource "google_sql_database" "app" {
  name     = "chatterbox"
  instance = google_sql_database_instance.pg.name
  project  = var.project_id
}

resource "google_sql_user" "app" {
  name     = var.db_user
  instance = google_sql_database_instance.pg.name
  project  = var.project_id
  password = random_password.db.result
}

# Store the generated password as a new version of the (already-created) Secret Manager secret.
resource "google_secret_manager_secret_version" "db_password" {
  secret      = var.password_secret_id
  secret_data = random_password.db.result
}

output "connection_name" {
  value = google_sql_database_instance.pg.connection_name
}
output "instance_name" {
  value = google_sql_database_instance.pg.name
}
output "db_user" {
  value = google_sql_user.app.name
}
output "db_name" {
  value = google_sql_database.app.name
}
output "db_password" {
  value     = random_password.db.result
  sensitive = true
}
