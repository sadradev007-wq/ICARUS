"""Read-only Task Companion input and opt-in execution feedback events."""
from __future__ import annotations

import errno
import json
import os
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
from uuid import uuid4

from .training_data import redact_text

_ACTIVE_STATUSES = {"inbox", "next", "in_progress", "waiting"}
_LEGACY_TASK_SCHEMA = "icarus.tasks.v1"
_TASK_API_SCHEMAS = {"icarus.task-api.v1", "icarus.task-api.v2"}


def _read_task_store(store_path: Path) -> dict[str, Any]:
    """Read either the legacy TaskStore or a versioned, read-only unified API snapshot."""
    path = Path(store_path).expanduser()
    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise ValueError("Invalid ICARUS Task Companion store")
    schema = data.get("schema")
    if not isinstance(schema, str) or schema not in {_LEGACY_TASK_SCHEMA, *_TASK_API_SCHEMAS}:
        raise ValueError("Invalid ICARUS Task Companion store")
    if not isinstance(data.get("tasks"), list):
        raise ValueError("Invalid ICARUS Task Companion store")

    if schema in _TASK_API_SCHEMAS:
        counts = data.get("counts")
        required_counts = ("active_tasks", "critical_or_high_tasks", "pending_execution_events")
        if (
            not isinstance(data.get("generated_at"), str)
            or not isinstance(data.get("pending_execution_events"), list)
            or not isinstance(counts, dict)
            or any(type(counts.get(key)) is not int or counts[key] < 0 for key in required_counts)
        ):
            raise ValueError("Invalid ICARUS Task Companion API snapshot")
        required_task_fields = {
            "id", "title", "description", "priority", "status", "due_at",
            "project_id", "parent_id", "tags", "created_at", "updated_at",
        }
        if any(
            not isinstance(task, dict)
            or not required_task_fields.issubset(task)
            or not isinstance(task.get("id"), str)
            or not isinstance(task.get("title"), str)
            or not isinstance(task.get("description"), str)
            or not isinstance(task.get("priority"), str)
            or task.get("priority") not in {"critical", "high", "normal", "low"}
            or not isinstance(task.get("status"), str)
            or task.get("status") not in _ACTIVE_STATUSES
            or (task.get("due_at") is not None and not isinstance(task.get("due_at"), str))
            or (task.get("project_id") is not None and not isinstance(task.get("project_id"), str))
            or (task.get("parent_id") is not None and not isinstance(task.get("parent_id"), str))
            or not isinstance(task.get("tags"), list)
            or any(not isinstance(tag, str) for tag in task.get("tags", []))
            or not isinstance(task.get("created_at"), str)
            or not isinstance(task.get("updated_at"), str)
            for task in data["tasks"]
        ):
            raise ValueError("Invalid ICARUS Task Companion API snapshot task")
    return data


def supports_file_execution_feedback(store_path: Path) -> bool:
    """Return whether the source is the legacy writable-event file contract."""
    return _read_task_store(store_path).get("schema") == _LEGACY_TASK_SCHEMA


def _find_active_task(data: dict[str, Any], task_id: str) -> dict[str, Any]:
    matches = [item for item in data["tasks"] if isinstance(item, dict) and item.get("id") == task_id]
    if len(matches) != 1:
        raise ValueError("Task ID was not found exactly once")
    task = matches[0]
    if task.get("status") not in _ACTIVE_STATUSES:
        raise ValueError("Only active Task Companion tasks can be launched")
    return task


def load_task_prompt(store_path: Path, task_id: str) -> str:
    """Return a bounded prompt for one active legacy or unified Task Companion task."""
    data = _read_task_store(store_path)
    task = _find_active_task(data, task_id)
    title, description = task.get("title"), task.get("description", "")
    if not isinstance(title, str) or not title.strip():
        raise ValueError("Task Companion task has no valid title")
    if not isinstance(description, str):
        raise ValueError("Task Companion task description must be text")
    priority = task.get("priority", "normal")
    if priority not in {"critical", "high", "normal", "low"}:
        raise ValueError("Task Companion task has an invalid priority")
    due_at = task.get("due_at")
    if due_at is not None and not isinstance(due_at, str):
        raise ValueError("Task Companion due_at must be text or null")
    lines = [f"[Task Companion task: {task_id}]", f"Title: {title.strip()}", f"Priority: {priority}"]
    if due_at:
        lines.append(f"Due: {due_at}")
    if description.strip():
        lines.extend(["", "Description:", description.strip()])
    lines.extend(["", "Inspect the workspace and complete this task using the Coding Harness safety and approval rules."])
    return "\n".join(lines)


def _open_directory_chain(path: Path) -> int:
    """Open an existing absolute directory path without following symlinks."""
    flags = os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW
    descriptor = os.open(os.path.sep, flags)
    try:
        for component in path.parts[1:]:
            try:
                child = os.open(component, flags, dir_fd=descriptor)
            except OSError as exc:
                if exc.errno in {errno.ELOOP, errno.ENOTDIR}:
                    raise ValueError(
                        "execution-event path contains a symlink or non-directory component"
                    ) from exc
                raise
            os.close(descriptor)
            descriptor = child
        return descriptor
    except Exception:
        os.close(descriptor)
        raise


def _open_event_directory(store_path: Path) -> tuple[int, Path]:
    """Create/open the adjacent event directory through pinned directory descriptors."""
    required = (os.open, os.mkdir, os.unlink, os.rename)
    if (
        os.name != "posix"
        or not hasattr(os, "O_DIRECTORY")
        or not hasattr(os, "O_NOFOLLOW")
        or any(operation not in os.supports_dir_fd for operation in required)
    ):
        raise RuntimeError(
            "secure execution-event writes require POSIX directory-descriptor support"
        )

    resolved_store_path = Path(store_path).expanduser().resolve()
    event_dir = Path(str(resolved_store_path) + ".events")
    parent_fd = _open_directory_chain(event_dir.parent)
    flags = os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW
    try:
        try:
            os.mkdir(event_dir.name, 0o700, dir_fd=parent_fd)
        except FileExistsError:
            pass
        try:
            event_fd = os.open(event_dir.name, flags, dir_fd=parent_fd)
        except OSError as exc:
            if exc.errno in {errno.ELOOP, errno.ENOTDIR}:
                raise ValueError(
                    "execution-event directory is a symlink or not a directory"
                ) from exc
            raise
        return event_fd, event_dir
    finally:
        os.close(parent_fd)


def write_execution_event(
    store_path: Path, task_id: str, run_status: str, summary: str, *,
    run_id: str | None = None,
) -> Path:
    """Write an immutable result suggestion; never changes Task Companion task state."""
    if run_status not in {"completed", "step_limit"}:
        raise ValueError("Only completed or step-limited runs can produce feedback")
    # Re-check the source before writing; API snapshots are read-only and must not
    # receive orphaned legacy .events files that the unified SQLite store cannot consume.
    store = _read_task_store(store_path)
    if store.get("schema") != _LEGACY_TASK_SCHEMA:
        raise ValueError("Unified Task API snapshots are read-only and do not accept file-based execution feedback")
    # Reuse the full prompt validation so malformed legacy records cannot receive feedback.
    load_task_prompt(store_path, task_id)
    if not isinstance(summary, str):
        raise ValueError("Execution summary must be text")
    if run_id is not None and (
        not isinstance(run_id, str)
        or len(run_id) != 32
        or any(character not in "0123456789abcdef" for character in run_id)
    ):
        raise ValueError("run_id must be a 32-character lowercase UUID hex value")
    event_id = "E-" + uuid4().hex
    event = {
        "schema": "icarus.execution-event.v1",
        "event_id": event_id,
        "task_id": task_id,
        "run_status": run_status,
        "proposed_status": "completed" if run_status == "completed" else "in_progress",
        "summary": redact_text(summary, 1000),
        "created_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
    }
    if run_id is not None:
        event["run_id"] = run_id
    output_fd, event_dir = _open_event_directory(Path(store_path))
    destination_name, temporary_name = f"{event_id}.json", f".{event_id}.tmp"
    try:
        fd = os.open(
            temporary_name,
            os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW,
            0o600,
            dir_fd=output_fd,
        )
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as stream:
                json.dump(event, stream, ensure_ascii=False, indent=2)
                stream.write("\n")
                stream.flush()
                os.fsync(stream.fileno())
            os.rename(
                temporary_name,
                destination_name,
                src_dir_fd=output_fd,
                dst_dir_fd=output_fd,
            )
            os.fsync(output_fd)
        except Exception:
            try:
                os.unlink(temporary_name, dir_fd=output_fd)
            except OSError:
                pass
            raise
    finally:
        os.close(output_fd)
    return event_dir / destination_name
