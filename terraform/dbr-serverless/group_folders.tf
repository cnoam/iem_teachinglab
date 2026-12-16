#
# Notebook-folder isolation (students sharing work only inside their own group).
# Test: tests/test_group_folders.sh <profile> <users csv>
#
# /Workspace/Groups/group_NN -- one folder per users.csv row; only that group (plus admins) can see or use it.
# The /Groups parent gets no permissions resource: it inherits the workspace root, which grants admins only,
# so a student sees nothing under /Groups except their own group's folder.
#
# Limitation: whoever creates a notebook gets CAN_MANAGE on it and can still share it with "all users"
# from the Share dialog. Folders make the right way easy; they cannot forbid the wrong one.
#

resource "databricks_directory" "groups_root" {
  path = "/Groups"
}

resource "databricks_directory" "group_folder" {
  for_each = { for k, v in local.group_configs : v.group_name => v }
  path     = "${databricks_directory.groups_root.path}/${each.key}"
}

resource "databricks_permissions" "group_folder" {
  for_each       = databricks_directory.group_folder
  directory_path = each.value.path

  access_control {
    group_name       = databricks_group.student_groups[each.key].display_name
    permission_level = "CAN_MANAGE" # CAN_EDIT may be enough to create notebooks -- untested
  }
}

# /Shared cannot be locked: Databricks rejects any permission change on it, even by an admin
# ("Cannot modify permissions of directory ..." -- tried on dev 2026-12-16). Every user keeps CAN_MANAGE there,
# so misuse of /Shared can only be detected (audit log / scheduled ACL check), not prevented.
