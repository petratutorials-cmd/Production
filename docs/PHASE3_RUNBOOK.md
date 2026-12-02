# Phase 3 — Provision the GCP foundation (dev) with Terraform

Run these from your **VSCode terminal**, where `gcloud` is authenticated to project **chatterBox**.
Claude can't run them for you — your GCP credentials live on your machine, not in the session.

**What gets created (foundation only):** 4 GCS buckets (CMEK), Artifact Registry repo, KMS keyring+key,
3 Secret Manager secrets, a Cloud SQL **PostgreSQL 16 + pgvector** instance (`db-g1-small`, public IP
reached only via the Cloud SQL Auth Proxy), the app database + user (password auto-generated into
Secret Manager), and a least-privilege runtime service account. **Cloud Run is NOT deployed yet**
(`deploy_api = false`) — that happens in Phase 4 once the API image is built and pushed.

**Rough dev cost:** ~$35–45/mo, almost all the Cloud SQL instance. Buckets/KMS/Secrets/Registry are
cents at this scale. `terraform destroy` tears it all down (dev has `deletion_protection = false`).

---

## 0. Prerequisites (once)

```bash
terraform version          # need >= 1.6
gcloud auth login                       # user login
gcloud auth application-default login   # ADC — this is what Terraform actually uses
export PROJECT_ID="$(gcloud config get-value project)"
echo "$PROJECT_ID"         # confirm it's the chatterBox project id
```

## 1. Bootstrap state bucket + base APIs (idempotent)

```bash
bash terraform/scripts/bootstrap.sh "$PROJECT_ID" us-central1
```

## 2. Set your project id in tfvars

```bash
cd terraform/environments/dev
cp terraform.tfvars.example terraform.tfvars
# edit terraform.tfvars -> project_id = "<your real project id>"
```

## 3. Init (pass the state bucket name)

```bash
terraform init -backend-config="bucket=${PROJECT_ID}-tfstate"
```

## 4. Plan and review

```bash
terraform plan -out tfplan
```
Expect ~20 resources to **add**, 0 to change/destroy. Skim for: `google_sql_database_instance.pg`,
4× `google_storage_bucket`, `google_kms_crypto_key`, 3× `google_secret_manager_secret`,
`google_artifact_registry_repository`, `google_service_account.api`, and the API-enable resources.
There should be **no** `google_cloud_run_v2_service` (that's Phase 4).

## 5. Apply (this is the step that creates billable resources)

```bash
terraform apply tfplan
```
Cloud SQL takes ~5–10 min. When it finishes:

```bash
terraform output        # db_connection_name, bucket_names, registry_repo, api_service_account
```

## 6. Enable pgvector + create the schema

The instance has no public authorized networks, so connect through the Cloud SQL Auth Proxy.

```bash
# Install the proxy if needed: https://cloud.google.com/sql/docs/postgres/sql-proxy
CONN="$(terraform output -raw db_connection_name)"
cloud-sql-proxy "$CONN" &          # listens on 127.0.0.1:5432

# password Terraform generated and stored:
gcloud secrets versions access latest --secret=db-password      # copy it

# apply the migration (creates EXTENSION vector + tables + the halfvec HNSW index):
psql "host=127.0.0.1 port=5432 user=chatterbox dbname=chatterbox" \
  -f ../../../app/database/migrations/001_init.sql
# (paste the password when prompted)
```
Verify: `\dx` should list `vector`; `\d chunks` should show the `embedding` column and
`ix_chunks_embedding_hnsw`.

## 7. Load the app secrets (OpenAI, Cohere)

```bash
printf %s "$OPENAI_API_KEY" | gcloud secrets versions add openai-api-key --data-file=-
printf %s "$COHERE_API_KEY" | gcloud secrets versions add cohere-api-key --data-file=-   # optional
```

---

## Teardown (dev)

```bash
cd terraform/environments/dev
terraform destroy
```

## Next (Phase 4 — deploy the API)

Build & push the image to `${registry_repo}:<tag>`, then re-apply with
`-var deploy_api=true -var api_image=<image>` (or set them in tfvars). The `deploy.yml` GitHub Action
automates build → push → Cloud Run once you add the repo secrets. Ask me and I'll walk it with you.
