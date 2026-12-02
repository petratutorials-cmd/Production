# prod environment
Mirror of `../dev` with its own `terraform.tfvars`, state prefix (`env/prod`), and tighter settings
(prod: `availability_type = REGIONAL`, `min_instance_count >= 1`, stricter IAM). Copy dev's
`*.tf`, set `backend.tf` prefix to `env/prod`, and apply behind the approval gate in the Terraform workflow.
