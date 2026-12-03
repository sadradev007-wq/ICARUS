import contextlib
import io
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

from icarus_harness import cli
from icarus_harness.models import RunResult


class CliCorrelationTests(unittest.TestCase):
    def test_task_companion_cli_passes_run_id_to_feedback_event(self):
        run_id = "d" * 32
        with tempfile.TemporaryDirectory() as temp:
            workspace = Mock()
            workspace.root = Path(temp)
            runtime = Mock()
            runtime.run.return_value = RunResult("completed", "Finished", 2, [], run_id=run_id)
            task_store = str(Path(temp) / "tasks.json")

            with (
                patch.object(sys, "argv", [
                    "icarus-harness", "run", "--workspace", temp,
                    "--task-store", task_store, "--task-id", "T-abc123",
                ]),
                patch.object(cli, "Workspace", return_value=workspace),
                patch.object(cli.HarnessConfig, "load", return_value=Mock()),
                patch.object(cli, "load_task_prompt", return_value="Loaded task"),
                patch.object(cli, "AgentRuntime", return_value=runtime),
                patch.object(cli, "supports_file_execution_feedback", return_value=True),
                patch.object(cli, "_approve", return_value=True),
                patch.object(cli, "write_execution_event") as write_event,
                contextlib.redirect_stdout(io.StringIO()) as output,
            ):
                cli.main()

            runtime.run.assert_called_once_with("Loaded task", task_id="T-abc123")
            write_event.assert_called_once_with(
                Path(task_store), "T-abc123", "completed", "Finished", run_id=run_id
            )
            response = json.loads(output.getvalue())
            self.assertEqual(response["run_id"], run_id)
            self.assertEqual(response["task_id"], "T-abc123")

    def test_feedback_prompt_eof_preserves_completed_run_result(self):
        run_id = "e" * 32
        with tempfile.TemporaryDirectory() as temp:
            workspace = Mock()
            workspace.root = Path(temp)
            runtime = Mock()
            runtime.run.return_value = RunResult("completed", "Finished", 2, [], run_id=run_id)
            task_store = str(Path(temp) / "tasks.json")

            with (
                patch.object(sys, "argv", [
                    "icarus-harness", "run", "--workspace", temp,
                    "--task-store", task_store, "--task-id", "T-abc123",
                ]),
                patch.object(cli, "Workspace", return_value=workspace),
                patch.object(cli.HarnessConfig, "load", return_value=Mock()),
                patch.object(cli, "load_task_prompt", return_value="Loaded task"),
                patch.object(cli, "AgentRuntime", return_value=runtime),
                patch.object(cli, "supports_file_execution_feedback", return_value=True),
                patch.object(cli, "_approve", side_effect=EOFError),
                patch.object(cli, "write_execution_event") as write_event,
                contextlib.redirect_stdout(io.StringIO()) as output,
            ):
                cli.main()

            write_event.assert_not_called()
            response = json.loads(output.getvalue())
            self.assertEqual(response["status"], "completed")
            self.assertEqual(response["run_id"], run_id)
            self.assertIsNone(response["task_companion_feedback"])
            self.assertIn("unavailable", response["feedback_error"])

    def test_unified_task_api_snapshot_skips_legacy_feedback_writer(self):
        run_id = "f" * 32
        with tempfile.TemporaryDirectory() as temp:
            workspace = Mock()
            workspace.root = Path(temp)
            runtime = Mock()
            runtime.run.return_value = RunResult("completed", "Finished", 2, [], run_id=run_id)
            task_store = Path(temp) / "task-api-v2.json"
            task_store.write_text(json.dumps({
                "schema": "icarus.task-api.v2",
                "generated_at": "2026-12-01T07:00:00Z",
                "tasks": [{
                    "id": "T-abc123", "title": "Connect systems",
                    "description": "Use the unified task snapshot", "priority": "high",
                    "status": "next", "due_at": None, "project_id": None,
                    "parent_id": None, "tags": [],
                    "created_at": "2026-12-01T07:00:00Z",
                    "updated_at": "2026-12-01T07:00:00Z",
                }],
                "pending_execution_events": [],
                "counts": {
                    "active_tasks": 1, "critical_or_high_tasks": 1,
                    "pending_execution_events": 0,
                },
            }), encoding="utf-8")

            with (
                patch.object(sys, "argv", [
                    "icarus-harness", "run", "--workspace", temp,
                    "--task-store", str(task_store), "--task-id", "T-abc123",
                ]),
                patch.object(cli, "Workspace", return_value=workspace),
                patch.object(cli.HarnessConfig, "load", return_value=Mock()),
                patch.object(cli, "load_task_prompt", return_value="Loaded task"),
                patch.object(cli, "AgentRuntime", return_value=runtime),
                patch.object(cli, "_approve") as approve,
                patch.object(cli, "write_execution_event") as write_event,
                contextlib.redirect_stdout(io.StringIO()) as output,
            ):
                cli.main()

            approve.assert_not_called()
            write_event.assert_not_called()
            response = json.loads(output.getvalue())
            self.assertEqual(response["status"], "completed")
            self.assertIsNone(response["task_companion_feedback"])
            self.assertIn("native unified Task Companion feedback endpoint", response["feedback_error"])

    def test_native_event_submission_requires_explicit_approval_and_uses_task_api(self):
        run_id = "1" * 32
        with tempfile.TemporaryDirectory() as temp:
            workspace = Mock()
            workspace.root = Path(temp)
            runtime = Mock()
            runtime.run.return_value = RunResult("completed", "Finished safely", 2, [], run_id=run_id)
            task_store = Path(temp) / "task-api-v2.json"
            task_store.write_text(json.dumps({
                "schema": "icarus.task-api.v2",
                "generated_at": "2026-12-03T07:00:00Z",
                "tasks": [{
                    "id": "T-abc123", "title": "Connect systems",
                    "description": "Use native feedback", "priority": "high",
                    "status": "next", "due_at": None, "project_id": None,
                    "parent_id": None, "tags": [],
                    "created_at": "2026-12-03T07:00:00Z",
                    "updated_at": "2026-12-03T07:00:00Z",
                }],
                "pending_execution_events": [],
                "counts": {"active_tasks": 1, "critical_or_high_tasks": 1, "pending_execution_events": 0},
            }), encoding="utf-8")
            with (
                patch.object(sys, "argv", [
                    "icarus-harness", "run", "--workspace", temp,
                    "--task-store", str(task_store), "--task-id", "T-abc123",
                    "--submit-task-event",
                ]),
                patch.object(cli, "Workspace", return_value=workspace),
                patch.object(cli.HarnessConfig, "load", return_value=Mock()),
                patch.object(cli, "load_task_prompt", return_value="Loaded task"),
                patch.object(cli, "AgentRuntime", return_value=runtime),
                patch.object(cli, "_approve", return_value=True) as approve,
                patch.object(cli, "submit_execution_event", return_value={
                    "event_id": "E-" + "2" * 32, "run_id": run_id,
                    "state": "pending", "created": True, "duplicate": False,
                }) as submit,
                patch.object(cli, "write_execution_event") as legacy_write,
                patch.dict("os.environ", {
                    "ICARUS_TASK_API_URL": "https://icarus.example",
                    "ICARUS_HARNESS_EVENT_TOKEN": "s" * 40,
                }),
                contextlib.redirect_stdout(io.StringIO()) as output,
            ):
                cli.main()

            approve.assert_called_once()
            submit.assert_called_once_with(
                "https://icarus.example", "s" * 40, "T-abc123",
                run_id, "completed", "Finished safely",
            )
            legacy_write.assert_not_called()
            result = json.loads(output.getvalue())
            self.assertTrue(result["feedback_requires_task_companion_confirmation"])
            self.assertEqual(result["task_companion_feedback"]["state"], "pending")

if __name__ == "__main__":
    unittest.main()
