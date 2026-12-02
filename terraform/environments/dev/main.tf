# Dev environment composition. staging/ and prod/ mirror this with their own tfvars + state prefix.
# Foundation = project APIs, registry, security (KMS+secrets), storage, Cloud SQL, runtime SA + IAM.
# Cloud Run is gated behind var.deploy_api (false until the API image is built and pushed).

module "project" {
  source     = "../../modules/project"
  project_id = var.project_id
}

module "registry" {
  source     = "../../modules/registry"
  project_id = var.project_id
  region     = var.region
  depends_on = [module.project]
}

module "security" {
  source     = "../../modules/security"
  project_id = var.project_id
  region     = var.region
  depends_on = [module.project]
}

module "storage" {
  source      = "../../modules/storage"
  project_id  = var.project_id
  location    = var.region
  name_prefix = var.name_prefix
  kms_key     = module.security.kms_key
  depends_on  = [module.project]
}

module "database" {
  source              = "../../modules/database"
  project_id          = var.project_id
  region              = var.region
  name                = "${var.name_prefix}-pg"
  tier                = var.db_tier
  private_network     = var.network # null in dev -> public IP via Cloud SQL Auth Proxy
  deletion_protection = var.deletion_protection
  password_secret_id  = module.security.db_password_secret_id
  depends_on          = [module.project]
}

# Least-privilege runtime service account for the API (created now; used by Cloud Run later).
resource "google_service_account" "api" {
  project      = var.project_id
  account_id   = "${var.name_prefix}-api"
  display_name = "ChatterBox API runtime"
}

resource "google_project_iam_member" "api_roles" {
  for_each = toset([
    "roles/cloudsql.client",
    "roles/secretmanager.secretAccessor",
    "roles/storage.objectAdmin",
    "roles/logging.logWriter",
    "roles/monitoring.metricWriter",
  ])
  project = var.project_id
  role    = each.value
  member  = "serviceAccount:${google_service_account.api.email}"
}

# Deployed only when var.deploy_api = true (after an image exists in Artifact Registry).
module "api" {
  count                 = var.deploy_api ? 1 : 0
  source                = "../../modules/cloudrun"
  project_id            = var.project_id
  region                = var.region
  image                 = var.api_image
  service_account_email = google_service_account.api.email
  db_connection_name    = module.database.connection_name
  env = {
    CHATTERBOX_ENVIRONMENT          = "dev"
    CHATTERBOX_GCS_BUCKET_PDFS      = module.storage.bucket_names["pdfs"]
    CHATTERBOX_GCS_BUCKET_ARTIFACTS = module.storage.bucket_names["artifacts"]
    CHATTERBOX_GCS_BUCKET_IMAGES    = module.storage.bucket_names["images"]
  }
}

module "monitoring" {
  source             = "../../modules/monitoring"
  project_id         = var.project_id
  notification_email = var.alert_email
  cloud_run_service  = "chatterbox-api"
  uptime_host        = var.uptime_host
  depends_on         = [module.project]
}

output "db_connection_name" { value = module.database.connection_name }
output "monitoring_dashboard" { value = module.monitoring.dashboard_id }
output "db_user" { value = module.database.db_user }
output "bucket_names" { value = module.storage.bucket_names }
output "registry_repo" { value = "${var.region}-docker.pkg.dev/${var.project_id}/chatterbox" }
output "api_service_account" { value = google_service_account.api.email }

output "deployed_api_image" {
  description = "API image currently managed by this Terraform environment"
  value       = var.deploy_api ? var.api_image : null
}
