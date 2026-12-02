# Manual verification checklist -- can students actually work?
*Updated: 2026-12-02*


Run this once with a test user (currently `efratsupp@technion.ac.il`) before real students start, and again
any time compute mode, UC grants, or storage wiring changes. This is not automated -- log in as the test
user (or have them run it) and check off each step.

See also: `~/proto/accessing_dbr/test_connection.py`, an automated script that validates a group's
**service principal** credentials (OAuth, schema isolation) -- a different, narrower check than this one,
which is about the actual interactive student experience.

## 1. Azure access

- [x] User can see the Databricks workspace resource in the Azure Portal (not just other resources in the
      subscription). If not: check the role assignment is **Active**, not PIM **Eligible**, and scoped to
      the resource group that actually contains the workspace -- see `../../dbr/readme.md`, section
      "A user has a visible Reader role but still can't see/open the Databricks workspace".
- [x] Confirm it's the **correct** workspace (compare the URL, `adb-<id>.<n>.azuredatabricks.net`, against
      the `host` in the relevant `.databrickscfg` profile) -- it's easy to open a leftover workspace from a
      previous course/year by mistake.

## 2. Workspace login

- [x] User can open the Databricks workspace UI (Entra SSO).
- [x] User does NOT see other students'/groups' home folders under Workspace > Users (aside from their own
      and admins) -- if they do, verify they actually opened the intended workspace (see 1 above), not an
      unrelated one. [ DEFFERED -- there are no other users]

## 3. Notebook + Serverless compute

- [x] User can create a new notebook.
- [x] **Serverless** appears in the compute dropdown (if it does not, and only Serverless is absent while a
      classic cluster is selectable, check cluster ACLs / `single_user_name`; see `../../dbr/readme.md`,
      "Cluster ownership (service principals)"). In the current serverless-only setup, Serverless should be
      the only/default option since students have `allow_cluster_create = false` and no clusters exist.

- [ ] ONLY "CPU serverless" can be used. Specifically, not "GPU serverless".      

- [x] Attaching to Serverless succeeds and a trivial cell (`print("hello")`) runs.

## 4. Per-group UC schema (read/write, own data)

```python
data = [(1, "a"), (2, "b"), (3, "c")]
df = spark.createDataFrame(data, ["id", "value"])
df.write.mode("overwrite").saveAsTable("94290_lab.schema_NN.verification_test")  # replace NN with your group

df_read = spark.table("94290_lab.schema_NN.verification_test")
display(df_read)
```

- [x] User can run the write above (creates a table in their own group's schema).
- [x] User can read it back with the `spark.table(...)` call and sees the same 3 rows.

**Where does this data actually get written?** `saveAsTable` creates a **managed table**. Unity Catalog
stores managed-table data in the metastore's own managed storage location (an internal, UC-controlled Azure
storage account, scoped under the catalog/schema) -- not on the local disk of the compute node. This
matters because a Serverless node has no persistent local disk to speak of: anything written to local/tmp
storage on a serverless session is ephemeral and disappears when the session ends. Managed tables (and the
external volumes in section 6) are the durable storage; local paths are not.

## 5. Cross-group isolation (should FAIL)

- [x] User attempts to read/write another group's schema (e.g. `schema_02` if they're in `schema_01`) and
      gets a permission-denied error, not data.
- [x] user attempt the write to non-existing schema. should fail with "not found"

## 6. Shared course dataset (read-only) -- NEW, added 2026-09-10

Setup documented in `../../docs/course_data_storage_setup.md`.

- [x] Read test -- user can load a dataframe from a **subset** of files in each volume (verified 2026-09-10
      with `efratsupp` reading a specific file from each container):
  ```python
  df = spark.read.format("csv").option("header", True).load("/Volumes/94290_lab/course_data/airbnb/AirBNB 1.csv")
  display(df.limit(10))

  df2 = spark.read.format("json").load("/Volumes/94290_lab/course_data/booking/Booking 1.jsonl")
  display(df2.limit(10))
  ```
  (Adjust `.format(...)`/options/filenames to match the actual files in each container.)
- [x] Write-denied test -- confirm this fails with a permission/read-only error, not silently succeeding:
  ```python
  dbutils.fs.put("/Volumes/94290_lab/course_data/airbnb/should_not_write.txt", "test", overwrite=True)
  ```
  Expected: error. The external location is created with `--read-only`, so this should fail at the UC/Azure
  level even if a grant were ever mistakenly widened to include write privileges.

### Confirmed 2026-09-10: full working grant chain, per student email

Getting this to actually work took several fixes, all captured in `../../docs/course_data_storage_setup.md`
("Key gotchas"). In short: grants must go to each student's email, not the `all_student_groups` workspace
group (accepted without error but doesn't resolve); the Azure Access Connector needs both `Storage Blob Data
Reader` and `Storage Blob Delegator`; the external location must use a non-default storage credential; and
`READ_FILES` on the external location is required in addition to `READ_VOLUME` on the volume. Read that doc
before re-deriving any of this.

## 7. Per-group file volume (read/write, own group only) -- NEW, added 2026-12-02

Only when `enable_group_volumes = true` (on in `dev.tfvars` and, since 2026-12-02, `prod.tfvars`). Each group has a managed
volume `/Volumes/<catalog>/schema_NN/files`. Data is in the catalog's UC-managed storage; isolation comes from
`READ_VOLUME`/`WRITE_VOLUME` on the group schema (students' emails + the group SP); the catalog owner
(workspace admins) reads all.

### 7a. From a laptop CLI, as the group's service principal

The SP belongs to the **group** (`sp_NN`), not to a person: whoever holds its client ID + secret acts as
group NN. The test user `efratsupp` is in group 01, so she uses `sp_01`.

**Admin -- hand out the credentials** (in `terraform/dbr-serverless`, TF workspace selected):
```bash
# Write group 01's SP credentials as a one-profile CLI config file (contains the secret!)
terraform output -json sp_credentials_and_env_vars | jq -r '."01" | "[DEFAULT]\nhost          = \(.DATABRICKS_HOST)\nclient_id     = \(.DATABRICKS_CLIENT_ID)\nclient_secret = \(.DATABRICKS_CLIENT_SECRET)\nauth_type     = oauth-m2m"' > sp01.cfg
# Print the group's volume path to send along with it
terraform output -json sp_credentials_and_env_vars | jq -r '."01".DATABRICKS_VOLUME_PATH'
```
Send `sp01.cfg` privately (not by email in plain text / not in a shared channel), then delete your copy.

**Tester -- set up and use the SP** (Databricks CLI installed; nothing else needed, no `databricks auth login`):
```bash
# Keep the secret readable only by you
chmod 600 ~/sp01.cfg
# Point the CLI at that file for this shell only -- your own ~/.databrickscfg is not read or changed
export DATABRICKS_CONFIG_FILE=~/sp01.cfg
# Confirm you are now the SP (expect: sp_01)
databricks current-user me -o json | jq -r .displayName
```
Then, with `V=/Volumes/<catalog>/schema_01/files` (the path printed above; dev: catalog `094290_dev_7405613340318936`):
```bash
# Upload a file to the group's own volume (expect OK)
echo hello > hello.txt && databricks fs cp hello.txt dbfs:$V/hello.txt --overwrite
# List and read it back (expect hello.txt, then "hello")
databricks fs ls dbfs:$V && databricks fs cat dbfs:$V/hello.txt
# Try another group's volume (expect: does not have USE SCHEMA on Schema ...schema_02)
databricks fs ls dbfs:/Volumes/<catalog>/schema_02/files
```
When done: `unset DATABRICKS_CONFIG_FILE` (or close the terminal).

**Running it on the admin's own machine, next to your `cnoam` login:** use exactly the steps above -- the
separate file is what keeps the two apart. Do **not** add the SP as a profile in `~/.databrickscfg` and do not
`export DATABRICKS_HOST/CLIENT_ID/CLIENT_SECRET`: env vars mix with whatever profile is selected and give
"more than one authorization method configured", or silently act as the wrong identity. Before and after,
check who you are: `databricks current-user me -o json | jq -r .userName` (with `-p 94290_dev` for your own
login). Clean up with `unset DATABRICKS_CONFIG_FILE; shred -u ~/sp01.cfg`.

- [x] SP writes, lists and reads its own volume (dev, sp_01 and sp_02, 2026-12-02).
- [x] SP is refused on another group's volume: list/read -> `does not have USE SCHEMA on Schema ...schema_02`,
      write -> `Forbidden` (dev, 2026-12-02).
- [x] Separate-config-file login verified next to an admin CLI login: SP while the variable is set, `cnoam`
      again after (dev, 2026-12-02).
- [x] Admin lists every group's volume (dev, 2026-12-02).
- [x] `efratsupp` runs 7a on her own laptop with `sp01.cfg` (dev, 2026-12-02).

### 7b. In a notebook, as the student

- [x] (dev, 2026-12-02) As `efratsupp` (group 01): `dbutils.fs.put("/Volumes/<catalog>/schema_01/files/nb.txt", "x", True)`
      succeeds, `spark.read.text(...)` of it works, and `dbutils.fs.ls("/Volumes/<catalog>/schema_02/files")` fails.

The SP needs the `databricks_sql_access` entitlement for any of 7a -- without it every call fails with
"This API is disabled for users without the databricks-sql-access or workspace-access or workspace-consume
entitlements".

## If anything fails

Note which step failed and the exact error message before escalating -- most of the failure modes above
have a documented root cause and fix linked from this checklist.
