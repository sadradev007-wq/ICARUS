from __future__ import annotations

import json
import os
import re
import sys
import tempfile
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

IS_WINDOWS = os.name == "nt" or sys.platform.startswith("win")
REPO_ROOT = Path(__file__).resolve().parent.parent


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


_SECRET_PATTERNS = [
    re.compile(r"(sk-[A-Za-z0-9_\-]{16,})"),
    re.compile(r"(sk-ant-[A-Za-z0-9_\-]{16,})"),
    re.compile(r"(sk-or-v1-[A-Za-z0-9_\-]{16,})"),
    re.compile(r"(ghp_[A-Za-z0-9]{20,})"),
    re.compile(r"(AIza[0-9A-Za-z\-_]{25,})"),
    re.compile(r"(?i)(bearer\s+[A-Za-z0-9\-._~+/]+=*)"),
    re.compile(r"(?i)((?:api[_-]?key|token|secret|password)\s*[:=]\s*['\"]?[A-Za-z0-9\-._~+/]{8,}['\"]?)"),
]


def redact_secrets(text: str) -> str:
    if not text:
        return ""
    out = text
    for pat in _SECRET_PATTERNS:
        out = pat.sub("[REDACTED]", out)
    return out


def atomic_write_text(target: Path, content: str, encoding: str = "utf-8") -> None:
    """Cross-platform atomic text write supporting both Linux (POSIX) and Windows."""
    target.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(dir=str(target.parent), prefix=f".{target.name}.", suffix=".tmp")
    tmp_path = Path(tmp_name)
    try:
        with os.fdopen(fd, "w", encoding=encoding, newline="\n") as fh:
            fh.write(content)
            fh.flush()
            try:
                os.fsync(fh.fileno())
            except OSError:
                pass
        if not IS_WINDOWS:
            try:
                os.chmod(tmp_path, 0o600)
            except OSError:
                pass
        os.replace(str(tmp_path), str(target))
    finally:
        if tmp_path.exists():
            try:
                tmp_path.unlink()
            except OSError:
                pass


def atomic_write_json(target: Path, payload: Any) -> None:
    atomic_write_text(target, json.dumps(payload, ensure_ascii=False, indent=2) + "\n")


@dataclass
class IcarusSettings:
    repo_root: Path = field(default_factory=lambda: REPO_ROOT)
    data_dir: Path = field(default_factory=lambda: Path(os.environ.get("ICARUS_DATA_DIR", str(REPO_ROOT / ".icarus_data"))))
    execution_mode: str = "trusted_autopilot"  # chat_only | supervised | trusted_autopilot
    offline_shield: bool = False
    max_ephemeral_agents: int = 500
    swarm_concurrency: int = 16  # Low-RAM/CPU friendly coroutine worker cap
    rtk_token_saver: bool = True
    default_timezone: str = "Asia/Tehran"
    persona_mode: str = "critical_advisor"  # critical_advisor | concise_eng | warm_companion

    @property
    def db_path(self) -> Path:
        return self.data_dir / "icarus.sqlite3"

    @property
    def exports_dir(self) -> Path:
        return self.data_dir / "exports"

    @property
    def inbox_dir(self) -> Path:
        return self.data_dir / "inbox"

    @property
    def checkpoints_dir(self) -> Path:
        return self.data_dir / "checkpoints"

    @property
    def taxonomy_path(self) -> Path:
        return self.repo_root / "Harness" / "Tools" / "Personal Companion" / "data" / "taxonomy.fa.json"

    @property
    def train_events_dir(self) -> Path:
        return self.repo_root / "Local LLM" / "Train Data" / "events"

    @property
    def train_datasets_dir(self) -> Path:
        return self.data_dir / "datasets"

    def ensure_dirs(self) -> None:
        for d in (
            self.data_dir,
            self.exports_dir,
            self.exports_dir / "memories",
            self.exports_dir / "tasks",
            self.exports_dir / "knowledge",
            self.inbox_dir,
            self.checkpoints_dir,
            self.train_datasets_dir,
        ):
            d.mkdir(parents=True, exist_ok=True)
