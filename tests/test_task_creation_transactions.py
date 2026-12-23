from __future__ import annotations

import sqlite3

import pytest

from icarus.config import IcarusSettings
from icarus.db import IcarusDB
from icarus.tasks import UnifiedTaskAndDagEngine


class _Memory:
    def classify_into_taxonomy(self, _text):
        return {
            "domain_title": "Engineering",
            "domain_id": "engineering",
            "topic_id": "task-management",
        }


class _Policy:
    def evaluate(self, *_args, **_kwargs):
        return None


class _ObservedTaskEngine(UnifiedTaskAndDagEngine):
    insertion_saw_transaction = False

    @staticmethod
    def _insert_task_with_connection(connection, values):
        assert connection.in_transaction
        _ObservedTaskEngine.insertion_saw_transaction = True
        UnifiedTaskAndDagEngine._insert_task_with_connection(connection, values)


def test_create_task_inserts_inside_transaction_and_exports_after_commit(tmp_path):
    db = IcarusDB(IcarusSettings(data_dir=tmp_path / "icarus-data"))
    try:
        engine = _ObservedTaskEngine(db, IcarusSettings(data_dir=tmp_path / "icarus-data"), _Policy(), _Memory())
        export_states = []
        original_export = db.export_snapshots

        def observe_export():
            export_states.append(db._conn.in_transaction)
            return original_export()

        db.export_snapshots = observe_export
        task = engine.create_task(
            "Prepare transaction-safe task insertion",
            project_id="PRJ-test",
            dag_node_id="N1",
            source="idea_architect_dag",
            tags=["DAG"],
        )

        assert _ObservedTaskEngine.insertion_saw_transaction is True
        assert export_states == [False]
        assert task["title"] == "Prepare transaction-safe task insertion"
        assert task["project_id"] == "PRJ-test"
        assert task["dag_node_id"] == "N1"
        assert task["tags"] == ["DAG", "Engineering"]
        assert db._conn.in_transaction is False
    finally:
        db.close()


def test_task_insert_helper_rejects_connection_without_transaction(tmp_path):
    db = IcarusDB(IcarusSettings(data_dir=tmp_path / "icarus-data"))
    try:
        with pytest.raises(RuntimeError, match="requires an active SQLite transaction"):
            UnifiedTaskAndDagEngine._insert_task_with_connection(db._conn, ())
        assert db._conn.in_transaction is False
    finally:
        db.close()



def test_batch_task_insert_rolls_back_all_rows_on_duplicate_id(tmp_path):
    db = IcarusDB(IcarusSettings(data_dir=tmp_path / "icarus-data"))
    task_values = (
        "T-batch-rollback", "Batch rollback", "", "normal", "next", None, 30,
        None, None, None, "test", 0, None, None, "[]",
        "2026-12-21T00:00:00Z", "2026-12-21T00:00:00Z", None,
    )
    try:
        with pytest.raises(sqlite3.IntegrityError):
            with db.transaction() as connection:
                UnifiedTaskAndDagEngine._insert_tasks_with_connection(
                    connection, [task_values, task_values]
                )

        assert db.query_one(
            "SELECT id FROM tasks WHERE id = ?", ("T-batch-rollback",)
        ) is None
        assert db._conn.in_transaction is False
    finally:
        db.close()


def test_empty_batch_task_insert_is_a_transactional_noop(tmp_path):
    db = IcarusDB(IcarusSettings(data_dir=tmp_path / "icarus-data"))
    try:
        with db.transaction() as connection:
            UnifiedTaskAndDagEngine._insert_tasks_with_connection(connection, [])
            assert connection.in_transaction is True

        assert db.query_all("SELECT id FROM tasks") == []
        assert db._conn.in_transaction is False
    finally:
        db.close()


def test_empty_batch_task_insert_rejects_connection_without_transaction(tmp_path):
    db = IcarusDB(IcarusSettings(data_dir=tmp_path / "icarus-data"))
    try:
        with pytest.raises(RuntimeError, match="requires an active SQLite transaction"):
            UnifiedTaskAndDagEngine._insert_tasks_with_connection(db._conn, [])
        assert db._conn.in_transaction is False
        assert db.query_all("SELECT id FROM tasks") == []
    finally:
        db.close()
