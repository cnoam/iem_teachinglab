"""
Cron entry point (daily): report student work shared with / used by other groups.
Report only -- never changes permissions. See resource_manager/workspace_share_alert.py.

    python -m dbr_admin.workspace_share_alert                 # cron: dedupe + email admin and students
    python -m dbr_admin.workspace_share_alert --mark-only       # go-live: record what exists now, email nothing
    python -m dbr_admin.workspace_share_alert --dry-run --profile 94290_2026 --lookback-days 30
                                                              # print the emails; no DB, nothing sent

Env vars (from .env):
  DATABRICKS_HOST, DATABRICKS_TOKEN   (unless --profile)
  AZURE_EMAIL_ACCESS_KEY, ADMIN_EMAIL (required unless --dry-run)
  SERVERLESS_BILLING_WAREHOUSE_ID     dedicated admin warehouse; stopped after the query
  SHARE_ALERT_LOOKBACK_DAYS           default 3 (audit rows arrive late; dedupe prevents repeats)
"""
import argparse
import logging
import os
import re
import traceback

JOB = 'workspace_share_alert'


def _client(profile):
    from databricks.sdk import WorkspaceClient
    if profile:  # local runs: ignore DATABRICKS_HOST/TOKEN from .env, they would clash with the profile
        for v in ('DATABRICKS_HOST', 'DATABRICKS_TOKEN'):
            os.environ.pop(v, None)
        return WorkspaceClient(profile=profile)
    from .resource_manager.dbr_host import normalize_dbr_host
    return WorkspaceClient(host=normalize_dbr_host(os.getenv('DATABRICKS_HOST')),
                           token=os.getenv('DATABRICKS_TOKEN'))


def _warehouse(client, explicit):
    wh = explicit or os.getenv('SERVERLESS_BILLING_WAREHOUSE_ID')
    if wh:
        return wh
    # local dry runs: the terraform-managed admin warehouse (admin_warehouse.tf)
    for w in client.warehouses.list():
        if re.search('admin', w.name or '', re.I):
            return w.id
    raise EnvironmentError("SERVERLESS_BILLING_WAREHOUSE_ID not set and no admin warehouse found")


def _text(html: str) -> str:
    t = re.sub(r'</tr>|</p>|<br>|</li>', '\n', html)
    t = re.sub(r'</t[dh]>', ' | ', t)
    return re.sub(r'<[^>]+>', '', t).replace('&nbsp;', ' ').replace('&gt;', '>')


def main(argv=None):
    from .resource_manager import workspace_share_alert as wsa
    from .resource_manager.warehouse_stop import stop_warehouse

    ap = argparse.ArgumentParser()
    ap.add_argument('--dry-run', action='store_true', help='print emails; no DB, nothing sent')
    ap.add_argument('--mark-only', action='store_true',
                    help='record current findings as already reported, send nothing (go-live baseline)')
    ap.add_argument('--profile', help='databricks CLI profile (instead of DATABRICKS_HOST/TOKEN)')
    ap.add_argument('--warehouse-id')
    ap.add_argument('--lookback-days', type=int, default=int(os.getenv('SHARE_ALERT_LOOKBACK_DAYS', 3)))
    args = ap.parse_args(argv)
    logger = logging.getLogger('SHARE_ALERT')

    client = _client(args.profile)
    wh = _warehouse(client, args.warehouse_id)

    if args.dry_run:  # no DB; the warehouse is left to its own auto-stop
        findings = wsa.check(client, wh, args.lookback_days, logger)
        for recipients, subject, html in wsa.emails_for(findings):
            print(f"\n===== TO: {', '.join(recipients) or 'ADMIN'} (cc ADMIN)\nSUBJECT: {subject}\n{_text(html)}")
        print(f"\n{len(findings)} finding(s); dry run: nothing sent, nothing recorded")
        return findings

    from .database.db_operations import create_tables, initialize_production_db, WorkspaceShareAlertSent
    from .resource_manager.user_mail import send_emails

    admin = os.getenv('ADMIN_EMAIL')
    db = initialize_production_db()
    # DB open before the warehouse stop: stop_warehouse reports its own errors through error_report
    with db.connection_context():
        create_tables(db)
        try:
            findings = wsa.check(client, wh, args.lookback_days, logger)
        finally:
            stop_warehouse(client, wh, logger)  # dedicated admin warehouse
        fresh = [f for f in findings
                 if not WorkspaceShareAlertSent.select().where(WorkspaceShareAlertSent.key == f.key).exists()]
        if not fresh:
            logger.info(f"No new findings ({len(findings)} already reported in the lookback window).")
        if args.mark_only:
            logger.warning(f"--mark-only: {len(fresh)} finding(s) recorded as reported, no email sent")
        else:
            for recipients, subject, html in wsa.emails_for(fresh):
                send_emails(subject, html, recipients or [admin], logger)
        # mark only after every email went out, so a failed send is retried next run
        for f in fresh:
            WorkspaceShareAlertSent.get_or_create(key=f.key)
    if fresh:
        logger.warning(f"{len(fresh)} new finding(s): {sorted({f.actor for f in fresh})}")
    return fresh


if __name__ == "__main__":
    from dotenv import load_dotenv
    load_dotenv()
    logging.basicConfig(level=logging.INFO)
    try:
        main()
    except Exception as ex:
        logging.error(f"workspace share alert crashed: {ex}")
        if os.getenv('ADMIN_EMAIL') and os.getenv('AZURE_EMAIL_ACCESS_KEY'):
            from .resource_manager.user_mail import send_emails
            send_emails("Workspace share alert crashed!", f"<pre>{ex}\n\n{traceback.format_exc()}</pre>",
                        [os.getenv('ADMIN_EMAIL')], None)
        raise
