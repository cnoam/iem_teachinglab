resource "terraform_data" "workspace_validation" {
  lifecycle {
    precondition {
      condition = contains(keys(var.workspace_profiles), terraform.workspace)

      error_message = <<EOT
CRITICAL ERROR: Workspace Mismatch
The active Terraform workspace is '${terraform.workspace}', but this workspace is not defined in your 'workspace_profiles' variable.

To fix this:
1. Run 'terraform workspace list' to see available environments.
2. Run 'terraform workspace select <name>' to switch to a valid environment.
3. Or, add '${terraform.workspace}' to your 'workspace_profiles' map in your .tfvars file.
EOT
    }

    precondition {
      condition = var.env == terraform.workspace

      error_message = <<EOT
CRITICAL ERROR: tfvars / workspace mismatch
The active Terraform workspace is '${terraform.workspace}', but the variables were loaded for env '${var.env}'.
Applying another environment's tfvars (catalog, users file) here could delete every student in this workspace.

Use the matching file:  terraform plan -var-file=${terraform.workspace}.tfvars
EOT
    }
  }
}
