"""Command-line interface."""
from __future__ import annotations

import argparse
import json
import sqlite3
import sys

from . import __version__, inspect_database


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="sqlite-doctor", description="Read-only SQLite diagnostic reports")
    parser.add_argument("--version", action="version", version=__version__)
    sub = parser.add_subparsers(dest="command", required=True)
    scan = sub.add_parser("inspect", help="inspect a local SQLite database")
    scan.add_argument("database")
    scan.add_argument("--full", action="store_true", help="include full integrity, exact row counts and foreign-key checks")
    scan.add_argument("--timeout", type=float, default=10.0, help="approximate SQLite execution budget in seconds")
    scan.add_argument("--format", choices=("text", "json"), default="text")
    scan.add_argument("--fail-on-findings", action="store_true", help="exit 1 when findings are present")
    args = parser.parse_args(argv)
    try:
        report = inspect_database(args.database, timeout=args.timeout, full=args.full)
    except (OSError, ValueError, sqlite3.Error) as exc:
        print(f"sqlite-doctor: {exc}", file=sys.stderr)
        return 2
    if args.format == "json":
        print(json.dumps(report, indent=2, ensure_ascii=True))
    else:
        print(f"SQLite Doctor {__version__} | {report['mode']} | {'complete' if report['complete'] else 'incomplete'}")
        print(f"Integrity: {report['checks'].get('integrity', 'unknown')}")
        print(f"Tables: {len(report['tables'])} | Allocated bytes: {report['storage'].get('allocated_bytes', 'unknown')}")
        for item in report["findings"]:
            print(f"- {item['code']}: {item['message']}")
        for err in report["errors"]:
            print(f"- Check incomplete: {err['stage']!r} ({err['type']})")
    if not report["complete"]:
        return 2
    if report["checks"].get("integrity") == "failed" or (args.fail_on_findings and report["findings"]):
        return 1
    return 0
