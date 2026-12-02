# Remote state in GCS (never commit state — spec §4). The bucket is created by the bootstrap step
# and passed at init time so it can include the project id:
#   terraform init -backend-config="bucket=${PROJECT_ID}-tfstate"
terraform {
  backend "gcs" {
    prefix = "env/dev"
  }
}
