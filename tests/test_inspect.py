import hashlib
import json
import sqlite3
import tempfile
import unittest
from pathlib import Path

from sqlite_doctor import inspect_database
from sqlite_doctor.cli import main


class DoctorTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.path = Path(self.temp.name) / "fixture #1.sqlite"
        with sqlite3.connect(self.path) as db:
            db.executescript("""
                CREATE TABLE parent(id INTEGER PRIMARY KEY);
                CREATE TABLE child(id INTEGER PRIMARY KEY, parent_id INTEGER REFERENCES parent(id), label TEXT);
                INSERT INTO child VALUES(1, 99, 'private-row-value');
                CREATE INDEX child_a ON child(parent_id);
                CREATE INDEX child_b ON child(parent_id);
                CREATE INDEX child_c ON child(parent_id DESC);
                CREATE INDEX child_d ON child(parent_id) WHERE parent_id > 0;
                CREATE TABLE "strange""name"(value TEXT);
                CREATE VIEW sample_view AS SELECT * FROM child;
            """)

    def test_quick_read_only(self):
        before = hashlib.sha256(self.path.read_bytes()).digest()
        result = inspect_database(self.path)
        self.assertTrue(result["complete"])
        self.assertEqual(result["checks"]["integrity"], "ok")
        self.assertEqual(before, hashlib.sha256(self.path.read_bytes()).digest())
        self.assertIsNone(result["checks"]["foreign_key_violations"])
        self.assertNotIn("private-row-value", json.dumps(result))

    def test_full_counts_and_fk(self):
        result = inspect_database(self.path, full=True)
        self.assertTrue(result["complete"])
        self.assertEqual(result["checks"]["foreign_key_violations"], 1)
        tables = {t["name"]: t for t in result["tables"]}
        self.assertEqual(tables["child"]["row_count"], 1)
        self.assertEqual(tables['strange"name']["row_count"], 0)
        self.assertNotIn("sample_view", tables)

    def test_duplicate_indexes_conservative(self):
        result = inspect_database(self.path)
        matches = [x for x in result["findings"] if x["code"] == "equivalent_indexes"]
        self.assertEqual(len(matches), 1)
        self.assertEqual({matches[0]["index"], matches[0]["equivalent_to"]}, {"child_a", "child_b"})

    def test_missing_file_never_created(self):
        missing = self.path.with_name("missing.db")
        with self.assertRaises(FileNotFoundError):
            inspect_database(missing)
        self.assertFalse(missing.exists())

    def test_invalid_timeout(self):
        for value in (0, -1, float("nan"), float("inf")):
            with self.assertRaises(ValueError):
                inspect_database(self.path, timeout=value)

    def test_corrupt_file_returns_incomplete(self):
        p = self.path.with_name("bad.db")
        p.write_bytes(b"not sqlite")
        self.assertFalse(inspect_database(p)["complete"])

    def test_cli_severity(self):
        self.assertEqual(main(["inspect", str(self.path), "--fail-on-findings"]), 1)


if __name__ == "__main__":
    unittest.main()
