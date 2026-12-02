# DEV -- test workspace in rg databricks_test_ws. Use only with `terraform workspace select dev`.
env = "dev"

catalog_name       = "094290_dev_7405613340318936" # the workspace default catalog (the plain name was still held by a deleted ws)
sql_warehouse_name = "Shared Student Warehouse"
# This workspace was created with compute mode "Serverless": no classic VMs, so a classic warehouse never starts.
sql_warehouse_serverless = true
user_names_file          = "./users_dev.csv" # git-ignored, like users.csv

enable_unified_catalog_isolation = true

# Per-group read/write volume /Volumes/<catalog>/schema_NN/files (being tested here before prod).
enable_group_volumes = true

# Off: its storage credential / external locations are metastore-wide names already owned by prod.
enable_course_data = false
