import json
from typing import Callable
from uuid import uuid4
from .config import HarnessConfig
from .llm import OpenAICompatibleModel
from .embeddings import OpenAICompatibleEmbeddingProvider
from .semantic_index import SemanticVectorCache
from .memory import ProjectMemory
from .models import RunResult
from .policy import PolicyEngine
from .review import IndependentReviewer
from .tools import ToolRegistry
from .training_data import TaskDatasetWriter
from .workspace import Workspace
from .agent_gate import require_agent_runtime_enabled
from .run_journal import RunJournal

SYSTEM_PROMPT = """You are ICARUS, a careful senior software engineering agent.
Inspect before changing anything. Work only inside the supplied workspace.
Read relevant files before editing. Use small verifiable steps. Never claim tests
passed unless a test command returned exit code zero. Never expose secrets.
After any file mutation or command execution, run relevant tests when feasible,
then call review_changes before finishing. The reviewer is a separate, read-only
pass; do not claim it executed tests. If you change files after a review, review
again. Address concrete findings with approved changes and re-run review.
For each response return exactly one JSON object:
tool: {"type":"tool","tool":"TOOL_NAME","arguments":{}}
finish: {"type":"final","message":"summary"}
Use only registered tools. No markdown fences."""

_MUTATING_TOOLS = {"write_file", "apply_patch", "rollback_checkpoint", "run_command"}


class AgentRuntime:
    def __init__(self, workspace: Workspace, config: HarnessConfig, approve: Callable[[str], bool]):
        self.workspace, self.config = workspace, config
        self.memory = ProjectMemory(workspace)
        self.model = OpenAICompatibleModel(config.model)
        self.reviewer = IndependentReviewer(workspace, self.model.complete)
        embedding_provider = (
            OpenAICompatibleEmbeddingProvider(config.embeddings)
            if config.embeddings.enabled else None
        )
        embedding_cache = (
            SemanticVectorCache(workspace.root, embedding_provider.cache_identity())
            if embedding_provider is not None and config.embeddings.cache_enabled is True else None
        )
        self.tools = ToolRegistry(
            workspace,
            PolicyEngine(config.policy, approve),
            reviewer=self.reviewer,
            embedding_provider=embedding_provider,
            embedding_cache=embedding_cache,
        )
        self.dataset = TaskDatasetWriter(workspace.root)

    def _record_result(
        self, task: str, result: RunResult, *, task_id: str | None, run_id: str
    ) -> RunResult:
        result.run_id = run_id
        try:
            self.dataset.record(task, result, task_id=task_id, run_id=run_id)
        except Exception:
            # A telemetry failure must never turn a completed coding task into a failed run.
            pass
        return result

    def run(self, task: str, *, task_id: str | None = None) -> RunResult:
        require_agent_runtime_enabled()
        run_id = uuid4().hex
        journal = None
        if getattr(self.config.agent, "structured_logs", False) is True:
            try:
                journal = RunJournal(self.workspace.root, run_id)
            except Exception:
                journal = None

        def record_event(
            event: str,
            step: int = 0,
            *,
            tool: str | None = None,
            outcome: str | None = None,
        ) -> None:
            nonlocal journal
            if journal is None:
                return
            try:
                journal.record(event, step, tool=tool, outcome=outcome)
            except Exception:
                # Observability must never change the result of a coding task.
                journal = None

        record_event("run_started")
        messages = [
            {"role":"system","content":SYSTEM_PROMPT},
            {"role":"user","content":f"WORKSPACE: {self.workspace.root}\nPROJECT MEMORY:\n{self.memory.read()}\nTASK:\n{task}\nInspect and proceed safely."}
        ]
        transcript = []
        review_required = False
        review_current = False
        for step in range(1, self.config.agent.max_steps + 1):
            record_event("model_request_started", step, outcome="started")
            try:
                raw = self.model.complete(messages, self.tools.descriptions())
            except Exception:
                record_event("run_error", step, outcome="error")
                raise
            record_event("model_response_received", step, outcome="received")
            try:
                action = json.loads(raw)
            except json.JSONDecodeError:
                record_event("invalid_model_response", step, outcome="invalid")
                messages += [{"role":"assistant","content":raw},{"role":"user","content":"Return exactly one valid JSON action object."}]
                continue
            if action.get("type") == "final":
                if review_required and not review_current:
                    record_event("review_required", step, outcome="blocked")
                    messages += [
                        {"role":"assistant","content":raw},
                        {"role":"user","content":"A mutating tool was used since the last successful independent review. Do not finish yet: call review_changes now. If the reviewer is unavailable, explain that limitation rather than claiming review passed."}
                    ]
                    continue
                summary = str(action.get("message","Task finished."))
                transcript.append({"role":"assistant","content":summary})
                record_event("run_completed", step, outcome="ok")
                return self._record_result(
                    task, RunResult("completed", summary, step, transcript),
                    task_id=task_id, run_id=run_id,
                )
            if action.get("type") != "tool" or not isinstance(action.get("arguments",{}),dict):
                record_event("invalid_action", step, outcome="invalid")
                messages.append({"role":"user","content":"Invalid action. Use a registered tool or final response."})
                continue
            name, args = str(action.get("tool","")), action.get("arguments",{})
            record_event("tool_started", step, tool=name, outcome="started")
            try:
                output = self.tools.execute(name,args)
            except Exception:
                record_event("tool_completed", step, tool=name, outcome="error")
                record_event("run_error", step, outcome="error")
                raise
            record_event("tool_completed", step, tool=name, outcome="returned")
            transcript.append({"role":"tool","content":f"{name}: {output}"})
            if name in _MUTATING_TOOLS:
                review_required = True
                review_current = False
            elif name == "review_changes" and output.startswith(("review_status=completed", "review_status=no_changes")):
                review_current = True
            messages += [{"role":"assistant","content":raw},{"role":"user","content":f"TOOL RESULT ({name}):\n{output}\nContinue or finish."}]
        record_event("run_step_limit", self.config.agent.max_steps, outcome="paused")
        summary = "Stopped at configured step limit; inspect Git diff before continuing."
        if review_required and not review_current:
            summary += " A successful independent review is still required."
        return self._record_result(
            task, RunResult("step_limit", summary, self.config.agent.max_steps, transcript),
            task_id=task_id, run_id=run_id,
        )
