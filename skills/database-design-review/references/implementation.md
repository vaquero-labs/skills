# From business rules to implementation checks

The numbers follow [Database Deslop at revision 8fe0726](https://github.com/reylosql/database-deslop/blob/8fe0726e15dd59e02e366194cf0f5a03e8abe397/README.md#rules) by reylosql ([MIT license](https://github.com/reylosql/database-deslop/blob/8fe0726e15dd59e02e366194cf0f5a03e8abe397/LICENSE)). This revision matches the “33 database rules” poster. The [live guide](https://dbdeslop.com/) has since changed wording and scope. These review questions use the poster's numbering. Check the manual for the target engine and version before applying an example.

## Schema and modeling · 1–10

| Rule | What evidence would settle the question? |
| --- | --- |
| 1 | Follow a normal write and a bulk import. Which database constraint rejects the same invalid state from either path? Verify it is enforced at the expected time, including commit for deferred checks. |
| 2 | Change a source fact. Which copies must change, which must stay historical, and how can discrepancies be detected or repaired? |
| 3 | Try a missing value, a blank, and two values the business considers equivalent. Check how nulls, normalization and collation affect checks and uniqueness. |
| 4 | For each variant, list permitted owners and required fields. Can a record have neither owner, both owners, or a dangling target? Check whether the business permits each case before choosing a constraint or subtype table. |
| 5 | Trace a parent deletion to the last dependent row. Verify required history survives, owned details follow the intended lifecycle, and any null assignment is legal. Check the effective default when no action is written. |
| 6 | Archive, reuse the key, then restore. Check uniqueness, dependent rows, visibility, and the expected outcome of a restore conflict. |
| 7 | Round-trip a large identifier, a fractional amount, or a precise timestamp through the actual input, driver, and output. Compare values at the promised precision. |
| 8 | Add a second occurrence or repeat a relationship later. Can the model identify each occurrence without numbered columns, packed lists, or an overly broad unique key? |
| 9 | For a new rule, compare a default, generated value, constraint or atomic operation with a hook. Identify which writers each covers and when it runs. |
| 10 | Match range, units, time zone semantics and precision to native types. Follow project naming conventions. The poster's preference for `snake_case` is stylistic. |

The pinned guide scopes 8–10 to new tables and columns. In existing designs, report a demonstrated anomaly on its own merits.

- **PostgreSQL.** A [check constraint](https://www.postgresql.org/docs/18/ddl-constraints.html) accepts an unknown result. For required positive quantities, test both `NULL` and zero.
- **SQLite.** In [ordinary rowid tables](https://www.sqlite.org/lang_createtable.html), even a primary key can admit nulls unless it is an `INTEGER PRIMARY KEY`, explicitly non-null, or the table is strict. Test fractional cents in a fee column because [type affinity](https://www.sqlite.org/datatype3.html) alone can admit them. Verify [foreign keys](https://www.sqlite.org/foreignkeys.html) on every writer connection.

### Can the library lend a copy twice?

A library allows at most one open loan per copy and retains returned loans. Under ordinary `UNIQUE (copy_id, returned_at)`, two loans for the same copy can both have a null return time. Making `copy_id` alone unique would forbid lending it again. With a required copy ID and null meaning open, check for multiple open loans per copy before proposing a partial unique index in [PostgreSQL](https://www.postgresql.org/docs/18/indexes-partial.html) or [SQLite](https://www.sqlite.org/partialindex.html).

```sql
CREATE UNIQUE INDEX one_open_loan_per_copy
    ON loans (copy_id) WHERE returned_at IS NULL;
```

Try to open a second loan for the same copy while the first is open. It should fail. Return the copy and lend it again. Both records should remain. Overlapping completed loans would need a separate rule.

## Migrations and DDL · 11–15

| Rule | What to inspect |
| --- | --- |
| 11 | Compare the intended rule with emitted DDL. Preserve unsupported features such as filtered uniqueness in a versioned SQL step and check the next generated migration retains them. |
| 12 | Read the pending SQL in execution order, including transaction wrappers. Identify lost data, casts, rewrites, missing backfills, and old clients that still write the old shape. |
| 13 | Estimate lock duration and scan cost for live tables. Separate compatible additions, bounded backfill, validation, and removal where needed. Specify recovery from a failed step. |
| 14 | Compare deployed migration history with version control. For an already applied change, plan a forward correction and account for any drift. |
| 15 | Rehearse both a clean install and an upgrade with representative old rows on a disposable instance matching the target engine, version, settings, and migration runner. |

For PostgreSQL, [concurrent index builds](https://www.postgresql.org/docs/18/sql-createindex.html) can leave an invalid index after failure and cannot run in a transaction block. For a suitable foreign key or check, [deferred validation](https://www.postgresql.org/docs/18/sql-altertable.html) can separate enforcing new writes from scanning existing rows. Neither approach eliminates all locking.

## Access and tenancy · 16–20

| Rule | What must stay true? |
| --- | --- |
| 16 | Every parent ID, child ID, join and alternative predicate uses the authorized scope. Derive tenant identity from trusted context and carry it unchanged through the operation. |
| 17 | Missing required scope, an empty list, and an absent optional filter have explicit, distinct meanings. Inspect emitted predicates so missing scope fails closed. |
| 18 | Bind values at each raw SQL boundary. Map dynamic column names and sort directions to permitted SQL fragments. See [OWASP guidance](https://cheatsheetseries.owasp.org/cheatsheets/SQL_Injection_Prevention_Cheat_Sheet.html). |
| 19 | When child and parent both carry the tenant, check that the pair refers to the same tenant's parent. A composite foreign key needs a matching parent key. Check nullable components and distinguish global reference data. |
| 20 | Confirm effective role, grants and tenant context for reads and writes, including pooled connections, views, and elevated routines. Verify the intended behavior under the application role in a fixture. |

In PostgreSQL, owners normally bypass [row security](https://www.postgresql.org/docs/18/ddl-rowsecurity.html). Check whose policies apply through a [view](https://www.postgresql.org/docs/18/sql-createview.html). For [`SECURITY DEFINER`](https://www.postgresql.org/docs/18/sql-createfunction.html), restrict execution and use a trusted search path with `pg_temp` last.

## Transactions and concurrency · 21–28

| Rule | Failure to simulate on a fixture |
| --- | --- |
| 21 | Stop between dependent writes. Verify all roll back together through one transaction handle. Check for helpers that acquire a [different pooled connection](https://node-postgres.com/features/transactions). |
| 22 | Change the row between reading and writing. Use a guarded update and check its affected row count, or show how locking or isolation protects the decision. |
| 23 | Let two sessions observe one remaining place and try to reserve different rows. Show what serializes the shared decision, such as a locked parent, atomic capacity update, or serializable transaction with retry. |
| 24 | Race two creations of the same business key. Verify uniqueness at the correct scope and that the losing writer returns the right existing row or a defined conflict. |
| 25 | Distinguish a known abort from a lost commit acknowledgment. Bound retries of the whole aborted transaction. Reconcile an unknown outcome by durable operation identity before repeating it. |
| 26 | Pause a worker until its lease is reassigned. Verify atomic claim, renewal, and completion bound to the current claim token. Protect external effects from stale or repeated delivery separately. |
| 27 | Roll back before commit, then simulate a crash just after commit. If delivery must survive that gap, persist the intent with the write and make consumers tolerate redelivery. See [transactional outbox](https://docs.aws.amazon.com/prescriptive-guidance/latest/cloud-design-patterns/transactional-outbox.html). |
| 28 | Trigger cancellation, a lock wait, and an error. Check acquisition and statement deadlines, rollback, [pool release](https://node-postgres.com/features/pooling), and the total connection budget across processes. |

In PostgreSQL, a transaction alone at [Read Committed](https://www.postgresql.org/docs/18/transaction-iso.html) can observe different committed state between statements. For [serialization failures](https://www.postgresql.org/docs/18/mvcc-serialization-failure-handling.html), recompute the decisions on retry. [`SKIP LOCKED`](https://www.postgresql.org/docs/18/sql-select.html) can distribute queue work but gives no protection once a claim transaction ends.

## Queries and scale · 29–33

| Rule | Result or cost to verify |
| --- | --- |
| 29 | Include a null in a [`NOT IN` subquery](https://www.postgresql.org/docs/18/functions-subquery.html), an unmatched outer row, and timestamps exactly on adjacent boundaries. Check whether missing rows and endpoints match business expectations. |
| 30 | For literal [`LIKE` searches](https://www.postgresql.org/docs/18/functions-matching.html), escape the escape character, `%`, and `_` before binding. Match the indexed expression or use a direct range. A matching [expression index](https://www.postgresql.org/docs/18/indexes-expressional.html) can support a function. |
| 31 | Verify bounded pages with a [unique ordering](https://www.postgresql.org/docs/18/queries-limit.html). For deep sequential reads, test a cursor carrying all sort values including the tie-breaker. Check ties, nulls and concurrent changes. A stable historical result may require a snapshot. |
| 32 | Compare the actual plan and workload with existing indexes, including parent deletes and child lookups. Justify added write cost with observed access patterns. |
| 33 | Count queries as parent count grows. Join two 100¢ bookings and three sessions for one workshop. A flat join can report 600¢ and six sessions. `SUM(DISTINCT fee)` gives 100¢. Aggregate each set by workshop first and verify 200¢ and three sessions. |
