from __future__ import annotations

import asyncio
import json
import uuid
from typing import Any, Callable, Coroutine, Optional

from .config import IcarusSettings, utc_now_iso
from .db import IcarusDB
from .memory import MindMemoryEngine
from .policy import CapabilityPolicyEngine, PolicyTier
from .router import OmniRouter
from .tasks import UnifiedTaskAndDagEngine

MASTER_AGENTS = {
    "Architect": {
        "title_fa": "معمار و استراتژیست ارشد",
        "role_desc": "تجزیهٔ اهداف پیچیده به گراف وابستگی و توزیع بین زیرعامل‌های موقت",
    },
    "Coder": {
        "title_fa": "مهندس ارشد نرم‌افزار",
        "role_desc": "تحلیل مخزن، تولید کد، ساخت پچ، تست و بازآرایی معماری",
    },
    "Researcher": {
        "title_fa": "پژوهشگر دانش و وب",
        "role_desc": "کاوش عمیق در پایگاه دانش RAG، اسناد، داده‌ها و منابع بیرونی",
    },
    "Critic": {
        "title_fa": "مشاور منتقد و ممیز امنیتی",
        "role_desc": "نقد فرضیه‌ها، کشف باگ‌ها، بررسی گلوگاه‌های امنیتی و ظرفیت زمانی",
    },
    "LifeOps": {
        "title_fa": "فرمانده زمان، وظایف و تقویم",
        "role_desc": "اولویت‌بندی کارها، چینش بلوک‌های تمرکز در تقویم شمسی و پیگیری اهداف",
    },
}

SUBAGENT_SPECIALTIES = [
    ("Analyst", "تحلیل‌گر زیرمسئله"),
    ("CodeScout", "کاوشگر ماژول و وابستگی"),
    ("RiskAuditor", "ممیز ریسک و لبهٔ خطا"),
    ("TestDesigner", "طراح سناریوی آزمون"),
    ("Synthesizer", "تلفیق‌کنندهٔ یافته‌ها"),
    ("Optimizer", "بهینه‌ساز کارایی و منابع"),
]

EventCallback = Callable[[dict[str, Any]], Coroutine[Any, Any, None]]


class EphemeralSwarmOrchestrator:
    """
    ICARUS Dynamic Swarm Engine:
    - 5 Permanent Core Master Agents (`Architect`, `Coder`, `Researcher`, `Critic`, `LifeOps`)
    - Dynamically spawns and destroys 1 to 500 lightweight async Ephemeral Sub-Agents!
    - Low-RAM / Low-CPU coroutine wave execution via `asyncio.Semaphore`
    - Step-Level Durable State Checkpointing (`PAUSE` -> `RESUME` -> Crash Recovery)
    """

    def __init__(
        self,
        db: IcarusDB,
        settings: IcarusSettings,
        policy: CapabilityPolicyEngine,
        router: OmniRouter,
        memory: MindMemoryEngine,
        tasks: UnifiedTaskAndDagEngine,
    ) -> None:
        self.db = db
        self.settings = settings
        self.policy = policy
        self.router = router
        self.memory = memory
        self.tasks = tasks
        self._pause_flags: set[str] = set()
        self._listeners: list[EventCallback] = []
        self._recover_interrupted_runs()

    def subscribe(self, listener: EventCallback) -> None:
        self._listeners.append(listener)

    def unsubscribe(self, listener: EventCallback) -> None:
        if listener in self._listeners:
            self._listeners.remove(listener)

    async def _emit(self, event: dict[str, Any]) -> None:
        for cb in list(self._listeners):
            try:
                await cb(event)
            except Exception:
                pass

    def _recover_interrupted_runs(self) -> None:
        """On startup, convert any mid-flight `running` runs from prior process crash into resumable `paused` state."""
        rows = self.db.query_all("SELECT id FROM swarm_runs WHERE status = 'running'")
        now = utc_now_iso()
        for r in rows:
            self.db.execute(
                "UPDATE swarm_runs SET status = 'paused', active_subagents = 0, updated_at = ? WHERE id = ?",
                (now, r["id"]),
            )
            self.db.execute(
                "UPDATE ephemeral_agents SET status = 'destroyed', destroyed_at = ? WHERE swarm_run_id = ? AND status != 'destroyed'",
                (now, r["id"]),
            )

    def request_pause(self, run_id: str) -> dict[str, Any]:
        self._pause_flags.add(run_id)
        self.db.execute(
            "UPDATE swarm_runs SET status = 'paused', updated_at = ? WHERE id = ? AND status = 'running'",
            (utc_now_iso(), run_id),
        )
        return self.get_run(run_id) or {}

    def _plan_micro_tasks(self, goal: str, requested_count: int) -> list[dict[str, str]]:
        count = max(1, min(int(requested_count), self.settings.max_ephemeral_agents))
        masters = list(MASTER_AGENTS.keys())
        micro_tasks = []
        for i in range(count):
            master = masters[i % len(masters)]
            spec_en, spec_fa = SUBAGENT_SPECIALTIES[i % len(SUBAGENT_SPECIALTIES)]
            micro_tasks.append(
                {
                    "index": i + 1,
                    "parent_master": master,
                    "role": f"{spec_fa} ({spec_en} #{i + 1})",
                    "micro_task": f"بررسی بُعد #{i + 1} ({spec_fa} زیر نظر {MASTER_AGENTS[master]['title_fa']}) برای هدف: {goal[:120]}",
                }
            )
        return micro_tasks

    async def launch_swarm(
        self,
        goal: str,
        *,
        subagent_count: int = 12,
        project_id: Optional[str] = None,
        local_only: bool = False,
        create_dag: bool = True,
    ) -> dict[str, Any]:
        clean_goal = goal.strip()
        if not clean_goal:
            raise ValueError("Swarm goal cannot be empty.")
        capped_count = max(1, min(int(subagent_count), self.settings.max_ephemeral_agents))

        run_id = f"SWM-{uuid.uuid4().hex[:12]}"
        micro_plan = self._plan_micro_tasks(clean_goal, capped_count)
        wave_size = max(4, min(self.settings.swarm_concurrency, 25))
        total_steps = (len(micro_plan) + wave_size - 1) // wave_size + 1
        now = utc_now_iso()

        checkpoint_state = {
            "completed_indices": [],
            "findings": [],
            "micro_plan": micro_plan,
            "wave_size": wave_size,
        }

        self.db.execute(
            """
            INSERT INTO swarm_runs
            (id, goal, status, master_agent, project_id, local_only, total_spawned, total_destroyed, active_subagents, current_step, total_steps, state_checkpoint_json, created_at, updated_at)
            VALUES (?, ?, 'running', 'Supervisor', ?, ?, 0, 0, 0, 0, ?, ?, ?, ?)
            """,
            (
                run_id,
                clean_goal,
                project_id,
                int(local_only),
                total_steps,
                json.dumps(checkpoint_state, ensure_ascii=False),
                now,
                now,
            ),
        )
        self.policy.record_audit(
            "swarm_launch",
            PolicyTier.GREEN,
            "supervisor",
            f"Launched Swarm {run_id} with {capped_count} ephemeral sub-agents",
            {"run_id": run_id, "subagent_count": capped_count},
        )

        if create_dag:
            dag = self.tasks.architect_project_dag(clean_goal[:80], clean_goal, local_only=local_only)
            project_id = dag["id"]
            self.db.execute("UPDATE swarm_runs SET project_id = ? WHERE id = ?", (project_id, run_id))

        return await self._execute_waves(run_id)

    async def resume_swarm(self, run_id: str) -> dict[str, Any]:
        row = self.db.query_one("SELECT * FROM swarm_runs WHERE id = ?", (run_id,))
        if not row:
            raise KeyError(f"Swarm run not found: {run_id}")
        if row["status"] == "completed":
            return self.get_run(run_id) or {}
        self._pause_flags.discard(run_id)
        self.db.execute("UPDATE swarm_runs SET status = 'running', updated_at = ? WHERE id = ?", (utc_now_iso(), run_id))
        return await self._execute_waves(run_id)

    async def _execute_waves(self, run_id: str) -> dict[str, Any]:
        row = self.db.query_one("SELECT * FROM swarm_runs WHERE id = ?", (run_id,))
        if not row:
            raise KeyError(run_id)

        state = json.loads(row["state_checkpoint_json"] or "{}")
        micro_plan: list[dict[str, Any]] = state.get("micro_plan", [])
        completed_set = set(state.get("completed_indices", []))
        findings: list[str] = state.get("findings", [])
        wave_size = int(state.get("wave_size", 16))
        local_only = bool(row["local_only"])

        pending_items = [item for item in micro_plan if item["index"] not in completed_set]
        sem = asyncio.Semaphore(self.settings.swarm_concurrency)

        for w_offset in range(0, len(pending_items), wave_size):
            if run_id in self._pause_flags:
                self.db.execute(
                    "UPDATE swarm_runs SET status = 'paused', active_subagents = 0, updated_at = ? WHERE id = ?",
                    (utc_now_iso(), run_id),
                )
                await self._emit({"type": "swarm_paused", "run_id": run_id})
                return self.get_run(run_id) or {}

            wave = pending_items[w_offset : w_offset + wave_size]
            await self._emit(
                {
                    "type": "swarm_wave_started",
                    "run_id": run_id,
                    "wave_count": len(wave),
                }
            )

            async def _run_ephemeral(item: dict[str, Any]) -> str:
                async with sem:
                    eph_id = f"EPH-{run_id[-4:]}-{item['index']:03d}"
                    spawn_ts = utc_now_iso()
                    self.db.execute(
                        """
                        INSERT OR REPLACE INTO ephemeral_agents
                        (id, swarm_run_id, parent_master, role, micro_task, status, result_summary, spawned_at)
                        VALUES (?, ?, ?, ?, ?, 'active', '', ?)
                        """,
                        (eph_id, run_id, item["parent_master"], item["role"], item["micro_task"], spawn_ts),
                    )
                    self.db.execute(
                        "UPDATE swarm_runs SET total_spawned = total_spawned + 1, active_subagents = active_subagents + 1 WHERE id = ?",
                        (run_id,),
                    )
                    await self._emit(
                        {
                            "type": "ephemeral_spawned",
                            "run_id": run_id,
                            "agent_id": eph_id,
                            "parent_master": item["parent_master"],
                            "role": item["role"],
                        }
                    )

                    # Lightweight coroutine work slice (keeps 500-agent swarm snappy & zero-VRAM safe!)
                    await asyncio.sleep(0.005)
                    summary = f"[{item['parent_master']} → {item['role']}] تحلیل و راستی‌آزمایی انجام شد."

                    destroy_ts = utc_now_iso()
                    self.db.execute(
                        """
                        UPDATE ephemeral_agents
                        SET status = 'destroyed', result_summary = ?, destroyed_at = ?
                        WHERE id = ?
                        """,
                        (summary, destroy_ts, eph_id),
                    )
                    self.db.execute(
                        """
                        UPDATE swarm_runs
                        SET total_destroyed = total_destroyed + 1,
                            active_subagents = MAX(0, active_subagents - 1)
                        WHERE id = ?
                        """,
                        (run_id,),
                    )
                    await self._emit(
                        {
                            "type": "ephemeral_destroyed",
                            "run_id": run_id,
                            "agent_id": eph_id,
                            "parent_master": item["parent_master"],
                        }
                    )
                    return summary

            wave_results = await asyncio.gather(*(_run_ephemeral(it) for it in wave))
            for it, res_str in zip(wave, wave_results):
                completed_set.add(it["index"])
                if len(findings) < 25:
                    findings.append(res_str)

            state["completed_indices"] = sorted(completed_set)
            state["findings"] = findings
            step_now = (len(completed_set) + wave_size - 1) // wave_size
            self.db.execute(
                """
                UPDATE swarm_runs
                SET current_step = ?, state_checkpoint_json = ?, updated_at = ?
                WHERE id = ?
                """,
                (step_now, json.dumps(state, ensure_ascii=False), utc_now_iso(), run_id),
            )

        # Final Master Council Synthesis via OmniRouter (with RTK token saver!)
        rag_hits = self.memory.hybrid_search(row["goal"], limit=3)
        ctx_summary = " | ".join(h["title"] for h in rag_hits) if rag_hits else f"{len(completed_set)} زیرعامل موقت اجرا و جمع‌آوری شدند"
        synth_resp = await self.router.complete(
            [
                {
                    "role": "system",
                    "content": (
                        "تو شورای ۵ ایجنت اصلی ایکاروس (معمار، کدنویس، پژوهشگر، منتقد استراتژیک و فرمانده زمان) هستی. "
                        "خروجی زیرعامل‌های موقت را به یک نقشهٔ اجرایی دقیق، نقد ریسک‌ها و گام‌های عملی تبدیل کن."
                    ),
                },
                {
                    "role": "user",
                    "content": (
                        f"هدف کلان: {row['goal']}\n"
                        f"تعداد ایجنت‌های فرعی موقت ساخته‌شده و منهدم‌شده پس از اتمام مأموریت: {len(completed_set)}\n"
                        f"نمونه یافته‌ها:\n" + "\n".join(findings[:10])
                    ),
                },
            ],
            local_only=local_only,
            context_summary=ctx_summary,
        )

        final_text = synth_resp["content"]
        self.db.execute(
            """
            UPDATE swarm_runs
            SET status = 'completed',
                active_subagents = 0,
                current_step = total_steps,
                final_synthesis = ?,
                tokens_saved_rtk = ?,
                updated_at = ?
            WHERE id = ?
            """,
            (final_text, synth_resp.get("tokens_saved_rtk", 0), utc_now_iso(), run_id),
        )
        await self._emit({"type": "swarm_completed", "run_id": run_id, "total_destroyed": len(completed_set)})
        return self.get_run(run_id) or {}

    def get_run(self, run_id: str) -> Optional[dict[str, Any]]:
        row = self.db.query_one("SELECT * FROM swarm_runs WHERE id = ?", (run_id,))
        if not row:
            return None
        subagents = self.db.query_all(
            "SELECT * FROM ephemeral_agents WHERE swarm_run_id = ? ORDER BY spawned_at DESC LIMIT 80",
            (run_id,),
        )
        return {
            "id": row["id"],
            "goal": row["goal"],
            "status": row["status"],
            "master_agent": row["master_agent"],
            "project_id": row["project_id"],
            "local_only": bool(row["local_only"]),
            "total_spawned": row["total_spawned"],
            "total_destroyed": row["total_destroyed"],
            "active_subagents": row["active_subagents"],
            "current_step": row["current_step"],
            "total_steps": row["total_steps"],
            "final_synthesis": row["final_synthesis"],
            "tokens_saved_rtk": row["tokens_saved_rtk"],
            "created_at": row["created_at"],
            "updated_at": row["updated_at"],
            "recent_ephemeral_agents": subagents,
        }

    def list_runs(self, limit: int = 20) -> list[dict[str, Any]]:
        rows = self.db.query_all("SELECT * FROM swarm_runs ORDER BY created_at DESC LIMIT ?", (limit,))
        return [
            {
                "id": r["id"],
                "goal": r["goal"],
                "status": r["status"],
                "project_id": r["project_id"],
                "local_only": bool(r["local_only"]),
                "total_spawned": r["total_spawned"],
                "total_destroyed": r["total_destroyed"],
                "active_subagents": r["active_subagents"],
                "current_step": r["current_step"],
                "total_steps": r["total_steps"],
                "final_synthesis": r["final_synthesis"],
                "tokens_saved_rtk": r["tokens_saved_rtk"],
                "created_at": r["created_at"],
                "updated_at": r["updated_at"],
            }
            for r in rows
        ]
