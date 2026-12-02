from __future__ import annotations

import json
import os
import re
import stat
from datetime import datetime, timezone
from pathlib import Path

try:
    import fcntl
except ImportError:  # pragma: no cover - Windows fails closed when logging is requested
    fcntl = None


_EVENTS = {
    "run_started", "model_request_started", "model_response_received",
    "invalid_model_response", "invalid_action", "tool_started", "tool_completed",
    "review_required", "run_completed", "run_step_limit", "run_error",
}
_OUTCOMES = {"started", "received", "returned", "ok", "error", "invalid", "blocked", "paused"}
_TOOL_NAME = re.compile(r"^[a-z][a-z0-9_]{0,63}$")
_RUN_ID = re.compile(r"^[a-f0-9]{32}$")
_MAX_LOG_BYTES = 256 * 1024
_MAX_EVENTS = 1000


class RunJournalError(RuntimeError):
    """Sanitized failure while writing the optional local run journal."""


class RunJournal:
    """Append-only, metadata-only JSONL journal scoped to one workspace run."""

    def __init__(self, workspace_root: Path, run_id: str):
        if not isinstance(run_id, str) or not _RUN_ID.fullmatch(run_id):
            raise ValueError("run_id must be a 32-character lowercase UUID hex value")
        self.workspace_root = Path(workspace_root).expanduser().resolve()
        self.run_id = run_id
        self.sequence = 0

    def _open_workspace_root(self, directory_flags: int) -> int:
        try:
            descriptor = os.open(os.path.sep, directory_flags)
        except OSError:
            raise RunJournalError("workspace root could not be opened safely") from None
        try:
            for component in self.workspace_root.parts[1:]:
                try:
                    child = os.open(component, directory_flags, dir_fd=descriptor)
                except OSError:
                    raise RunJournalError("workspace path contains an unsafe or unavailable component") from None
                os.close(descriptor)
                descriptor = child
            result = descriptor
            descriptor = -1
            return result
        finally:
            if descriptor >= 0:
                os.close(descriptor)

    def _open_journal_directory(self) -> int:
        if (
            os.name != "posix" or fcntl is None
            or not hasattr(os, "O_DIRECTORY") or not hasattr(os, "O_NOFOLLOW")
            or os.open not in os.supports_dir_fd or os.mkdir not in os.supports_dir_fd
        ):
            raise RunJournalError("secure run journals require POSIX directory-descriptor support")

        directory_flags = os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW
        root_fd = self._open_workspace_root(directory_flags)
        meta_fd = None
        runs_fd = None
        try:
            try:
                os.mkdir(".icarus_data", 0o700, dir_fd=root_fd)
            except FileExistsError:
                pass
            try:
                meta_fd = os.open(".icarus_data", directory_flags, dir_fd=root_fd)
            except OSError:
                raise RunJournalError("workspace metadata directory is not a safe real directory") from None
            meta_stat = os.fstat(meta_fd)
            if (
                not stat.S_ISDIR(meta_stat.st_mode)
                or stat.S_IMODE(meta_stat.st_mode) & 0o022
                or (hasattr(os, "getuid") and meta_stat.st_uid != os.getuid())
            ):
                raise RunJournalError("workspace metadata directory is not safely owned and writable")

            try:
                os.mkdir("harness-runs", 0o700, dir_fd=meta_fd)
            except FileExistsError:
                pass
            try:
                runs_fd = os.open("harness-runs", directory_flags, dir_fd=meta_fd)
            except OSError:
                raise RunJournalError("run journal directory is not a safe real directory") from None
            runs_stat = os.fstat(runs_fd)
            if (
                not stat.S_ISDIR(runs_stat.st_mode)
                or stat.S_IMODE(runs_stat.st_mode) & 0o077
                or (hasattr(os, "getuid") and runs_stat.st_uid != os.getuid())
            ):
                raise RunJournalError("run journal directory must be private to the current user")
            result = runs_fd
            runs_fd = None
            return result
        finally:
            if runs_fd is not None:
                os.close(runs_fd)
            if meta_fd is not None:
                os.close(meta_fd)
            os.close(root_fd)

    def record(
        self, event: str, step: int = 0, *, tool: str | None = None,
        outcome: str | None = None,
    ) -> None:
        if not isinstance(event, str) or event not in _EVENTS:
            raise ValueError("unsupported run journal event")
        if isinstance(step, bool) or not isinstance(step, int) or step < 0:
            raise ValueError("step must be a non-negative integer")
        if tool is not None and (
            not isinstance(tool, str) or not _TOOL_NAME.fullmatch(tool)
        ):
            raise ValueError("tool must be a registered-style tool name")
        if outcome is not None and (
            not isinstance(outcome, str) or outcome not in _OUTCOMES
        ):
            raise ValueError("unsupported run journal outcome")
        if self.sequence >= _MAX_EVENTS:
            raise RunJournalError("run journal event limit reached")

        next_sequence = self.sequence + 1
        payload = {
            "schema": "icarus.run-event.v1",
            "run_id": self.run_id,
            "sequence": next_sequence,
            "timestamp": datetime.now(timezone.utc).isoformat(timespec="milliseconds"),
            "event": event,
            "step": step,
        }
        if tool is not None:
            payload["tool"] = tool
        if outcome is not None:
            payload["outcome"] = outcome
        encoded = (
            json.dumps(payload, ensure_ascii=False, separators=(",", ":"), allow_nan=False) + "\n"
        ).encode("utf-8")
        if len(encoded) > 2048:
            raise RunJournalError("run journal record exceeded its size limit")

        directory_fd = None
        file_fd = None
        locked = False
        try:
            directory_fd = self._open_journal_directory()
            filename = f"{self.run_id}.jsonl"
            try:
                file_fd = os.open(
                    filename,
                    os.O_WRONLY | os.O_APPEND | os.O_CREAT | os.O_NOFOLLOW | getattr(os, "O_NONBLOCK", 0),
                    0o600,
                    dir_fd=directory_fd,
                )
            except OSError:
                raise RunJournalError("run journal file could not be opened safely") from None
            metadata = os.fstat(file_fd)
            if (
                not stat.S_ISREG(metadata.st_mode)
                or stat.S_IMODE(metadata.st_mode) & 0o077
                or metadata.st_nlink != 1
                or (hasattr(os, "getuid") and metadata.st_uid != os.getuid())
            ):
                raise RunJournalError("run journal file is not a private regular file")

            fcntl.flock(file_fd, fcntl.LOCK_EX)
            locked = True
            metadata = os.fstat(file_fd)
            start_size = metadata.st_size
            if start_size + len(encoded) > _MAX_LOG_BYTES:
                raise RunJournalError("run journal byte limit reached")

            try:
                view = memoryview(encoded)
                while view:
                    written = os.write(file_fd, view)
                    if written <= 0:
                        raise OSError("run journal append made no progress")
                    view = view[written:]
                os.fsync(file_fd)
                os.fsync(directory_fd)
            except OSError:
                try:
                    os.ftruncate(file_fd, start_size)
                    os.fsync(file_fd)
                except OSError:
                    pass
                raise
            self.sequence = next_sequence
        except RunJournalError:
            raise
        except OSError:
            raise RunJournalError("run journal write failed") from None
        finally:
            if locked and file_fd is not None:
                try:
                    fcntl.flock(file_fd, fcntl.LOCK_UN)
                except OSError:
                    pass
            if file_fd is not None:
                os.close(file_fd)
            if directory_fd is not None:
                os.close(directory_fd)
