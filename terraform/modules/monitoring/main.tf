# Cloud Monitoring: notification channel, alert policies (Cloud Run 5xx + latency, Cloud SQL CPU),
# a log-based metric for new-PDF ingestion, an optional uptime check, and a dashboard. Spec §13.
variable "project_id" {
  type = string
}
variable "notification_email" {
  type    = string
  default = ""
}
variable "cloud_run_service" {
  type    = string
  default = "chatterbox-api"
}
variable "uptime_host" {
  type    = string
  default = "" # public host (e.g. a load-balancer domain); empty = skip the uptime check
}

resource "google_monitoring_notification_channel" "email" {
  count        = var.notification_email == "" ? 0 : 1
  project      = var.project_id
  display_name = "ChatterBox alerts"
  type         = "email"
  labels = {
    email_address = var.notification_email
  }
}

locals {
  channels = var.notification_email == "" ? [] : [google_monitoring_notification_channel.email[0].id]
}

resource "google_monitoring_alert_policy" "run_5xx" {
  project      = var.project_id
  display_name = "Cloud Run 5xx errors — ${var.cloud_run_service}"
  combiner     = "OR"
  conditions {
    display_name = "5xx request rate > 5/min"
    condition_threshold {
      filter          = "resource.type=\"cloud_run_revision\" AND resource.labels.service_name=\"${var.cloud_run_service}\" AND metric.type=\"run.googleapis.com/request_count\" AND metric.labels.response_code_class=\"5xx\""
      comparison      = "COMPARISON_GT"
      threshold_value = 5
      duration        = "300s"
      aggregations {
        alignment_period   = "60s"
        per_series_aligner = "ALIGN_RATE"
      }
    }
  }
  notification_channels = local.channels
}

resource "google_monitoring_alert_policy" "run_latency" {
  project      = var.project_id
  display_name = "Cloud Run p95 latency — ${var.cloud_run_service}"
  combiner     = "OR"
  conditions {
    display_name = "p95 latency > 2s"
    condition_threshold {
      filter          = "resource.type=\"cloud_run_revision\" AND resource.labels.service_name=\"${var.cloud_run_service}\" AND metric.type=\"run.googleapis.com/request_latencies\""
      comparison      = "COMPARISON_GT"
      threshold_value = 2000
      duration        = "300s"
      aggregations {
        alignment_period   = "60s"
        per_series_aligner = "ALIGN_PERCENTILE_95"
      }
    }
  }
  notification_channels = local.channels
}

resource "google_monitoring_alert_policy" "sql_cpu" {
  project      = var.project_id
  display_name = "Cloud SQL CPU high"
  combiner     = "OR"
  conditions {
    display_name = "CPU > 90%"
    condition_threshold {
      filter          = "resource.type=\"cloudsql_database\" AND metric.type=\"cloudsql.googleapis.com/database/cpu/utilization\""
      comparison      = "COMPARISON_GT"
      threshold_value = 0.9
      duration        = "300s"
      aggregations {
        alignment_period   = "60s"
        per_series_aligner = "ALIGN_MEAN"
      }
    }
  }
  notification_channels = local.channels
}

# Count new-PDF ingestion events emitted by the /documents/ingest-pdf endpoint.
resource "google_logging_metric" "ingest_pdf" {
  project = var.project_id
  name    = "chatterbox_ingest_pdf"
  filter  = "resource.type=\"cloud_run_revision\" AND textPayload:\"ingest-pdf accepted\""
  metric_descriptor {
    metric_kind = "DELTA"
    value_type  = "INT64"
  }
}

resource "google_monitoring_uptime_check_config" "api" {
  count        = var.uptime_host == "" ? 0 : 1
  project      = var.project_id
  display_name = "ChatterBox API /health"
  timeout      = "10s"
  period       = "60s"
  http_check {
    path         = "/api/v1/health"
    port         = 443
    use_ssl      = true
    validate_ssl = true
  }
  monitored_resource {
    type = "uptime_url"
    labels = {
      host       = var.uptime_host
      project_id = var.project_id
    }
  }
}

resource "google_monitoring_dashboard" "main" {
  project = var.project_id
  dashboard_json = jsonencode({
    displayName = "ChatterBox RAG"
    gridLayout = {
      columns = 2
      widgets = [
        {
          title = "Cloud Run request count"
          xyChart = {
            dataSets = [{
              timeSeriesQuery = {
                timeSeriesFilter = {
                  filter      = "resource.type=\"cloud_run_revision\" AND metric.type=\"run.googleapis.com/request_count\""
                  aggregation = { alignmentPeriod = "60s", perSeriesAligner = "ALIGN_RATE" }
                }
              }
            }]
          }
        },
        {
          title = "Cloud Run p95 latency"
          xyChart = {
            dataSets = [{
              timeSeriesQuery = {
                timeSeriesFilter = {
                  filter      = "resource.type=\"cloud_run_revision\" AND metric.type=\"run.googleapis.com/request_latencies\""
                  aggregation = { alignmentPeriod = "60s", perSeriesAligner = "ALIGN_PERCENTILE_95" }
                }
              }
            }]
          }
        },
      ]
    }
  })
}

output "dashboard_id" {
  value = google_monitoring_dashboard.main.id
}
