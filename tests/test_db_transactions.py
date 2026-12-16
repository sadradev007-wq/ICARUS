from __future__ import annotations

import sqlite3

import pytest

from icarus.config import IcarusSettings
from icarus.db import IcarusDB


def _database(tmp_path):
    return IcarusDB(IcarusSettings(data_dir=tmp_path / "icarus-data"))


def test_transaction_commits_all_statements(tmp_path):
    db = _database(tmp_path)
    try:
        with db.transaction() as connection:
            connection.execute(
                "INSERT INTO kv_settings (key, value_json, updated_at) VALUES (?, ?, ?)",
                ("approval.state", '"approved"', "2026-12-13T00:00:00Z"),
            )
            connection.execute(
                "INSERT INTO kv_settings (key, value_json, updated_at) VALUES (?, ?, ?)",
                ("approval.actor", '"human"', "2026-12-13T00:00:00Z"),
            )
        assert db.get_setting("approval.state") == "approved"
        assert db.get_setting("approval.actor") == "human"
    finally:
        db.close()


def test_transaction_rolls_back_all_statements_on_error(tmp_path):
    db = _database(tmp_path)
    try:
        with pytest.raises(RuntimeError, match="abort transaction"):
            with db.transaction() as connection:
                connection.execute(
                    "INSERT INTO kv_settings (key, value_json, updated_at) VALUES (?, ?, ?)",
                    ("approval.state", '"approved"', "2026-12-13T00:00:00Z"),
                )
                raise RuntimeError("abort transaction")
        assert db.get_setting("approval.state") is None
    finally:
        db.close()


def test_nested_transaction_is_rejected_without_committing_outer_work(tmp_path):
    db = _database(tmp_path)
    try:
        with db.transaction() as connection:
            connection.execute(
                "INSERT INTO kv_settings (key, value_json, updated_at) VALUES (?, ?, ?)",
                ("outer", '"kept"', "2026-12-13T00:00:00Z"),
            )
            with pytest.raises(RuntimeError, match="Nested IcarusDB transactions"):
                with db.transaction():
                    pass
        assert db.get_setting("outer") == "kept"
    finally:
        db.close()


def test_execute_is_rejected_inside_transaction(tmp_path):
    db = _database(tmp_path)
    try:
        with db.transaction() as connection:
            connection.execute(
                "INSERT INTO kv_settings (key, value_json, updated_at) VALUES (?, ?, ?)",
                ("outer", '"kept"', "2026-12-13T00:00:00Z"),
            )
            with pytest.raises(RuntimeError, match="cannot run inside a transaction"):
                db.execute("SELECT 1")
        assert db.get_setting("outer") == "kept"
    finally:
        db.close()


def test_transaction_rolls_back_when_commit_itself_fails(tmp_path):
    db = _database(tmp_path)
    try:
        with pytest.raises(sqlite3.IntegrityError):
            with db.transaction() as connection:
                connection.execute(
                    "CREATE TABLE deferred_parent (id INTEGER PRIMARY KEY)"
                )
                connection.execute(
                    "CREATE TABLE deferred_child ("
                    "parent_id INTEGER, "
                    "FOREIGN KEY(parent_id) REFERENCES deferred_parent(id) "
                    "DEFERRABLE INITIALLY DEFERRED)"
                )
                connection.execute(
                    "INSERT INTO deferred_child (parent_id) VALUES (99)"
                )
        assert db._conn.in_transaction is False
        assert db.query_one("SELECT name FROM sqlite_master WHERE name = ?", ("deferred_child",)) is None
        with db.transaction() as connection:
            connection.execute(
                "INSERT INTO kv_settings (key, value_json, updated_at) VALUES (?, ?, ?)",
                ("after_failed_commit", '"usable"', "2026-12-14T00:00:00Z"),
            )
        assert db.get_setting("after_failed_commit") == "usable"
    finally:
        db.close()


def test_existing_execution_event_table_receives_decision_audit_columns(tmp_path):
    settings = IcarusSettings(data_dir=tmp_path / "icarus-data")
    settings.ensure_dirs()
    legacy = sqlite3.connect(str(settings.db_path))
    try:
        legacy.execute(
            "CREATE TABLE execution_events ("
            "event_id TEXT PRIMARY KEY, task_id TEXT NOT NULL, run_id TEXT, "
            "run_status TEXT NOT NULL, proposed_status TEXT NOT NULL, "
            "summary TEXT NOT NULL, state TEXT NOT NULL DEFAULT 'pending', "
            "created_at TEXT NOT NULL)"
        )
        legacy.execute(
            "INSERT INTO execution_events "
            "(event_id, task_id, run_status, proposed_status, summary, created_at) "
            "VALUES ('E-' || printf('%032d', 1), 'T-legacy', 'completed', "
            "'completed', 'historical event', '2026-12-14T00:00:00Z')"
        )
        legacy.commit()
    finally:
        legacy.close()

    db = IcarusDB(settings)
    try:
        columns = {
            row["name"]
            for row in db.query_all("PRAGMA table_info(execution_events)")
        }
        assert {"decided_at", "decided_by"}.issubset(columns)
        historical = db.query_one(
            "SELECT decided_at, decided_by FROM execution_events WHERE task_id = ?",
            ("T-legacy",),
        )
        assert historical == {"decided_at": None, "decided_by": None}
    finally:
        db.close()


def test_execution_event_decision_migration_is_idempotent(tmp_path):
    settings = IcarusSettings(data_dir=tmp_path / "icarus-data")
    first = IcarusDB(settings)
    try:
        first.execute(
            """
            INSERT INTO execution_events
                (event_id, task_id, run_id, run_status, proposed_status,
                 summary, state, created_at, decided_at, decided_by)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                "E-" + "2" * 32,
                "T-decided",
                "3" * 32,
                "completed",
                "completed",
                "reviewed result",
                "approved",
                "2026-12-15T00:00:00Z",
                "2026-12-15T00:05:00Z",
                "test-actor",
            ),
        )
    finally:
        first.close()

    second = IcarusDB(settings)
    try:
        row = second.query_one(
            "SELECT state, decided_at, decided_by FROM execution_events WHERE event_id = ?",
            ("E-" + "2" * 32,),
        )
        assert row == {
            "state": "approved",
            "decided_at": "2026-12-15T00:05:00Z",
            "decided_by": "test-actor",
        }
        columns = [
            row["name"]
            for row in second.query_all("PRAGMA table_info(execution_events)")
        ]
        assert columns.count("decided_at") == 1
        assert columns.count("decided_by") == 1
    finally:
        second.close()
