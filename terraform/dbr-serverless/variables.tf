variable "env" {
  description = "Which environment this tfvars file is for. Must equal the active TF workspace (checked in safety.tf), so prod.tfvars can only be used in 'prod' and dev.tfvars only in 'dev'."
  type        = string
}

variable "user_names_file" {
  description = "Path to the CSV file of student groups (one row per group). No default: set it in <env>.tfvars, so a dev run can never read the prod roster or vice versa."
  type        = string
}

variable "databricks_profile" {
  description = "The Databricks CLI profile to use."
  type        = string
  default     = "default"
}

variable "workspace_profiles" {
  type        = map(string)
  description = "Maps TF workspace names to ~/.databrickscfg profile names"
}
