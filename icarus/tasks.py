from __future__ import annotations

import json
import re
import uuid
from datetime import date, datetime, timedelta, timezone
from typing import Any, Optional

from .config import IcarusSettings, redact_secrets, utc_now_iso
from .db import IcarusDB
from .jalali import describe_date, parse_persian_natural_date
from .memory import MindMemoryEngine
from .policy import CapabilityPolicyEngine

PRIORITY_RANK = {"critical": 0, "high": 1, "normal": 2, "low": 3}
ACTIVE_STATUSES = ("inbox", "next", "in_progress", "waiting")


def advance_dag_node_state(
    nodes: list[dict[str, Any]], dag_node_id: str
) -> tuple[list[dict[str, Any]], bool]:
    """Return an updated DAG node snapshot and whether every node is complete.

    This pure transition helper performs no database writes, task creation, or
    exports, so callers can validate the state change before persisting it.
    """
    updated_nodes = [dict(node) for node in nodes]
    for node in updated_nodes:
        if node.get("id") == dag_node_id:
            node["status"] = "completed"
    return updated_nodes, all(node.get("status") == "completed" for node in updated_nodes)


def refresh_dag_node_readiness(
    nodes: list[dict[str, Any]],
) -> tuple[list[dict[str, Any]], list[str]]:
    """Return a copied DAG snapshot and IDs of nodes whose dependencies are complete.

    Completed nodes remain terminal. Other nodes are ready only when all declared
    dependencies are completed. This helper has no database or task-store effects.
    """
    updated_nodes = [dict(node) for node in nodes]
    completed_ids = {node.get("id") for node in updated_nodes if node.get("status") == "completed"}
    ready_ids: list[str] = []
    for node in updated_nodes:
        if node.get("status") == "completed":
            continue
        dependencies = node.get("depends_on", [])
        # Malformed persisted DAG data must fail closed instead of raising or
        # treating a string as an iterable of dependency IDs.
        is_ready = isinstance(dependencies, list) and all(
            isinstance(dependency, str) and dependency in completed_ids
            for dependency in dependencies
        )
        node["status"] = "ready" if is_ready else "blocked"
        if is_ready and isinstance(node.get("id"), str):
            ready_ids.append(node["id"])
    return updated_nodes, ready_ids

class UnifiedTaskAndDagEngine:
    """
    Unified SQLite Task Store + Idea Architect DAG Live Sync + Strategic Time Coach:
    - Backward-compatible snapshots for `GET /api/v1/tasks` and `GET /api/v2/tasks`
    - Two-way sync between Idea Architect DAG leaf nodes and Global Left Task Drawer
    - Auto Time-Blocking, Overload Warnings, Pomodoro Focus Logger & Nightly Auto-Reschedule
    """

    def __init__(
        self,
        db: IcarusDB,
        settings: IcarusSettings,
        policy: CapabilityPolicyEngine,
        memory: MindMemoryEngine,
    ) -> None:
        self.db = db
        self.settings = settings
        self.policy = policy
        self.memory = memory

    @staticmethod
    def _insert_tasks_with_connection(
        connection: Any, rows: list[tuple[Any, ...]]
    ) -> None:
        """Insert prepared task rows within the caller's active transaction."""
        if not connection.in_transaction:
            raise RuntimeError("Task insertion requires an active SQLite transaction")
        if not rows:
            return
        connection.executemany(
            """
            INSERT INTO tasks
            (id, title, description, priority, status, due_at, estimated_minutes, project_id, parent_id, dag_node_id, source, local_only, taxonomy_domain_id, taxonomy_topic_id, tags_json, created_at, updated_at, completed_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            rows,
        )

    @staticmethod
    def _insert_task_with_connection(connection: Any, values: tuple[Any, ...]) -> None:
        """Compatibility wrapper for inserting one prepared task row."""
        UnifiedTaskAndDagEngine._insert_tasks_with_connection(connection, [values])

    def create_task(
        self,
        title: str,
        *,
        description: str = "",
        priority: str = "normal",
        status: str = "next",
        due_at: Optional[str] = None,
        estimated_minutes: int = 35,
        project_id: Optional[str] = None,
        parent_id: Optional[str] = None,
        dag_node_id: Optional[str] = None,
        source: str = "user",
        local_only: bool = False,
        tags: Optional[list[str]] = None,
    ) -> dict[str, Any]:
        clean_title = title.strip()
        if not clean_title:
            raise ValueError("Task title cannot be empty.")
        if priority not in PRIORITY_RANK:
            priority = "normal"
        if status not in (*ACTIVE_STATUSES, "completed", "archived"):
            status = "next"

        # Parse conversational Persian date if due_at not explicitly given
        if not due_at:
            parsed_d = parse_persian_natural_date(clean_title)
            if parsed_d:
                due_at = f"{parsed_d.isoformat()}T18:00:00Z"

        tax = self.memory.classify_into_taxonomy(f"{clean_title} {description}")
        final_tags = list(dict.fromkeys((tags or []) + [tax["domain_title"]]))
        tid = f"T-{uuid.uuid4().hex[:12]}"
        now = utc_now_iso()
        completed_at = now if status == "completed" else None

        self.policy.evaluate("task_mutate", f"ثبت کار جدید: {clean_title[:60]}")
        task_values = (
            tid,
            clean_title,
            description,
            priority,
            status,
            due_at,
            max(5, int(estimated_minutes)),
            project_id,
            parent_id,
            dag_node_id,
            source,
            int(local_only),
            tax["domain_id"],
            tax["topic_id"],
            json.dumps(final_tags, ensure_ascii=False),
            now,
            now,
            completed_at,
        )
        with self.db.transaction() as connection:
            self._insert_task_with_connection(connection, task_values)
        self.db.export_snapshots()
        return self.get_task(tid) or {}

    def get_task(self, task_id: str) -> Optional[dict[str, Any]]:
        row = self.db.query_one("SELECT * FROM tasks WHERE id = ?", (task_id,))
        return self._format_task(row) if row else None

    def _format_task(self, r: dict[str, Any]) -> dict[str, Any]:
        due_jalali = None
        if r.get("due_at"):
            try:
                d_part = str(r["due_at"])[:10]
                due_jalali = describe_date(date.fromisoformat(d_part)).jalali_persian_digits
            except Exception:
                due_jalali = None
        return {
            "id": r["id"],
            "title": r["title"],
            "description": r["description"],
            "priority": r["priority"],
            "status": r["status"],
            "due_at": r["due_at"],
            "due_jalali": due_jalali,
            "scheduled_start": r["scheduled_start"],
            "scheduled_end": r["scheduled_end"],
            "estimated_minutes": r["estimated_minutes"],
            "project_id": r["project_id"],
            "parent_id": r["parent_id"],
            "dag_node_id": r["dag_node_id"],
            "source": r["source"],
            "local_only": bool(r["local_only"]),
            "taxonomy_domain_id": r["taxonomy_domain_id"],
            "taxonomy_topic_id": r["taxonomy_topic_id"],
            "tags": json.loads(r.get("tags_json") or "[]"),
            "created_at": r["created_at"],
            "updated_at": r["updated_at"],
            "completed_at": r["completed_at"],
        }

    def list_tasks(self, include_completed: bool = False) -> list[dict[str, Any]]:
        if include_completed:
            rows = self.db.query_all("SELECT * FROM tasks WHERE status != 'archived'")
        else:
            rows = self.db.query_all("SELECT * FROM tasks WHERE status IN ('inbox', 'next', 'in_progress', 'waiting')")

        def sort_key(r: dict[str, Any]) -> tuple[int, str, str]:
            pr = PRIORITY_RANK.get(r["priority"], 2)
            due = r["due_at"] or "9999-12-31T23:59:59Z"
            return (pr, due, r["created_at"])

        rows.sort(key=sort_key)
        return [self._format_task(r) for r in rows]

    def update_task(self, task_id: str, patch: dict[str, Any]) -> dict[str, Any]:
        cur = self.db.query_one("SELECT * FROM tasks WHERE id = ?", (task_id,))
        if not cur:
            raise KeyError(f"Task not found: {task_id}")

        self.policy.evaluate(
            "task_mutate",
            f"بروزرسانی کار: {cur['title'][:50]}",
            payload={"previous_task": {"id": cur["id"], "title": cur["title"], "status": cur["status"], "priority": cur["priority"]}},
        )
        new_title = patch.get("title", cur["title"]).strip()
        new_desc = patch.get("description", cur["description"])
        new_prio = patch.get("priority", cur["priority"])
        new_status = patch.get("status", cur["status"])
        new_due = patch.get("due_at", cur["due_at"])
        if patch.get("snooze_days"):
            base_d = datetime.now(timezone.utc) + timedelta(days=int(patch["snooze_days"]))
            new_due = base_d.replace(microsecond=0).isoformat().replace("+00:00", "Z")
            if new_status == "inbox":
                new_status = "next"

        now = utc_now_iso()
        comp_at = now if new_status == "completed" else (None if new_status in ACTIVE_STATUSES else cur["completed_at"])

        self.db.execute(
            """
            UPDATE tasks
            SET title = ?, description = ?, priority = ?, status = ?, due_at = ?, updated_at = ?, completed_at = ?
            WHERE id = ?
            """,
            (new_title, new_desc, new_prio, new_status, new_due, now, comp_at, task_id),
        )

        # Two-way DAG Sync: if this task belongs to an Idea Architect DAG node and is completed, advance DAG!
        if new_status == "completed" and cur.get("project_id") and cur.get("dag_node_id"):
            self._advance_dag_on_task_complete(cur["project_id"], cur["dag_node_id"])

        self.db.export_snapshots()
        return self.get_task(task_id) or {}

    def record_execution_event(
        self,
        *,
        task_id: str,
        event_id: str,
        run_id: str,
        run_status: str,
        proposed_status: str,
        summary: str,
        created_at: str,
    ) -> dict[str, Any]:
        """Store an immutable, idempotent Harness suggestion without changing the task."""
        if not isinstance(task_id, str) or not 3 <= len(task_id) <= 128:
            raise ValueError("task_id must contain 3 to 128 characters")
        if not isinstance(event_id, str) or re.fullmatch(r"E-[a-f0-9]{32}", event_id) is None:
            raise ValueError("event_id must be E- followed by 32 lowercase hexadecimal characters")
        if not isinstance(run_id, str) or re.fullmatch(r"[a-f0-9]{32}", run_id) is None:
            raise ValueError("run_id must be 32 lowercase hexadecimal characters")
        if run_status not in {"completed", "step_limit"}:
            raise ValueError("run_status must be completed or step_limit")
        expected_status = "completed" if run_status == "completed" else "in_progress"
        if proposed_status != expected_status:
            raise ValueError("proposed_status does not match run_status")
        if not isinstance(summary, str) or len(summary) > 1000:
            raise ValueError("summary must be text of at most 1000 characters")

        try:
            parsed_created_at = datetime.fromisoformat(created_at.replace("Z", "+00:00"))
        except (AttributeError, TypeError, ValueError) as exc:
            raise ValueError("created_at must be an ISO-8601 timestamp") from exc
        if parsed_created_at.tzinfo is None or parsed_created_at.utcoffset() is None:
            raise ValueError("created_at must include a timezone")
        normalized_created_at = (
            parsed_created_at.astimezone(timezone.utc)
            .replace(microsecond=0)
            .isoformat()
            .replace("+00:00", "Z")
        )

        # A retry after a lost HTTP response must not create a second suggestion.
        existing_run = self.db.query_one("SELECT * FROM execution_events WHERE run_id = ?", (run_id,))
        if existing_run:
            if (
                existing_run["task_id"] != task_id
                or existing_run["run_status"] != run_status
                or existing_run["proposed_status"] != proposed_status
                or existing_run["summary"] != redact_secrets(summary)[:1000]
            ):
                raise ValueError("run_id is already associated with a different task or result")
            return {
                "event_id": existing_run["event_id"],
                "run_id": run_id,
                "state": existing_run["state"],
                "created": False,
                "duplicate": True,
            }

        existing_event = self.db.query_one("SELECT * FROM execution_events WHERE event_id = ?", (event_id,))
        if existing_event:
            raise ValueError("event_id is already associated with another execution event")

        task = self.db.query_one("SELECT id, status FROM tasks WHERE id = ?", (task_id,))
        if not task:
            raise KeyError(f"Task not found: {task_id}")
        if task["status"] not in ACTIVE_STATUSES:
            raise ValueError("Only active tasks can receive execution suggestions")

        safe_summary = redact_secrets(summary)[:1000]
        cursor = self.db.execute(
            """
            INSERT INTO execution_events
                (event_id, task_id, run_id, run_status, proposed_status, summary, state, created_at)
            SELECT ?, ?, ?, ?, ?, ?, 'pending', ?
            WHERE NOT EXISTS (
                SELECT 1 FROM execution_events WHERE run_id = ? OR event_id = ?
            )
              AND EXISTS (
                SELECT 1 FROM tasks
                WHERE id = ? AND status IN ('inbox', 'next', 'in_progress', 'waiting')
            )
            """,
            (
                event_id,
                task_id,
                run_id,
                run_status,
                proposed_status,
                safe_summary,
                normalized_created_at,
                run_id,
                event_id,
                task_id,
            ),
        )
        if cursor.rowcount == 1:
            return {
                "event_id": event_id,
                "run_id": run_id,
                "state": "pending",
                "created": True,
                "duplicate": False,
            }

        # The single INSERT...SELECT is atomic; re-read the winner of a concurrent retry.
        existing_run = self.db.query_one("SELECT * FROM execution_events WHERE run_id = ?", (run_id,))
        if existing_run and existing_run["task_id"] == task_id:
            if (
                existing_run["run_status"] == run_status
                and existing_run["proposed_status"] == proposed_status
                and existing_run["summary"] == safe_summary
            ):
                return {
                    "event_id": existing_run["event_id"],
                    "run_id": run_id,
                    "state": existing_run["state"],
                    "created": False,
                    "duplicate": True,
                }
        current_task = self.db.query_one("SELECT id, status FROM tasks WHERE id = ?", (task_id,))
        if not current_task:
            raise KeyError(f"Task not found: {task_id}")
        if current_task["status"] not in ACTIVE_STATUSES:
            raise ValueError("Only active tasks can receive execution suggestions")
        raise ValueError("event_id or run_id is already in use")

    def suggest_next_action(self) -> Optional[dict[str, Any]]:
        active = [t for t in self.list_tasks(include_completed=False) if t["status"] in ("in_progress", "next", "inbox")]
        if not active:
            return None
        top = active[0]
        reasons = []
        if top["priority"] in ("critical", "high"):
            reasons.append(f"اولویت {top['priority']}")
        if top.get("due_jalali"):
            reasons.append(f"موعد: {top['due_jalali']}")
        if top.get("dag_node_id"):
            reasons.append("گام آماده در گراف پروژه (پیش‌نیازها تکمیل شده)")
        if not reasons:
            reasons.append("بالاترین امتیاز آمادگی در صف کارهای فعال")
        return {"task": top, "reason": " • ".join(reasons)}

    # ---------------- Schema-Compliant Task Companion API v1 & v2 ----------------

    def get_public_snapshot(self, version: str = "v2") -> dict[str, Any]:
        active = self.list_tasks(include_completed=False)
        public_tasks = [
            {
                "id": t["id"],
                "title": t["title"],
                "description": t["description"],
                "priority": t["priority"],
                "status": t["status"],
                "due_at": t["due_at"],
                "project_id": t["project_id"],
                "parent_id": t["parent_id"],
                "tags": t["tags"],
                "created_at": t["created_at"],
                "updated_at": t["updated_at"],
            }
            for t in active
        ]
        ev_rows = self.db.query_all("SELECT * FROM execution_events WHERE state = 'pending' ORDER BY created_at ASC")
        pending_events = []
        for ev in ev_rows:
            item: dict[str, Any] = {
                "event_id": ev["event_id"],
                "task_id": ev["task_id"],
                "run_status": ev["run_status"],
                "proposed_status": ev["proposed_status"],
                "summary": ev["summary"][:1000],
                "created_at": ev["created_at"],
            }
            if version == "v2" and ev.get("run_id"):
                item["run_id"] = ev["run_id"]
            pending_events.append(item)

        crit_high = sum(1 for t in public_tasks if t["priority"] in ("critical", "high"))
        return {
            "schema": f"icarus.task-api.{version}",
            "generated_at": utc_now_iso(),
            "tasks": public_tasks,
            "pending_execution_events": pending_events,
            "counts": {
                "active_tasks": len(public_tasks),
                "critical_or_high_tasks": crit_high,
                "pending_execution_events": len(pending_events),
            },
        }

    # ---------------- Idea Architect DAG <-> Global Task Drawer Live Bridge ----------------

    def architect_project_dag(
        self,
        title: str,
        goal: str,
        *,
        custom_steps: Optional[list[dict[str, Any]]] = None,
        local_only: bool = False,
    ) -> dict[str, Any]:
        """
        Decompose a raw idea/project into a validated topological DAG and automatically
        sync ready leaf nodes (no unmet dependencies) into the Left Task Drawer!
        """
        proj_id = f"PRJ-{uuid.uuid4().hex[:10]}"
        now = utc_now_iso()

        if custom_steps:
            nodes = custom_steps
        else:
            nodes = [
                {
                    "id": "N1",
                    "title": f"تحلیل نیازمندی‌ها و مرزهای ریسک: {title}",
                    "phase": "معماری (System 2)",
                    "depends_on": [],
                    "estimated_minutes": 30,
                    "priority": "high",
                    "status": "ready",
                },
                {
                    "id": "N2",
                    "title": f"طراحی قرارداد داده‌ها، API و ساختار ماژول‌های {title}",
                    "phase": "طراحی فنی",
                    "depends_on": ["N1"],
                    "estimated_minutes": 45,
                    "priority": "high",
                    "status": "blocked",
                },
                {
                    "id": "N3",
                    "title": f"پیاده‌سازی هستهٔ اجرایی و منطق اصلی {title}",
                    "phase": "ساخت و کدنویسی",
                    "depends_on": ["N2"],
                    "estimated_minutes": 60,
                    "priority": "critical",
                    "status": "blocked",
                },
                {
                    "id": "N4",
                    "title": f"ساخت رابط کاربری و اتصال سرتاسری {title}",
                    "phase": "تجربهٔ کاربری",
                    "depends_on": ["N2"],
                    "estimated_minutes": 50,
                    "priority": "normal",
                    "status": "blocked",
                },
                {
                    "id": "N5",
                    "title": f"ارزیابی منتقدانه، تست خودکار و تحویل نهایی {title}",
                    "phase": "ممیزی و تست",
                    "depends_on": ["N3", "N4"],
                    "estimated_minutes": 35,
                    "priority": "high",
                    "status": "blocked",
                },
            ]

        edges = []
        for n in nodes:
            for dep in n.get("depends_on", []):
                edges.append({"from": dep, "to": n["id"]})

        self.db.execute(
            """
            INSERT INTO projects_dag (id, title, goal, local_only, status, nodes_json, edges_json, created_at, updated_at)
            VALUES (?, ?, ?, ?, 'active', ?, ?, ?, ?)
            """,
            (proj_id, title, goal, int(local_only), json.dumps(nodes, ensure_ascii=False), json.dumps(edges), now, now),
        )
        self._sync_ready_dag_nodes_to_tasks(proj_id, nodes, local_only=local_only)
        return self.get_project_dag(proj_id) or {}

    def _sync_ready_dag_nodes_to_tasks(self, project_id: str, nodes: list[dict[str, Any]], local_only: bool = False) -> None:
        previous_nodes = nodes
        nodes, ready_node_ids = refresh_dag_node_readiness(nodes)
        ready_ids = set(ready_node_ids)
        changed = nodes != previous_nodes
        for n in nodes:
            if n.get("id") in ready_ids:
                existing = self.db.query_one(
                    "SELECT id FROM tasks WHERE project_id = ? AND dag_node_id = ?",
                    (project_id, n["id"]),
                )
                if not existing:
                    self.create_task(
                        n["title"],
                        description=f"گام خودکار از گراف معمار ایده ({n.get('phase', 'پروژه')})",
                        priority=n.get("priority", "high"),
                        status="next",
                        estimated_minutes=int(n.get("estimated_minutes", 40)),
                        project_id=project_id,
                        dag_node_id=n["id"],
                        source="idea_architect_dag",
                        local_only=local_only,
                        tags=["DAG", n.get("phase", "پروژه")],
                    )
        if changed:
            self.db.execute(
                "UPDATE projects_dag SET nodes_json = ?, updated_at = ? WHERE id = ?",
                (json.dumps(nodes, ensure_ascii=False), utc_now_iso(), project_id),
            )

    def _advance_dag_on_task_complete(self, project_id: str, dag_node_id: str) -> None:
        row = self.db.query_one("SELECT * FROM projects_dag WHERE id = ?", (project_id,))
        if not row:
            return
        nodes, all_done = advance_dag_node_state(
            json.loads(row["nodes_json"] or "[]"), dag_node_id
        )
        self.db.execute(
            "UPDATE projects_dag SET status = ?, nodes_json = ?, updated_at = ? WHERE id = ?",
            ("completed" if all_done else "active", json.dumps(nodes, ensure_ascii=False), utc_now_iso(), project_id),
        )
        self._sync_ready_dag_nodes_to_tasks(project_id, nodes, local_only=bool(row["local_only"]))

    def list_projects_dag(self) -> list[dict[str, Any]]:
        rows = self.db.query_all("SELECT * FROM projects_dag ORDER BY updated_at DESC")
        return [self._format_dag(r) for r in rows]

    def get_project_dag(self, project_id: str) -> Optional[dict[str, Any]]:
        row = self.db.query_one("SELECT * FROM projects_dag WHERE id = ?", (project_id,))
        return self._format_dag(row) if row else None

    def _format_dag(self, r: dict[str, Any]) -> dict[str, Any]:
        nodes = json.loads(r["nodes_json"] or "[]")
        done = sum(1 for n in nodes if n.get("status") == "completed")
        return {
            "id": r["id"],
            "title": r["title"],
            "goal": r["goal"],
            "local_only": bool(r["local_only"]),
            "status": r["status"],
            "progress_pct": int((done / len(nodes)) * 100) if nodes else 0,
            "nodes": nodes,
            "edges": json.loads(r["edges_json"] or "[]"),
            "created_at": r["created_at"],
            "updated_at": r["updated_at"],
        }

    # ---------------- Strategic Time Coach: Auto Time-Blocking & Nightly Review ----------------

    def auto_time_block_today(self, target_date: Optional[date] = None, work_start_hour: int = 9, work_end_hour: int = 18) -> dict[str, Any]:
        """Schedule highest-priority active tasks into conflict-free focus blocks & critique capacity overload."""
        d = target_date or datetime.now(timezone.utc).date()
        active = [t for t in self.list_tasks(include_completed=False) if t["status"] in ("in_progress", "next")]
        existing_events = self.db.query_all(
            "SELECT * FROM calendar_events WHERE substr(start_at, 1, 10) = ? ORDER BY start_at ASC",
            (d.isoformat(),),
        )

        cursor_dt = datetime(d.year, d.month, d.day, work_start_hour, 0, tzinfo=timezone.utc)
        end_limit = datetime(d.year, d.month, d.day, work_end_hour, 0, tzinfo=timezone.utc)

        scheduled_blocks = []
        total_demand_minutes = sum(int(t.get("estimated_minutes", 35)) for t in active)

        for t in active:
            dur = timedelta(minutes=int(t.get("estimated_minutes", 35)))
            # Advance cursor past overlapping existing events
            for ev in existing_events:
                try:
                    ev_s = datetime.fromisoformat(ev["start_at"].replace("Z", "+00:00"))
                    ev_e = datetime.fromisoformat(ev["end_at"].replace("Z", "+00:00"))
                    if cursor_dt < ev_e and (cursor_dt + dur) > ev_s:
                        cursor_dt = ev_e + timedelta(minutes=10)
                except Exception:
                    continue

            if cursor_dt + dur > end_limit:
                break

            s_iso = cursor_dt.replace(microsecond=0).isoformat().replace("+00:00", "Z")
            e_iso = (cursor_dt + dur).replace(microsecond=0).isoformat().replace("+00:00", "Z")
            ev_id = f"CAL-{uuid.uuid4().hex[:10]}"
            now = utc_now_iso()
            self.db.execute(
                """
                INSERT INTO calendar_events (id, title, description, start_at, end_at, task_id, source, is_focus_block, created_at, updated_at)
                VALUES (?, ?, ?, ?, ?, ?, 'time_coach', 1, ?, ?)
                """,
                (ev_id, f"🎯 تمرکز: {t['title']}", "بلوک زمانی خودکار مربی زمان ایکاروس", s_iso, e_iso, t["id"], now, now),
            )
            self.db.execute(
                "UPDATE tasks SET scheduled_start = ?, scheduled_end = ?, updated_at = ? WHERE id = ?",
                (s_iso, e_iso, now, t["id"]),
            )
            scheduled_blocks.append({"event_id": ev_id, "task_id": t["id"], "title": t["title"], "start_at": s_iso, "end_at": e_iso})
            cursor_dt = cursor_dt + dur + timedelta(minutes=10)  # 10-min recovery buffer

        critique = None
        if total_demand_minutes > 360:
            critique = (
                f"⚠️ هشدار مشاور منتقد: مجموع کارهای باز شما ({total_demand_minutes} دقیقه) از سقف واقع‌بینانهٔ کار عمیق روزانه "
                f"(۳۶۰ دقیقه) بیشتر است. اکیداً توصیه می‌کنم کارهای با اولویت پایین‌تر را به فردا منتقل یا به لشکر ایجنت‌ها واگذار کنید."
            )

        return {
            "date": describe_date(d).to_dict(),
            "scheduled_count": len(scheduled_blocks),
            "blocks": scheduled_blocks,
            "total_demand_minutes": total_demand_minutes,
            "critical_advisor_warning": critique,
        }

    def nightly_reschedule_unfinished(self) -> dict[str, Any]:
        """Move overdue/today unfinished tasks cleanly to tomorrow morning with audit trail."""
        today_iso = datetime.now(timezone.utc).date().isoformat()
        tomorrow = datetime.now(timezone.utc).date() + timedelta(days=1)
        tomorrow_due = f"{tomorrow.isoformat()}T10:00:00Z"
        moved = []
        for t in self.list_tasks(include_completed=False):
            if t.get("due_at") and str(t["due_at"])[:10] <= today_iso:
                self.update_task(t["id"], {"due_at": tomorrow_due, "status": "next"})
                moved.append(t["id"])
        return {
            "rescheduled_count": len(moved),
            "moved_task_ids": moved,
            "new_target_jalali": describe_date(tomorrow).jalali_persian_digits,
        }
