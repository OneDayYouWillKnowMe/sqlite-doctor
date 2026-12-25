# SQLite Doctor

Read-only health checks and reproducible diagnostics for SQLite databases in local applications and data pipelines.

**Status:** early alpha (0.1.0). Designed to be useful without accounts, telemetry, external services or paid dependencies. This project does not repair databases or modify schemas.

## Why

SQLite is often the durable state of an application or a data pipeline. When a job slows down or data becomes inconsistent, basic checks are scattered across PRAGMAs and ad hoc queries. SQLite Doctor brings conservative, repeatable checks into one local report, suitable for a terminal or automated jobs.

## Quick start

Requires Python 3.10+ and SQLite 3.37+. No third-party runtime dependencies.

```sh
git clone https://github.com/OneDayYouWillKnowMe/sqlite-doctor.git
cd sqlite-doctor
python -m venv .venv
# Activate your virtual environment, then:
python -m pip install -e .
python examples/create_demo.py demo.sqlite
sqlite-doctor inspect demo.sqlite
sqlite-doctor inspect demo.sqlite --full --format json
```

The demo uses synthetic data and deliberately contains equivalent indexes and an invalid foreign-key relationship.

## Implemented checks

| Check | Default | Full |
| --- | --- | --- |
| SQLite quick integrity check | Yes | Replaced with full integrity check |
| Page allocation, freelist and journal mode | Yes | Yes |
| Ordinary table and column metadata | Yes | Yes |
| Index definitions and exact equivalent-index candidates | Yes | Yes |
| Foreign-key declarations | Yes | Yes |
| Foreign-key violation count | No | Yes |
| Exact row counts | No | Yes |

The report intentionally excludes stored row values and raw integrity messages. It includes schema names, counts and check status, so inspect a report before sharing it. JSON output has a schema version for downstream consumers.

```sh
sqlite-doctor inspect path/to/database.sqlite --timeout 20 --format json
sqlite-doctor inspect path/to/database.sqlite --full --fail-on-findings
```

Exit codes: 0 completed; 1 integrity failed or findings were requested to be treated as failures; 2 an input error or incomplete inspection. Findings are advice, not automatic repair instructions.

## Safety and limitations

- Opens the existing database in read-only mode, with query-only and trusted-schema protections.
- Uses a read transaction, so a long audit can hold read locks or delay WAL checkpointing. Use a consistent backup for very large or busy production databases. SQLite may need access to WAL/SHM sidecars.
- The timeout is an approximate SQLite execution budget, not a guaranteed OS-level deadline. Lock waits are separately limited. Integrity checks and exact counts may still be expensive.
- Equivalent index candidates compare key columns, order and collation; partial, expression, unique and constraint indexes are excluded. Evaluate workloads before removing indexes.
- Views and virtual/shadow tables are not inspected. The tool does not infer schema-specific data quality, index usefulness or corruption repair steps.
- Do not run untrusted database files outside an appropriately isolated environment.

## Development

```sh
python -m pip install -e .
python -m unittest discover -s tests -v
```

See [CONTRIBUTING.md](CONTRIBUTING.md) and [ROADMAP.md](ROADMAP.md). Issues and small, focused pull requests are welcome.

## License

MIT. See [LICENSE](LICENSE).
