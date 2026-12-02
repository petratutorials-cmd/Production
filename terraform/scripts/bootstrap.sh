#!/usr/bin/env bash
# One-time bootstrap before `terraform init`: enables the APIs Terraform needs to manage everything
# else, and creates the versioned GCS bucket that holds remote state. Safe to re-run (idempotent).
#
#   bash terraform/scripts/bootstrap.sh <PROJECT_ID> [REGION]
set -euo pipefail

PROJECT_ID="${1:?Usage: bootstrap.sh <PROJECT_ID> [REGION]}"
REGION="${2:-us-central1}"

echo ">> Setting active project: $PROJECT_ID"
gcloud config set project "$PROJECT_ID" >/dev/null

echo ">> Enabling bootstrap APIs (Terraform enables the rest)"
gcloud services enable \
  serviceusage.googleapis.com \
  cloudresourcemanager.googleapis.com \
  storage.googleapis.com \
  iam.googleapis.com \
  --project "$PROJECT_ID"

BUCKET="gs://${PROJECT_ID}-tfstate"
if gcloud storage buckets describe "$BUCKET" >/dev/null 2>&1; then
  echo ">> State bucket already exists: $BUCKET"
else
  echo ">> Creating state bucket: $BUCKET"
  gcloud storage buckets create "$BUCKET" \
    --project "$PROJECT_ID" \
    --location "$REGION" \
    --uniform-bucket-level-access
  gcloud storage buckets update "$BUCKET" --versioning
fi

echo
echo "Bootstrap complete."
echo "  State bucket : $BUCKET"
echo "  Next         : cd terraform/environments/dev && terraform init -backend-config=\"bucket=${PROJECT_ID}-tfstate\""
