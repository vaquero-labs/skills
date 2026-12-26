import sqlite3
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "skills" / "sqlite-performance-tuning" / "scripts"))
from compare_batches import CHANNELS, replay, setup, write_batch


class BatchTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        path = Path(tmp.name) / "test.db"
        self.writer = sqlite3.connect(path, isolation_level=None)
        self.addCleanup(self.writer.close)
        setup(self.writer)
        self.reader = sqlite3.connect(path, isolation_level=None)
        self.addCleanup(self.reader.close)

    def state(self):
        events = self.reader.execute("SELECT * FROM events ORDER BY id").fetchall()
        hits = dict(self.reader.execute("SELECT * FROM channels WHERE hits > 0"))
        return events, hits

    def test_duplicate_reverts_its_counter_only(self):
        rejected = write_batch(self.writer, [(1, 5), (1, 7), (2, 5)], savepoints=True)
        self.assertEqual(rejected, [1])
        self.assertEqual(self.state(), ([(1, 5), (2, 5)], {5: 2}))

    def test_duplicate_aborts_group_without_savepoints(self):
        with self.assertRaises(ValueError):
            write_batch(self.writer, [(1, 5), (1, 7)], savepoints=False)
        self.assertFalse(self.writer.in_transaction)
        self.assertEqual(self.state(), ([], {}))

    def test_deferred_constraint_aborts_released_items_at_commit(self):
        write_batch(self.writer, [(1, 5)], savepoints=True)
        with self.assertRaises(sqlite3.IntegrityError):
            write_batch(self.writer, [(2, 5), (2, 7), (3, CHANNELS)], savepoints=True)
        self.assertFalse(self.writer.in_transaction)
        self.assertEqual(self.state(), ([(1, 5)], {5: 1}))

    def test_partial_bursts_and_batches(self):
        events = [(i, i % 3) for i in range(13)]
        count, _, latencies = replay(self.writer, events, burst=5, batch=3, savepoints=True)
        self.assertEqual(count, 5)
        self.assertEqual(len(latencies), len(events))
        self.assertEqual(self.state(), (events, {0: 5, 1: 4, 2: 4}))
