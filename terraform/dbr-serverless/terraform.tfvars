# Shared by every environment (always auto-loaded).
# Per-environment values live in <env>.tfvars -- always pass the one matching the
# active TF workspace:  terraform plan -var-file=$(terraform workspace show).tfvars
# (safety.tf refuses to run if they don't match).

workspace_profiles = {
  "prod" = "94290_2026" # real course workspace (students!)
  "dev"  = "94290_dev"  # test workspace in rg databricks_test_ws, a few test users
}
