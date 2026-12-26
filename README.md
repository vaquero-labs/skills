# Vaquero Labs Skills

Agent skills for diagnosing performance problems and testing changes against real workloads.

## [SQLite performance tuning](skills/sqlite-performance-tuning/SKILL.md)

Find out why a query is slow, why writes queue up, or why latency spikes as the write-ahead log grows. The skill walks through query plans, transaction timing, and how to verify a change without weakening durability.

Install with the [Skills CLI](https://github.com/vercel-labs/skills) from your project directory.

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

Run the correctness tests with `python3 -m unittest discover -s tests`.

## License

[GNU Affero General Public License v3.0 only](LICENSE)
