# Deploying a new course -- Serverless Databricks
*Updated: 2026-12-02*

Default deployment for new semesters. Students use Serverless compute (no clusters).
Need Maven/JVM libraries (e.g. `spark-nlp`)? Use `../dbr/` instead. Background: `MIGRATION.md`.
Install terraform, databricks CLI and az CLI as described in `../dbr/readme.md` ("Installation").

## Checklist

**Workspace & auth**
- [ ] Create the Databricks workspace in the Azure portal (with Unity Catalog; same region as the course storage).
- [x] `databricks auth login --host adb-<id>.<n>.azuredatabricks.net` -> creates a profile in `~/.databrickscfg`.
- [ ] Verify identity: `databricks current-user me --profile <profile>`.

**Terraform config**
- [x] `tf init`, then `tf workspace new <name>` (or `tf workspace select <name>`).
- [x] `terraform.tfvars` (shared): `workspace_profiles` -- map the TF workspace name to the DBR profile
  (`safety.tf` blocks unmapped workspaces).
- [x] `<env>.tfvars` (one per TF workspace, e.g. `prod.tfvars`, `dev.tfvars`):
  - `env` -- must equal the TF workspace name (`safety.tf` refuses a mismatch, so another env's roster can't be applied here).
  - `catalog_name` -- an existing UC catalog (`databricks catalogs list`).
  - `user_names_file` -- this env's roster CSV (`users.csv` for prod, `users_dev.csv` for dev; both git-ignored).
  - `enable_course_data` + `course_data_*` -- storage account, containers, access connector ID (Azure RBAC
    prerequisites: `../docs/course_data_storage_setup.md`). **Only one workspace (prod) may enable it**: its
    storage credential and external locations are metastore-wide names, shared by all workspaces in the region.

**Students**
- [x] Export "Students create groups" CSV from Moodle, then
  `python ../convert_moodle_to_tf_format.py <csv>` -> `users.csv` (one row per group, emails only).

**Deploy**
Always pass the tfvars file of the active TF workspace:
- [x] `tf plan -var-file=$(tf workspace show).tfvars -out tfplan` -- sanity check the plan.
- [x] `tf apply tfplan` -- creates users, groups, UC schemas, SQL warehouse, SP secrets, course-data volumes and grants.

**Manual, once per workspace**
- [x] Admin console -> Settings -> Compute -> **Serverless interactive execution timeout**: set to 30-60 min (no TF/API for this).
- [x] Azure role assignment for the course Entra group: **Reader** on the resource group *containing the workspace*,
  assignment type **Active + Time bound** (not PIM Eligible!). Same for the test user `efratsupp@technion.ac.il`.
  Details: `../dbr/readme.md`, "Adding Azure Role Assignments to students".

**Verify**
- [x] Run `docs/student_verification_checklist.md` with the test user.
- [ ] Optional: quota monitor -- see `../../dbr_admin/`.

## Dev workspace
`dev` TF workspace -> profile `94290_dev`, a test workspace in rg `databricks_test_ws`, catalog `094290_dev_7405613340318936`,
roster `users_dev.csv` (a few test users). Same metastore as prod. Try changes here first:
`tf workspace select dev && tf plan -var-file=dev.tfvars`.

Lives in the course subscription ("DDS - 094290 (EA)"), rg `databricks_test_ws`. Differs from prod: it was
created with compute mode **Serverless** -- no managed resource group, no classic VMs, no access connector.
So `sql_warehouse_serverless = true` there (a classic warehouse fails with "Clusters are failing to launch"
and Databricks deletes it), and anything needing the workspace's own access connector can't be tried on dev.

## Updating during the semester
Edit `users.csv` (or `prod.tfvars`) and `tf apply` again. Group numbers come from **row order** --
append new groups at the end, never reorder/delete rows in the middle.

## Notes
- State is local (`terraform.tfstate.d/<tf-workspace>/dev.tfstate`, git-ignored) -- back it up.
- UC grants go to individual student emails (workspace-local groups don't resolve in UC).
- `admin_warehouse.tf` creates an admin-only warehouse for `dbr_admin`'s billing and GPU-alert checks
  (they stop it after each query). Never grant students access to it. ID: `tf output admin_checks_warehouse_id`.
- **External apps / service principals**: students may write apps (on a laptop or VM) that connect to
  Databricks, e.g. SQL queries via the shared warehouse. Each group gets a service principal (`sp_NN`)
  limited to its own schema. The SPs have the `databricks_sql_access` entitlement (needed for SQL and the Files
  API; without it every call fails with "This API is disabled for users without ... entitlements"). Hand each group its credentials from
  `tf output -json sp_credentials_and_env_vars` (sensitive -- send privately, per group).
  Secrets expire 180 days after `tf apply` (`lifetime` in `modules/unified_catalog_setup/service_principals.tf`)
  -- make sure that outlasts the semester; renew with `tf apply -replace=<secret resource>`.
- **Per-group file storage** (`enable_group_volumes`, on in dev and prod since 2026-12-02): a managed volume
  `/Volumes/<catalog>/schema_NN/files` per group, read/write for that group's students and SP, readable by admins.
  `DATABRICKS_VOLUME_PATH` is in the SP output. From a laptop: `databricks fs cp <file> dbfs:<volume path>/`.
  Tests: `docs/student_verification_checklist.md` §7.
- Troubleshooting (state lock, workspace mismatch, auth, Reader-but-no-access): `../dbr/readme.md`, "Troubleshooting".
