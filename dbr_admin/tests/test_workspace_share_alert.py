# test_workspace_share_alert.py -- classification and emails of the report-only sharing detector.
# Scenarios are the real 2026-12-15 incident (anonymised).

from dbr_admin.resource_manager.workspace_share_alert import classify, emails_for, audit_query
from datetime import date

E2G = {'a@x': 'group_24', 'a2@x': 'group_24', 'k@x': 'group_15', 'h@x': 'group_07'}
ID2NAME = {'1': 'users', '2': 'all_student_groups', '3': 'group_15', '10': 'a2@x', '11': 'k@x',
           '12': 'staff@x'}


def row(actor, action, path=None, nb_id=None, target_id=None, acl_resource=None, acl_perms=None,
        n=1, day='2026-12-15', first='2026-12-15T10:00:00Z', last='2026-12-15T10:05:00Z'):
    return dict(event_date=day, actor=actor, action=action, path=path, nb_id=nb_id, target_id=target_id,
                acl_resource=acl_resource, acl_perms=acl_perms, n=str(n), first=first, last=last)


def kinds(fs):
    return sorted((f.kind, f.actor, f.path, f.target) for f in fs)


def test_shared_folder_use_by_any_student():
    fs = classify([row('a@x', 'importNotebook', '/Shared/HW2/t'),
                   row('k@x', 'modifyNotebook', '/Shared/HW2/t', n=119)], ID2NAME, E2G)
    assert kinds(fs) == [('SHARED_FOLDER', 'a@x', '/Shared/HW2/t', ''),
                         ('SHARED_FOLDER', 'k@x', '/Shared/HW2/t', '')]
    assert fs[1].actions == {'modifyNotebook': 119}


def test_workspace_prefix_already_stripped_in_sql():
    assert "'^/Workspace'" in audit_query('1', date(2026, 12, 1))
    assert "DATE'2026-12-01'" in audit_query('1', date(2026, 12, 1))


def test_cross_group_home_and_group_folder():
    fs = classify([row('k@x', 'openNotebook', '/Users/h@x/HW1'),
                   row('k@x', 'workspaceExport', '/Groups/group_24/hw2'),
                   row('a2@x', 'openNotebook', '/Users/a@x/HW1'),          # same group: fine
                   row('k@x', 'openNotebook', '/Users/staff@x/demo')],     # staff home: not a group's work
                  ID2NAME, E2G)
    assert kinds(fs) == [('CROSS_GROUP', 'k@x', '/Groups/group_24/hw2', 'group_24'),
                         ('CROSS_GROUP', 'k@x', '/Users/h@x/HW1', 'group_07')]


def test_notebook_id_only_rows_resolve_path():
    fs = classify([row('k@x', 'openNotebook', '/Shared/HW2/t', nb_id='99'),
                   row('k@x', 'submitCommand', nb_id='99', n=1024)], ID2NAME, E2G)
    assert len(fs) == 1 and fs[0].actions == {'openNotebook': 1, 'submitCommand': 1024}


def test_share_wide_targets():
    fs = classify([
        row('h@x', 'changeWorkspaceAcl', target_id='1', acl_resource='notebooks/50', acl_perms='Run,View,Edit'),
        row('h@x', 'changeWorkspaceAcl', target_id='3', acl_resource='notebooks/50', acl_perms='View'),
        row('h@x', 'changeWorkspaceAcl', target_id='11', acl_resource='notebooks/50', acl_perms='View'),
        row('a@x', 'changeWorkspaceAcl', target_id='10', acl_resource='notebooks/51', acl_perms='Edit'),  # same group
        row('a@x', 'changeWorkspaceAcl', target_id='12', acl_resource='notebooks/51', acl_perms='Edit'),  # staff
        row('a@x', 'changeWorkspaceAcl', target_id='2', acl_resource='notebooks/51', acl_perms=''),       # removal
        row('h@x', 'openNotebook', '/Users/h@x/HW1', nb_id='50'),
    ], ID2NAME, E2G)
    assert kinds(fs) == [('SHARE_WIDE', 'h@x', '/Users/h@x/HW1', 'group_15 (View)'),
                         ('SHARE_WIDE', 'h@x', '/Users/h@x/HW1', 'k@x (View)'),
                         ('SHARE_WIDE', 'h@x', '/Users/h@x/HW1', 'users (Run,View,Edit)')]


def test_staff_and_service_principals_ignored():
    fs = classify([row('staff@x', 'modifyNotebook', '/Shared/x'),
                   row('5f1c0c1e-aaaa-bbbb-cccc-000000000000', 'openNotebook', '/Users/a@x/y'),
                   row('staff@x', 'changeWorkspaceAcl', target_id='1', acl_resource='notebooks/1', acl_perms='View')],
                  ID2NAME, E2G)
    assert fs == []


def test_emails_admin_summary_then_one_per_student():
    fs = classify([row('a@x', 'importNotebook', '/Shared/HW2/t'),
                   row('k@x', 'modifyNotebook', '/Shared/HW2/t'),
                   row('k@x', 'openNotebook', '/Users/h@x/HW1')], ID2NAME, E2G)
    mails = emails_for(fs)
    assert [m[0] for m in mails] == [[], ['a@x'], ['k@x']]
    admin_html = mails[0][2]
    assert 'CROSS-GROUP' in admin_html and 'group_15, group_24' in admin_html
    k_html = mails[2][2]
    assert 'group_15' in k_html and 'h@x' not in k_html.split('<table')[0]
    assert '/Users/h@x/HW1' in k_html and 'a@x' not in k_html   # only their own items
    assert emails_for([]) == []


def test_finding_keys_unique_per_day():
    fs = classify([row('k@x', 'openNotebook', '/Shared/HW2/t', day='2026-12-14'),
                   row('k@x', 'openNotebook', '/Shared/HW2/t', day='2026-12-15')], ID2NAME, E2G)
    assert len({f.key for f in fs}) == 2


def test_email_rows_merged_per_folder_and_days():
    fs = classify([row('k@x', 'modifyNotebook', '/Shared/HW2/t', n=14, day='2026-12-11'),
                   row('k@x', 'workspaceExport', '/Shared/HW2/q.csv', day='2026-12-11'),
                   row('k@x', 'modifyNotebook', '/Shared/HW2/t', n=93, day='2026-12-15')], ID2NAME, E2G)
    assert len(fs) == 3                       # dedupe stays per day and item
    html = emails_for(fs)[1][2]
    assert html.count('<td>Worked in the public /Shared folder</td>') == 1
    assert '2026-12-11 .. 2026-12-15 (2 days)' in html and '/Shared/HW2 (2 items)' in html
    assert 'modifyNotebook&nbsp;×107' in html


def test_production_db_binds_every_table(tmp_path, monkeypatch):
    # Regression (2026-12-16): the new table was in create_tables() but not bound by
    # initialize_production_db(), so the first server run crashed.
    from dbr_admin.database import db_operations as dbo
    monkeypatch.setattr(dbo, 'DATABASE_FILE_NAME', str(tmp_path / 'x.db'))  # path is fixed at import
    db = dbo.initialize_production_db()
    with db.connection_context():
        dbo.create_tables(db)
        dbo.WorkspaceShareAlertSent.get_or_create(key='k')
        assert dbo.WorkspaceShareAlertSent.select().count() == 1
