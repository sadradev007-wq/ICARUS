import json
import re
import unittest
from unittest.mock import patch
from pathlib import Path
from types import SimpleNamespace

from icarus_harness.runtime import AgentRuntime


class DatasetSpy:
    def __init__(self):
        self.calls = []

    def record(self, task, result, **kwargs):
        self.calls.append((task, result, kwargs))


class RuntimeCorrelationTests(unittest.TestCase):
    def test_quarantine_blocks_model_calls_and_dataset_writes(self):
        model_calls = []
        runtime = AgentRuntime.__new__(AgentRuntime)
        runtime.model = SimpleNamespace(complete=lambda *args: model_calls.append(args))
        with patch("icarus_harness.agent_gate.AGENTS_ENABLED", False):
            with self.assertRaisesRegex(RuntimeError, "agent is quarantined"):
                runtime.run("must not execute")
        self.assertEqual(model_calls, [])

    def test_task_companion_run_id_is_shared_with_dataset_record(self):
        runtime = AgentRuntime.__new__(AgentRuntime)
        runtime.workspace = SimpleNamespace(root=Path("."))
        runtime.memory = SimpleNamespace(read=lambda: "")
        runtime.model = SimpleNamespace(
            complete=lambda messages, tools: json.dumps(
                {"type": "final", "message": "Task finished"}
            )
        )
        runtime.tools = SimpleNamespace(descriptions=lambda: [])
        runtime.config = SimpleNamespace(agent=SimpleNamespace(max_steps=1))
        runtime.dataset = DatasetSpy()

        with patch("icarus_harness.agent_gate.AGENTS_ENABLED", True):
            result = runtime.run("Task Companion task", task_id="T-abc123")

        self.assertRegex(result.run_id, re.compile(r"^[a-f0-9]{32}$"))
        self.assertEqual(len(runtime.dataset.calls), 1)
        task, recorded_result, metadata = runtime.dataset.calls[0]
        self.assertEqual(task, "Task Companion task")
        self.assertIs(recorded_result, result)
        self.assertEqual(metadata["task_id"], "T-abc123")
        self.assertEqual(metadata["run_id"], result.run_id)



    def test_structured_journal_records_metadata_only_when_opted_in(self):
        runtime = AgentRuntime.__new__(AgentRuntime)
        runtime.workspace = SimpleNamespace(root=Path("."))
        runtime.memory = SimpleNamespace(read=lambda: "")
        runtime.model = SimpleNamespace(
            complete=lambda messages, tools: json.dumps(
                {"type": "final", "message": "Task finished"}
            )
        )
        runtime.tools = SimpleNamespace(descriptions=lambda: [])
        runtime.config = SimpleNamespace(
            agent=SimpleNamespace(max_steps=1, structured_logs=True)
        )
        runtime.dataset = DatasetSpy()

        with patch("icarus_harness.runtime.RunJournal") as journal_class:
            with patch("icarus_harness.agent_gate.AGENTS_ENABLED", True):
                result = runtime.run("private task prompt")

        self.assertEqual(result.status, "completed")
        journal = journal_class.return_value
        events = [call.args[0] for call in journal.record.call_args_list]
        self.assertEqual(
            events,
            ["run_started", "model_request_started", "model_response_received", "run_completed"],
        )
        recorded = repr(journal.record.call_args_list)
        self.assertNotIn("private task prompt", recorded)
        self.assertNotIn("Task finished", recorded)

    def test_structured_journal_failure_does_not_fail_coding_run(self):
        runtime = AgentRuntime.__new__(AgentRuntime)
        runtime.workspace = SimpleNamespace(root=Path("."))
        runtime.memory = SimpleNamespace(read=lambda: "")
        runtime.model = SimpleNamespace(
            complete=lambda messages, tools: json.dumps(
                {"type": "final", "message": "Task finished"}
            )
        )
        runtime.tools = SimpleNamespace(descriptions=lambda: [])
        runtime.config = SimpleNamespace(
            agent=SimpleNamespace(max_steps=1, structured_logs=True)
        )
        runtime.dataset = DatasetSpy()

        with patch("icarus_harness.runtime.RunJournal", side_effect=OSError("unavailable")):
            with patch("icarus_harness.agent_gate.AGENTS_ENABLED", True):
                result = runtime.run("task")

        self.assertEqual(result.status, "completed")

if __name__ == "__main__":
    unittest.main()
