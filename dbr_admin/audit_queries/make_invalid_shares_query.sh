#!/usr/bin/env bash
# Prints a SQL query listing shares across group boundaries (from the Share dialog):
# a student sharing with all users / all_student_groups, another group_NN, or a student of
# another group. The audit log has only numeric ids, and no system table maps them to names,
# so this embeds a snapshot of the workspace's users, groups and group_NN membership.
# The output contains student emails: keep it out of git (*.generated.sql is ignored).
#
#   make_invalid_shares_query.sh [profile] > invalid_shares.generated.sql
set -euo pipefail
P=${1:-94290_2026}
q="'"
T=$(mktemp -d); trap 'rm -rf "$T"' EXIT
databricks -p "$P" users list --attributes id,userName -o json > "$T/users.json"
databricks -p "$P" groups list --attributes id,displayName,members -o json > "$T/groups.json"
WS=$(databricks -p "$P" metastores current -o json | jq -r .workspace_id)

{ jq -r --arg q "$q" '.[] | "(\($q)\(.id)\($q), \($q)\(.userName)\($q))"' "$T/users.json"
  jq -r --arg q "$q" '.[] | "(\($q)\(.id)\($q), \($q)\(.displayName)\($q))"' "$T/groups.json"; } > "$T/ids"
jq -r --arg q "$q" --slurpfile u "$T/users.json" \
  '($u[0] | map({key:(.id|tostring), value:.userName}) | from_entries) as $m
   | .[] | select(.displayName|test("^group_[0-9]+$")) | .displayName as $g
   | (.members // [])[] | $m[.value] // empty | "(\($q)\(.)\($q), \($q)\($g)\($q))"' "$T/groups.json" > "$T/members"

echo "-- Shares across group boundaries. Generated $(date +%F) from profile $P by make_invalid_shares_query.sh"
echo "WITH who (id, name) AS (VALUES"; sed '$!s/$/,/; s/^/  /' "$T/ids"; echo "),"
echo "member (email, grp) AS (VALUES"; sed '$!s/$/,/; s/^/  /' "$T/members"; echo "),"
cat <<SQL
shares AS (
  SELECT a.event_time,
         a.user_identity.email                           AS shared_by,
         sm.grp                                          AS sharer_group,
         a.request_params.aclChangeResourceName          AS object,
         coalesce(w.name, a.request_params.targetUserId) AS shared_with,
         coalesce(tm.grp, CASE WHEN w.name RLIKE '^group_[0-9]+\$' THEN w.name END) AS target_group,
         a.request_params.aclPermissionSet               AS permissions  -- empty = access removed
  FROM system.access.audit a
  LEFT JOIN who w     ON w.id = a.request_params.targetUserId
  LEFT JOIN member sm ON sm.email = a.user_identity.email
  LEFT JOIN member tm ON tm.email = w.name
  WHERE a.workspace_id = '$WS'
    AND a.event_date >= '2026-11-01'
    AND a.action_name = 'changeWorkspaceAcl'
)
SELECT * FROM shares
WHERE sharer_group IS NOT NULL
  AND (shared_with IN ('users', 'all_student_groups')
       OR (target_group IS NOT NULL AND target_group <> sharer_group))
ORDER BY event_time;
SQL
