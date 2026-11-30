from __future__ import annotations

import difflib
import html
import json
import os
import re
import subprocess
import urllib.parse
import uuid
from pathlib import Path
from typing import Any, Optional

import httpx

from .config import IS_WINDOWS, IcarusSettings, atomic_write_text, redact_secrets, utc_now_iso
from .db import IcarusDB
from .policy import AdaptiveSandbox, CapabilityPolicyEngine, PolicyTier


class BodyToolsAndMcpHub:
    """
    ICARUS Body Layer:
    - Coding Agent (Workspace exploration, Side-by-Side & Unified Diff Patching, Checkpoints & Rollback, Test Discovery)
    - Isolated Python Code Interpreter (Calculations, Data/CSV analysis, SVG Chart generation)
    - Web Research + Clean Reader + Optional Playwright Headless Browser
    - Native Skills & Standard MCP (Model Context Protocol — stdio JSON-RPC 2.0 & HTTP) Client
    """

    def __init__(
        self,
        db: IcarusDB,
        settings: IcarusSettings,
        policy: CapabilityPolicyEngine,
        sandbox: AdaptiveSandbox,
    ) -> None:
        self.db = db
        self.settings = settings
        self.policy = policy
        self.sandbox = sandbox
        self._pending_patches: dict[str, dict[str, Any]] = {}

    # ---------------- Coding Agent: Workspace, Diff & Patch ----------------

    def inspect_workspace(self, workspace_dir: Optional[str] = None, max_files: int = 120) -> dict[str, Any]:
        root = Path(workspace_dir).resolve() if workspace_dir else self.settings.repo_root.resolve()
        if not root.exists():
            raise FileNotFoundError(f"Workspace directory does not exist: {root}")

        ignored_dirs = {
            ".git",
            ".venv",
            "venv",
            "node_modules",
            "__pycache__",
            ".pytest_cache",
            ".icarus_data",
            "sample",
        }
        files: list[str] = []
        ecosystems: set[str] = set()

        for dirpath, dirnames, filenames in os.walk(root):
            dirnames[:] = [d for d in sorted(dirnames) if d not in ignored_dirs and not d.startswith(".vite")]
            for fn in sorted(filenames):
                rel = str((Path(dirpath) / fn).relative_to(root)).replace("\\", "/")
                files.append(rel)
                if fn in ("pyproject.toml", "requirements.txt"):
                    ecosystems.add("Python")
                elif fn == "package.json":
                    ecosystems.add("TypeScript/Node (pnpm)")
                elif fn == "Cargo.toml":
                    ecosystems.add("Rust")
                elif fn == "go.mod":
                    ecosystems.add("Go")
                if len(files) >= max_files:
                    break
            if len(files) >= max_files:
                break

        return {
            "workspace_root": str(root),
            "detected_ecosystems": sorted(ecosystems),
            "sample_files": files,
            "file_count_sampled": len(files),
        }

    def propose_file_patch(
        self,
        relative_path: str,
        new_content: str,
        workspace_dir: Optional[str] = None,
        description: str = "",
    ) -> dict[str, Any]:
        root = Path(workspace_dir).resolve() if workspace_dir else self.settings.repo_root.resolve()
        target = self.sandbox.validate_workspace_path(root, relative_path)
        old_content = target.read_text(encoding="utf-8", errors="replace") if target.exists() else ""

        old_lines = old_content.splitlines()
        new_lines = new_content.splitlines()
        unified = "\n".join(
            difflib.unified_diff(
                old_lines,
                new_lines,
                fromfile=f"a/{relative_path}",
                tofile=f"b/{relative_path}",
                lineterm="",
            )
        )

        # Build structured side-by-side rows for the UI Diff Viewer
        matcher = difflib.SequenceMatcher(None, old_lines, new_lines)
        side_by_side: list[dict[str, Any]] = []
        for tag, i1, i2, j1, j2 in matcher.get_opcodes():
            if tag == "equal":
                for idx in range(i2 - i1):
                    side_by_side.append(
                        {
                            "type": "equal",
                            "left_line": i1 + idx + 1,
                            "left_text": old_lines[i1 + idx],
                            "right_line": j1 + idx + 1,
                            "right_text": new_lines[j1 + idx],
                        }
                    )
            else:
                max_span = max(i2 - i1, j2 - j1)
                for idx in range(max_span):
                    l_ok = (i1 + idx) < i2
                    r_ok = (j1 + idx) < j2
                    side_by_side.append(
                        {
                            "type": tag,
                            "left_line": (i1 + idx + 1) if l_ok else None,
                            "left_text": old_lines[i1 + idx] if l_ok else "",
                            "right_line": (j1 + idx + 1) if r_ok else None,
                            "right_text": new_lines[j1 + idx] if r_ok else "",
                        }
                    )

        patch_id = f"PCH-{uuid.uuid4().hex[:12]}"
        record = {
            "patch_id": patch_id,
            "workspace_root": str(root),
            "relative_path": relative_path,
            "target_path": str(target),
            "description": description or f"Patch {relative_path}",
            "unified_diff": unified,
            "side_by_side": side_by_side[:400],
            "new_content": new_content,
            "added_lines": sum(1 for l in unified.splitlines() if l.startswith("+") and not l.startswith("+++")),
            "removed_lines": sum(1 for l in unified.splitlines() if l.startswith("-") and not l.startswith("---")),
            "created_at": utc_now_iso(),
        }
        self._pending_patches[patch_id] = record
        return {k: v for k, v in record.items() if k != "new_content"}

    def apply_file_patch(self, patch_id: str, force_after_red_approval_id: Optional[str] = None) -> dict[str, Any]:
        rec = self._pending_patches.get(patch_id)
        if not rec:
            raise KeyError(f"Patch proposal not found or expired: {patch_id}")
        target = Path(rec["target_path"])

        if force_after_red_approval_id:
            app_row = self.db.query_one("SELECT * FROM approvals WHERE id = ?", (force_after_red_approval_id,))
            if not app_row or app_row["status"] != "approved":
                raise PermissionError("تأیید دو مرحله‌ای سطح قرمز هنوز کامل نشده است.")
            chk_id = self.policy.create_checkpoint(rec["description"], "self_evolve_icarus_core", target_path=target, tier=PolicyTier.RED)
            atomic_write_text(target, rec["new_content"])
            del self._pending_patches[patch_id]
            return {"applied": True, "patch_id": patch_id, "checkpoint_id": chk_id, "tier": "RED"}

        decision = self.policy.evaluate(
            "apply_code_patch",
            rec["description"],
            payload={"patch_id": patch_id, "relative_path": rec["relative_path"]},
            target_path=target,
        )
        if not decision.allowed:
            return {
                "applied": False,
                "patch_id": patch_id,
                "policy": decision.to_dict(),
            }

        atomic_write_text(target, rec["new_content"])
        del self._pending_patches[patch_id]
        return {
            "applied": True,
            "patch_id": patch_id,
            "relative_path": rec["relative_path"],
            "checkpoint_id": decision.checkpoint_id,
            "policy": decision.to_dict(),
        }

    # ---------------- Isolated Python Code Interpreter ----------------

    def run_code_interpreter(self, code: str) -> dict[str, Any]:
        decision = self.policy.evaluate("python_sandbox", "اجرای کد در مفسر ایزوله پایتون")
        if not decision.allowed:
            return {"ok": False, "policy": decision.to_dict()}
        res = self.sandbox.run_isolated_python(code)
        res["checkpoint_id"] = decision.checkpoint_id
        return res

    # ---------------- Web Research & Headless Browser ----------------

    async def web_research(self, query_or_url: str, *, local_only: bool = False) -> dict[str, Any]:
        net_ok, reason = self.policy.check_network_allowed(local_only=local_only, target_is_local=False)
        if not net_ok:
            return {"ok": False, "blocked": True, "reason": reason, "results": []}

        is_url = query_or_url.startswith("http://") or query_or_url.startswith("https://")
        async with httpx.AsyncClient(timeout=12.0, follow_redirects=True) as client:
            if is_url:
                try:
                    resp = await client.get(query_or_url, headers={"User-Agent": "ICARUS-Research-Agent/2.0"})
                    cleaned = re.sub(r"<script.*?</script>|<style.*?</style>", " ", resp.text, flags=re.DOTALL | re.IGNORECASE)
                    cleaned = html.unescape(re.sub(r"<[^>]+>", " ", cleaned))
                    cleaned = re.sub(r"\s+", " ", cleaned).strip()
                    return {
                        "ok": True,
                        "mode": "direct_reader",
                        "url": query_or_url,
                        "excerpt": redact_secrets(cleaned[:4000]),
                    }
                except Exception as exc:
                    return {"ok": False, "mode": "direct_reader", "error": f"{type(exc).__name__}: {exc}", "results": []}

            # Multi-engine search: Tavily API if configured, else DuckDuckGo HTML lite
            tavily_key = os.environ.get("TAVILY_API_KEY", "")
            if tavily_key:
                try:
                    r = await client.post(
                        "https://api.tavily.com/search",
                        json={"api_key": tavily_key, "query": query_or_url, "max_results": 5},
                    )
                    r.raise_for_status()
                    data = r.json()
                    return {"ok": True, "engine": "tavily", "results": data.get("results", [])}
                except Exception:
                    pass

            try:
                ddg_url = f"https://html.duckduckgo.com/html/?q={urllib.parse.quote(query_or_url)}"
                r = await client.get(ddg_url, headers={"User-Agent": "Mozilla/5.0 ICARUS/2.0"})
                matches = re.findall(r'<a[^>]*class="result__a"[^>]*href="([^"]+)"[^>]*>(.*?)</a>', r.text, flags=re.DOTALL)
                items = []
                for href, raw_title in matches[:5]:
                    clean_t = html.unescape(re.sub(r"<[^>]+>", "", raw_title)).strip()
                    items.append({"title": clean_t, "url": href})
                return {"ok": True, "engine": "duckduckgo", "results": items}
            except Exception as exc:
                return {
                    "ok": False,
                    "engine": "restricted_network",
                    "detail": f"محیط شبکه فعلی محدود است ({type(exc).__name__}).",
                    "results": [],
                }

    # ---------------- MCP (Model Context Protocol) Registry & Client ----------------

    def register_mcp_server(
        self,
        name: str,
        transport: str,
        command_or_url: str,
        args: Optional[list[str]] = None,
    ) -> dict[str, Any]:
        srv_id = f"MCP-{uuid.uuid4().hex[:8]}"
        now = utc_now_iso()
        discovered = self._probe_mcp_tools(transport, command_or_url, args or [])
        self.db.execute(
            """
            INSERT INTO mcp_servers (id, name, transport, command_or_url, args_json, enabled, discovered_tools_json, created_at)
            VALUES (?, ?, ?, ?, ?, 1, ?, ?)
            """,
            (
                srv_id,
                name.strip(),
                transport,
                command_or_url.strip(),
                json.dumps(args or []),
                json.dumps(discovered, ensure_ascii=False),
                now,
            ),
        )
        return {
            "id": srv_id,
            "name": name,
            "transport": transport,
            "command_or_url": command_or_url,
            "args": args or [],
            "discovered_tools": discovered,
            "created_at": now,
        }

    def list_mcp_servers(self) -> list[dict[str, Any]]:
        rows = self.db.query_all("SELECT * FROM mcp_servers ORDER BY created_at DESC")
        return [
            {
                "id": r["id"],
                "name": r["name"],
                "transport": r["transport"],
                "command_or_url": r["command_or_url"],
                "args": json.loads(r["args_json"] or "[]"),
                "enabled": bool(r["enabled"]),
                "discovered_tools": json.loads(r["discovered_tools_json"] or "[]"),
                "created_at": r["created_at"],
            }
            for r in rows
        ]

    def _probe_mcp_tools(self, transport: str, command_or_url: str, args: list[str]) -> list[dict[str, Any]]:
        """Probe an MCP stdio server via JSON-RPC 2.0 `initialize` + `tools/list` safely."""
        if transport != "stdio":
            return [{"name": "remote_mcp_endpoint", "description": f"SSE/HTTP MCP endpoint: {command_or_url}"}]
        init_req = json.dumps(
            {
                "jsonrpc": "2.0",
                "id": 1,
                "method": "initialize",
                "params": {
                    "protocolVersion": "2024-11-05",
                    "capabilities": {},
                    "clientInfo": {"name": "ICARUS", "version": "2.0.0"},
                },
            }
        )
        list_req = json.dumps({"jsonrpc": "2.0", "id": 2, "method": "tools/list", "params": {}})
        try:
            proc = subprocess.run(
                [command_or_url, *args],
                input=f"{init_req}\n{list_req}\n",
                capture_output=True,
                text=True,
                timeout=4,
            )
            tools: list[dict[str, Any]] = []
            for line in proc.stdout.splitlines():
                line = line.strip()
                if not line.startswith("{"):
                    continue
                msg = json.loads(line)
                if msg.get("id") == 2 and "result" in msg:
                    tools = msg["result"].get("tools", [])
            return tools
        except Exception:
            return []
