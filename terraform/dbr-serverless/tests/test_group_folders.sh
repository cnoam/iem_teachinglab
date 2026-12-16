#!/usr/bin/env bash
# Verifies notebook-folder isolation in a Databricks workspace (read-only; changes nothing).
#
#   /Workspace/Groups            exists; only admins have any permission (students see nothing but their own subfolder)
#   /Workspace/Groups/group_NN   exists for every row of the users CSV; group_NN has CAN_MANAGE,
#                                and no other student principal (users, all_student_groups, other group_MM) has access
#   /Workspace/Shared            WARN only: 'users' has CAN_MANAGE and Databricks forbids changing it
#
# Usage:  tests/test_group_folders.sh <databricks-profile> <users.csv>
#   e.g.  tests/test_group_folders.sh 94290_dev users_dev.csv
# Exit code 0 = all checks pass, 1 = at least one failed.
set -uo pipefail

PROFILE=${1:?profile}; CSV=${2:?users csv}
DBX=(databricks -p "$PROFILE")
FAILS=0
pass() { echo "PASS  $*"; }
fail() { echo "FAIL  $*"; FAILS=$((FAILS + 1)); }

# acl <object_id>  ->  lines "principal<TAB>LEVEL[,LEVEL]"  (direct and inherited, levels de-duplicated)
acl() {
  "${DBX[@]}" permissions get directories "$1" -o json |
    jq -r '.access_control_list[] | [(.user_name // .group_name // .service_principal_name),
            ([.all_permissions[].permission_level] | unique | join(","))] | @tsv'
}
dir_id() { "${DBX[@]}" workspace get-status "$1" -o json 2>/dev/null | jq -r 'select(.object_type=="DIRECTORY") | .object_id'; }

# CSV: first line is a header, each further line is one group (group_01, group_02, ... in row order)
NGROUPS=$(tail -n +2 "$CSV" | grep -c '[^[:space:],]')
# Abort (not pass) when the API is unreachable: an auth error must never look like "no permissions".
me=$("${DBX[@]}" current-user me -o json 2>&1 | jq -r .userName 2>/dev/null) || true
[[ -n $me && $me != null ]] || { echo "ERROR cannot authenticate with profile $PROFILE (try: databricks auth login --profile $PROFILE)"; exit 2; }
echo "running as $me"
echo "profile=$PROFILE  groups in $CSV: $NGROUPS"

# --- /Workspace/Groups parent
GID=$(dir_id /Workspace/Groups)
if [[ -z $GID ]]; then
  fail "/Workspace/Groups does not exist"
else
  others=$(acl "$GID" | cut -f1 | grep -vx admins || true)
  [[ -z $others ]] && pass "/Workspace/Groups: admins only" \
                   || fail "/Workspace/Groups: non-admin principals: $(echo $others)"
fi

# --- one folder per group
for i in $(seq 1 "$NGROUPS"); do
  g=$(printf 'group_%02d' "$i"); p="/Workspace/Groups/$g"
  id=$(dir_id "$p")
  if [[ -z $id ]]; then fail "$p does not exist"; continue; fi
  a=$(acl "$id")
  echo "$a" | grep -qP "^$g\t.*CAN_MANAGE" && pass "$p: $g has CAN_MANAGE" || fail "$p: $g lacks CAN_MANAGE"
  # allowed: admins, the group itself, the identity running terraform (folder creator), service principals
  bad=$(echo "$a" | cut -f1 | grep -vx -e admins -e "$g" -e "$me" | grep -vE '^[0-9a-f-]{36}$' || true)
  [[ -z $bad ]] && pass "$p: no other student principal" || fail "$p: foreign principals: $(echo $bad)"
done

# --- /Workspace/Shared
SID=$(dir_id /Workspace/Shared)
[[ -n $SID ]] || { echo "ERROR cannot read /Workspace/Shared"; exit 2; }
sacl=$(acl "$SID") && [[ -n $sacl ]] || { echo "ERROR cannot read ACL of /Workspace/Shared"; exit 2; }
ulev=$(echo "$sacl" | awk -F'\t' '$1=="users"{print $2}')
if [[ -z $ulev || $ulev == CAN_READ ]]; then pass "/Workspace/Shared: users has '${ulev:-nothing}'"
else echo "WARN  /Workspace/Shared: users has $ulev (students can write; Databricks does not allow changing this)"; fi

echo; [[ $FAILS -eq 0 ]] && { echo "ALL PASSED"; exit 0; } || { echo "$FAILS FAILED"; exit 1; }
