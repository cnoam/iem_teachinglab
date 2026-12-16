# Student notice: keep your work inside your group's folder
*Updated: 2026-12-16*

Subject: **Databricks: your group's notebook folder, and what not to do**

Hi all,

In HW1 and HW2 several groups' work ended up open to the whole class, and students of other groups
opened it, downloaded it, edited it, and in one case replaced and deleted it. This happened in two
ways:

1. **Working in the `Shared` folder.** Everything in `Workspace > Shared` can be opened, edited and
   deleted by **every student in the course**. Databricks does not allow us to change that.
2. **Sharing a notebook with "All workspace users"** (or with a student of another group) in the
   Share dialog. That gives every student in the course access to it.

Please do not use another group's work: opening, copying or downloading it is an academic integrity
violation. Every open, edit and download in the workspace is logged.

**From now on we monitor sharing in the workspace.** Any work placed in `Shared`, or shared with "All
workspace users" or with students of another group, **will be treated as a violation.**

We are currently checking whether work was copied between groups in HW1 and HW2. Disciplinary action may
follow.

## From now on: your group's folder

Each group now has its own notebook folder:

```
Workspace > Groups > group_NN
```

`NN` is your group number, the same as your schema (`schema_07` is group 7). Every member of your
group can see and edit everything in it; no other group can see it. You don't need to share anything:
your teammates already have access.

## What to do now

1. **Move your work into your group folder.** In the workspace browser, right-click your notebook or
   folder > **Move**, and choose `Groups/group_NN`.
2. **If you have anything in `Shared`, move it out** (as above). Do not create anything new there.
3. **Remove "All workspace users" and outsiders** from any notebook you shared: open the notebook >
   **Share** > remove them. Sharing with your own teammates is fine, but no longer needed.
4. Data files and results go in your group's file folder, `/Volumes/94290_lab/schema_NN/files`,
   as before.

Questions: contact the course staff.
