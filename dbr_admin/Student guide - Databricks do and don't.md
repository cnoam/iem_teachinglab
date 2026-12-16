# Student guide: working in the course Databricks workspace
*Updated: 2026-12-16*

Subject: **Databricks for this course: where to work, what not to do**

Hi all,

Every group has its own space in the course's Databricks workspace. Please read this once before
you start; it covers the mistakes that cost students work, money or grades in previous semesters.

## Where your group's work lives

`NN` is your group number (group 7 = `group_07` = `schema_07`). Only your group and the course staff
can see these:

| What | Where |
|---|---|
| Notebooks | `Workspace > Groups > group_NN` |
| Tables | schema `94290_lab.schema_NN` |
| Data files, results | `/Volumes/94290_lab/schema_NN/files` |
| Course datasets (read-only) | `/Volumes/94290_lab/course_data/...` |

Your teammates already have access to all of it. You never need to share anything.

## Do

- **Work in `Groups/group_NN`.** Create, import and keep all notebooks there.
- **Use serverless CPU compute** (the default for notebooks).
- **Keep one session.** In a notebook, detach when you're done. From your laptop (Databricks
  Connect, VS Code), create the session once and reuse it.
- **Develop on a small sample** locally, run the full job on Databricks when the code works.
- **Keep your own copy** of anything you need: everything is deleted at the end of the semester.
- **Keep your group's credentials file (`sp_NN.cfg`) private**: not in git, chats or shared drives.

## Don't

- **Don't use `Workspace > Shared`.** Every student in the course can open, edit and delete what is
  there, and this cannot be changed.
- **Don't share notebooks with "All workspace users" or with students of other groups.**
- **Don't open, copy or download another group's work**, even if you can see it.
- **Don't use GPU compute** (AI Runtime / serverless GPU): it costs 10-20 times more.
- **Don't start a new session per command** (`python -c ...` in a loop, an AI agent re-running
  scripts): each one is a separately billed machine.

## Monitoring

Every open, edit, download and share in the workspace is logged. Compute use is tracked per group
per day; a group far above normal may be blocked until midnight. Shares outside your group, work
in `Shared`, and use of another group's work are detected automatically, emailed to you and to the
staff, and **treated as academic integrity violations**.

Questions: contact the course staff.
