# PostgreSQL contention and throughput

## Estimate the limits

[Amdahl's law](https://www.cs.cmu.edu/~18742/papers/Hill2008.pdf) bounds the speedup of a fixed amount of work. If a fraction `f` of elapsed time gets `k` times faster, the ideal speedup is `1 / (1 - f + f/k)` with everything else fixed. A 1 ms query plus 9 ms of client delay can get at most 1.11× faster from SQL optimization alone. Once queues form, remeasure. Shortening a critical section can reduce waiting for many requests.

For concurrent throughput, use [resource occupancy](https://www.cse.wustl.edu/~jain/cse567-17/ftp/k_33ol.pdf). With times in seconds, the smallest applicable ceiling wins.

| Resource | Optimistic limit in operations per second | What to measure |
| --- | --- | --- |
| Pool of C usable connections | C / D | D is total occupied connection-seconds divided by successful operations. Include time spent holding connections across retries. Exclude time waiting to acquire a connection. |
| One contested row | 1 / (p × H) | p is the fraction of operations that lock the row. H is the mean time each holds a conflicting lock, from acquisition to release. Exclude the initial wait. If attempts abort, use total lock-seconds per success as the denominator. |

In [Anders Murphy's experiment](https://andersmurphy.com/2025/12/02/100000-tps-over-a-billion-rows-the-unreasonable-effectiveness-of-sqlite.html), the [client pauses between updates](https://github.com/andersmurphy/clj-cookbook/blob/master/sqlite-vs-postgres/src/app/core.clj). A 10 ms pause alone caps eight connections at 800 TPS even on disjoint keys. In a hypothetical workload where 20% of operations hold one shared row for 10 ms, that row caps total throughput at 500 TPS regardless of pool size. These ceilings change with load. A row lock wait can itself inflate connection occupancy.

## Find the wait

Run [activity.sql](../scripts/activity.sql) in an authorized monitoring session. Sample a few times in separate transactions. A single snapshot misses short waits. Visibility depends on privileges. The query omits SQL text and parameters.

| Evidence | Next experiment |
| --- | --- |
| Pool checkout waits rise, few PostgreSQL lock waits | Look for leaked checkouts, client work while connected, an external pooler queue, or network hops. Move independent work before checkout. Vary concurrency at fixed arrival rate and stop increasing it when throughput flattens or tails worsen. |
| `Lock` waits, often `transactionid` | Follow [blocking PIDs](https://www.postgresql.org/docs/current/functions-info.html) to the holder, including idle transactions. Compare uniform traffic to hot keys. A transaction ID wait alone cannot identify the row. |
| Blocker is `idle in transaction` with `ClientRead` | Trace what the application does between statements. Transaction age is an upper bound on how long a particular lock has been held. `ClientRead` alone can be normal. |
| `WALSync`, `WALWrite`, or `SyncRep` dominates | Correlate commit latency with storage and replica acknowledgments. Check [WAL group commit](https://www.postgresql.org/docs/current/wal-configuration.html) before changing application commit boundaries. Increasing pool size can increase contention. |
| `LWLock`, I/O, or CPU dominates | A lightweight lock protects internal state. Inspect the [specific wait event](https://www.postgresql.org/docs/current/monitoring-stats.html), page access, and resource saturation before attributing it to a row. |

## Shorten the transaction

For a single stock reservation, combine validation and mutation. Assume one row per SKU and a positive integer quantity. At [Read Committed](https://www.postgresql.org/docs/current/transaction-iso.html), a waiting updater rechecks its predicate against the committed row version.

```sql
UPDATE stock
SET available = available - $2
WHERE id = $1 AND $2 > 0 AND available >= $2
RETURNING available;
```

Zero rows means no reservation. Preserve any required distinction between missing stock and insufficient quantity. Keep other dependent changes in the same transaction and publish success only after commit.

- Move independent computation and external calls outside the transaction. Keep decisions based on mutable state inside it or enforce them atomically. For multiple rows, acquire locks in a [consistent order](https://www.postgresql.org/docs/current/explicit-locking.html).
- Use [pipelining](https://www.postgresql.org/docs/current/libpq-pipeline-mode.html) when the next command is already known. For dependent steps, compare one SQL statement or a server-side function. For bulk work, compare set-based operations or `COPY`. A larger batch can reduce round trips while extending lock duration and sharing failure across items.
- Spread an additive counter over independent rows only when the read and consistency requirements permit aggregation. A strict inventory limit needs a coordinated invariant. Serializing every writer would also sacrifice concurrency on disjoint keys.
- On serialization failure (`40001`) or deadlock (`40P01`), check that replay is safe. [Retry the complete transaction](https://www.postgresql.org/docs/current/mvcc-serialization-failure-handling.html) with fresh reads, bounded backoff, an attempt cap, and a deadline. Preserve request identity. Reconcile ambiguous commits before replay. Count exhausted retries as failures.

## Run the local experiment

From the skill directory, use Python 3 and PostgreSQL 16+ tools (`initdb`, `pg_ctl`, `psql`, `pgbench`) on PATH as an unprivileged Unix user. [compare_contention.py](../scripts/compare_contention.py) starts a temporary cluster with a private socket, no TCP listener, and synchronous commits. It takes no database URL.

```sh
python3 scripts/compare_contention.py --clients 8 --transactions 25 --delay-ms 5
python3 scripts/compare_contention.py --clients 4 --distribution hot --isolation serializable
```

Each [pgbench](https://www.postgresql.org/docs/current/pgbench.html) client keeps its connection. Each transaction increments one counter. The same delay falls after BEGIN but before UPDATE (`before`) or between UPDATE and COMMIT (`held`). Compare 10,000 uniform keys, Zipfian skew, and one shared row. If only the hot case slows dramatically, investigate time spent holding locks. Both variants occupy the connection, so measure application pool wait separately.

TPS counts commits. Latencies cover successful logical transactions including retries, with at most three attempts. The script reconciles outcomes against persisted increments. WAL bytes measure cluster-wide log position changes over the run. Background work can contribute. Short runs verify behavior and give noisy tails.

For a scaling study, vary one factor at a time. Sweep 1–128 clients, 0–20 ms delays, and `read-committed`, `repeatable-read`, or `serializable`. Repeat trials. Keep production isolation and durability fixed for any claimed improvement. Recheck promising changes at the application's offered rate with its real pool, network, and data distribution.
