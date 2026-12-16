# Audit-log queries: student sharing and cross-group access

*Updated: 2026-12-16*

Evidence queries on `system.access.audit` for workspace sharing incidents (see the 2026-12-15
`/Shared/HW2` incident). Run in the **prod** SQL editor as an admin, on the admin warehouse.
Times are UTC (Israel = UTC+2). Download results as CSV to keep the evidence.

| File | Shows |
|---|---|
| `student_activity.sql` | everything one student did on notebooks/files (replace `<STUDENT_EMAIL>`) |
| `folder_users.sql` | who used a folder, per student and action; first rows = who created it |
| `make_invalid_shares_query.sh` | generates a query of shares across group boundaries |

`make_invalid_shares_query.sh [profile] > invalid_shares.generated.sql` -- the audit log holds
only numeric ids, so the script embeds a snapshot of users, groups and `group_NN` membership.
The output contains student emails: `*.generated.sql` is git-ignored. Re-generate after roster
changes.

## Reading the actions

- `openNotebook`, `wsfsStreamingRead` -- viewed (not proof of copying)
- `workspaceExport` -- downloaded; `cloneNotebook` -- copied inside Databricks
- `modifyNotebook` -- edited (autosave: many per session); `submitCommand` -- ran a cell
- `importNotebook`, `fileCreate`, `createFolder` -- added content
- `deleteNotebook`, `fileDelete`, `renameWorkspaceNode` -- removed or replaced content
- `changeWorkspaceAcl` -- sharing change; empty permissions = access removed

## Caveats

- The log names the account, not the person (shared logins).
- Deleted notebooks keep their audit rows but links no longer open.
- Notebook *Version history* (File menu) is a second source, for notebooks that still exist.
- The daily detector `dbr_admin.workspace_share_alert` uses the same data.
