-- One snapshot, scoped to this database. No query text or parameter values.
SELECT pid,
       application_name,
       state,
       clock_timestamp() - xact_start AS transaction_age,
       clock_timestamp() - state_change AS time_in_state,
       wait_event_type,
       wait_event,
       CASE WHEN wait_event_type = 'Lock'
            THEN pg_blocking_pids(pid)
       END AS blocking_pids
FROM pg_stat_activity
WHERE datname = current_database()
  AND backend_type = 'client backend'
  AND pid <> pg_backend_pid()
  AND state IS DISTINCT FROM 'idle'
ORDER BY xact_start NULLS LAST, pid;
