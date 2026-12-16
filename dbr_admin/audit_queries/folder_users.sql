-- Who used a folder, per student and action (UTC). The first rows show who created it
-- (createFolder / importNotebook / fileCreate). Replace /Shared/HW2 with the folder to check.
SELECT user_identity.email, action_name, count(*) AS n,
       min(event_time) AS first, max(event_time) AS last
FROM system.access.audit
WHERE workspace_id = '7405616428502221'
  AND event_date >= '2026-11-01'
  AND coalesce(request_params.path, request_params.notebookFullPath)
      RLIKE '^(/Workspace)?/Shared/HW2'
GROUP BY ALL
ORDER BY first;
