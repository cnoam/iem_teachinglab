terraform {
  required_providers {
    databricks = {
      source = "databricks/databricks"
    }
  }
}

#
# Service Principals
#
resource "databricks_service_principal" "group_sps" {
  for_each = var.group_configs

  display_name = each.value.service_principal_name
  active       = true

  # Without any entitlement the SP is refused by the Files API ("This API is disabled for users
  # without the databricks-sql-access or workspace-access or workspace-consume entitlements").
  # SQL access is the narrowest that works: no notebooks / workspace UI. Students get their own
  # entitlements via all_student_groups; the SPs are not in that group.
  # TODO: tied to enable_group_volumes only to keep prod's plan unchanged -- prod SPs have no
  # entitlement either (checked 2026-12-02), so make this unconditional once confirmed there.
  databricks_sql_access = var.enable_group_volumes
}

#
# SQL Warehouse (Shared)
#
resource "databricks_sql_endpoint" "shared_warehouse" {
  name             = var.sql_warehouse_name
  cluster_size     = "2X-Small"
  max_num_clusters = 1
  auto_stop_mins   = 10
  warehouse_type   = "PRO"

  enable_serverless_compute = var.sql_warehouse_serverless
}

#
# Schemas (Unity Catalog)
#
resource "databricks_schema" "group_schemas" {
  for_each = var.group_configs

  catalog_name = var.catalog_name
  name         = each.value.schema_name
  comment      = "Dedicated schema for ${each.value.schema_name}"
}

#
# Per-group file storage: one MANAGED volume per group schema, /Volumes/<catalog>/schema_NN/files.
# Data lives in the catalog's UC-managed storage (no Azure RBAC / access connector needed).
# Isolation comes from the schema grants below (READ_VOLUME/WRITE_VOLUME granted at schema level,
# inherited by the volume); the catalog owner (workspace admins) can read every group's volume.
# Dropping the volume (terraform destroy) deletes its files.
#
resource "databricks_volume" "group_files" {
  for_each = var.enable_group_volumes ? var.group_configs : {}

  catalog_name = var.catalog_name
  schema_name  = databricks_schema.group_schemas[each.key].name
  name         = "files"
  volume_type  = "MANAGED"
  comment      = "Files of ${each.value.group_name} (read/write for its members and ${each.value.service_principal_name} only)"
}

#
# Grants
#

resource "databricks_permissions" "warehouse_usage" {
  sql_endpoint_id = databricks_sql_endpoint.shared_warehouse.id

  access_control {
    group_name       = var.all_student_groups_name
    permission_level = "CAN_USE"
  }

  dynamic "access_control" {
    for_each = databricks_service_principal.group_sps
    content {
      service_principal_name = access_control.value.application_id
      permission_level       = "CAN_USE"
    }
  }
}

locals {
  volume_privileges = var.enable_group_volumes ? ["READ_VOLUME", "WRITE_VOLUME"] : []
}

resource "databricks_grants" "schema_grants" {
  for_each = var.group_configs

  schema = databricks_schema.group_schemas[each.key].id

  grant {
    principal  = databricks_service_principal.group_sps[each.key].application_id
    privileges = concat(["USE_SCHEMA", "CREATE_TABLE", "SELECT"], local.volume_privileges)
  }

  # WORKAROUND: UC cannot resolve workspace-local groups, so grants go to individual emails.
  dynamic "grant" {
    for_each = [for m in var.student_groups_csv_rows[each.value.index] : trimspace(m) if trimspace(m) != ""]

    content {
      principal  = grant.value
      privileges = concat(["USE_SCHEMA", "CREATE_TABLE", "SELECT", "MODIFY"], local.volume_privileges)
    }
  }

  depends_on = [databricks_grants.catalog_grants]
}

resource "databricks_grants" "catalog_grants" {
  catalog = var.catalog_name

  grant {
    principal  = var.all_student_groups_name
    privileges = ["USE_CATALOG", "BROWSE"]
  }

  dynamic "grant" {
    for_each = databricks_service_principal.group_sps
    content {
      principal  = grant.value.application_id
      privileges = ["USE_CATALOG"]
    }
  }

  dynamic "grant" {
    for_each = toset([for m in var.group_members_flattened : m.member_name])
    content {
      principal  = grant.value
      privileges = ["USE_CATALOG", "BROWSE"]
    }
  }
}
