---
name: sqlite-performance-tuning
description: Diagnose and tune SQLite performance when queries are slow, writes queue or return SQLITE_BUSY, WAL files grow, or an application needs a realistic throughput benchmark. Use for SQLite query plans, indexing, transaction design, and read/write concurrency.
license: AGPL-3.0-only
---

# SQLite performance tuning

Find where one application request spends its time. Preserve its results, atomicity, isolation, and durability while improving the metric the user cares about.

## Establish a baseline

- Trace the actual driver calls and transaction boundaries. Separate pool or queue wait, lock acquisition, SQL execution and row decoding, application work inside the transaction, and commit time. A fast statement can sit behind a slow writer.
- Prefer the project's benchmark or a representative disposable database. Match data volume, hot keys, read/write mix, request bursts, and cache state. A large table with a tiny active set can behave very differently from uniform random access. Use a [consistent SQLite backup](https://sqlite.org/backup.html) for a live WAL database. Copying the main file alone can omit committed changes.
- Keep live inspection within the user's scope. Test load, schema changes, checkpoints, and setting changes on a copy unless authorized for the target.

Check the SQLite runtime, storage, processes, and connection setup. Inspect settings on the application's physical connections. A fresh shell can use a different build and different defaults.

```sql
SELECT sqlite_version();
PRAGMA journal_mode;
PRAGMA synchronous;
PRAGMA busy_timeout;
PRAGMA wal_autocheckpoint;
```

## Follow the measured cost

**Slow SQL.** Run [EXPLAIN QUERY PLAN](https://sqlite.org/eqp.html) on the exact statement with representative bindings. Look for repeated inner scans, unexpectedly broad searches, temporary sorts, and correlated subqueries. Check actual work with statement counters or `.scanstats` when available. A scan can be optimal for a small table or a query returning most rows.

For example, consider a feed with a stable tie-breaker. Try the candidate index on a copy and repeat the plan and timings.

```sql
EXPLAIN QUERY PLAN
SELECT id, created_at FROM events
WHERE tenant_id = ? AND kind = ?
ORDER BY created_at DESC, id DESC LIMIT 50;

CREATE INDEX events_feed ON events(tenant_id, kind, created_at DESC, id DESC);
```

The equality prefix locates one feed. The remaining keys allow an ordered walk that can stop after 50 matches. If a range or a gap interrupts the [index prefix](https://sqlite.org/optoverview.html#where_clause_analysis), check which terms actually narrow the search. Compare existing indexes and measure extra storage and write cost. If statistics are stale, test [PRAGMA optimize](https://sqlite.org/lang_analyze.html#periodically_run_pragma_optimize) on SQLite 3.46+ and recheck the plan. It can write statistics.

**Lock waits, slow commits, or WAL growth.** Follow [the write path](references/write-path.md) to distinguish contention, writer occupancy, sync cost, and checkpoint stalls. Consider batching only when requests can share a commit. To isolate the cost of grouping commits on synthetic data, use [the optional experiment](references/write-path.md#compare-commit-strategies).

## Verify the change

Replay the same workload before and after each candidate. Compare completed logical requests per second separately from SQL statements, rows changed, and outer commits per second. Include end-to-end p50/p95/p99 latency, failed requests, and retries. Run long enough to include checkpoints and check both light and peak traffic.

Verify returned values and ordering, committed state, and rollback behavior. Report the bottleneck, evidence, smallest effective change, tradeoffs, and how to revert it. If measurements are unavailable, label the hypothesis and give a concrete test that could disprove it.
