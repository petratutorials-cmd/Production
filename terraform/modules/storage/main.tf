# GCS buckets: PDFs / parsed-JSON / images / eval-outputs (spec §4). Versioned, uniform access, CMEK.
variable "project_id" {
  type = string
}
variable "location" {
  type = string
}
variable "name_prefix" {
  type = string
}
variable "kms_key" {
  type    = string
  default = null
}
variable "enable_cmek" {
  description = "Whether to enable customer-managed encryption for GCS buckets"
  type        = bool
  default     = false
}

locals {
  buckets = ["pdfs", "artifacts", "images", "eval"]
}

# CMEK requires the GCS service agent to be able to use the key, or bucket creation fails.
data "google_storage_project_service_account" "gcs" {
  project = var.project_id
}

resource "google_kms_crypto_key_iam_member" "gcs" {
  count         = var.enable_cmek ? 1 : 0
  crypto_key_id = var.kms_key
  role          = "roles/cloudkms.cryptoKeyEncrypterDecrypter"
  member        = "serviceAccount:${data.google_storage_project_service_account.gcs.email_address}"

  lifecycle {
    precondition {
      condition     = var.kms_key != null
      error_message = "kms_key must be provided when enable_cmek is true."
    }
  }
}

resource "google_storage_bucket" "this" {
  for_each                    = toset(local.buckets)
  name                        = "${var.name_prefix}-${each.value}"
  project                     = var.project_id
  location                    = var.location
  uniform_bucket_level_access = true
  force_destroy               = false

  versioning {
    enabled = true
  }

  dynamic "encryption" {
    for_each = var.enable_cmek ? [1] : []
    content {
      default_kms_key_name = var.kms_key
    }
  }

  lifecycle_rule {
    condition {
      age = 365
    }
    action {
      type          = "SetStorageClass"
      storage_class = "NEARLINE"
    }
  }

  depends_on = [google_kms_crypto_key_iam_member.gcs]
}

output "bucket_names" {
  value = { for k, b in google_storage_bucket.this : k => b.name }
}
