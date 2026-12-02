# Cloud Run service for the API (spec §3/§12). Deployed only once a real image exists
# (gated by var.deploy_api in the environment). Internal ingress — front with a load balancer / IAP.
variable "project_id" {
  type = string
}
variable "region" {
  type = string
}
variable "image" {
  type = string
}
variable "service_account_email" {
  type = string
}
variable "db_connection_name" {
  type = string
}
variable "env" {
  type    = map(string)
  default = {}
}

resource "google_cloud_run_v2_service" "api" {
  name     = "chatterbox-api"
  project  = var.project_id
  location = var.region
  ingress  = "INGRESS_TRAFFIC_INTERNAL_LOAD_BALANCER"

  template {
    service_account = var.service_account_email

    scaling {
      min_instance_count = 0
      max_instance_count = 10
    }

    volumes {
      name = "cloudsql"
      cloud_sql_instance {
        instances = [var.db_connection_name]
      }
    }

    containers {
      image = var.image

      ports {
        container_port = 8080
      }

      dynamic "env" {
        for_each = var.env
        content {
          name  = env.key
          value = env.value
        }
      }

      resources {
        limits = {
          cpu    = "2"
          memory = "2Gi"
        }
      }
    }
  }
}

output "uri" {
  value = google_cloud_run_v2_service.api.uri
}
