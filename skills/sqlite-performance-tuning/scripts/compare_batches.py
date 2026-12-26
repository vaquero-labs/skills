"""Compare SQLite commit strategies on the same synthetic bursts of events."""

import argparse
import math
import random
import sqlite3
from collections import Counter
from contextlib import closing
from pathlib import Path
from tempfile import TemporaryDirectory
from time import perf_counter_ns

CHANNELS = 10_000


def setup(db):
    if db.execute("PRAGMA journal_mode=WAL").fetchone()[0] != "wal":
        raise RuntimeError("This experiment needs a WAL-capable temporary filesystem")
    db.execute("PRAGMA synchronous=FULL")
    db.execute("PRAGMA foreign_keys=ON")
    if db.execute("PRAGMA synchronous").fetchone() != (2,):
        raise RuntimeError("Could not enable synchronous=FULL")
    if db.execute("PRAGMA foreign_keys").fetchone() != (1,):
        raise RuntimeError("This experiment requires foreign key enforcement")
    db.execute("CREATE TABLE channels(id INTEGER PRIMARY KEY, hits INTEGER NOT NULL)")
    db.execute("""CREATE TABLE events(
        id INTEGER PRIMARY KEY,
        channel INTEGER NOT NULL REFERENCES channels(id) DEFERRABLE INITIALLY DEFERRED
    )""")
    db.execute("BEGIN")
    db.executemany("INSERT INTO channels VALUES (?, 0)", ((i,) for i in range(CHANNELS)))
    db.execute("COMMIT")
    db.execute("PRAGMA wal_checkpoint(TRUNCATE)").fetchone()


def write_batch(db, items, savepoints):
    """Commit the group, optionally rolling back individual duplicates."""
    rejected = []
    db.execute("BEGIN IMMEDIATE")
    try:
        for event_id, channel in items:
            if savepoints:
                db.execute("SAVEPOINT item")
            db.execute("UPDATE channels SET hits = hits + 1 WHERE id = ?", (channel,))
            inserted = db.execute(
                "INSERT INTO events VALUES (?, ?) ON CONFLICT(id) DO NOTHING",
                (event_id, channel),
            ).rowcount
            if not inserted:
                if not savepoints:
                    raise ValueError(f"Duplicate event {event_id}")
                db.execute("ROLLBACK TO item")
                rejected.append(event_id)
            if savepoints:
                db.execute("RELEASE item")
        db.execute("COMMIT")
    except BaseException:
        if db.in_transaction:
            db.execute("ROLLBACK")
        raise
    return rejected


def replay(db, events, burst, batch, savepoints):
    latencies = []
    commits = 0
    start = perf_counter_ns()
    for first in range(0, len(events), burst):
        arrival = perf_counter_ns()
        end = min(first + burst, len(events))
        for pos in range(first, end, batch):
            items = events[pos : min(pos + batch, end)]
            if write_batch(db, items, savepoints):
                raise RuntimeError("Unexpected rejection in the generated trace")
            latencies.extend([perf_counter_ns() - arrival] * len(items))
            commits += 1
    elapsed = (perf_counter_ns() - start) / 1e9

    # Verify the event log and every counter outside the timed region.
    counts = dict(db.execute("SELECT id, hits FROM channels WHERE hits <> 0"))
    if counts != Counter(channel for _, channel in events):
        raise RuntimeError("Incorrect channel counts")
    if db.execute("SELECT id, channel FROM events ORDER BY id").fetchall() != events:
        raise RuntimeError("Incorrect event log")
    latencies.sort()
    return commits, elapsed, latencies


def positive(value):
    n = int(value)
    if n < 1:
        raise argparse.ArgumentTypeError("expected a positive integer")
    return n


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--requests", type=positive, default=4096, help="total events")
    parser.add_argument("--burst", type=positive, default=64, help="events arriving together")
    parser.add_argument("--batch", type=positive, default=16, help="maximum events per group")
    parser.add_argument("--uniform", action="store_true", help="disable hot channels")
    args = parser.parse_args()

    rng = random.Random(42)
    events = []
    for i in range(args.requests):
        hot = not args.uniform and rng.random() < 0.9
        events.append((i, rng.randrange(100 if hot else CHANNELS)))

    print(
        f"SQLite {sqlite3.sqlite_version} WAL FULL | {len(events)} requests | "
        f"burst {args.burst} | batch cap {args.batch} | "
        f"{'uniform' if args.uniform else 'hot channels'}"
    )
    print("strategy      commits   requests/s   commits/s    p50 ms    p95 ms    p99 ms")
    modes = [
        ("individual", 1, False),
        ("group", args.batch, False),
        ("savepoints", args.batch, True),
    ]
    with TemporaryDirectory() as tmp:
        for name, cap, savepoints in modes:
            path = Path(tmp) / (name + ".db")
            with closing(sqlite3.connect(path, isolation_level=None)) as db:
                setup(db)
                commits, seconds, ns = replay(db, events, args.burst, cap, savepoints)
            ms = [ns[math.ceil(p * len(ns) / 100) - 1] / 1e6 for p in (50, 95, 99)]
            print(
                f"{name:<12} {commits:>8} {len(ns)/seconds:>12.0f} {commits/seconds:>11.0f}"
                f" {ms[0]:>9.3f} {ms[1]:>9.3f} {ms[2]:>9.3f}"
            )


if __name__ == "__main__":
    main()
