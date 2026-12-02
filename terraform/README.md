# Terraform and GitHub Actions

The [Build, test and deploy workflow](../.github/workflows/pipeline.yml) runs Python
unit, API and offline end-to-end tests, validates Terraform without cloud
credentials, and builds the API, worker and frontend images on pull requests and
pushes to `master`. The API image also gets an HTTP health check.

The Terraform root in `environments/dev` manages the GCP dev stack. Staging and
production currently contain placeholders.

## Set up the dev release environment

1. From an authorized GCP account, bootstrap the existing project and its
   versioned state bucket with `bash terraform/scripts/bootstrap.sh PROJECT_ID [REGION]`.
2. Configure [Workload Identity Federation](https://github.com/google-github-actions/auth#workload-identity-federation)
   for a deployment service account. Restrict its provider to this repository
   (GitHub repository ID `1480078669`), the `refs/heads/master` ref, and
   the subject `repo:petratutorials-cmd/Production:environment:gcp-dev`.
   Give the service account access to the state bucket, permissions to manage the
   resources in the dev Terraform root, Artifact Registry write access, and
   permission to act as the Cloud Run runtime service account.
3. In **Settings → Environments**, create `gcp-dev`, restrict deployments to
   `master`, and configure a required reviewer before using the apply or deploy
   operations. Set these environment variables:

   | Variable | Value |
   | --- | --- |
   | `GCP_PROJECT_ID` | Existing GCP project ID |
   | `WIF_PROVIDER` | Full workload identity provider resource name |
   | `DEPLOY_SA` | Deployment service account email |
   | `GCP_REGION` | Optional. Defaults to `us-central1` |
   | `GCP_NAME_PREFIX` | Optional. Defaults to `chatterbox-dev`. Choose a globally unique prefix for a new stack because GCS bucket names are global. Keep it stable for an existing stack. |

## Run from the Actions tab

Select **Build, test and deploy → Run workflow**, choose `master`, and select an operation.

| Operation | Behavior |
| --- | --- |
| `plan` | Plans against GCS state and reports action counts in the run summary. |
| `apply-foundation` | Applies the saved Terraform plan after authorization. Run this first on a fresh stack to create Artifact Registry and the other foundation resources. An API previously deployed by this workflow retains its image. |
| `deploy-api` | Builds and smoke-tests the release image, publishes it to Artifact Registry, and applies its digest to Cloud Run through Terraform. |

The environment approval gates the cloud job. Apply operations reject plans
that delete or replace resources. Detailed plans and apply logs stay on the
temporary runner because they can contain sensitive data. Use an authenticated
terminal to inspect a full plan or investigate cloud errors:

```bash
cd terraform/environments/dev
export TF_VAR_project_id=YOUR_PROJECT_ID
terraform init -backend-config="bucket=${TF_VAR_project_id}-tfstate"
terraform plan
```

For an existing deployment, also set `TF_VAR_deploy_api=true` and
`TF_VAR_api_image` to the current image before using the terminal plan command.
Match the region and name prefix to the existing stack.

The workflow checks container health locally. Cloud Run uses internal ingress.
Database schema initialization, live model credentials, and loading the lesson
corpus are separate application setup steps.
