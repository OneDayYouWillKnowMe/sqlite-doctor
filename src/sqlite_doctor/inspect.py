"""Inspect database structure without changing database contents."""
from __future__ import annotations

import sqlite3
import time
from pathlib import Path
from typing import Any


def quote_identifier(name: str) -> str:
    return '"' + name.replace('"', '""') + '"'


def inspect_database(
    database: str | Path, *, timeout: float = 10.0, full: bool = False
) -> dict[str, Any]:
    """Return a JSON-compatible report; full enables potentially costly checks.

    Timeout limits SQLite VM execution approximately; lock waits are separately
    limited. Reports contain schema names, counts and diagnostics, not row values.
    """
    if sqlite3.sqlite_version_info < (3, 37, 0):
        raise ValueError("SQLite 3.37 or later is required")
    if not 0 < timeout <= 3600:
        raise ValueError("timeout must be between 0 and 3600 seconds")
    path = Path(database).expanduser().resolve(strict=True)
    if not path.is_file():
        raise ValueError("database must be a regular file")
    deadline = time.monotonic() + timeout
    conn = sqlite3.connect(
        path.as_uri() + "?mode=ro", uri=True, timeout=min(timeout, 2.0)
    )
    conn.row_factory = sqlite3.Row
    report: dict[str, Any] = {
        "schema_version": 1, "sqlite_version": sqlite3.sqlite_version,
        "mode": "full" if full else "quick", "complete": True,
        "storage": {}, "checks": {}, "tables": [], "findings": [],
        "errors": [],
    }

    def finding(code: str, message: str, **context: Any) -> None:
        report["findings"].append({"code": code, "message": message, **context})

    def rows(sql: str, args: tuple = ()) -> list[sqlite3.Row]:
        return conn.execute(sql, args).fetchall()

    def scalar(sql: str) -> Any:
        return conn.execute(sql).fetchone()[0]

    def error(stage: str, exc: Exception) -> None:
        # SQLite exceptions can include schema identifiers; no data rows or paths.
        report["complete"] = False
        report["errors"].append({"stage": stage, "type": type(exc).__name__})

    try:
        conn.execute("PRAGMA query_only=ON")
        conn.execute("PRAGMA trusted_schema=OFF")
        conn.set_progress_handler(lambda: int(time.monotonic() >= deadline), 1000)
        # A single read transaction gives all checks the same snapshot.
        conn.execute("BEGIN")
        for key in ("page_size", "page_count", "freelist_count", "journal_mode"):
            report["storage"][key] = scalar("PRAGMA " + key)
        storage = report["storage"]
        storage["allocated_bytes"] = storage["page_size"] * storage["page_count"]
        storage["free_page_bytes"] = storage["page_size"] * storage["freelist_count"]
        if storage["page_count"] and storage["freelist_count"] / storage["page_count"] >= .2:
            finding("free_pages", "At least 20% of allocated pages are free; file size may be larger than needed.")

        try:
            vals = rows("PRAGMA integrity_check(10)" if full else "PRAGMA quick_check(10)")
            status = "ok" if len(vals) == 1 and vals[0][0] == "ok" else "failed"
            report["checks"]["integrity"] = status
            if status != "ok":
                finding("integrity_failure", "SQLite reported integrity problems; inspect a copy before repair.")
        except sqlite3.Error as exc:
            report["checks"]["integrity"] = "unknown"
            error("integrity", exc)

        table_rows = rows("PRAGMA table_list")
        # SQLite >=3.37 exposes type and without-rowid metadata. Skip views,
        # virtual/shadow tables, internal names and temporary schemas.
        for row in sorted(table_rows, key=lambda t: t["name"]):
            if row["schema"] != "main" or row["type"] != "table" or row["name"].startswith("sqlite_"):
                continue
            name = row["name"]
            table: dict[str, Any] = {"name": name, "columns": [], "indexes": [], "foreign_keys": []}
            report["tables"].append(table)
            try:
                columns = rows("SELECT * FROM pragma_table_xinfo(?)", (name,))
                table["columns"] = [
                    {"name": c["name"], "type": c["type"], "not_null": bool(c["notnull"]),
                     "primary_key_position": c["pk"], "hidden": c["hidden"]}
                    for c in columns
                ]
                indexes = rows("SELECT * FROM pragma_index_list(?) ORDER BY name", (name,))
                for idx in indexes:
                    info = rows("SELECT * FROM pragma_index_xinfo(?) ORDER BY seqno", (idx["name"],))
                    key_columns = [c for c in info if c["key"]]
                    table["indexes"].append({
                        "name": idx["name"], "unique": bool(idx["unique"]),
                        "origin": idx["origin"], "partial": bool(idx["partial"]),
                        "keys": [{"column": c["name"], "cid": c["cid"],
                                  "descending": bool(c["desc"]), "collation": c["coll"]}
                                 for c in key_columns],
                    })
                # Exact equivalence only, not general workload optimization.
                # Expressions, partial indexes, constraints and unique indexes
                # are excluded from duplicate recommendations.
                seen: dict[tuple, str] = {}
                for idx in table["indexes"]:
                    if idx["unique"] or idx["partial"] or idx["origin"] != "c" or any(k["cid"] < 0 for k in idx["keys"]):
                        continue
                    sig = tuple((k["cid"], k["descending"], k["collation"]) for k in idx["keys"])
                    if sig in seen:
                        finding("equivalent_indexes", "Two non-unique indexes have identical key definitions; review workload before removing either.",
                                table=name, index=idx["name"], equivalent_to=seen[sig])
                    else:
                        seen[sig] = idx["name"]
                fks = rows("SELECT * FROM pragma_foreign_key_list(?) ORDER BY id, seq", (name,))
                table["foreign_keys"] = [
                    {"id": f["id"], "sequence": f["seq"], "column": f["from"],
                     "parent_table": f["table"], "parent_column": f["to"]} for f in fks
                ]
                if full:
                    table["row_count"] = scalar("SELECT COUNT(*) FROM " + quote_identifier(name))
            except sqlite3.Error as exc:
                error("table:" + name, exc)

        if full:
            try:
                # Count only, never return the row identifiers reported by SQLite.
                count = scalar("SELECT COUNT(*) FROM pragma_foreign_key_check")
                report["checks"]["foreign_key_violations"] = count
                if count:
                    finding("foreign_key_violations", "Foreign-key violations exist.", count=count)
            except sqlite3.Error as exc:
                report["checks"]["foreign_key_violations"] = None
                error("foreign_keys", exc)
        else:
            report["checks"]["foreign_key_violations"] = None
    except sqlite3.Error as exc:
        error("database", exc)
    finally:
        conn.close()
    return report
