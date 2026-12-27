"""Compare identical client delays before and after taking a PostgreSQL row lock."""

import argparse
import math
import os
import shutil
import subprocess
import tempfile
from contextlib import contextmanager
from pathlib import Path


KEYS = {
    "uniform": "random(1, 10000)",
    "zipfian": "random_zipfian(1, 10000, 1.2)",
    "hot": "1",
}


@contextmanager
def cluster(clients):
    # Never inherit a user's target database, service file or connection options.
    env = {k: v for k, v in os.environ.items() if not k.startswith("PG")}
    env.update(LC_ALL="C", PGUSER="bench", PGDATABASE="postgres", PGPORT="5432")
    with tempfile.TemporaryDirectory(prefix="pgbench-", dir="/tmp") as directory:
        work = Path(directory)
        env["PGHOST"] = directory

        def run(*cmd):
            result = subprocess.run(cmd, cwd=work, env=env, text=True, capture_output=True)
            if result.returncode:
                raise RuntimeError(f"{cmd[0]} failed: {result.stderr or result.stdout}")
            return result.stdout

        run(
            "initdb", "-D", "data", "-U", "bench", "--no-locale", "-E", "UTF8",
            "--auth-local=trust", "--auth-host=reject",
        )
        (work / "data" / "postgresql.auto.conf").write_text(
            "listen_addresses = ''\n"
            f"unix_socket_directories = '{directory}'\n"
            f"max_connections = {max(20, clients + 5)}\n"
            "shared_buffers = '32MB'\nfsync = on\nsynchronous_commit = on\n"
        )
        ctl = ("pg_ctl", "-D", "data", "-w", "-t", "30")
        try:
            try:
                run(*ctl, "-l", "server.log", "start")
            except RuntimeError as exc:
                log = work / "server.log"
                if log.exists():
                    raise RuntimeError(f"{exc}\n{log.read_text()[-1500:]}") from exc
                raise
            yield work, run
        finally:
            if (work / "data" / "postmaster.pid").exists():
                run(*ctl, "-m", "fast", "stop")


def workload(distribution, stage, delay_ms, isolation):
    pause = f"\\sleep {delay_ms} ms"
    update = "UPDATE counters SET hits = hits + 1 WHERE id = :key;"
    steps = [pause, update] if stage == "before" else [update, pause]
    return "\n".join([
        f"\\set key {KEYS[distribution]}",
        f"BEGIN ISOLATION LEVEL {isolation.replace('-', ' ').upper()};",
        *steps,
        "COMMIT;",
        "",
    ])


def summarize(lines, expected, hits):
    latencies = []
    failures = retries = 0
    # pgbench -l, no rate limit, max-tries > 1. Times are in microseconds.
    for line in lines:
        _, _, latency, _, _, _, extra = line.split()
        retries += int(extra)
        if latency == "failed":
            failures += 1
        else:
            latencies.append(int(latency) / 1000)
    if len(latencies) + failures != expected or len(latencies) != hits:
        raise RuntimeError("Transaction log and committed counters do not reconcile")
    latencies.sort()
    percentiles = [latencies[math.ceil(p * hits / 100) - 1] for p in (50, 95, 99)] if hits else []
    return failures, retries, percentiles


def compare(args, work, run):
    def sql(statement):
        return run("psql", "-X", "-qAt", "-v", "ON_ERROR_STOP=1", "-c", statement).strip()

    version = sql("SHOW server_version")
    print(
        f"PostgreSQL {version} | {args.clients} clients | {args.transactions} tx/client | "
        f"{args.delay_ms} ms delay | {args.isolation} | synchronous_commit=on"
    )
    print("keys     delay     commits  failed retries      TPS   p50 ms   p95 ms   p99 ms  WAL bytes")
    sql("CREATE TABLE counters(id integer PRIMARY KEY, hits bigint NOT NULL)")
    for dist in args.distribution:
        for stage in ("before", "held"):
            sql(
                "TRUNCATE counters; "
                "INSERT INTO counters SELECT i, 0 FROM generate_series(1,10000) i; "
                "ANALYZE counters"
            )
            (work / "case.sql").write_text(workload(dist, stage, args.delay_ms, args.isolation))
            start = sql("SELECT pg_current_wal_insert_lsn()")
            output = run(
                "pgbench", "-n", "-M", "prepared", "-c", str(args.clients),
                "-t", str(args.transactions), "--max-tries=3", "--random-seed=42",
                "-l", "-f", "case.sql",
            )
            hits, wal = map(int, sql(
                f"SELECT sum(hits), pg_wal_lsn_diff(pg_current_wal_insert_lsn(), '{start}') "
                "FROM counters"
            ).split("|"))
            log, = work.glob("pgbench_log.*")
            with log.open() as lines:
                failed, retries, times = summarize(lines, args.clients * args.transactions, hits)
            log.unlink()
            tps, ms = 0, "       -        -        -"
            if hits:
                tps = next(float(row.split()[2]) for row in output.splitlines()
                           if row.startswith("tps = "))
                ms = " ".join(f"{value:8.2f}" for value in times)
            print(f"{dist:8} {stage:7} {hits:8} {failed:7} {retries:7} {tps:8.1f} {ms} {wal:10}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--clients", type=int, default=8)
    parser.add_argument("--transactions", type=int, default=25, help="per client and case")
    parser.add_argument("--delay-ms", type=int, default=5)
    parser.add_argument("--distribution", nargs="+", choices=KEYS, default=list(KEYS))
    parser.add_argument("--isolation", default="read-committed",
                        choices=("read-committed", "repeatable-read", "serializable"))
    args = parser.parse_args()
    if not 1 <= args.clients <= 128 or args.transactions < 1 or args.delay_ms < 0:
        parser.error("use 1–128 clients, positive transactions and a nonnegative delay")
    if os.name != "posix" or os.getuid() == 0:
        parser.error("run as an unprivileged Unix user")
    missing = [tool for tool in ("initdb", "pg_ctl", "psql", "pgbench") if not shutil.which(tool)]
    if missing:
        parser.error("missing PostgreSQL tools on PATH: " + ", ".join(missing))
    try:
        with cluster(args.clients) as (work, run):
            compare(args, work, run)
    except RuntimeError as exc:
        raise SystemExit(str(exc)) from exc


if __name__ == "__main__":
    main()
