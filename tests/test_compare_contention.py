import os
import shutil
import sys
import unittest
from argparse import Namespace
from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path
from unittest.mock import patch

SCRIPTS = Path(__file__).resolve().parents[1] / "skills" / "postgres-performance-tuning" / "scripts"
sys.path.insert(0, str(SCRIPTS))
from compare_contention import cluster, compare, summarize


class ContentionTests(unittest.TestCase):
    def test_success_latency_excludes_failures_but_counts_all_retries(self):
        lines = [
            "0 1 11000 0 1710000000 0 1",
            "1 1 failed 0 1710000000 0 2",
            "1 2 1000 0 1710000000 0 0",
            "0 2 5500 0 1710000000 0 0",
        ]
        self.assertEqual(summarize(lines, 4, 3), (1, 3, [5.5, 11, 11]))
        self.assertEqual(summarize([lines[1]], 1, 0), (1, 2, []))

    def test_missing_log_or_counter_change_fails_verification(self):
        lines = ["0 1 200 0 1710000000 0 0"]
        with self.assertRaises(RuntimeError):
            summarize(lines, 2, 1)
        with self.assertRaises(RuntimeError):
            summarize(lines, 1, 0)

    @unittest.skipUnless(
        os.name == "posix" and os.getuid() != 0
        and all(shutil.which(tool) for tool in ("initdb", "pg_ctl", "psql", "pgbench")),
        "requires local PostgreSQL tools and an unprivileged Unix account",
    )
    def test_disposable_cluster(self):
        args = Namespace(clients=2, transactions=4, delay_ms=1, isolation="read-committed",
                         distribution=["uniform", "zipfian", "hot"])
        with patch.dict(os.environ, PGHOST="invalid.invalid", PGDATABASE="unused"):
            with cluster(args.clients) as (work, run):
                self.assertEqual(run("psql", "-XAtc", "SHOW listen_addresses").strip(), "")
                run("psql", "-X", "-v", "ON_ERROR_STOP=1", "-f", str(SCRIPTS / "activity.sql"))
                with redirect_stdout(StringIO()):
                    compare(args, work, run)
                total = run("psql", "-XAtc", "SELECT hits FROM counters WHERE id = 1")
                self.assertEqual(int(total), 8)
            self.assertFalse(work.exists())
