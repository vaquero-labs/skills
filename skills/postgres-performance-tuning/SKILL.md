---
name: postgres-performance-tuning
description: Diagnose PostgreSQL performance problems such as slow queries, connection pool saturation, lock contention, serialization retries, and throughput that stalls as concurrency rises. Use for Postgres execution plans, transaction tuning, and pgbench experiments.
license: AGPL-3.0-only
---

# PostgreSQL performance tuning

Identify what limits completed work under the user's workload. Preserve query results, isolation, atomicity, and durability. Prefer the smallest change that improves the target metric.

## Separate request latency from database time

Trace a representative operation from arrival through acknowledgment. Separate waiting for a connection from time holding it. Within checkout, locate client round trips, application work, SQL, lock waits, and commit. A statement timer may already include a lock wait. Avoid adding overlapping times.

Record PostgreSQL version, pool sizes across all processes, any external pooler, isolation, storage and replication settings. Match input skew, concurrency, cache state, and offered load. Compare common and unusually busy keys.

- **Slow SQL at low concurrency** — inspect the [execution plan](#read-the-plan).
- **Fast in isolation, slow under load** — use [activity.sql](scripts/activity.sql) during the incident and follow [the contention guide](references/contention.md). Distinguish a saturated pool, a blocking transaction, and a shared resource like WAL.
- **Capacity or architecture question** — estimate the upper bounds in [the contention guide](references/contention.md#estimate-the-limits), then test the prediction. The [local pgbench experiment](references/contention.md#run-the-local-experiment) isolates the cost of holding a row lock across a client delay.

Keep live inspection within authorized scope. Run load tests and experimental writes on a disposable instance. Avoid changing production settings, resetting shared statistics, or terminating a blocker as part of diagnosis.

## Read the plan

If [pg_stat_statements](https://www.postgresql.org/docs/current/pgstatstatements.html) is already available, compare two samples over the incident window. Rank by the increase in `total_exec_time`, then divide by the increase in `calls` to distinguish high volume from expensive calls. Check for resets and evictions. Normalized aggregates can hide outlier parameters and cannot supply p99.

Start with `EXPLAIN` on the actual SQL and representative parameters. Reproduce the driver's prepared plan when selectivity varies. [EXPLAIN ANALYZE runs the statement](https://www.postgresql.org/docs/current/sql-explain.html). Rollback cannot undo every side effect, including sequence advancement or external calls. When execution is safe, use `EXPLAIN (ANALYZE, BUFFERS, TIMING OFF)`. Add `WAL` when studying writes on a test copy.

- Find the earliest large error in estimated rows. Check statistics, skew, and correlated predicates before changing join or planner settings.
- [Actual rows are per loop](https://www.postgresql.org/docs/current/using-explain.html). Multiply by loops to spot repeated work. Parent times and buffers include children. Look for rows discarded by filters, heap fetches, and temporary I/O from sorts or hashes.
- For a selective ordered limit, test an index matching equality filters followed by sort keys and a stable tie-breaker. Confirm the sort or excess reads disappear. Measure index maintenance and WAL costs on writes. A sequential scan may win for a large result.

## Verify the outcome

Replay comparable traffic before and after one change. Report successful logical operations per second, end-to-end p50/p95/p99, queue time, failures, retries, and relevant resource costs. Count retries and grouped commits separately from business operations. Check returned values, ordering, and rollback under concurrency. Give the evidence, remaining limit, and rollback plan. If the workload is unavailable, separate the hypothesis from measured results and specify a falsifying test.
