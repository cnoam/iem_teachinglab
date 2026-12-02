# Student notice: your group's file folder, and working from your laptop
*Updated: 2026-12-02*

Subject: **Databricks: a new file folder for your group, and how to work from your laptop**

Hi all,

Two updates about Databricks:

1. **New:** each group now has its own private folder for files, reachable from notebooks and from
   your laptop.
2. **Working from your laptop** (Databricks Connect, VS Code, AI coding agents) is allowed, but one
   common way of doing it costs many times more than the work itself and counts against your group's
   daily compute limit. Please read how to avoid it.

## 1. A private file folder for your group

Each group has its own folder in Databricks, for data files, results and anything else your group
wants to keep:

```
/Volumes/94290_lab/schema_NN/files
```

`NN` is your group number, the same as your schema (`schema_07` is group 7). Only the members of your
group, your group's service principal and the course staff can read or write it. Other groups cannot
see it.

**In a Databricks notebook**, use the path like any file path:
```python
path = "/Volumes/94290_lab/schema_NN/files"
dbutils.fs.ls(path)                                                 # list the folder
df = spark.read.csv(f"{path}/data.csv", header=True)                # read with Spark
df.write.mode("overwrite").parquet(f"{path}/results")               # write with Spark
import pandas as pd; pdf = pd.read_csv(f"{path}/data.csv")          # plain Python works too
```
To upload from the browser: **Catalog** -> `94290_lab` -> `schema_NN` -> **Volumes** -> `files` ->
**Upload to this volume**.

**From your laptop**, use the Databricks CLI with your group's service principal. Copying files this
way doesn't start a Databricks session, so it doesn't count against your group's compute limit.

*Getting the CLI (once):* install the Databricks CLI, version 0.205 or newer:
- Windows: `winget install Databricks.DatabricksCLI`
- macOS: `brew tap databricks/tap && brew install databricks`
- Linux (or macOS without Homebrew): `curl -fsSL https://raw.githubusercontent.com/databricks/setup-cli/main/install.sh | sh`
  (add `sudo` before `sh` if it can't write to `/usr/local/bin`)

Check it with `databricks -v`. Other options (e.g. a zip download):
https://learn.microsoft.com/azure/databricks/dev-tools/cli/install. Do **not** use
`pip install databricks-cli`: that is the old, retired CLI (version 0.18) and these commands don't work in it.

1. We send each group a small file, `sp_NN.cfg`, with its service principal's credentials. Keep it
   private: don't share it outside your group, and don't put it in git or on a shared drive.
2. In a terminal, point the CLI at it. This affects this terminal only:
   ```bash
   export DATABRICKS_CONFIG_FILE=~/sp_NN.cfg            # Windows PowerShell: $env:DATABRICKS_CONFIG_FILE="$HOME\sp_NN.cfg"
   databricks current-user me                           # should show sp_NN
   ```
3. Copy files in and out:
   ```bash
   databricks fs cp data.csv dbfs:/Volumes/94290_lab/schema_NN/files/            # upload
   databricks fs ls dbfs:/Volumes/94290_lab/schema_NN/files/                     # list
   databricks fs cp dbfs:/Volumes/94290_lab/schema_NN/files/results.csv .        # download
   databricks fs cp -r my_folder dbfs:/Volumes/94290_lab/schema_NN/files/my_folder   # whole folder
   ```
   If you already use the CLI with your own login, open a new terminal afterwards (or
   `unset DATABRICKS_CONFIG_FILE`) to go back to it.

**Important:**
- **Everything in this folder is deleted at the end of the semester.** Keep your own copy of anything
  you need.
- There is no hard size limit, but the staff watch usage. Store what your project needs, not backups
  of your laptop.

## 2. Working from your laptop: don't start a new session for every command

Some of you run your homework from your own computer instead of from a Databricks notebook, using
Databricks Connect, VS Code, or an AI coding agent (Claude Code, Copilot, Cursor, ...). That is fine,
as long as you keep **one** session open rather than starting a new one for every command.

### What happened recently (anonymized)

Two students had a normal homework day. Between them they used about **$53 of compute in one day**,
about a third of the whole class's compute that day. Yet the code they ran from their laptops
was busy for only about **35 minutes** in total.

- **Student A** ran each command as a separate Python script from a terminal on their laptop, for example:
  `python -c "print(df.select(...).collect())"`.
  Every run opened a **new** Databricks session. Over two work sessions that day this added up to
  **61 sessions**, a new one every 30-60 seconds, often several at the same time, with 15 minutes of real work.
- **Student B** let an AI coding agent drive Databricks from their laptop. In 52 minutes the agent
  opened **11 sessions**, several at the same time, and kept re-running scripts that failed.

**Why it costs so much:** each session is a separate serverless machine. It is billed from
the moment it starts until it shuts down after being idle, not just while your code runs.
Ten sessions open at once cost ten times as much.

### What to do instead

1. **Prefer the Databricks notebook.** One notebook keeps one session. Detach it when you are done
   (see "How to use the Databricks notebook").
2. **If you work from your laptop, open one session and keep it.** Run your code in one long-lived
   process, such as a Jupyter notebook or IPython in VS Code, and create the session once:
   ```python
   from databricks.connect import DatabricksSession
   spark = DatabricksSession.builder.getOrCreate()   # once, then reuse `spark`
   ```
   Do **not** start a new `python ...` process for every command.
3. **If you use an AI agent:**
   - Let it develop and debug on a **small local sample** (pandas, or local PySpark) and run on
     Databricks only when the code works.
   - Don't let it loop "run, fail, fix, run again" against Databricks.
   - Watch what it runs: every `python -c` or script run it makes opens a new billed session.
4. **Close what you opened.** Stop the Python process or kernel when you finish. A forgotten
   session keeps billing until it times out.

Moving files to and from your group folder with `databricks fs cp` (section 1) is not a session and
is not billed as compute.

### Limits

Compute is now also tracked by its actual billed cost per group per day. A group whose usage is far above normal
may be contacted, and may be blocked until midnight, like the existing daily quota.

Questions: reply to this email.
