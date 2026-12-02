# staging environment
Mirror of `../dev` with its own `terraform.tfvars`, state prefix (`env/staging`), and tighter settings
(prod: `availability_type = REGIONAL`, `min_instance_count >= 1`, stricter IAM). Copy dev's
`*.tf`, set `backend.tf` prefix to `env/staging`, and apply behind the approval gate in the Terraform workflow.
