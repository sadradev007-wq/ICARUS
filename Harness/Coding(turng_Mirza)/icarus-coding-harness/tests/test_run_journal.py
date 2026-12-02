import json
import os
import stat
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from icarus_harness.config import AgentConfig
from icarus_harness.run_journal import RunJournal, RunJournalError


class RunJournalTests(unittest.TestCase):
    def test_writes_private_metadata_only_jsonl_records(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            journal = RunJournal(root, "a" * 32)
            journal.record("run_started")
            journal.record("tool_started", 2, tool="write_file", outcome="started")
            journal.record("tool_completed", 2, tool="write_file", outcome="returned")

            path = root / ".icarus_data" / "harness-runs" / (("a" * 32) + ".jsonl")
            records = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]
            self.assertEqual([item["sequence"] for item in records], [1, 2, 3])
            self.assertEqual(records[1]["tool"], "write_file")
            self.assertEqual(records[1]["event"], "tool_started")
            self.assertTrue(all(item["schema"] == "icarus.run-event.v1" for item in records))
            self.assertEqual(
                set(records[0]),
                {"schema", "run_id", "sequence", "timestamp", "event", "step"},
            )
            self.assertEqual(stat.S_IMODE(path.stat().st_mode), 0o600)
            self.assertEqual(stat.S_IMODE(path.parent.stat().st_mode), 0o700)
            self.assertFalse((root / ".icarus").exists())
            self.assertNotIn("password", path.read_text(encoding="utf-8"))

    def test_rejects_invalid_identifiers_and_event_fields(self):
        with tempfile.TemporaryDirectory() as temp:
            with self.assertRaises(ValueError):
                RunJournal(Path(temp), "../escape")
            journal = RunJournal(Path(temp), "b" * 32)
            invalid_calls = (
                (("not-an-event", 0), {}),
                (("run_started", True), {}),
                (("tool_started", 1), {"tool": "../escape"}),
                (("run_started", 0), {"outcome": []}),
                (([], 0), {}),
            )
            for args, kwargs in invalid_calls:
                with self.subTest(args=args, kwargs=kwargs), self.assertRaises(ValueError):
                    journal.record(*args, **kwargs)

    def test_rejects_symlinked_workspace_ancestor_after_initialization(self):
        if os.name != "posix":
            self.skipTest("no-follow descriptor checks are POSIX-only")
        with tempfile.TemporaryDirectory() as temp:
            base = Path(temp)
            parent = base / "parent"
            workspace = parent / "workspace"
            workspace.mkdir(parents=True)
            journal = RunJournal(workspace, "2" * 32)
            held = base / "parent-held"
            parent.rename(held)
            outside = base / "outside"
            (outside / "workspace").mkdir(parents=True)
            try:
                parent.symlink_to(outside, target_is_directory=True)
            except (OSError, NotImplementedError):
                self.skipTest("directory symlinks are unavailable")
            with self.assertRaises(RunJournalError):
                journal.record("run_started")
            self.assertFalse((outside / "workspace" / ".icarus_data").exists())

    def test_rejects_symlinked_run_file(self):
        if os.name != "posix":
            self.skipTest("no-follow descriptor checks are POSIX-only")
        with tempfile.TemporaryDirectory() as temp, tempfile.TemporaryDirectory() as outside:
            root = Path(temp)
            runs = root / ".icarus_data" / "harness-runs"
            runs.mkdir(parents=True, mode=0o700)
            target = Path(outside) / "target.jsonl"
            target.write_text("", encoding="utf-8")
            try:
                (runs / (("c" * 32) + ".jsonl")).symlink_to(target)
            except (OSError, NotImplementedError):
                self.skipTest("file symlinks are unavailable")
            with self.assertRaises(RunJournalError):
                RunJournal(root, "c" * 32).record("run_started")
            self.assertEqual(target.read_text(encoding="utf-8"), "")

    def test_rejects_symlinked_runs_directory(self):
        if os.name != "posix":
            self.skipTest("no-follow descriptor checks are POSIX-only")
        with tempfile.TemporaryDirectory() as temp, tempfile.TemporaryDirectory() as outside:
            root = Path(temp)
            (root / ".icarus_data").mkdir(mode=0o700)
            try:
                (root / ".icarus_data" / "harness-runs").symlink_to(outside, target_is_directory=True)
            except (OSError, NotImplementedError):
                self.skipTest("directory symlinks are unavailable")
            with self.assertRaises(RunJournalError):
                RunJournal(root, "d" * 32).record("run_started")
            self.assertEqual(list(Path(outside).iterdir()), [])

    def test_rejects_non_private_existing_run_directory(self):
        if os.name != "posix":
            self.skipTest("POSIX permissions are required")
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            runs = root / ".icarus_data" / "harness-runs"
            runs.mkdir(parents=True, mode=0o700)
            runs.chmod(0o755)
            with self.assertRaises(RunJournalError):
                RunJournal(root, "e" * 32).record("run_started")

    def test_rejects_hardlinked_log_file(self):
        if os.name != "posix":
            self.skipTest("POSIX hard links are required")
        with tempfile.TemporaryDirectory() as temp, tempfile.TemporaryDirectory() as outside:
            root = Path(temp)
            runs = root / ".icarus_data" / "harness-runs"
            runs.mkdir(parents=True, mode=0o700)
            log = runs / (("1" * 32) + ".jsonl")
            log.write_text("", encoding="utf-8")
            log.chmod(0o600)
            linked = Path(outside) / "linked.jsonl"
            try:
                os.link(log, linked)
            except OSError:
                self.skipTest("hard links are unavailable")
            with self.assertRaises(RunJournalError):
                RunJournal(root, "1" * 32).record("run_started")
            self.assertEqual(linked.read_text(encoding="utf-8"), "")

    def test_enforces_bounded_file_size_and_event_count(self):
        with tempfile.TemporaryDirectory() as temp:
            journal = RunJournal(Path(temp), "f" * 32)
            with patch("icarus_harness.run_journal._MAX_LOG_BYTES", 1):
                with self.assertRaises(RunJournalError):
                    journal.record("run_started")
            self.assertEqual(journal.sequence, 0)
            with patch("icarus_harness.run_journal._MAX_EVENTS", 0):
                with self.assertRaises(RunJournalError):
                    journal.record("run_started")
            self.assertEqual(journal.sequence, 0)

    def test_structured_logs_configuration_is_strictly_boolean(self):
        self.assertFalse(AgentConfig().structured_logs)
        self.assertTrue(AgentConfig(structured_logs=True).structured_logs)
        with self.assertRaisesRegex(ValueError, "boolean"):
            AgentConfig(structured_logs="true")


if __name__ == "__main__":
    unittest.main()
