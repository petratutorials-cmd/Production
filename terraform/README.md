# Terraform — ChatterBox RAG infrastructure

Reusable modules (`modules/`) composed per environment (`environments/{dev,staging,prod}`).
State is remote in GCS with locking + encryption. **Nothing is applied without explicit authorization
(spec rule 15).** GitHub Actions authenticates via Workload Identity Federation (no long-lived keys).

Resources: API enablement, GCS buckets (pdfs/artifacts/images/eval), Cloud SQL Postgres+pgvector
(private IP, backups, PITR), KMS + Secret Manager, Artifact Registry, Cloud Run, least-privilege IAM.

## Apply (dev)
```
cd environments/dev
cp terraform.tfvars.example terraform.tfvars   # fill in project_id, network, image
terraform init
terraform plan
terraform apply      # only after approval
```
