import argparse
import json
import os
import sys
from pathlib import Path
from . import __version__
from .config import HarnessConfig
from .doctor import run_doctor
from .embedding_doctor import run_embedding_doctor
from .provider_doctor import run_provider_doctor
from .report_output import write_json_report
from .git import diff, status
from .runtime import AgentRuntime
from .task_bridge import load_task_prompt, supports_file_execution_feedback, write_execution_event
from .event_client import submit_execution_event
from .workspace import Workspace


def _approve(prompt: str) -> bool:
    return input(f"\n[ICARUS approval] {prompt} [y/N] ").strip().lower() in {"y", "yes"}


def main() -> None:
    parser = argparse.ArgumentParser(prog="icarus-harness", description="ICARUS approval-first coding agent")
    parser.add_argument("--version", action="version", version=__version__)
    sub = parser.add_subparsers(dest="action", required=True)
    init = sub.add_parser("init")
    init.add_argument("--workspace", default=".")
    run = sub.add_parser("run")
    run.add_argument("task", nargs="?")
    run.add_argument("--workspace", default=".")
    run.add_argument("--task-store", help="Path to legacy tasks.json or exported read-only Task API v1/v2 snapshot")
    run.add_argument("--task-id", help="Run one active Task Companion task by ID")
    run.add_argument("--submit-task-event", action="store_true", help="After explicit approval, submit the run suggestion to the authenticated native Task API")
    inspect = sub.add_parser("inspect")
    inspect.add_argument("--workspace", default=".")
    git = sub.add_parser("status")
    git.add_argument("--workspace", default=".")
    doctor = sub.add_parser(
        "doctor",
        help="Check one model endpoint or all configured provider routes; optional inference probe is loopback-only",
    )
    doctor.add_argument("--workspace", default=".")
    doctor.add_argument("--output", help="Atomically save the JSON report to this path (file mode 0600)")
    doctor.add_argument(
        "--probe-local-inference",
        action="store_true",
        help="Explicitly send one bounded, tool-free Chat Completions request to each enabled loopback local route",
    )
    doctor.add_argument(
        "--probe-embeddings",
        action="store_true",
        help="Explicitly probe the configured semantic embedding endpoint with one fixed synthetic input",
    )
    doctor.add_argument(
        "--probe-semantic-cache",
        action="store_true",
        help="Read-only integrity check of the configured local semantic vector cache; no network request unless --probe-embeddings is also set",
    )
    doctor.add_argument(
        "--providers-config",
        help="Diagnostics for a Personal Companion providers.local.json file; inference is opt-in",
    )

    args = parser.parse_args()
    if args.action == "doctor" and args.probe_local_inference and not args.providers_config:
        parser.error("--probe-local-inference requires --providers-config")
    if args.action == "doctor" and args.probe_embeddings and args.providers_config:
        parser.error("--probe-embeddings cannot be combined with --providers-config")
    if args.action == "doctor" and args.probe_semantic_cache and args.providers_config:
        parser.error("--probe-semantic-cache cannot be combined with --providers-config")
    if args.action == "run":
        if args.task_id and (not args.task_store or args.task):
            parser.error("--task-id requires --task-store and cannot be combined with a task prompt")
        if args.task_store and not args.task_id:
            parser.error("--task-store requires --task-id")
        if not args.task_id and not args.task:
            parser.error("run requires a task prompt or --task-store with --task-id")
        if args.submit_task_event and not args.task_id:
            parser.error("--submit-task-event requires --task-store and --task-id")
    try:
        if args.action == "doctor":
            if args.output:
                output_path = Path(args.output).expanduser()
                input_config_path = (
                    Path(args.providers_config).expanduser()
                    if args.providers_config
                    else Path(args.workspace).expanduser().resolve() / ".icarus" / "config.json"
                )
                if output_path.resolve() == input_config_path.resolve():
                    raise ValueError("doctor report output must not overwrite its input configuration")

            if args.probe_embeddings or args.probe_semantic_cache:
                report = run_embedding_doctor(
                    HarnessConfig.load(Path(args.workspace).resolve()).embeddings,
                    workspace_root=Path(args.workspace).resolve(),
                    probe_embeddings=args.probe_embeddings,
                    probe_cache=args.probe_semantic_cache,
                )
            elif args.providers_config:
                report = run_provider_doctor(
                    Path(args.providers_config),
                    probe_local_inference=args.probe_local_inference,
                )
            else:
                report = run_doctor(HarnessConfig.load(Path(args.workspace).resolve()).model)

            if args.output:
                write_json_report(Path(args.output), report)
            print(json.dumps(report, ensure_ascii=False, indent=2))
            if report["status"] == "error":
                sys.exit(2)
            return

        ws = Workspace(Path(args.workspace))
        if args.action == "init":
            meta = ws.resolve(".icarus")
            meta.mkdir(parents=True, exist_ok=True)
            example = Path(__file__).resolve().parent.parent / "config.example.json"
            config = meta / "config.json"
            if not config.exists() and example.exists():
                config.write_text(example.read_text(encoding="utf-8"), encoding="utf-8")
            memory = meta / "memory.md"
            if not memory.exists():
                memory.write_text("# Project memory\n\nUser-approved durable facts only.\n", encoding="utf-8")
            print(f"Initialized {meta}")
        elif args.action == "inspect":
            print("\n".join(ws.list_files()) or "(no files found)")
        elif args.action == "status":
            print(status(ws.root) or "(clean)")
            print("\n" + diff(ws.root))
        elif args.action == "run":
            task = load_task_prompt(Path(args.task_store), args.task_id) if args.task_id else args.task
            result = AgentRuntime(ws, HarnessConfig.load(ws.root), _approve).run(task, task_id=args.task_id)
            event_path, submitted_event, feedback_error = None, None, None
            if args.task_id and result.status in {"completed", "step_limit"}:
                proposed = "completed" if result.status == "completed" else "in_progress"
                if args.submit_task_event:
                    try:
                        approved_feedback = _approve(
                            f"Submit a Task Companion result suggestion ({proposed}) for {args.task_id}? This does not change task status."
                        )
                    except (EOFError, OSError):
                        approved_feedback = False
                        feedback_error = "Optional submission prompt unavailable; suggestion was not sent"
                    if approved_feedback:
                        try:
                            if not result.run_id:
                                raise RuntimeError("Coding Harness did not return a run ID; event was not submitted")
                            submitted_event = submit_execution_event(
                                os.environ.get("ICARUS_TASK_API_URL", ""),
                                os.environ.get("ICARUS_HARNESS_EVENT_TOKEN", ""),
                                args.task_id,
                                result.run_id,
                                result.status,
                                result.summary,
                            )
                        except Exception as exc:
                            feedback_error = f"{type(exc).__name__}: {exc}"
                else:
                    try:
                        feedback_supported = supports_file_execution_feedback(Path(args.task_store))
                    except Exception as exc:
                        feedback_supported = False
                        feedback_error = f"{type(exc).__name__}: {exc}"
                    if not feedback_supported and feedback_error is None:
                        feedback_error = (
                            "Read-only Task API snapshot: file-based feedback was not written. "
                            "Use --submit-task-event with ICARUS_TASK_API_URL and ICARUS_HARNESS_EVENT_TOKEN "
                            "to submit to the native unified Task Companion feedback endpoint; "
                            "the result remains pending until explicitly approved."
                        )
                    if feedback_supported:
                        try:
                            approved_feedback = _approve(
                                f"Save a Task Companion result suggestion ({proposed}) for {args.task_id}? This does not change task status."
                            )
                        except (EOFError, OSError):
                            approved_feedback = False
                            feedback_error = "Optional feedback prompt unavailable; suggestion was not written"
                        if approved_feedback:
                            try:
                                if not result.run_id:
                                    raise RuntimeError("Coding Harness did not return a run ID; feedback was not written")
                                event_path = write_execution_event(
                                    Path(args.task_store), args.task_id, result.status, result.summary,
                                    run_id=result.run_id,
                                )
                            except Exception as exc:
                                feedback_error = f"{type(exc).__name__}: {exc}"
            print(json.dumps({
                "status": result.status, "steps": result.steps, "summary": result.summary,
                "run_id": result.run_id, "task_id": args.task_id,
                "task_companion_feedback": submitted_event or (str(event_path) if event_path else None),
                "feedback_requires_task_companion_confirmation": bool(event_path or submitted_event),
                "feedback_error": feedback_error,
            }, ensure_ascii=False, indent=2))
            if result.status != "completed":
                sys.exit(2)
    except Exception as exc:
        print(f"icarus-harness: {exc}", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()
