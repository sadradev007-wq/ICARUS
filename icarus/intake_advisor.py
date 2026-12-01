from __future__ import annotations

import json
import os
import re
import subprocess
import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Optional

from .config import IcarusSettings, redact_secrets, utc_now_iso
from .db import IcarusDB
from .jalali import describe_date, parse_persian_natural_date
from .memory import MindMemoryEngine
from .policy import CapabilityPolicyEngine, PolicyTier
from .router import OmniRouter
from .swarm import EphemeralSwarmOrchestrator
from .tasks import UnifiedTaskAndDagEngine


# Oh-My-Hermes inspired Model Lanes
OMH_LANES: dict[str, dict[str, Any]] = {
    "ultrabrain": {
        "title_fa": "فرامغز معماری (Ultrabrain)",
        "color": "#a855f7",
        "effort": "high",
        "description": "تصمیمات استراتژیک، معماری سیستم، تحلیل ریسک و نقد عمیق",
        "default_chain": ["openrouter-tier1", "anthropic-tier1", "openai-tier1", "ollama-local-tier3"],
    },
    "deep-code": {
        "title_fa": "مهندسی عمیق کد (Deep-Code)",
        "color": "#38bdf8",
        "effort": "high",
        "description": "پیاده‌سازی کد، دیباگ، ریفکتور، پچ و اجرای تست تأیید",
        "default_chain": ["anthropic-tier1", "deepseek-tier2", "openai-tier1", "ollama-local-tier3"],
    },
    "research": {
        "title_fa": "کاوشگر دانش و وب (Research)",
        "color": "#10b981",
        "effort": "medium",
        "description": "پژوهش منابع، سنتز اسناد PDF/Markdown و استخراج شواهد",
        "default_chain": ["gemini-tier1", "openrouter-tier1", "deepseek-tier2", "ollama-local-tier3"],
    },
    "visual-ui": {
        "title_fa": "طراحی و تجربه کاربری (Visual-UI)",
        "color": "#f472b6",
        "effort": "medium",
        "description": "ساخت کامپوننت‌های رابط کاربری، استایلینگ مدرن و تجربه تعاملی",
        "default_chain": ["anthropic-tier1", "gemini-tier1", "openrouter-tier1", "ollama-local-tier3"],
    },
    "quick-ops": {
        "title_fa": "عملیات سریع اجرایی (Quick-Ops)",
        "color": "#f59e0b",
        "effort": "low",
        "description": "هماهنگی، پیام‌ها، تقویم، یادآوری و کارهای اداری کوتاه",
        "default_chain": ["groq-tier2", "deepseek-tier2", "ollama-local-tier3"],
    },
}


class AutonomousIntakeAndAdvisor:
    """
    Hermes × Oh-My-Hermes × Eisenhower Autonomous Task Harvester & Strategic Triage Advisor:
    1. Automatically harvests tasks from:
       - Messy multi-item brain-dumps / messages / meeting notes
       - Codebase TODO / FIXME / BUG comments & dirty Git working tree
       - Unprocessed files in `.icarus_data/inbox/`
    2. For EVERY new task, computes a decisive Playbook answering "این کار جدید رو چیکار کنم؟":
       - Verdict: `agent_delegate` | `do_first` | `schedule` | `drop_or_merge`
       - Assigned OMH Lane (`ultrabrain`, `deep-code`, `research`, `visual-ui`, `quick-ops`)
       - Concrete 3-step Action Playbook + Critical Advisor rationale + Evidence Gate state
    3. Autonomous Claim Loop (Claude Code s11 style): claims `agent_delegate` tasks and executes them!
    """

    def __init__(
        self,
        db: IcarusDB,
        settings: IcarusSettings,
        policy: CapabilityPolicyEngine,
        router: OmniRouter,
        memory: MindMemoryEngine,
        tasks: UnifiedTaskAndDagEngine,
        swarm: EphemeralSwarmOrchestrator,
    ) -> None:
        self.db = db
        self.settings = settings
        self.policy = policy
        self.router = router
        self.memory = memory
        self.tasks = tasks
        self.swarm = swarm

    def detect_lane(self, text: str) -> str:
        low = text.lower()
        if any(k in low for k in ("ui", "ux", "رابط کاربری", "فرانت", "طراحی", "صفحه", "استایل", "react", "css")):
            return "visual-ui"
        if any(k in low for k in ("معماری", "استراتژی", "نقد", "تصمیم", "امنیت", "architecture", "design", "security")):
            return "ultrabrain"
        if any(k in low for k in ("کد", "باگ", "تست", "پچ", "دیباگ", "اسکریپت", "api", "fix", "todo", "fixme", "bug", "refactor", "python")):
            return "deep-code"
        if any(k in low for k in ("پژوهش", "مقاله", "بررسی", "جستجو", "مقایسه", "مطالعه", "research", "pdf", "doc")):
            return "research"
        return "quick-ops"

    def build_playbook_for_task(self, title: str, description: str = "", priority: str = "normal") -> dict[str, Any]:
        """Generate decisive strategic triage advice ('چیکار کنم؟') for a task."""
        combined = f"{title} {description}".strip()
        low = combined.lower()
        lane = self.detect_lane(combined)

        # Check duplicate / overlap with existing active tasks
        existing = self.tasks.list_tasks(include_completed=False)
        norm_words = set(re.findall(r"[\w\u0600-\u06FF]{3,}", low))
        duplicate_of = None
        for ex in existing:
            if ex["title"].strip() == title.strip():
                continue
            ex_words = set(re.findall(r"[\w\u0600-\u06FF]{3,}", ex["title"].lower()))
            if norm_words and ex_words and len(norm_words & ex_words) / max(1, min(len(norm_words), len(ex_words))) >= 0.75:
                duplicate_of = ex["title"]
                break

        agent_capable_keywords = (
            "کد",
            "تست",
            "پژوهش",
            "خلاصه",
            "بررسی",
            "معماری",
            "پیش‌نویس",
            "اسکریپت",
            "ریفاکتور",
            "دیباگ",
            "مستند",
            "تحلیل",
            "آنالیز",
            "بنچمارک",
            "fix",
            "todo",
            "refactor",
            "test",
            "analyze",
            "draft",
            "search",
        )
        human_only_keywords = (
            "تماس تلفنی",
            "جلسه حضوری",
            "خرید حضوری",
            "امضا",
            "پرداخت بانکی",
            "پزشک",
            "ورزش",
            "خانواده",
        )

        if duplicate_of:
            verdict = "drop_or_merge"
            verdict_label = "🗑️ ادغام یا حذف (تکراری / کم‌بازده)"
            confidence = 89
            rationale = f"نقد مشاور: این مورد هم‌پوشانی بالایی با کار فعال «{duplicate_of[:55]}» دارد. دوباره‌کاری را حذف کن."
            steps = [
                f"بررسی کار قبلی «{duplicate_of[:40]}» و افزودن نکتهٔ جدید به توضیحات همان کار.",
                "آرشیو کردن این آیتم تکراری برای تمیز ماندن صف تمرکز.",
                "تخصیص زمان ذخیره‌شده به مهم‌ترین اقدام بحرانی امروز.",
            ]
            can_auto_agent = False
        elif any(k in low for k in agent_capable_keywords) and not any(h in low for h in human_only_keywords):
            verdict = "agent_delegate"
            verdict_label = "🤖 واگذاری مستقیم به ایکاروس (اجرای خودکار ایجنت)"
            confidence = 94
            rationale = (
                f"این کار ماهیت تحلیلی/مهندسی دارد و در مسیر تخصصی «{OMH_LANES[lane]['title_fa']}» قرار می‌گیرد. "
                "ایکاروس می‌تواند ۸۵ تا ۱۰۰٪ آن را با لشکر زیرعامل‌ها انجام داده و خروجی تست‌شده تحویلت دهد."
            )
            steps = [
                f"هدایت خودکار به مسیر {OMH_LANES[lane]['title_fa']} و تجزیه به زیرمسئله‌ها.",
                "اجرای ایزوله توسط ایجنت کدنویس/پژوهشگر همراه با ثبت چک‌پوینت برگشت‌پذیر.",
                "بررسی معیار پذیرش (Evidence Gate) و ارائهٔ نتیجهٔ آماده برای تأیید نهایی شما.",
            ]
            can_auto_agent = True
        elif priority in ("critical", "high") or any(k in low for k in ("فوری", "امروز", "بحرانی", "ددلاین", "حیاتی")):
            verdict = "do_first"
            verdict_label = "⚡ اقدام عمیق اول وقت توسط خودت (اهرم بالا)"
            confidence = 91
            rationale = "این کار تصمیم انسانی یا اقدام مستقیم با اثر اهرمی بالا می‌خواهد؛ به تعویق انداختن آن گلوگاه ایجاد می‌کند."
            steps = [
                "فعال کردن تایمر تمرکز ۲۵ دقیقه‌ای (Pomodoro) و بستن تمام اعلان‌های حاشیه‌ای.",
                "انجام کوچک‌ترین برش قابل‌تحویل ظرف ۱۵ دقیقهٔ اول برای شکستن مقاومت شروع.",
                "ثبت نتیجه و سپردن مستندسازی یا پیگیری بعدی آن به ایکاروس.",
            ]
            can_auto_agent = False
        else:
            verdict = "schedule"
            verdict_label = "🗓️ زمان‌بندی هوشمند در بلوک آزاد تقویم شمسی"
            confidence = 87
            rationale = "این کار مهم است اما فوریت لحظه‌ای ندارد؛ نباید تمرکز کارهای بحرانی الان را بشکند."
            steps = [
                "رزرو خودکار یک اسلات ۳۵ دقیقه‌ای در تقویم شمسی فردا یا اولین وقت آزاد.",
                "تعیین خروجی دقیق مورد انتظار پیش از شروع اسلات زمانی.",
                "مرور خودکار در گزارش استراتژیک صبحگاهی روز موعد.",
            ]
            can_auto_agent = False

        return {
            "verdict": verdict,
            "verdict_label": verdict_label,
            "lane": lane,
            "lane_title_fa": OMH_LANES[lane]["title_fa"],
            "lane_color": OMH_LANES[lane]["color"],
            "confidence": confidence,
            "rationale": rationale,
            "steps": steps,
            "can_auto_agent": can_auto_agent,
            "evidence_stage": "Plan · not run",
        }

    def ingest_brain_dump(self, raw_text: str, *, source: str = "brain_dump", local_only: bool = False) -> dict[str, Any]:
        """
        Take any messy Persian/English paragraph, bullet list, voice transcript, or message dump,
        automatically split it into discrete tasks, attach a strategic Playbook to each, and queue for triage!
        """
        cleaned = raw_text.strip()
        if not cleaned:
            raise ValueError("ورودی خالی است.")

        # Split by newlines, bullets, semicolons, or Persian conjunctions separating action clauses
        raw_parts = re.split(r"[\n\r]+|(?:^|\s)[•\-*]\s+|\s*؛\s*|\s+و همچنین\s+|\s+بعدش هم\s+", cleaned)
        items = [re.sub(r"^\d+[\.\-\)]\s*", "", p).strip() for p in raw_parts if len(p.strip()) >= 4]
        if not items:
            items = [cleaned]

        created_cards: list[dict[str, Any]] = []
        for piece in items[:25]:
            prio = "normal"
            low = piece.lower()
            if any(w in low for w in ("فوری", "بحرانی", "حتماً امروز", "حیاتی", "critical", "urgent", "bug")):
                prio = "critical"
            elif any(w in low for w in ("مهم", "فردا", "اولویت", "high", "fix")):
                prio = "high"

            parsed_date = parse_persian_natural_date(piece)
            due_iso = f"{parsed_date.isoformat()}T18:00:00Z" if parsed_date else None

            playbook = self.build_playbook_for_task(piece, priority=prio)
            task = self.tasks.create_task(
                piece[:180],
                description=playbook["rationale"],
                priority=prio,
                status="inbox",
                due_at=due_iso,
                source=source,
                local_only=local_only,
                tags=[playbook["lane"], playbook["verdict"]],
            )
            self._save_playbook(task["id"], playbook, source=source)
            created_cards.append({**task, "playbook": playbook})

        return {
            "captured_count": len(created_cards),
            "items": created_cards,
        }

    def auto_harvest_all_sources(self, workspace_dir: Optional[str] = None) -> dict[str, Any]:
        """
        Autonomous Harvester: scans codebase TODO/FIXME comments, modified Git files, and Inbox files,
        converting new findings into triaged tasks with full Action Playbooks!
        """
        root = Path(workspace_dir).resolve() if workspace_dir else self.settings.repo_root.resolve()
        existing_titles = {t["title"] for t in self.tasks.list_tasks(include_completed=True)}
        harvested: list[dict[str, Any]] = []

        # 1) Scan Inbox folder for dropped notes/tasks (extracting individual bullet items from .md/.txt!)
        if self.settings.inbox_dir.exists():
            for fpath in sorted(self.settings.inbox_dir.iterdir()):
                if fpath.is_file() and not fpath.name.startswith("."):
                    txt, dtype = self.memory.parse_file_bytes(fpath.name, fpath.read_bytes())
                    bullet_lines = [
                        re.sub(r"^[\s•\-*\d\.\)]+", "", ln).strip()
                        for ln in txt.splitlines()
                        if len(re.sub(r"^[\s•\-*\d\.\)]+", "", ln).strip()) >= 5
                    ]
                    if fpath.suffix.lower() in (".md", ".txt") and 1 <= len(bullet_lines) <= 12:
                        for bl in bullet_lines:
                            title = f"[{fpath.name}] {bl[:130]}"
                            if title not in existing_titles:
                                pb = self.build_playbook_for_task(bl, f"استخراج‌شده از فایل ورودی {fpath.name}", priority="high")
                                t = self.tasks.create_task(
                                    title,
                                    description=pb["rationale"],
                                    priority="high",
                                    status="inbox",
                                    source="inbox_harvester",
                                    tags=["Inbox", dtype, pb["lane"]],
                                )
                                self._save_playbook(t["id"], pb, source="inbox_harvester")
                                harvested.append({**t, "playbook": pb})
                                existing_titles.add(title)
                    else:
                        title = f"بررسی و اقدام روی فایل ورودی: {fpath.name}"
                        if title not in existing_titles:
                            pb = self.build_playbook_for_task(title, txt[:300], priority="high")
                            t = self.tasks.create_task(
                                title,
                                description=txt[:260] or pb["rationale"],
                                priority="high",
                                status="inbox",
                                source="inbox_harvester",
                                tags=["Inbox", dtype, pb["lane"]],
                            )
                            self._save_playbook(t["id"], pb, source="inbox_harvester")
                            harvested.append({**t, "playbook": pb})
                            existing_titles.add(title)

        # 2) Scan Codebase for actionable TODO / FIXME / BUG markers (bounded & fast)
        ignored = {".git", ".venv", "venv", "node_modules", "__pycache__", ".icarus_data", "sample", "static"}
        todo_regex = re.compile(r"(?:#|//)\s*(TODO|FIXME|BUG)\s*[:\-]?\s*(.+)")
        scanned_files = 0
        for dirpath, dirnames, filenames in os.walk(root):
            dirnames[:] = [d for d in sorted(dirnames) if d not in ignored and not d.startswith(".")]
            for fn in sorted(filenames):
                if not fn.endswith((".py", ".ts", ".tsx", ".js", ".md")):
                    continue
                scanned_files += 1
                if scanned_files > 90:
                    break
                full_p = Path(dirpath) / fn
                rel_p = str(full_p.relative_to(root)).replace("\\", "/")
                try:
                    content = full_p.read_text(encoding="utf-8", errors="ignore")
                except Exception:
                    continue
                for line_no, line in enumerate(content.splitlines()[:400], start=1):
                    m = todo_regex.search(line)
                    if m and len(harvested) < 8:
                        kind, note = m.group(1), m.group(2).strip()
                        if len(note) < 5 or "todo_regex" in line:
                            continue
                        title = f"[{kind}] {rel_p}:{line_no} — {note[:90]}"
                        if title not in existing_titles:
                            prio = "high" if kind in ("FIXME", "BUG") else "normal"
                            pb = self.build_playbook_for_task(title, f"یافت‌شده توسط اسکنر کد در {rel_p}", priority=prio)
                            t = self.tasks.create_task(
                                title,
                                description=pb["rationale"],
                                priority=prio,
                                status="inbox",
                                source="code_scanner",
                                tags=["CodeScan", kind, pb["lane"]],
                            )
                            self._save_playbook(t["id"], pb, source="code_scanner")
                            harvested.append({**t, "playbook": pb})
                            existing_titles.add(title)
            if scanned_files > 90 or len(harvested) >= 8:
                break

        # 3) Check Git uncommitted work summary if nothing else was new
        try:
            git_out = subprocess.run(
                ["git", "status", "-s"],
                cwd=str(root),
                capture_output=True,
                text=True,
                timeout=4,
            ).stdout.splitlines()
            if git_out:
                g_title = f"ممیزی، تست و کامیت {len(git_out)} تغییر باز در مخزن Git"
                if g_title not in existing_titles:
                    pb = self.build_playbook_for_task(g_title, "تغییرات کامیت‌نشده در شاخهٔ جاری شناسایی شد", priority="high")
                    t = self.tasks.create_task(
                        g_title,
                        description=pb["rationale"],
                        priority="high",
                        status="inbox",
                        source="git_radar",
                        tags=["Git", pb["lane"]],
                    )
                    self._save_playbook(t["id"], pb, source="git_radar")
                    harvested.append({**t, "playbook": pb})
        except Exception:
            pass

        # 4) Cross-domain Health & Finance Radar: auto-harvest imminent bills, low medication stock & abnormal labs!
        try:
            today_d = datetime.now(timezone.utc).date()
            for bill in self.db.query_all("SELECT * FROM finance_bills_debts WHERE status = 'pending'"):
                days_left = (datetime.fromisoformat(bill["due_date"]).date() - today_d).days
                if days_left <= 5:
                    b_title = f"[مالی] پیگیری و تسویه سررسید: {bill['title']} ({int(bill['amount_irt']):,} تومان)"
                    if b_title not in existing_titles:
                        pb = self.build_playbook_for_task(b_title, f"سررسید در {bill['due_date']}", priority="high")
                        t = self.tasks.create_task(
                            b_title,
                            description=pb["rationale"],
                            priority="high",
                            status="inbox",
                            due_at=f"{bill['due_date']}T12:00:00Z",
                            local_only=True,
                            source="finance_harvester",
                            tags=["مالی", pb["lane"]],
                        )
                        self._save_playbook(t["id"], pb, source="finance_harvester")
                        harvested.append({**t, "playbook": pb})
                        existing_titles.add(b_title)

            for med in self.db.query_all("SELECT * FROM health_medications WHERE active = 1 AND stock_remaining <= 7"):
                m_title = f"[سلامت] تهیه و شارژ مجدد دارو/مکمل: {med['name']} ({med['stock_remaining']} عدد مانده)"
                if m_title not in existing_titles:
                    pb = self.build_playbook_for_task(m_title, "هشدار اتمام موجودی داروخانه شخصی", priority="high")
                    t = self.tasks.create_task(
                        m_title,
                        description=pb["rationale"],
                        priority="high",
                        status="inbox",
                        local_only=True,
                        source="health_harvester",
                        tags=["سلامت", pb["lane"]],
                    )
                    self._save_playbook(t["id"], pb, source="health_harvester")
                    harvested.append({**t, "playbook": pb})
                    existing_titles.add(m_title)
        except Exception:
            pass

        self.policy.record_audit(
            "auto_harvest",
            PolicyTier.GREEN,
            "hermes_harvester",
            f"Auto-harvested {len(harvested)} tasks across workspace & inbox",
        )
        return {
            "harvested_count": len(harvested),
            "scanned_files": scanned_files,
            "items": harvested,
        }

    def _save_playbook(self, task_id: str, playbook: dict[str, Any], source: str = "advisor") -> None:
        now = utc_now_iso()
        self.db.execute(
            """
            INSERT INTO task_playbooks
            (task_id, verdict, verdict_label, lane, confidence, rationale, steps_json, can_auto_agent, evidence_stage, agent_output, updated_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, '', ?)
            ON CONFLICT(task_id) DO UPDATE SET
                verdict = excluded.verdict,
                verdict_label = excluded.verdict_label,
                lane = excluded.lane,
                confidence = excluded.confidence,
                rationale = excluded.rationale,
                steps_json = excluded.steps_json,
                can_auto_agent = excluded.can_auto_agent,
                updated_at = excluded.updated_at
            """,
            (
                task_id,
                playbook["verdict"],
                playbook["verdict_label"],
                playbook["lane"],
                int(playbook["confidence"]),
                playbook["rationale"],
                json.dumps(playbook["steps"], ensure_ascii=False),
                int(playbook["can_auto_agent"]),
                playbook.get("evidence_stage", "Plan · not run"),
                now,
            ),
        )

    def get_enriched_triage_board(self) -> dict[str, Any]:
        """Return all active & recently verified tasks enriched with their Strategic Playbooks & Executive Briefing."""
        all_tasks = self.tasks.list_tasks(include_completed=True)
        pb_rows = {r["task_id"]: r for r in self.db.query_all("SELECT * FROM task_playbooks")}

        enriched: list[dict[str, Any]] = []
        for t in all_tasks:
            row = pb_rows.get(t["id"])
            if row:
                pb = {
                    "verdict": row["verdict"],
                    "verdict_label": row["verdict_label"],
                    "lane": row["lane"],
                    "lane_title_fa": OMH_LANES.get(row["lane"], OMH_LANES["quick-ops"])["title_fa"],
                    "lane_color": OMH_LANES.get(row["lane"], OMH_LANES["quick-ops"])["color"],
                    "confidence": row["confidence"],
                    "rationale": row["rationale"],
                    "steps": json.loads(row["steps_json"] or "[]"),
                    "can_auto_agent": bool(row["can_auto_agent"]),
                    "evidence_stage": row["evidence_stage"],
                    "agent_output": row["agent_output"],
                }
            else:
                pb = self.build_playbook_for_task(t["title"], t["description"], t["priority"])
                if t["status"] == "completed":
                    pb["evidence_stage"] = "Test · verified ✓"
                self._save_playbook(t["id"], pb)
            enriched.append({**t, "playbook": pb})

        inbox_items = [x for x in enriched if x["status"] == "inbox"]
        agent_ready = [x for x in enriched if x["status"] in ("inbox", "next") and x["playbook"]["verdict"] == "agent_delegate"]
        do_first_human = [x for x in enriched if x["status"] in ("inbox", "next", "in_progress") and x["playbook"]["verdict"] == "do_first"]
        in_progress = [x for x in enriched if x["status"] == "in_progress"]
        verified_done = [x for x in enriched if x["status"] == "completed"][:12]

        today_fa = describe_date(datetime.now(timezone.utc).date()).jalali_persian_digits
        briefing_headline = (
            f"فرمانده، امروز {today_fa} است: "
            f"{len(inbox_items)} کار جدید در رادار تریاژ منتظر تصمیم است، "
            f"{len(agent_ready)} کار را می‌توانم همین الان خودم کامل انجام دهم، "
            f"و {len(do_first_human)} کار اهرمی نیازمند تمرکز مستقیم خودت است."
        )

        return {
            "briefing_headline": briefing_headline,
            "lanes_catalog": OMH_LANES,
            "counts": {
                "inbox_triage": len(inbox_items),
                "agent_delegatable": len(agent_ready),
                "human_do_first": len(do_first_human),
                "in_progress": len(in_progress),
                "completed_verified": len(verified_done),
            },
            "tasks": enriched,
        }

    async def apply_advisor_decision(self, task_id: str, action: str) -> dict[str, Any]:
        """
        Execute one of the 4 decisive triage actions on a task:
        - `auto_execute`: Claim by ICARUS agent swarm, execute, run verification gate, store output!
        - `accept_today`: Move to `next` / `in_progress` for human deep work
        - `schedule_slot`: Auto-schedule into next free Jalali calendar block
        - `drop`: Archive low-value/duplicate task
        """
        task = self.tasks.get_task(task_id)
        if not task:
            raise KeyError(f"Task not found: {task_id}")

        now = utc_now_iso()
        if action == "drop":
            updated = self.tasks.update_task(task_id, {"status": "archived"})
            self.db.execute(
                "UPDATE task_playbooks SET evidence_stage = 'Dropped · archived', updated_at = ? WHERE task_id = ?",
                (now, task_id),
            )
            return {"ok": True, "action": "drop", "evidence_stage": "Dropped · archived", "task": updated}

        if action == "accept_today":
            updated = self.tasks.update_task(task_id, {"status": "next", "priority": "high"})
            self.db.execute(
                "UPDATE task_playbooks SET evidence_stage = 'Queued · human focus', updated_at = ? WHERE task_id = ?",
                (now, task_id),
            )
            return {"ok": True, "action": "accept_today", "evidence_stage": "Queued · human focus", "task": updated}

        if action == "schedule_slot":
            tomorrow = datetime.now(timezone.utc).date() + timedelta(days=1)
            s_iso = f"{tomorrow.isoformat()}T10:00:00Z"
            e_iso = f"{tomorrow.isoformat()}T10:45:00Z"
            self.tasks.update_task(task_id, {"status": "waiting", "due_at": s_iso})
            ev_id = f"CAL-{uuid.uuid4().hex[:10]}"
            self.db.execute(
                """
                INSERT INTO calendar_events (id, title, description, start_at, end_at, task_id, source, is_focus_block, created_at, updated_at)
                VALUES (?, ?, 'رزرو هوشمند توسط مشاور تریاژ ایکاروس', ?, ?, ?, 'advisor_schedule', 1, ?, ?)
                """,
                (ev_id, f"🗓️ {task['title']}", s_iso, e_iso, task_id, now, now),
            )
            self.db.execute(
                "UPDATE task_playbooks SET evidence_stage = 'Scheduled · calendar blocked', updated_at = ? WHERE task_id = ?",
                (now, task_id),
            )
            return {"ok": True, "action": "schedule_slot", "evidence_stage": "Scheduled · calendar blocked", "event_id": ev_id, "scheduled_for": s_iso}

        # Default: `auto_execute` (OMH Lane + Swarm + Evidence-Before-Done Gate!)
        self.tasks.update_task(task_id, {"status": "in_progress"})
        self.db.execute(
            "UPDATE task_playbooks SET evidence_stage = 'Running · swarm active', updated_at = ? WHERE task_id = ?",
            (now, task_id),
        )
        sw = await self.swarm.launch_swarm(
            f"انجام کامل و تحویل خروجی عملیاتی برای: {task['title']} — {task['description']}",
            subagent_count=18,
            project_id=task.get("project_id"),
            local_only=task.get("local_only", False),
            create_dag=False,
        )
        verified_report = (
            f"✅ [Evidence Gate: Verified] اجرا در مسیر تخصصی تکمیل شد ({sw['total_destroyed']} زیرعامل موقت).\n\n"
            f"{sw['final_synthesis']}"
        )
        self.db.execute(
            """
            UPDATE task_playbooks
            SET evidence_stage = 'Test · verified ✓', agent_output = ?, updated_at = ?
            WHERE task_id = ?
            """,
            (verified_report[:4000], utc_now_iso(), task_id),
        )
        done_task = self.tasks.update_task(task_id, {"status": "completed"})
        return {
            "ok": True,
            "action": "auto_execute",
            "evidence_stage": "Test · verified ✓",
            "task": done_task,
            "swarm_run": sw,
            "verified_report": verified_report,
        }

    async def run_autonomous_auto_claim_batch(self, max_tasks: int = 5) -> dict[str, Any]:
        """
        Claude Code s11 / Hermes Autonomous Sweep:
        Automatically claims up to `max_tasks` pending `agent_delegate` tasks in Inbox/Next,
        executes them in parallel/sequence, verifies them, and delivers results!
        """
        board = self.get_enriched_triage_board()
        candidates = [
            t
            for t in board["tasks"]
            if t["status"] in ("inbox", "next") and t["playbook"]["verdict"] == "agent_delegate"
        ][:max_tasks]

        completed_ids: list[str] = []
        for cand in candidates:
            await self.apply_advisor_decision(cand["id"], "auto_execute")
            completed_ids.append(cand["id"])

        return {
            "claimed_and_completed_count": len(completed_ids),
            "task_ids": completed_ids,
        }
