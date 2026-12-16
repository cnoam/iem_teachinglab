*Updated: 2026-12-16*

This readme file details how to prepare for Databricks clusters deployment for a course.


Before the course starts, there a few steps:
- check autoshutdown + email notifications.
- create workspaces
- create users for in the workspace, using dummy values, for testing.
- prepare needed setup: libraries + storage + mounting it


2024-12-05: During 2023 and 2034, I wrote python scripts to deploy the needed Databricks clusters from Moodle CSV file.
   Then, migrated the code to Terraform. 

# Creating Databricks workspace
2025-09-01
The DBR workspace costs money even when idle[I might be wrong here], so I delete it at end of semester.

- Sign in to the Azure portal.
- Find "Azure Databricks". If you don't see it, ask the admin to enable this for you.
- select the relevant subscription
- click "create" button.
- choose a new ResourceGroup name (e.g. dbr_2025w)
- in the Tags tab, add "CreatedBy" "your name"
- press "Create". wait . "Go to resource" -> "Launch Workspace"
- save the url. You will need it in the `.env` file . It looks like https://adb-1146639627338169.9.azuredatabricks.net/
- since you are already in the workspace, create a token.
- - [2026-06-30] tokens now have scopes try to use [clusters, workspace] .
- that's it. Note: It can be done using TF, but not worth the effort.




# Configuring Databricks clusters for Moodle users [TF has modern implementation]

Students use Moodle to assign themselves into groups. 

This data is used to automatically generate the same structure in Databricks workspace.

First, save the groups data as CSV to your PC. Remove the "..." line before the headers. Replace non English group names.

Then, create a token if you didn't so far, and save it. You will need it in the `.env` file


# The old way, using python scripts

```
cd dbr_admin 
source venv/bin/activate
pip install -r requirements.txt
``` 
Run `python3 DataBricksClusterOps.py --create_from_csv path/to/csv-file`

Check the workspace: you should see all the users, all the groups, and all the clusters.
Each cluster has permission ('restart') for the group created.

## Old Clusters are deleted
By default, clusters that are not used for 30 days are deleted. see https://kb.databricks.com/en_US/clusters/pin-cluster-configurations-using-the-api

# The proper way - terraform
See the code in iem_teachinglab/terraform/dbr

https://learn.microsoft.com/en-us/azure/databricks/security/auth-authz/access-control/cluster-acl#terraform-integration

# Enforcing quota
In order to save money, I defined the following policy:

  Each cluster can be up (cumulative time) to T minutes every day. <br>
  At midnight the count is reset.<br>
  When a cluster reaches (or exceeds) the quota, it is terminated and cannot be turned on until the next cycle (next day)


# Running The policy checking

The polling process runs in a small VM in the cloud.

Follow the steps below to perform polling periodically.

IMPORTANT: make sure the env vars are correctly set!
1. Create a VM
2. `ssh azureuser@quotaserver****.com`
3. 
```
sudo timedatectl set-timezone Israel
sudo apt update
sudo apt install -y python3-venv
git clone https://github.com/cnoam/iem_teachinglab.git
cd ~/iem_teachinglab/databricks
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
deactivate
```
4.  copy the `.env` file from your working dir to databricks dir in the VM.
    DO NOT add the vars to `.bashrc` since cron will not use them!
5. As user azureuser (the default user in azure VM): `crontab -e`

add these lines:
```
# Check every 15 minutes: 23:00, 23:15, 23:30, 23:45, 00:00 ... 
*/15 * * * * /home/azureuser/periodic_poll.sh 2>&1 | systemd-cat -t dbr_scripts

# run every midnight + a little, to avoid clashing with the other job, and to make sure the cluster uptimes are up to date
7 0 * * * /home/azureuser/end_of_day_ops.sh 2>&1 | systemd-cat -t dbr_scripts
```
In `/home/azureuser`, create the files:

> **If `periodic_poll.sh` / `end_of_day_ops.sh` already exist on the quota-checker VM from
> before 2026-09-16**, they were written against the old package name (`databricks`, not
> `dbr_admin`) and must be updated to match the templates below (`cd dbr_admin`,
> `source dbr_admin/venv/bin/activate`, `python -m dbr_admin.poll_clusters` /
> `python -m dbr_admin.end_of_day_operations`) the next time this repo is deployed there --
> these scripts live only on the server (see the `quota-server-setup` memory note), not in
> this repo, so this rename does not update them automatically. Until they're updated, cron
> will fail with `ModuleNotFoundError: No module named 'databricks'`.

Each wrapper just calls the shared runner `dbr_admin/scripts/run_job.sh <job> <timeout> <module>`, which
runs the job under `timeout`, then `python -m dbr_admin.job_status <job> <rc>` -- that emails `ADMIN_EMAIL` on
**any** non-zero exit (timeout kill = rc 124, config error, crash) and counts the run (see "Error reporting").
```
~$ cat periodic_poll.sh
#!/bin/bash
exec /home/azureuser/iem_teachinglab/dbr_admin/scripts/run_job.sh periodic_poll 90 dbr_admin.poll_clusters

~$ cat end_of_day_ops.sh
#!/bin/bash
exec /home/azureuser/iem_teachinglab/dbr_admin/scripts/run_job.sh end_of_day 600 dbr_admin.end_of_day_operations

~$ cat gpu_alert.sh
#!/bin/bash
exec /home/azureuser/iem_teachinglab/dbr_admin/scripts/run_job.sh gpu_alert 150 dbr_admin.gpu_alert

~$ cat workspace_share_alert.sh
#!/bin/bash
exec /home/azureuser/iem_teachinglab/dbr_admin/scripts/run_job.sh workspace_share_alert 400 dbr_admin.workspace_share_alert
```
The job name must match `EXPECTED_RUNS_PER_DAY` in `resource_manager/error_report.py`. Poll timeout is 90s:
a normal poll takes 4-6s, the hourly backstop run ~36s.
and `$ chmod +x ~/*.sh`



The output of cron itself is at `journalctl` and so are the script outputs.

To see the output of the scripts which cron ran, `journalctl -t dbr_scripts` . Add `-r` to see the latest records first.

## Error reporting (every error is emailed)
Rule (2026-11-11): every error must reach `ADMIN_EMAIL`. Code: `resource_manager/error_report.py`.

| Error | Reported by | Email subject |
|---|---|---|
| any job exits non-zero: timeout kill (rc 124), config error, crash | `run_job.sh` -> `job_status` | `ERROR: <job>: exit status` |
| Python crash (poll, GPU check) | the job itself, with traceback | `... crashed!` (plus the line above) |
| billing backstop query failed | `serverless_billing.backstop_check` | `ERROR: billing_backstop: query failed` |
| GPU query didn't finish | `gpu_alert.check_and_alert` | `ERROR: gpu_alert: check skipped` |
| admin warehouse would not stop (costs money) | `warehouse_stop.stop_warehouse` | `ERROR: warehouse_stop: not stopped` |

- Throttling: first occurrence emails at once; while the same error repeats, at most one "still failing" email
  every 6h. When it works again, one `RECOVERED: ...` email. State: table `error_report`.
- Daily report (00:07) has a **health section**: yesterday's ok/failed runs per job vs expected
  (poll 96, backstop 24, GPU 4, end of day 1, Spark Connect report 1), plus open errors. Missing runs mean cron or the server stopped.
- What cannot email: the server being down, or email itself broken (Azure key). Then the **daily report
  doesn't arrive** -- treat a missing daily report as an alarm. The journal still has
  `<job>: job_status FAILED to report`.
- **Known issue (2026-11-13, not fixed yet):** `send_emails_azure` waits on `poller.result()` with no timeout.
  On 2026-11-13 00:07 Azure accepted the daily report but never returned a status, so `end_of_day` hung until its
  600s timeout (restore and roll-up had already finished), and the error email then hung the same way
  (`end_of_day: job_status FAILED to report rc=124`). Planned fix: bounded wait (~120s) that raises, and send the
  daily report last.

## Deploying to the quota server
Repo files reach the server only through git -- never scp:
```
git push origin main
ssh quota 'git -C ~/iem_teachinglab pull --ff-only'
```
The server repo is on `main` (since 2026-11-11). Server-only files (`~/*.sh` wrappers, `dbr_admin/.env`) are
edited in place; back them up as `<file>.bak-<date>` first.

## GPU usage alert (serverless)
Serverless GPU ("AI Runtime") can't be disabled from the workspace (the `air_interactive` setting is
`false` but effective `true` since GA -- needs Databricks account admin, request sent to IT 2026-11-05).
Until then, `python -m dbr_admin.gpu_alert` emails `ADMIN_EMAIL` about any GPU usage found in
`system.billing.usage`. Alert only, never blocks. Billing data is hours-delayed.
Each (date, user, notebook) is reported once (table `gpu_alert_sent`).

- **Use the dedicated admin warehouse** "Admin Checks (no students)", created by
  `terraform/dbr-serverless/admin_warehouse.tf`. Get its ID with `tf output admin_checks_warehouse_id`.
  In `.env`, set `GPU_ALERT_WAREHOUSE_ID=<id>`, `GPU_ALERT_STOP_WAREHOUSE=true` and optionally
  `GPU_ALERT_LOOKBACK_DAYS` (default 3).
  Setting `SERVERLESS_BILLING_WAREHOUSE_ID=<id>` to the same ID also activates the billing backstop.
  The poll needs a 90s timeout (not 30): a normal poll takes 4-6s, the hourly backstop
  run ~36s (cold-start query plus ~15s of warehouse stopping).
- **Billing backstop limit is in DBU per group per day** (`SERVERLESS_BACKSTOP_MAX_DBU`, no default).
  - **Unset = report only:** nobody is blocked or emailed. Each hourly run records every group's DBU for
    today and yesterday (table `group_daily_dbu`), and the daily report shows the last 3 days.
    Use a few days of that to choose the limit, then set it to enforce: over it, the whole group is
    blocked and emailed.
  - Why not minutes: the first version (2026-11-11 to 11-15) summed each billing row's
    start-to-end time. That is the row's aggregation window (an hour, or 10 minutes inside an hourly
    row), not attached time, so overlapping rows and two open notebooks were counted twice. It blocked
    group_06 on 2026-11-13 at "320 min" for 2.36 DBU, and groups 11 and 12 on 11-14 (8-15 DBU).
    Commented out in the server `.env` on 2026-11-15.
  - Days are local (Python buckets the UTC billing rows). Staff not in a `group_NN` are not counted.
    Serverless `INTERACTIVE` rows all have `run_as`; SQL-warehouse rows have none, so the backstop
    can't attribute them (the primary quota covers those).
- **Databricks Connect section of the daily report** (`resource_manager/spark_connect_report.py`): users with
  `SPARK_CONNECT_MIN_SESSIONS` (default 10) or more Spark Connect sessions yesterday, from `system.query.history`,
  on the same admin warehouse. Why: on 2026-11-18 two students running scripts from their laptops (one through an
  AI agent) opened 61 and 11 sessions and used 44 and 33 DBU for 15-21 minutes of query time. Every new Python
  process is a new billed serverless session, and the primary quota (query time) barely sees it. Student
  notice: `Student notice - Databricks Connect and AI agents.md`.
- Why it's dedicated: both checks stop the warehouse after the query, which would kill students' sessions
  on a shared warehouse. Without stopping, each run on `Serverless Starter Warehouse` (Small, 10 min
  auto-stop) costs about $1.40. Don't use `Shared Student Warehouse`: it's classic, so a cold start takes
  minutes and the query times out.
- The billing-backstop query (`serverless_billing.py`) does **not** see GPU usage: GPU rows have
  `product_features.serverless_gpu`, not `is_serverless`, and `run_as` is NULL (user is in `created_by`).
- Cron (4x/day is enough given the hours-long billing delay), wrapper `~/gpu_alert.sh` as above:
  ```
  23 7,12,17,22 * * * /home/azureuser/gpu_alert.sh 2>&1 | systemd-cat -t dbr_scripts
  ```
- On the first run it reports all GPU usage in the lookback window, including earlier sessions.
- Emails to `ADMIN_EMAIL`: a GPU usage alert; "ERROR: gpu_alert: check skipped" (query didn't finish,
  e.g. warehouse cold start -- nothing was checked that run); "GPU alert check crashed!"; and, from the
  runner, "ERROR: gpu_alert: exit status" for a timeout kill or any non-zero exit.
- Verify it ran: `journalctl -t dbr_scripts --since "-2 days" --no-pager | grep -i gpu` -- each run logs
  `gpu_alert starting`, then `INFO:GPU_ALERT:No new GPU usage (...)` (or an alert/skip line), then
  `gpu_alert finished rc=0`. Also see the health section of the daily report.

## Workspace sharing alert (report only)

`python -m dbr_admin.workspace_share_alert` (`resource_manager/workspace_share_alert.py`) reads
`system.access.audit` once a day and reports students who share work with "All workspace users" or another
group, use another group's `/Users` or `/Groups` work, or work in `/Shared` (open to everybody; Databricks does
not allow locking it). Why: the 2026-12-15 `/Shared/HW2` incident. Groups have private notebook folders
`/Workspace/Groups/group_NN` (`terraform/dbr-serverless/group_folders.tf`).

- Emails `ADMIN_EMAIL` a summary and each offending student their own items (CC admin). Never changes permissions.
  Dedupe: table `workspace_share_alert_sent`. Lookback `SHARE_ALERT_LOOKBACK_DAYS` (default 3); runs on
  `SERVERLESS_BILLING_WAREHOUSE_ID`, stopped afterwards.
- Go-live: run once with `--mark-only` (records existing findings, emails nothing), so students are not emailed
  about activity before the notice (`Student notice - group notebook folders.md`).
- `--dry-run --profile 94290_2026 --lookback-days 31` prints the emails locally; nothing sent or recorded.
- Evidence queries for checking findings by hand: `audit_queries/`.
- Cron, wrapper `~/workspace_share_alert.sh` as above:
  ```
  40 6 * * * /home/azureuser/workspace_share_alert.sh 2>&1 | systemd-cat -t dbr_scripts
  ```



# Testing
Everything becomes stale. Must check every aspect.
-  First, activate the venv

##  email sending
- `cd ~/iemteachinglab` and run `python3 -m databricks.main --test_email` . Verify you got mail
- run `cd ~; source end_of_day_ops.sh`
- expect to get email with usage report. Having the report proves that there is access to the workspace.

##  cron works as expected 
**IMPORTANT** : cron jobs depends on many factors, so you MUST verify the full execution path!
1. copy the line of 'periodic_poll', changing the time to one shot a few minutes ahead, save,
2. verify you see expected output in journal and possibly in email. Remember to delete it.
2. verify you get the nightly email of 'end_of_day_ops'
3. open journalctl and see the script log output

## creating users in the workspace
1. create a file `..../terraform/users.csv`
```$ cat users.csv 
user1, user2, user3, user4
u1@campus.technion.ac.il,u2@campus.technion.ac.il,u3@campus.technion.ac.il,
smith@example.com,,,
```
2. Follow the instructions in terraform/dbr/readme.md
3. Open the portal, open the DBR workspace. 
4. Expect to see the four users, with two clusters
5. Verify the libraries/packages are installed (they are listed in terraform.tfvars)

<hr>

# TEARDOWN
At the end of the semester, you can delete the whole DBR workspace, or delete the clusters only, the users only, or users and their workspace folders.

To delete the workspace,  (after made sure all content is moved to a safe place), go to the Azure portal, choose Databricks workspace, and click the trashcan icon.  It will take a few minutes to delete, and remove the storage account as well (with name such as "dbstorageqz6q3h5ysfvqy")
> WARNING: The DBR workspace costs $700 a month just being there! (checked 2025-04-25)
> 
## Recommended Plan
1. Backup all user's DBR workspace by using the GUI (https://learn.microsoft.com/he-il/azure/databricks/notebooks/notebook-export-import#export-all-notebooks-in-a-folder) OR<br>
1.1  Set correct HOST/TOKEN in the .env file<br>
1.2  Set the backup folder name in "scripts/export_dbr_workspaces.py" .  e.g. "databricks_94290_2024w_backup" <br>
1.3  Run the script, make sure the folder is created and filled with python files <br>
1.4  To purge empty directories (created by DBR?), `find databricks_94290_backup_2024w/ -depth -type d -empty -delete`
1. We are using Terraform. If we delete the workspace, the TF state still think there are resources ("state drift"), which is a problem when re-deploying. See the comment below!
1.  (Read the comment below!) Delete the DBR workspace
1.  In the quota-checker machine , edit the crontab and comment out the tasks **
1.  Turn off (in the portal) the VM that runs the cron jobs. 

### Syncing DBR workspace state to Terraform 
Either run `tf destroy` which will clean the workspace, leaving the TF state file clean,

*or*, delete the DBR workspace, and one day after creating a new workspace (and updating its ID where needed), tell TF that its state is stale:
```
terraform apply -refresh-only
```
then, you can run `terraform apply`.


# More information
The MS Teams file https://teams.microsoft.com/_?culture=en-us&country=us#/apps/d7958adf-f419-46fa-941b-1b946497ef84/sections/MyNotebook
contains important info:
 - disabling cluster creation by users
 - more!
 
 # Download files or directories from dbfs
 The dbfs is an abstraction above MS storage or Amazon S3. Accessing the files can be using REST API, GUI or command line tool

 ## Downloading using the CLI
 - Install the current version of databricks cli (v0.18 in my ubuntu 22.04).
 - Generate a personal access token using the UI. (https://learn.microsoft.com/he-il/azure/databricks/dev-tools/auth/pat)
 - copy the URL (including 'https://'):    `export DATABRICKS_HOST=https://adb-4286500221395801.1.azuredatabricks.net`
 - copy the token:    `export DATABRICKS_TOKEN="dapi07a*************`
 - check it works ok:   ` databricks  fs ls dbfs:/`

Now you can download a whole directory tree using `databricks fs cp -r dbfs://SRC DST`


# Setting Access permissions to data storage
When a DBR workspace is created in Azure, a new Azure storage account is created. This storage account is managed ONLY by the DBR.
All users of the DBR workspace can read and write to anywhere in this storage, including UNMOUNTING directories.


# Sending email 
The cron job that monitors the cluster may want to send email messages to users.
In 2023 I used gmail, but it is no longer viable. I tried Mailjet, but the outlook server tags the message as Unverified and there is no way I can change it.
So, using Azure: 
Followed the instructions "Quickstart: How to send an email using Azure Communication Services" in Azure. 

Created "Communications Service" and "Email Communications Service", connected them to each other, and ran the sample curl code. It worked (sending from my PC in Technion).
To use it, need to have API key.


# Code cleaning
I ran dead code elimination:
`pip install vulture` and in the databricks dir, run `vulture . --exclude "*/tests/*,*/venv/*,*/docs/*"`

To silence a warning, add `# noqa: vul` at the first line (even if multiline) of function def
