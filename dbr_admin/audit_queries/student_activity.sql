-- Everything one student did on notebooks / workspace files, in time order (UTC).
-- Replace <STUDENT_EMAIL>. Run in the prod SQL editor as an admin.
SELECT event_time, action_name,
       coalesce(request_params.path, request_params.notebookFullPath) AS path,
       request_params.notebookId AS notebook_id
FROM system.access.audit
WHERE workspace_id = '7405616428502221'
  AND event_date >= '2026-11-01'
  AND user_identity.email = '<STUDENT_EMAIL>'
  AND service_name IN ('notebook', 'workspace')
ORDER BY event_time;
