from __future__ import annotations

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
