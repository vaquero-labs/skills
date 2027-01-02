# Vaquero Labs Skills

Agent skills for database design, database performance, and responsive, reliable user interfaces. Install a skill with the [Skills CLI](https://github.com/vercel-labs/skills) from your project directory.

## [Database design review](skills/database-design-review/SKILL.md)

Check whether the database can represent real business events and answer the questions users ask. The skill uses Michael J. Hernandez's [*Database Design for Mere Mortals*](https://www.informit.com/store/database-design-for-mere-mortals-9780136788058) for the logical model and [33 implementation checks](skills/database-design-review/references/implementation.md) drawn from [Database Deslop](https://dbdeslop.com/) for SQL and application behavior.

```sh
npx skills add vaquero-labs/skills --skill database-design-review
```

> Use $database-design-review to evaluate our library schema and checkout transaction. A copy can have only one open loan, and we must keep its full lending history. Show which cases the schema permits and how to test each fix.

## [SQLite performance tuning](skills/sqlite-performance-tuning/SKILL.md)

Find out why a query is slow, why writes queue up, or why latency spikes as the write-ahead log grows. The skill walks through query plans, transaction timing, and how to verify a change without weakening durability.

```sh
npx skills add vaquero-labs/skills --skill sqlite-performance-tuning
```

Try it in Codex with a concrete workload.

> Use $sqlite-performance-tuning to investigate why our event feed slows down during imports. Check the query plan and writer wait time, then compare p99 latency before and after the smallest fix.

### Try the batching experiment

From a local checkout, run the [benchmark](skills/sqlite-performance-tuning/scripts/compare_batches.py) with Python 3. It uses the standard library and creates its own temporary databases.

```sh
python3 skills/sqlite-performance-tuning/scripts/compare_batches.py --burst 64 --batch 16
```

Compare requests per second, commits per second, and latency. Repeat with `--burst 1` to see what happens when there is no queue to drain. The experiment draws on [Anders Murphy's SQLite benchmark](https://andersmurphy.com/2025/12/02/100000-tps-over-a-billion-rows-the-unreasonable-effectiveness-of-sqlite.html). For the tradeoffs and failure cases, see [the write path](skills/sqlite-performance-tuning/references/write-path.md).

## [PostgreSQL performance tuning](skills/postgres-performance-tuning/SKILL.md)

Separate slow queries, connection pool waits, and row lock contention. The skill uses [a live activity snapshot](skills/postgres-performance-tuning/scripts/activity.sql) and execution plans to identify which change to test first.

```sh
npx skills add vaquero-labs/skills --skill postgres-performance-tuning
```

> Use $postgres-performance-tuning to investigate why checkout slows down when everyone orders the same SKU. Check which sessions block writes and test a fix that preserves inventory limits.

### Try the row lock experiment

Run this from a local checkout as a non-root Unix user with Python 3 and PostgreSQL 16+ tools (`initdb`, `pg_ctl`, `psql`, `pgbench`) on your path.

```sh
python3 skills/postgres-performance-tuning/scripts/compare_contention.py --clients 8 --delay-ms 5
```

The [experiment](skills/postgres-performance-tuning/references/contention.md#run-the-local-experiment) starts a disposable local cluster. It moves a client delay from before an update to after it, while the transaction holds the row lock. Compare uniform traffic, skewed traffic, and writes to one row.

## [Immediate intent](skills/immediate-intent/SKILL.md)

Give users immediate feedback while a server-backed change is pending. A card can move as soon as you drop it, show “Moving to Review…” during the save, and return to its last confirmed column if the server rejects the move.

```sh
npx skills add vaquero-labs/skills --skill immediate-intent
```

> Use $immediate-intent to review our autosave form. Keep newer edits visible when an older save finishes, and show what happens if the server saves the draft but the reply never arrives.

The [recovery guide](skills/immediate-intent/references/reconciliation.md) covers overlapping edits, undo, offline queues, and ways to test delayed or missing replies.

## Tests

Run the database skill tests with `python3 -m unittest discover -s tests`. The PostgreSQL integration test skips when local server tools are unavailable.

## License

[GNU Affero General Public License v3.0 only](LICENSE)
