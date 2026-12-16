"""
Report-only detector: student work visible to, or used by, other student groups.

Why (incident 2026-12-15): a group worked in /Shared/HW2 -- Databricks gives every user
CAN_MANAGE there and forbids changing it -- and a student of another group edited and ran
their notebook; ~15 students from other groups opened or exported it. Others shared notebooks
with "all users". Per-group folders /Workspace/Groups/group_NN (terraform/dbr-serverless/
group_folders.tf) make the right way easy, but nothing can forbid the wrong one, so we detect.

Source: system.access.audit, not a poll of current permissions -- a share that is removed
after a few minutes is still in the audit log, together with who used it meanwhile.

Findings (students only: a user in a group_NN; staff and service principals are ignored):
  SHARE_WIDE    changeWorkspaceAcl granting anything to 'users', 'all_student_groups',
                another group_NN, or a student of another group
  CROSS_GROUP   any notebook/workspace action on /Users/<x>/... or /Groups/group_NN/...
                where x / group_NN belongs to another group than the actor
  SHARED_FOLDER any action under /Shared (open to everybody)

Emails: one summary to the admin, and one to each student with findings, listing only their
own (user_mail.send_emails CCs ADMIN_EMAIL on every email). Each (kind, day, actor, path,
target) is reported once (table workspace_share_alert_sent). Never changes permissions.
"""
import logging
import re
import time
from collections import defaultdict
from dataclasses import dataclass, field
from datetime import date, timedelta
from html import escape

from databricks.sdk.service.sql import StatementState

JOB = 'workspace_share_alert'
GROUP_RE = re.compile(r'^group_\d+$')
WIDE_TARGETS = ('users', 'all_student_groups')
QUERY_TIMEOUT_SECONDS = 300
_sleep = time.sleep

COLS = ['event_date', 'actor', 'action', 'path', 'nb_id', 'target_id', 'acl_resource', 'acl_perms',
        'n', 'first', 'last']


def audit_query(workspace_id: str, since: date) -> str:
    return f"""
SELECT event_date,
       user_identity.email AS actor,
       action_name,
       regexp_replace(coalesce(request_params.path, request_params.notebookFullPath,
                               request_params.destinationPath, request_params.sourcePath),
                      '^/Workspace', '') AS path,
       request_params.notebookId AS nb_id,
       request_params.targetUserId AS target_id,
       request_params.aclChangeResourceName AS acl_resource,
       request_params.aclPermissionSet AS acl_perms,
       count(*) AS n, min(event_time) AS first, max(event_time) AS last
FROM system.access.audit
WHERE workspace_id = '{workspace_id}'
  AND event_date >= DATE'{since.isoformat()}'
  AND service_name IN ('notebook', 'workspace')
  AND (request_params.path IS NOT NULL OR request_params.notebookFullPath IS NOT NULL
       OR request_params.destinationPath IS NOT NULL OR request_params.sourcePath IS NOT NULL
       OR request_params.notebookId IS NOT NULL OR action_name = 'changeWorkspaceAcl')
GROUP BY ALL
"""


def run_query(client, warehouse_id: str, sql: str) -> list[dict]:
    """Execute and poll up to QUERY_TIMEOUT_SECONDS (cold start included). Raises on failure/timeout."""
    deadline = time.monotonic() + QUERY_TIMEOUT_SECONDS
    r = client.statement_execution.execute_statement(statement=sql, warehouse_id=warehouse_id,
                                                     wait_timeout="30s")
    while r.status.state in (StatementState.PENDING, StatementState.RUNNING):
        if time.monotonic() > deadline:
            try:
                client.statement_execution.cancel_execution(r.statement_id)
            except Exception:
                pass
            raise RuntimeError(f"audit query still {r.status.state} after {QUERY_TIMEOUT_SECONDS}s")
        _sleep(5)
        r = client.statement_execution.get_statement(r.statement_id)
    if r.status.state != StatementState.SUCCEEDED:
        raise RuntimeError(f"audit query did not succeed: {r.status}")
    rows = list((r.result.data_array if r.result else None) or [])
    nxt = r.result.next_chunk_index if r.result else None
    while nxt is not None:
        chunk = client.statement_execution.get_statement_result_chunk_n(r.statement_id, nxt)
        rows += chunk.data_array or []
        nxt = chunk.next_chunk_index
    return [dict(zip(COLS, row)) for row in rows]


def load_directory(client) -> tuple[dict, dict]:
    """Returns (id_to_name, email_to_group): every user/group id -> userName/displayName,
    and every member of a group_NN -> that group."""
    id_to_name, id_to_email = {}, {}
    for u in client.users.list(attributes="id,userName"):
        id_to_name[str(u.id)] = u.user_name
        id_to_email[str(u.id)] = u.user_name
    email_to_group = {}
    for g in client.groups.list(attributes="id,displayName,members"):
        id_to_name[str(g.id)] = g.display_name
        if GROUP_RE.match(g.display_name or ''):
            for m in g.members or []:
                email = id_to_email.get(str(m.value))
                if email:
                    email_to_group.setdefault(email, g.display_name)
    return id_to_name, email_to_group


@dataclass
class Finding:
    kind: str
    day: str
    actor: str
    actor_group: str
    path: str
    target: str = ''          # SHARE_WIDE: who got access; CROSS_GROUP: the owning group
    actions: dict = field(default_factory=dict)   # action -> count
    first: str = ''
    last: str = ''

    @property
    def key(self) -> str:
        return f"{self.kind}|{self.day}|{self.actor}|{self.path}|{self.target}"


def _owner_group(path: str, email_to_group: dict):
    """Group owning a path, or None if not a student area."""
    parts = path.strip('/').split('/')
    if len(parts) >= 2 and parts[0] == 'Users':
        return email_to_group.get(parts[1])
    if len(parts) >= 2 and parts[0] == 'Groups' and GROUP_RE.match(parts[1]):
        return parts[1]
    return None


def classify(rows: list[dict], id_to_name: dict, email_to_group: dict) -> list[Finding]:
    # notebookId -> path, from rows that carry both (e.g. submitCommand has only the id)
    id_path = {}
    for r in rows:
        if r['nb_id'] and r['path']:
            id_path[str(r['nb_id'])] = r['path']

    found: dict[str, Finding] = {}

    def add(f: Finding, action: str, r: dict):
        f = found.setdefault(f.key, f)
        f.actions[action] = f.actions.get(action, 0) + int(r['n'])
        f.first = min(filter(None, [f.first, r['first']]))
        f.last = max(filter(None, [f.last, r['last']]))

    for r in rows:
        actor = r['actor']
        group = email_to_group.get(actor)
        if not group:
            continue  # staff, service principal, or not a student
        day = str(r['event_date'])
        action = r['action']

        if action == 'changeWorkspaceAcl':
            if not r['acl_perms']:
                continue  # a removal; the grant itself is reported
            target = id_to_name.get(str(r['target_id']), f"id {r['target_id']}")
            tgroup = target if GROUP_RE.match(target) else email_to_group.get(target)
            if target in WIDE_TARGETS or (tgroup and tgroup != group):
                res = r['acl_resource'] or ''
                rid = res.split('/')[-1]
                path = id_path.get(rid, res)
                add(Finding('SHARE_WIDE', day, actor, group, path, f"{target} ({r['acl_perms']})"), action, r)
            continue

        path = r['path'] or id_path.get(str(r['nb_id'] or ''))
        if not path:
            continue
        if path == '/Shared' or path.startswith('/Shared/'):
            add(Finding('SHARED_FOLDER', day, actor, group, path), action, r)
            continue
        owner = _owner_group(path, email_to_group)
        if owner and owner != group:
            add(Finding('CROSS_GROUP', day, actor, group, path, owner), action, r)

    return sorted(found.values(), key=lambda f: (f.kind, f.actor, f.day, f.path))


# ---------------------------------------------------------------- emails

KIND_TEXT = {
    'SHARE_WIDE': 'Shared with people outside your group',
    'CROSS_GROUP': "Used another group's work",
    'SHARED_FOLDER': 'Worked in the public /Shared folder',
}


def _folder(f: Finding) -> str:
    """Display unit: a /Shared top folder (/Shared/HW2), otherwise the object itself."""
    if f.kind == 'SHARED_FOLDER':
        return '/' + '/'.join(f.path.strip('/').split('/')[:2])
    return f.path


def _merge(findings: list[Finding]) -> list[dict]:
    """One display row per (kind, actor, folder, target): dates as a range, actions summed."""
    rows = {}
    for f in findings:
        k = (f.kind, f.actor, _folder(f), f.target)
        r = rows.setdefault(k, dict(kind=f.kind, actor=f.actor, group=f.actor_group, folder=k[2],
                                    target=f.target, days=set(), paths=set(), actions={}))
        r['days'].add(f.day)
        r['paths'].add(f.path)
        for a, n in f.actions.items():
            r['actions'][a] = r['actions'].get(a, 0) + n
    return [rows[k] for k in sorted(rows)]


def _table(findings: list[Finding], with_actor: bool) -> str:
    head = ("<tr>" + ("<th>student</th><th>group</th>" if with_actor else "") +
            "<th>what</th><th>dates</th><th>where</th><th>with / owner</th><th>actions</th></tr>")
    out = []
    for r in _merge(findings):
        days = sorted(r['days'])
        dates = days[0] if len(days) == 1 else f"{days[0]} .. {days[-1]} ({len(days)} days)"
        where = escape(r['folder']) + (f" ({len(r['paths'])} items)" if len(r['paths']) > 1 else '')
        acts = ', '.join(f"{a}&nbsp;×{n}" for a, n in sorted(r['actions'].items()))
        out.append("<tr>" + (f"<td>{escape(r['actor'])}</td><td>{r['group']}</td>" if with_actor else "") +
                   f"<td>{KIND_TEXT[r['kind']]}</td><td>{dates}</td><td>{where}</td>"
                   f"<td>{escape(r['target'])}</td><td>{acts}</td></tr>")
    return f"<table border='1' cellpadding='4' style='border-collapse:collapse'>{head}{''.join(out)}</table>"


def shared_folder_summary(findings: list[Finding]) -> str:
    """Per top-level /Shared folder: which groups touched it. More than one group = cross-group."""
    by_top = defaultdict(set)
    for f in findings:
        if f.kind == 'SHARED_FOLDER':
            parts = f.path.strip('/').split('/')
            by_top['/' + '/'.join(parts[:2])].add(f.actor_group)
    if not by_top:
        return ''
    rows = "".join(
        f"<tr><td>{escape(p)}</td><td>{', '.join(sorted(gs))}</td>"
        f"<td>{'<b>CROSS-GROUP</b>' if len(gs) > 1 else ''}</td></tr>"
        for p, gs in sorted(by_top.items()))
    return ("<p>/Shared folders and the groups that used them:</p>"
            "<table border='1' cellpadding='4' style='border-collapse:collapse'>"
            "<tr><th>folder</th><th>groups</th><th></th></tr>" + rows + "</table>")


def admin_email(findings: list[Finding]) -> tuple[str, str]:
    actors = sorted({f.actor for f in findings})
    subject = f"Workspace sharing: {len(findings)} new finding(s), {len(actors)} student(s)"
    body = ("<p>Student work visible to, or used by, other groups (from the audit log). "
            "Report only: no permission was changed. Each student below was emailed their own "
            "items (you are CC'd).</p>" + shared_folder_summary(findings) + "<p></p>" +
            _table(findings, with_actor=True))
    return subject, body


def student_email(actor: str, group: str, findings: list[Finding]) -> tuple[str, str]:
    subject = "Databricks course workspace: please keep your work inside your group folder"
    body = (
        f"<p>Hello,</p><p>This is an automatic notice from the course's Databricks workspace "
        f"(the course staff is CC'd). The audit log shows the following activity of yours that "
        f"lets students of other groups see or change homework, or uses another group's work:</p>"
        + _table(findings, with_actor=False) +
        f"<p>Please work only in your group's folder <b>Workspace &gt; Groups &gt; {group}</b>. "
        f"Every member of your group can see and edit it, and no other group can.</p>"
        "<ul><li>Do not create notebooks or files in <b>Shared</b>: every student in the course "
        "can open, edit and delete them.</li>"
        "<li>Do not share notebooks with <b>All workspace users</b> or with students outside "
        "your group.</li>"
        "<li>Do not open, copy or export other groups' work.</li></ul>"
        "<p>If this was a mistake, please move the work into your group folder and remove the "
        "share. Questions: contact the course staff (this address does not accept replies).</p>")
    return subject, body


def emails_for(findings: list[Finding]) -> list[tuple[list[str], str, str]]:
    """[(recipients, subject, html)] -- admin summary first (recipients [] = admin), then one per student."""
    if not findings:
        return []
    out = [([], *admin_email(findings))]
    by_actor = defaultdict(list)
    for f in findings:
        by_actor[f.actor].append(f)
    for actor, fs in sorted(by_actor.items()):
        out.append(([actor], *student_email(actor, fs[0].actor_group, fs)))
    return out


def since_date(lookback_days: int, today: date = None) -> date:
    return (today or date.today()) - timedelta(days=lookback_days)


def check(client, warehouse_id: str, lookback_days: int, logger: logging.Logger = None) -> list[Finding]:
    """Query + classify (no dedupe, no email)."""
    logger = logger or logging.getLogger('SHARE_ALERT')
    workspace_id = str(client.get_workspace_id())
    rows = run_query(client, warehouse_id, audit_query(workspace_id, since_date(lookback_days)))
    id_to_name, email_to_group = load_directory(client)
    logger.info(f"{len(rows)} audit row group(s), {len(email_to_group)} students in group_NN")
    return classify(rows, id_to_name, email_to_group)
