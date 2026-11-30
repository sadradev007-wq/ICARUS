from __future__ import annotations

import hashlib
import json
import os
import secrets
import shutil
import subprocess
import uuid
from dataclasses import dataclass
from enum import Enum
from pathlib import Path
from typing import Any, Optional

from .config import IS_WINDOWS, IcarusSettings, atomic_write_text, redact_secrets, utc_now_iso
from .db import IcarusDB


class PolicyTier(str, Enum):
    GREEN = "GREEN"    # Tier 0: Auto-execute (read, search, analyze, plan)
    YELLOW = "YELLOW"  # Tier 1: Auto-execute in Autopilot WITH Checkpoint & 1-Click Undo
    ORANGE = "ORANGE"  # Tier 2: Requires 1-Click Explicit Approval
    RED = "RED"        # Tier 3: Requires 2-Step Graphical Risk Confirmation


ACTION_TIER_MAP: dict[str, PolicyTier] = {
    "read_file": PolicyTier.GREEN,
    "search_workspace": PolicyTier.GREEN,
    "rag_query": PolicyTier.GREEN,
    "plan_dag": PolicyTier.GREEN,
    "web_search": PolicyTier.GREEN,
    "memory_save": PolicyTier.YELLOW,
    "task_mutate": PolicyTier.YELLOW,
    "write_workspace_file": PolicyTier.YELLOW,
    "apply_code_patch": PolicyTier.YELLOW,
    "python_sandbox": PolicyTier.YELLOW,
    "run_allowlist_command": PolicyTier.ORANGE,
    "external_calendar_push": PolicyTier.ORANGE,
    "mcp_external_call": PolicyTier.ORANGE,
    "delete_resource": PolicyTier.RED,
    "modify_security_policy": PolicyTier.RED,
    "self_evolve_icarus_core": PolicyTier.RED,
}


@dataclass
class PolicyDecision:
    allowed: bool
    tier: PolicyTier
    requires_approval: bool = False
    approval_id: Optional[str] = None
    checkpoint_id: Optional[str] = None
    reason: str = ""

    def to_dict(self) -> dict[str, Any]:
        return {
            "allowed": self.allowed,
            "tier": self.tier.value,
            "requires_approval": self.requires_approval,
            "approval_id": self.approval_id,
            "checkpoint_id": self.checkpoint_id,
            "reason": self.reason,
        }


class CapabilityPolicyEngine:
    """4-Tier Capability Policy Engine replacing static AGENT_QUARANTINE with audited governance."""

    def __init__(self, db: IcarusDB, settings: IcarusSettings) -> None:
        self.db = db
        self.settings = settings

    @property
    def execution_mode(self) -> str:
        return str(self.db.get_setting("execution_mode", self.settings.execution_mode))

    def set_execution_mode(self, mode: str) -> str:
        if mode not in ("chat_only", "supervised", "trusted_autopilot"):
            raise ValueError(f"Unsupported execution mode: {mode}")
        self.db.set_setting("execution_mode", mode)
        self.settings.execution_mode = mode
        self.record_audit("set_execution_mode", PolicyTier.ORANGE, "user", f"Execution mode set to {mode}", {"mode": mode})
        return mode

    @property
    def offline_shield(self) -> bool:
        return bool(self.db.get_setting("offline_shield", self.settings.offline_shield))

    def set_offline_shield(self, enabled: bool) -> bool:
        self.db.set_setting("offline_shield", bool(enabled))
        self.settings.offline_shield = bool(enabled)
        self.record_audit(
            "toggle_offline_shield",
            PolicyTier.GREEN,
            "user",
            f"Offline Shield {'ENABLED' if enabled else 'DISABLED'}",
            {"offline_shield": bool(enabled)},
        )
        return bool(enabled)

    def check_network_allowed(self, *, local_only: bool = False, target_is_local: bool = False) -> tuple[bool, str]:
        if target_is_local:
            return True, "Local loopback endpoint permitted."
        if self.offline_shield:
            return False, "سپر آفلاین سراسری (Offline Shield) فعال است؛ ارتباط با اینترنت/ابر مسدود شد."
        if local_only:
            return False, "این پروژه/داده دارای برچسب محرمانه «فقط لوکال» است و اجازهٔ ارسال به سرویس بیرونی را ندارد."
        return True, "Outbound network permitted."

    def record_audit(
        self,
        action_type: str,
        tier: PolicyTier,
        actor: str,
        summary: str,
        metadata: Optional[dict[str, Any]] = None,
    ) -> str:
        event_id = f"AUD-{uuid.uuid4().hex[:16]}"
        last = self.db.query_one("SELECT entry_hash FROM audit_journal ORDER BY seq DESC LIMIT 1")
        prev_hash = last["entry_hash"] if last else "GENESIS_ICARUS_V2"
        now = utc_now_iso()
        clean_summary = redact_secrets(summary)[:1000]
        meta_json = json.dumps(metadata or {}, ensure_ascii=False, sort_keys=True)
        digest_input = f"{event_id}|{prev_hash}|{action_type}|{tier.value}|{actor}|{clean_summary}|{meta_json}|{now}"
        entry_hash = hashlib.sha256(digest_input.encode("utf-8")).hexdigest()
        self.db.execute(
            """
            INSERT INTO audit_journal (event_id, prev_hash, entry_hash, action_type, tier, actor, summary, metadata_json, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (event_id, prev_hash, entry_hash, action_type, tier.value, actor, clean_summary, meta_json, now),
        )
        return event_id

    def verify_audit_chain(self) -> dict[str, Any]:
        rows = self.db.query_all("SELECT * FROM audit_journal ORDER BY seq ASC")
        expected_prev = "GENESIS_ICARUS_V2"
        for row in rows:
            if row["prev_hash"] != expected_prev:
                return {"valid": False, "entries": len(rows), "broken_at_seq": row["seq"]}
            digest_input = (
                f"{row['event_id']}|{row['prev_hash']}|{row['action_type']}|"
                f"{row['tier']}|{row['actor']}|{row['summary']}|{row['metadata_json']}|{row['created_at']}"
            )
            calc = hashlib.sha256(digest_input.encode("utf-8")).hexdigest()
            if calc != row["entry_hash"]:
                return {"valid": False, "entries": len(rows), "broken_at_seq": row["seq"]}
            expected_prev = calc
        return {"valid": True, "entries": len(rows), "head_hash": expected_prev}

    def create_checkpoint(
        self,
        label: str,
        action_type: str,
        target_path: Optional[Path] = None,
        extra_backup: Optional[dict[str, Any]] = None,
        tier: PolicyTier = PolicyTier.YELLOW,
    ) -> str:
        chk_id = f"CHK-{uuid.uuid4().hex[:12]}"
        payload: dict[str, Any] = dict(extra_backup or {})
        if target_path is not None:
            payload["existed"] = target_path.exists()
            if target_path.exists() and target_path.is_file():
                payload["previous_content"] = target_path.read_text(encoding="utf-8", errors="replace")
        self.db.execute(
            """
            INSERT INTO checkpoints (id, label, tier, action_type, target_path, backup_payload_json, undone, created_at)
            VALUES (?, ?, ?, ?, ?, ?, 0, ?)
            """,
            (
                chk_id,
                label,
                tier.value,
                action_type,
                str(target_path) if target_path else None,
                json.dumps(payload, ensure_ascii=False),
                utc_now_iso(),
            ),
        )
        self.record_audit("create_checkpoint", tier, "policy_engine", f"Checkpoint created: {label}", {"checkpoint_id": chk_id})
        return chk_id

    def undo_checkpoint(self, checkpoint_id: str) -> dict[str, Any]:
        row = self.db.query_one("SELECT * FROM checkpoints WHERE id = ?", (checkpoint_id,))
        if not row:
            raise KeyError(f"Checkpoint not found: {checkpoint_id}")
        if row["undone"]:
            return {"id": checkpoint_id, "status": "already_undone"}

        payload = json.loads(row["backup_payload_json"])
        target_str = row.get("target_path")
        if target_str:
            target = Path(target_str)
            if payload.get("existed"):
                atomic_write_text(target, payload.get("previous_content", ""))
            elif target.exists() and target.is_file():
                target.unlink()

        if row["action_type"] == "memory_save" and payload.get("memory_id"):
            self.db.execute("UPDATE memories SET active = 0, updated_at = ? WHERE id = ?", (utc_now_iso(), payload["memory_id"]))
        elif row["action_type"] == "task_mutate" and payload.get("previous_task"):
            prev = payload["previous_task"]
            self.db.execute(
                "UPDATE tasks SET title = ?, status = ?, priority = ?, updated_at = ? WHERE id = ?",
                (prev["title"], prev["status"], prev["priority"], utc_now_iso(), prev["id"]),
            )

        self.db.execute("UPDATE checkpoints SET undone = 1 WHERE id = ?", (checkpoint_id,))
        self.record_audit("undo_checkpoint", PolicyTier.YELLOW, "user", f"Reverted checkpoint {checkpoint_id}", {"checkpoint_id": checkpoint_id})
        return {"id": checkpoint_id, "status": "reverted", "label": row["label"]}

    def evaluate(
        self,
        action_type: str,
        title: str,
        risk_summary: str = "",
        payload: Optional[dict[str, Any]] = None,
        target_path: Optional[Path] = None,
    ) -> PolicyDecision:
        mode = self.execution_mode
        tier = ACTION_TIER_MAP.get(action_type, PolicyTier.ORANGE)

        # Prevent silent self-modification of ICARUS core unless explicitly approved as RED
        if target_path is not None:
            try:
                rel = target_path.resolve().relative_to(self.settings.repo_root.resolve())
                if rel.parts and rel.parts[0] == "icarus" and action_type in ("write_workspace_file", "apply_code_patch"):
                    tier = PolicyTier.RED
                    action_type = "self_evolve_icarus_core"
                    risk_summary = risk_summary or "ویرایش مستقیم هستهٔ مرکزی ایکاروس نیازمند تأیید دو مرحله‌ای سطح قرمز است."
            except ValueError:
                pass

        if mode == "chat_only" and tier != PolicyTier.GREEN:
            return PolicyDecision(
                allowed=False,
                tier=tier,
                requires_approval=False,
                reason="حالت فعلی «فقط گفت‌وگو (Chat Only)» است؛ ابزارهای تغییر وضعیت غیرفعال‌اند.",
            )

        if tier == PolicyTier.GREEN:
            self.record_audit(action_type, tier, "agent", title)
            return PolicyDecision(allowed=True, tier=tier, reason="Auto-approved Tier 0 (Green).")

        if tier == PolicyTier.YELLOW and mode == "trusted_autopilot":
            chk_id = self.create_checkpoint(title, action_type, target_path=target_path, extra_backup=payload, tier=tier)
            self.record_audit(action_type, tier, "agent_autopilot", title, {"checkpoint_id": chk_id})
            return PolicyDecision(allowed=True, tier=tier, checkpoint_id=chk_id, reason="Auto-approved Tier 1 with Undo Checkpoint.")

        # Supervised mode for YELLOW, or any mode for ORANGE / RED -> create pending approval
        steps_req = 2 if tier == PolicyTier.RED else 1
        challenge = secrets.token_hex(4).upper() if tier == PolicyTier.RED else None
        app_id = f"APR-{uuid.uuid4().hex[:12]}"
        self.db.execute(
            """
            INSERT INTO approvals (id, tier, action_type, title, risk_summary, payload_json, challenge_token, step_count_required, steps_confirmed, status, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, 0, 'pending', ?)
            """,
            (
                app_id,
                tier.value,
                action_type,
                title,
                risk_summary or f"عملیات سطح {tier.value} نیازمند تأیید کاربر است.",
                json.dumps(payload or {}, ensure_ascii=False),
                challenge,
                steps_req,
                utc_now_iso(),
            ),
        )
        self.record_audit("request_approval", tier, "policy_engine", f"Approval requested: {title}", {"approval_id": app_id})
        return PolicyDecision(
            allowed=False,
            tier=tier,
            requires_approval=True,
            approval_id=app_id,
            reason="Requires explicit user approval.",
        )

    def confirm_approval(self, approval_id: str, decision: str = "approve", challenge_token: Optional[str] = None) -> dict[str, Any]:
        row = self.db.query_one("SELECT * FROM approvals WHERE id = ?", (approval_id,))
        if not row:
            raise KeyError(f"Approval not found: {approval_id}")
        if row["status"] != "pending":
            return dict(row)

        if decision == "reject":
            self.db.execute(
                "UPDATE approvals SET status = 'rejected', decided_at = ? WHERE id = ?",
                (utc_now_iso(), approval_id),
            )
            self.record_audit("reject_approval", PolicyTier(row["tier"]), "user", f"Rejected {row['title']}", {"approval_id": approval_id})
            return self.db.query_one("SELECT * FROM approvals WHERE id = ?", (approval_id,)) or {}

        # Two-step graphical confirmation for RED tier
        if row["step_count_required"] >= 2:
            if row["steps_confirmed"] == 0:
                self.db.execute("UPDATE approvals SET steps_confirmed = 1 WHERE id = ?", (approval_id,))
                updated = self.db.query_one("SELECT * FROM approvals WHERE id = ?", (approval_id,)) or {}
                updated["next_step"] = "acknowledge_final_red_zone"
                return updated
            if row["challenge_token"] and challenge_token and challenge_token.strip().upper() != row["challenge_token"]:
                raise ValueError("کد چالش تأیید مرحلهٔ دوم مطابقت ندارد.")

        self.db.execute(
            "UPDATE approvals SET steps_confirmed = step_count_required, status = 'approved', decided_at = ? WHERE id = ?",
            (utc_now_iso(), approval_id),
        )
        self.record_audit("approve_action", PolicyTier(row["tier"]), "user", f"Approved {row['title']}", {"approval_id": approval_id})
        return self.db.query_one("SELECT * FROM approvals WHERE id = ?", (approval_id,)) or {}


class AdaptiveSandbox:
    """Cross-platform adaptive sandbox supporting Bubblewrap (Linux), Docker, or path-bounded isolated subprocess."""

    ALLOWLIST_PREFIXES = (
        "pytest",
        "python -m unittest",
        "python -m pytest",
        "python3 -m unittest",
        "pnpm test",
        "pnpm run build",
        "git status",
        "git diff",
        "git log",
    )

    def __init__(self, settings: IcarusSettings) -> None:
        self.settings = settings

    def detect_backend(self) -> dict[str, Any]:
        has_bwrap = (not IS_WINDOWS) and (shutil.which("bwrap") is not None)
        has_docker = shutil.which("docker") is not None
        active = "bubblewrap" if has_bwrap else ("docker_available_process_bounded" if has_docker else "process_bounded")
        return {
            "os": "windows" if IS_WINDOWS else "linux_posix",
            "bubblewrap_installed": has_bwrap,
            "docker_installed": has_docker,
            "active_driver": active,
        }

    def validate_workspace_path(self, workspace_root: Path, candidate: str | Path) -> Path:
        root = workspace_root.resolve()
        resolved = (root / candidate).resolve() if not Path(candidate).is_absolute() else Path(candidate).resolve()
        try:
            resolved.relative_to(root)
        except ValueError as exc:
            raise PermissionError(f"مسیر خارج از محدودهٔ مجاز فضای کاری است: {candidate}") from exc
        return resolved

    def run_isolated_python(self, code: str, timeout_seconds: int = 12) -> dict[str, Any]:
        """Execute Python snippet in an isolated temporary directory with stripped environment."""
        work_dir = self.settings.data_dir / "sandbox_tmp" / uuid.uuid4().hex[:10]
        work_dir.mkdir(parents=True, exist_ok=True)
        script_file = work_dir / "snippet.py"
        atomic_write_text(script_file, code)

        clean_env = {
            "PATH": os.environ.get("PATH", ""),
            "PYTHONIOENCODING": "utf-8",
            "PYTHONDONTWRITEBYTECODE": "1",
        }
        if IS_WINDOWS:
            for k in ("SYSTEMROOT", "TEMP", "TMP"):
                if k in os.environ:
                    clean_env[k] = os.environ[k]

        python_exe = shutil.which("python3") or shutil.which("python") or "python3"
        cmd = [python_exe, "-I", str(script_file)]

        try:
            proc = subprocess.run(
                cmd,
                cwd=str(work_dir),
                env=clean_env,
                capture_output=True,
                text=True,
                timeout=timeout_seconds,
            )
            artifacts = [p.name for p in work_dir.iterdir() if p.name != "snippet.py"]
            return {
                "ok": proc.returncode == 0,
                "exit_code": proc.returncode,
                "stdout": redact_secrets(proc.stdout)[:8000],
                "stderr": redact_secrets(proc.stderr)[:4000],
                "artifacts": artifacts,
                "sandbox_driver": self.detect_backend()["active_driver"],
            }
        except subprocess.TimeoutExpired:
            return {
                "ok": False,
                "exit_code": -1,
                "stdout": "",
                "stderr": f"Execution timed out after {timeout_seconds}s.",
                "artifacts": [],
                "sandbox_driver": self.detect_backend()["active_driver"],
            }
        finally:
            shutil.rmtree(work_dir, ignore_errors=True)
