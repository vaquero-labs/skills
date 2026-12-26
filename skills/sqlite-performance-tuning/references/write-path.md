# SQLite write contention and batching

Use the experiments in [Anders Murphy's SQLite benchmark](https://andersmurphy.com/2025/12/02/100000-tps-over-a-billion-rows-the-unreasonable-effectiveness-of-sqlite.html) as hypotheses. Its busiest keys, local storage, burst pattern, and definition of a completed request all matter. A request can run several statements and share one commit with other requests.

## Locate the wait

Estimate the writer's capacity from the time it is occupied. At 2 ms per transaction, a continuously busy writer can finish about 500 commits per second. Removing a 1 ms remote call from that interval could double capacity. Measure again after batching because a larger transaction also takes longer.

| Observation | Next experiment |
| --- | --- |
| Queue grows while individual statements stay fast | Time the entire interval from acquiring the writer through commit. Move network calls, sleeps, and independent computation out of that interval. Keep decisions based on mutable state inside it or guard the write with an atomic predicate and check affected rows. |
| Several connections compete to write | SQLite serializes writes per database. Test one writer connection behind a bounded queue. Inventory other processes, workers, and maintenance jobs that can still contend. More writer connections cannot increase simultaneous writes to that file. |
| A read followed by a write fails under load | For short transactions known to write, try `BEGIN IMMEDIATE` before reading. This competes for the writer earlier and can itself return busy. Keep dependent reads and writes on that same connection. |
| Independent reads wait behind writes | On a compatible local filesystem, test WAL and a bounded pool of readers. Increase readers only while read latency improves without starving the writer. Budget page caches per connection. |
| Commit time dominates | Check sync latency on the actual storage. Try sharing sync cost across requests before considering any durability change. |

Treat a [busy timeout](https://sqlite.org/pragma.html#pragma_busy_timeout) as part of the request deadline. Setting it can replace a driver's busy handler. For [SQLITE_BUSY_SNAPSHOT](https://sqlite.org/isolation.html), roll back the stale transaction and repeat its reads in a fresh one if replay is safe. Waiting cannot refresh a snapshot. Bound retries by attempts and elapsed time. If a busy commit leaves the transaction active, retry that commit within budget or roll back. Never replay a write with an uncertain outcome without reconciliation or deduplication.

## Check WAL behavior

- [WAL](https://sqlite.org/wal.html) persists across reopen and needs same-host shared memory for concurrent access. Avoid it on network filesystems. Transactions spanning attached databases are atomic only per file in WAL mode. Before overlapping writes and checkpoints across connections, verify the runtime includes the [WAL-reset fix](https://sqlite.org/wal.html#the_wal_reset_bug) or a vendor backport.
- Verify [synchronous](https://sqlite.org/pragma.html#pragma_synchronous) on each writer. In WAL mode, `FULL` syncs the log at each commit. `NORMAL` can lose recent acknowledged commits after power loss or an OS crash. Keep the durability contract fixed during comparisons.
- Correlate commit spikes with automatic checkpoints and the age of read transactions. A long-lived cursor or open snapshot can pin old frames. Close cursors and end transactions promptly. A large recycled WAL file alone does not establish backlog.
- On SQLite 3.51.0+, [`PRAGMA main.wal_checkpoint(NOOP)`](https://sqlite.org/pragma.html#pragma_wal_checkpoint) reports status, log frames, and checkpointed frames without advancing the checkpoint. Track the gap over time. On older builds an unknown mode can run a checkpoint. Even `PASSIVE` performs work. Avoid disabling automatic checkpoints without a tested replacement and a limit on backlog.

## Share a commit safely

Batch only when requests may share visibility, ordering, and outer failure. Later requests in a batch see earlier tentative writes. If independent commit boundaries are required, keep them.

When the writer becomes free, take the work already waiting up to a count or time budget. Start immediately at low load. Cap queue depth, apply backpressure, and track oldest wait and batch size. Avoid holding a transaction open to fill a batch.

For independent item rejection, use [nested savepoints](https://sqlite.org/lang_savepoint.html) inside one explicit transaction. Implement the branches in the driver.

```text
BEGIN IMMEDIATE
for each request in order:
    SAVEPOINT item
    try:
        apply all steps and check the business invariant
    on expected rejection with the savepoint still valid:
        ROLLBACK TO item
        record a tentative rejection
    RELEASE item
COMMIT
deliver results
```

`ROLLBACK TO` leaves the savepoint open. `RELEASE` removes it without committing the outer transaction. Handle only expected rejections. For example, target a duplicate with `ON CONFLICT(id) DO NOTHING` and check the affected row count. A generic constraint error could signal a different bug.

On unexpected errors or a failed commit, stop, check [transaction state](https://sqlite.org/lang_transaction.html#response_to_errors_within_a_transaction), and roll back if active. Discard tentative rejections as well as successes on rollback. A duplicate may depend on an earlier insert that just disappeared.

Test a rejection after the first mutation between two valid requests. Verify that only the valid changes persist. Then force a [deferred foreign key violation](https://sqlite.org/foreignkeys.html#fk_deferred) at commit with enforcement enabled. Verify zero success acknowledgments and no persisted changes after rollback.

## Compare commit strategies

Run [compare_batches.py](../scripts/compare_batches.py) from the skill directory with Python 3 and its standard SQLite module.

```sh
python3 scripts/compare_batches.py --burst 64 --batch 16
python3 scripts/compare_batches.py --burst 1 --batch 16
```

Each request increments a channel counter and logs one event. By default 90% of draws target the first 100 of 10,000 channels. Use `--uniform` for comparison.

Each strategy replays the same successful requests in a fresh temporary database with one writer, WAL, and `synchronous=FULL`. Compare one commit per request, a whole batch that fails together, and a batch with one savepoint per item. Latency spans burst arrival through the corresponding commit. Bursts drain before the next arrives. Validate any promising result in the application with its own arrival rate, concurrent readers, failures, storage, and latency target.
