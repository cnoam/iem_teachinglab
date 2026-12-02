# Serverless compute requires Unity Catalog; this flag defaults to true here.
variable "enable_unified_catalog_isolation" {
  description = "Enables UC schemas, SQL Warehouse, and SP secrets per group. Should stay true for serverless."
  type        = bool
  default     = true
}

variable "sql_warehouse_name" {
  description = "Name of the shared SQL Warehouse"
  type        = string
  default     = "Shared Student Warehouse"
}

variable "sql_warehouse_serverless" {
  description = "Run the shared student SQL warehouse as serverless. Required in a Serverless-only workspace (no classic VMs, e.g. dev); prod (hybrid workspace) keeps its classic PRO warehouse."
  type        = bool
  default     = false
}

variable "enable_group_volumes" {
  description = "Per-group read/write file storage: a managed UC volume /Volumes/<catalog>/schema_NN/files per group. Off by default so a mid-semester prod apply (roster change) doesn't roll it out by accident."
  type        = bool
  default     = false
}

variable "catalog_name" {
  description = "The Unity Catalog name where schemas will be created."
  type        = string
}

variable "enable_course_data" {
  description = "Create the shared read-only course-data volumes (course_data.tf). Their storage credential and external locations are metastore-wide names, shared with every workspace on the same metastore -- so enable this in ONE workspace only (prod)."
  type        = bool
  default     = false
}

variable "course_data_storage_account" {
  description = "Azure storage account (ADLS Gen2) holding the shared, read-only course dataset containers."
  type        = string
  default     = ""
}

variable "course_data_containers" {
  description = "Blob containers on course_data_storage_account to expose read-only, one external volume per container. Set, not list, so for_each keys are stable."
  type        = set(string)
  default     = []
}

variable "course_data_access_connector_id" {
  description = "Azure resource ID of the Databricks Access Connector whose managed identity has Storage Blob Data Reader + Storage Blob Delegator on course_data_storage_account (see docs/course_data_storage_setup.md). Reused here rather than creating a new connector."
  type        = string
  default     = ""
}
