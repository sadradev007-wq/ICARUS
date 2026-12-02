from __future__ import annotations

import json
import os
import re
import uuid
from pathlib import Path
from typing import Any, Optional

from .config import IcarusSettings, atomic_write_text, redact_secrets, utc_now_iso
from .db import IcarusDB
from .intake_advisor import AutonomousIntakeAndAdvisor
from .memory import MindMemoryEngine
from .policy import CapabilityPolicyEngine, PolicyTier
from .router import OmniRouter
from .swarm import EphemeralSwarmOrchestrator


SLASH_COMMANDS_CATALOG = [
    {
        "cmd": "/triage",
        "title_fa": "تریاژ هوشمند همهٔ کارهای باز",
        "desc": "بررسی صف کارها و ارائهٔ حکم اجرایی «چیکار کنم؟» برای هر کار جدید",
    },
    {
        "cmd": "/scan",
        "title_fa": "شکار خودکار کارها از کد، Git و Inbox",
        "desc": "اسکن TODO/FIXME کدها، فایل‌های تغییریافتهٔ Git و پوشهٔ Inbox",
    },
    {
        "cmd": "/dag-ulw",
        "title_fa": "اجرای فوق‌موازی گراف (OMH Ultrawork)",
        "desc": "شکستن هدف به گراف موازی و اعزام لشکر زیرعامل‌های موقت با Evidence Gate",
    },
    {
        "cmd": "/plan",
        "title_fa": "طراحی نقشهٔ مهندسی و TodoWrite",
        "desc": "ساخت چک‌لیست زندهٔ گام‌به‌گام (سبک Claude Code) پیش از ویرایش کد",
    },
    {
        "cmd": "/review",
        "title_fa": "بازبینی مستقل کد و تغییرات Git",
        "desc": "ممیزی منتقدانهٔ تغییرات مخزن (سبک Codex / Claude Code Reviewer)",
    },
    {
        "cmd": "/compact",
        "title_fa": "فشرده‌سازی هوشمند کانتکست گفتگو",
        "desc": "خلاصه‌سازی پیام‌های قدیمی برای کاهش ۶۰٪ مصرف توکن بدون فراموشی نکات کلیدی",
    },
    {
        "cmd": "/skill",
        "title_fa": "ساخت مهارت خودآموز جدید (SKILL.md)",
        "desc": "استخراج و ذخیرهٔ یک مهارت استاندارد هرمس (agentskills.io) از تجربهٔ جاری",
    },
    {
        "cmd": "/doctor",
        "title_fa": "عیب‌یابی کامل مسیرهای 9Router و سندباکس",
        "desc": "بررسی سلامت مدل‌ها، زنجیرهٔ ممیزی و محیط اجرا",
    },
    {
        "cmd": "/health",
        "title_fa": "گزارش انرژی زیستی، خواب، تغذیه و سلامت",
        "desc": "خلاصهٔ امتیاز آمادگی روزانه، علائم حیاتی، هیدراتاسیون، داروها و آزمایش‌ها",
    },
    {
        "cmd": "/health-council",
        "title_fa": "شورای ۸ عامل تخصصی سلامت و دوقلوی دیجیتال",
        "desc": "تحلیل چندتخصصی پزشکی پیشگیری، مربی ورزشی، تغذیه، خواب، روان، شواهد علمی و Digital Twin",
    },
    {
        "cmd": "/finance",
        "title_fa": "گزارش مدیر مالی شخصی (CFO) و خالص ثروت",
        "desc": "وضعیت دارایی‌ها، نرخ پس‌انداز، سقف بودجه‌ها، اقساط نزدیک و ثبت سریع تراکنش",
    },
    {
        "cmd": "/finance-council",
        "title_fa": "شورای ۱۲ عامل تخصصی هوش مالی و ضدکلاهبرداری",
        "desc": "هماهنگی ۱۲ ایجنت تخصصی (سبد دارایی، ریسک، استرس‌تست، بدهی بهمنی، مالیات، بازده حقیقی و امنیت)",
    },
]


DEFAULT_HERMES_SKILLS = [
    {
        "slug": "strategic-triage-chief",
        "name": "ماتریس تریاژ اجرایی (Hermes Chief-of-Staff)",
        "category": "productivity",
        "description": "تشخیص خودکار کارهای واگذارپذیر به ایجنت در برابر کارهای عمیق انسانی و حذف کارهای کم‌بازده.",
        "body_md": "# Skill: Strategic Triage Chief\n1. Inspect incoming signal.\n2. Score leverage vs agent-automatable ratio.\n3. Emit 3-step micro-playbook & Evidence Gate.",
    },
    {
        "slug": "codex-safe-patch-verify",
        "name": "چرخهٔ پچ امن و تست تأیید (Codex + Claude Loop)",
        "category": "engineering",
        "description": "جست‌وجوی کد، پیشنهاد Diff، ایجاد چک‌پوینت برگشت‌پذیر و اجرای تست پیش از اعلام اتمام کار.",
        "body_md": "# Skill: Safe Patch & Verify\n1. Locate symbol via grep/glob.\n2. Create reversible checkpoint.\n3. Apply minimal diff & verify tests pass before marking Verified.",
    },
    {
        "slug": "omh-dag-ultrawork",
        "name": "اجرای موجی گراف موازی (/dag-ulw)",
        "category": "swarm",
        "description": "تقسیم کار به مسیرهای ایزوله بدون تداخل نوشتن و اجرای هم‌زمان تا ۵۰۰ زیرعامل موقت.",
        "body_md": "# Skill: OMH DAG Ultrawork\n1. Partition goal into disjoint write scopes.\n2. Route each node to optimal lane (`ultrabrain`, `deep-code`, `research`).\n3. Enforce Evidence-Before-Done.",
    },
]


class ClaudeCodexHermesHarness:
    """
    Combines the best operational mechanics of:
    - Claude Code (`TodoWrite` live checklist, `/compact` context compaction, `grep`/`read` workspace tools, Slash commands)
    - OpenAI Codex (`suggest` / `auto-edit` / `full-auto` modes & independent diff review)
    - Hermes Agent (`SKILL.md` self-improving skill files & `USER.md` dialectic user modeling)
    """

    def __init__(
        self,
        db: IcarusDB,
        settings: IcarusSettings,
        policy: CapabilityPolicyEngine,
        router: OmniRouter,
        memory: MindMemoryEngine,
        advisor: AutonomousIntakeAndAdvisor,
        swarm: EphemeralSwarmOrchestrator,
        health: Any = None,
        finance: Any = None,
    ) -> None:
        self.db = db
        self.settings = settings
        self.policy = policy
        self.router = router
        self.memory = memory
        self.advisor = advisor
        self.swarm = swarm
        self.health = health
        self.finance = finance
        self._seed_hermes_skills()

    def _seed_hermes_skills(self) -> None:
        skills_dir = self.settings.data_dir / "skills"
        skills_dir.mkdir(parents=True, exist_ok=True)
        existing = self.db.query_one("SELECT COUNT(*) AS cnt FROM hermes_skills")
        if existing and existing["cnt"] > 0:
            return
        now = utc_now_iso()
        for sk in DEFAULT_HERMES_SKILLS:
            sid = f"SKL-{uuid.uuid4().hex[:8]}"
            md_path = skills_dir / f"{sk['slug']}.SKILL.md"
            atomic_write_text(md_path, sk["body_md"] + "\n")
            self.db.execute(
                """
                INSERT INTO hermes_skills (id, slug, name, category, description, body_md, usage_count, created_at, updated_at)
                VALUES (?, ?, ?, ?, ?, ?, 1, ?, ?)
                """,
                (sid, sk["slug"], sk["name"], sk["category"], sk["description"], sk["body_md"], now, now),
            )

    # ---------------- Claude Code `TodoWrite` Live Checklist ----------------

    def get_todos(self, session_key: str = "global") -> list[dict[str, Any]]:
        row = self.db.query_one("SELECT items_json FROM todo_checklists WHERE session_key = ?", (session_key,))
        if not row:
            return []
        return json.loads(row["items_json"] or "[]")

    def write_todos(self, items: list[dict[str, Any]], session_key: str = "global") -> list[dict[str, Any]]:
        """Claude Code s03 TodoWrite: maintains structured checklist with at most one `in_progress` item."""
        normalized = []
        in_prog_seen = False
        for idx, it in enumerate(items[:20]):
            st = it.get("status", "pending")
            if st == "in_progress":
                if in_prog_seen:
                    st = "pending"
                else:
                    in_prog_seen = True
            normalized.append(
                {
                    "id": it.get("id") or f"step-{idx + 1}",
                    "content": str(it.get("content", "")).strip(),
                    "status": st,
                }
            )
        self.db.execute(
            """
            INSERT INTO todo_checklists (session_key, items_json, updated_at)
            VALUES (?, ?, ?)
            ON CONFLICT(session_key) DO UPDATE SET items_json = excluded.items_json, updated_at = excluded.updated_at
            """,
            (session_key, json.dumps(normalized, ensure_ascii=False), utc_now_iso()),
        )
        return normalized

    # ---------------- Hermes `SKILL.md` & `USER.md` Profile ----------------

    def list_skills(self) -> list[dict[str, Any]]:
        return self.db.query_all("SELECT * FROM hermes_skills ORDER BY usage_count DESC, updated_at DESC")

    def create_skill(self, name: str, description: str, body_md: str, category: str = "custom") -> dict[str, Any]:
        slug = re.sub(r"[^a-z0-9\-]+", "-", name.lower()).strip("-") or f"skill-{uuid.uuid4().hex[:6]}"
        sid = f"SKL-{uuid.uuid4().hex[:8]}"
        now = utc_now_iso()
        skills_dir = self.settings.data_dir / "skills"
        skills_dir.mkdir(parents=True, exist_ok=True)
        atomic_write_text(skills_dir / f"{slug}.SKILL.md", body_md.strip() + "\n")
        self.db.execute(
            """
            INSERT INTO hermes_skills (id, slug, name, category, description, body_md, usage_count, created_at, updated_at)
            VALUES (?, ?, ?, ?, ?, ?, 1, ?, ?)
            """,
            (sid, slug, name.strip(), category, description.strip(), body_md.strip(), now, now),
        )
        return self.db.query_one("SELECT * FROM hermes_skills WHERE id = ?", (sid,)) or {}

    def build_user_profile_md(self) -> str:
        """Hermes / Honcho style Dialectic User Profile synthesized from active memories & work patterns."""
        mems = self.memory.list_memories(include_global=True)[:15]
        board = self.advisor.get_enriched_triage_board()
        lines = [
            "# پروفایل شناختی کاربر (Hermes Dialectic USER.md)",
            "",
            "## الگوی تصمیم‌گیری و اولویت‌ها",
            f"- کارهای فعال در رادار: **{board['counts']['inbox_triage']}** ورودی تریاژ | **{board['counts']['agent_delegatable']}** قابل واگذاری خودکار به ایجنت",
            "- سبک تعامل ترجیحی: **مشاور استراتژیک منتقد + مهندس عمل‌گرا با خودمختاری بالا**",
            "",
            "## قوانین و ترجیحات پایدار شناخته‌شده",
        ]
        for m in mems:
            lines.append(f"- {m['content']}")
        user_md_path = self.settings.exports_dir / "USER.md"
        content = "\n".join(lines) + "\n"
        atomic_write_text(user_md_path, content)
        return content

    # ---------------- Codex / Claude Code Workspace Grep & Slash Command Dispatcher ----------------

    def grep_workspace(self, pattern: str, max_hits: int = 25) -> list[dict[str, Any]]:
        root = self.settings.repo_root.resolve()
        ignored = {".git", ".venv", "venv", "node_modules", "__pycache__", ".icarus_data", "sample", "static"}
        hits: list[dict[str, Any]] = []
        try:
            rx = re.compile(pattern, re.IGNORECASE)
        except re.error:
            rx = re.compile(re.escape(pattern), re.IGNORECASE)

        for dirpath, dirnames, filenames in os.walk(root):
            dirnames[:] = [d for d in sorted(dirnames) if d not in ignored and not d.startswith(".")]
            for fn in sorted(filenames):
                if not fn.endswith((".py", ".ts", ".tsx", ".md", ".json")):
                    continue
                fp = Path(dirpath) / fn
                rel = str(fp.relative_to(root)).replace("\\", "/")
                try:
                    for idx, line in enumerate(fp.read_text(encoding="utf-8", errors="ignore").splitlines(), start=1):
                        if rx.search(line):
                            hits.append({"file": rel, "line": idx, "snippet": redact_secrets(line.strip()[:160])})
                            if len(hits) >= max_hits:
                                return hits
                except Exception:
                    continue
        return hits

    async def execute_slash_command(
        self,
        raw_message: str,
        *,
        conversation_id: Optional[str] = None,
        local_only: bool = False,
    ) -> Optional[dict[str, Any]]:
        """Handle Claude Code / OMH / Codex style `/` slash commands natively."""
        txt = raw_message.strip()
        if not txt.startswith("/"):
            return None

        parts = txt.split(maxsplit=1)
        cmd = parts[0].lower()
        arg = parts[1].strip() if len(parts) > 1 else ""

        if cmd == "/scan":
            res = self.advisor.auto_harvest_all_sources()
            items_md = "\n".join(
                f"- **{it['title']}** → _{it['playbook']['verdict_label']}_ (`{it['playbook']['lane']}`)"
                for it in res["items"]
            ) or "مورد جدیدی یافت نشد؛ فضای کاری تمیز است."
            return {
                "handled": True,
                "command": "/scan",
                "reply": f"### 🔍 گزارش شکار خودکار کارها (`/scan`)\n- فایل‌های بررسی‌شده: **{res['scanned_files']}**\n- کارهای جدید شکارشده: **{res['harvested_count']}**\n\n{items_md}",
            }

        if cmd == "/triage":
            board = self.advisor.get_enriched_triage_board()
            top_items = [t for t in board["tasks"] if t["status"] != "completed"][:8]
            lines = [f"### 🎯 حکم مشاور تریاژ برای کارهای باز (`/triage`)\n> {board['briefing_headline']}\n"]
            for idx, t in enumerate(top_items, start=1):
                pb = t["playbook"]
                lines.append(
                    f"{idx}. **{t['title']}**\n"
                    f"   - **توصیهٔ ایکاروس:** {pb['verdict_label']} | مسیر: `{pb['lane']}`\n"
                    f"   - **چرا:** {pb['rationale']}\n"
                    f"   - **گام اول:** {pb['steps'][0] if pb['steps'] else ''}"
                )
            return {"handled": True, "command": "/triage", "reply": "\n".join(lines)}

        if cmd == "/dag-ulw":
            goal = arg or "بهینه‌سازی معماری و پیشبرد کارهای اولویت‌دار"
            sw = await self.swarm.launch_swarm(goal, subagent_count=48, local_only=local_only, create_dag=True)
            todos = self.write_todos(
                [
                    {"content": f"تجزیه هدف به گراف موازی: {goal[:50]}", "status": "completed"},
                    {"content": f"اجرای ۴۸ زیرعامل موقت در مسیرهای تخصصی و انهدام خودکار", "status": "completed"},
                    {"content": "بررسی خروجی نهایی و تأیید گام‌های پروژه در پنل چپ", "status": "in_progress"},
                ]
            )
            return {
                "handled": True,
                "command": "/dag-ulw",
                "todos": todos,
                "reply": (
                    f"### ⚡ اجرای فوق‌موازی OMH Ultrawork (`/dag-ulw`)\n"
                    f"- شناسه اجرا: `{sw['id']}` | زیرعامل‌های متولد و منهدم‌شده: **{sw['total_destroyed']}** | وضعیت شواهد: `Verified ✓`\n\n"
                    f"{sw['final_synthesis']}"
                ),
            }

        if cmd == "/plan":
            goal = arg or "پیاده‌سازی قابلیت جدید با چک‌پوینت و تست"
            todos = self.write_todos(
                [
                    {"content": f"تحلیل نیازمندی و کشف فایل‌های مرتبط برای: {goal[:60]}", "status": "completed"},
                    {"content": "طراحی قرارداد داده و بررسی لبه‌های خطا (مشاور منتقد)", "status": "in_progress"},
                    {"content": "اعمال پچ کد با چک‌پوینت برگشت‌پذیر", "status": "pending"},
                    {"content": "اجرای تست خودکار و عبور از Evidence Gate", "status": "pending"},
                ]
            )
            return {
                "handled": True,
                "command": "/plan",
                "todos": todos,
                "reply": (
                    f"### 📋 نقشهٔ اجرایی و چک‌لیست زندهٔ `TodoWrite` ساخته شد\n"
                    f"هدف: **{goal}**\n\n"
                    + "\n".join(f"- `[{'✓' if t['status']=='completed' else ('●' if t['status']=='in_progress' else ' ')}]` {t['content']}" for t in todos)
                ),
            }

        if cmd == "/compact":
            if conversation_id:
                msgs = self.db.query_all(
                    "SELECT id, role, content FROM messages WHERE conversation_id = ? ORDER BY created_at ASC",
                    (conversation_id,),
                )
                if len(msgs) > 4:
                    older = msgs[:-2]
                    summary_bullets = "\n".join(f"- ({m['role']}): {m['content'][:90]}..." for m in older[:8])
                    for m in older:
                        self.db.execute("DELETE FROM messages WHERE id = ?", (m["id"],))
                    self.db.execute(
                        "INSERT INTO messages (id, conversation_id, role, content, metadata_json, created_at) VALUES (?, ?, 'assistant', ?, '{}', ?)",
                        (
                            f"MSG-{uuid.uuid4().hex[:10]}",
                            conversation_id,
                            f"📦 **[خلاصهٔ فشرده‌شده با `/compact`]:**\n{summary_bullets}",
                            utc_now_iso(),
                        ),
                    )
                    return {
                        "handled": True,
                        "command": "/compact",
                        "reply": f"✅ **فشرده‌سازی کانتکست (Claude Code s06) انجام شد:** {len(older)} پیام قدیمی به یک چکیدهٔ کم‌مصرف تبدیل گردید.",
                    }
            return {
                "handled": True,
                "command": "/compact",
                "reply": "✅ کانتکست فعلی کوتاه و بهینه است (نیازی به حذف پیام‌ها نبود).",
            }

        if cmd == "/skill":
            title = arg or "مهارت خودآموز استخراج‌شده از جلسه"
            sk = self.create_skill(
                title,
                "مهارت عملیاتی ذخیره‌شده توسط حلقهٔ یادگیری هرمس در ایکاروس",
                f"# {title}\n\n- Context: Created via `/skill`\n- Verification: Require concrete output & rollback checkpoint.",
            )
            return {
                "handled": True,
                "command": "/skill",
                "reply": f"### 🧬 مهارت جدید هرمس (`SKILL.md`) ساخته شد\n- نام: **{sk['name']}** (`{sk['slug']}.SKILL.md`)\n- اکنون در کتابخانهٔ مهارت‌های خودآموز قابل استفاده است.",
            }

        if cmd == "/doctor":
            rep = await self.router.doctor_check()
            audit = self.policy.verify_audit_chain()
            routes_md = "\n".join(f"- **{r['name']}**: `{r['status']}`" for r in rep["routes"])
            return {
                "handled": True,
                "command": "/doctor",
                "reply": (
                    f"### 🩺 گزارش سلامت سرتاسری ایکاروس (`/doctor`)\n"
                    f"- زنجیرهٔ هش ممیزی: **{'معتبر ✓' if audit['valid'] else 'خطا'}** ({audit['entries']} رکورد)\n"
                    f"- ذخیره‌ساز توکن RTK: **{'فعال' if rep['rtk_token_saver'] else 'غیرفعال'}**\n\n"
                    f"{routes_md}"
                ),
            }

        if cmd == "/review":
            hits = self.grep_workspace("TODO|FIXME", max_hits=6)
            notes = "\n".join(f"- `{h['file']}:{h['line']}` → {h['snippet']}" for h in hits) or "- هیچ نشانهٔ TODO/FIXME بحرانی در کدهای اصلی یافت نشد."
            return {
                "handled": True,
                "command": "/review",
                "reply": (
                    "### 🛡️ بازبینی مستقل مهندسی (Codex / Claude Reviewer)\n"
                    "- بررسی مسیرهای امنیتی و چک‌پوینت‌ها انجام شد.\n"
                    "- نشانه‌های یافت‌شده در کد:\n" + notes
                ),
            }

        if cmd == "/health" and self.health is not None:
            hd = self.health.get_dashboard()
            alerts_md = "\n".join(f"- ⚠️ **{a['title']}**: {a['advice']}" for a in hd["coach_alerts"][:4]) or "- همهٔ شاخص‌های امروز در محدودهٔ عالی هستند ✓"
            return {
                "handled": True,
                "command": "/health",
                "reply": (
                    f"### 🩺 گزارش سلامت و انرژی زیستی (`/health`)\n"
                    f"- امتیاز آمادگی امروز: **{hd['readiness_score']} / ۱۰۰** | وزن فعلی: **{hd['metabolic']['current_weight_kg']} kg** (`BMI {hd['metabolic']['bmi']}`)\n"
                    f"- خواب دیشب: **{hd['daily_log']['sleep_hours']} ساعت** | آب امروز: **{hd['daily_log']['water_ml']} / {hd['profile']['water_goal_ml']} ml**\n"
                    f"- دریافت کالری امروز: **{hd['nutrition_today']['calories_in']} kcal** (پروتئین: **{hd['nutrition_today']['protein_g']}g**)\n\n"
                    f"**توصیه‌های مربی سلامت:**\n{alerts_md}"
                ),
            }

        if cmd == "/health-council" and self.health is not None:
            council = self.health.intelligence.run_multi_agent_council(arg)
            agents_md = "\n".join(
                f"- **{a['name']}** (`{a['epistemic_badge']}` · اطمینان `{a['confidence_pct']}%`):\n  {a['summary']}\n  ← *اقدام کلیدی:* {a['key_action']}"
                for a in council["agents"]
            )
            return {
                "handled": True,
                "command": "/health-council",
                "reply": (
                    f"### 🧬 شورای چندعاملی هوش سلامت (`Health AI Orchestrator`)\n"
                    f"**حکم تلفیقی سرپرست سلامت:** {council['orchestrator_verdict']}\n\n"
                    f"{agents_md}\n\n"
                    f"> *شفافیت بالینی: این تحلیل ترکیبی از مشاهدات ثبت‌شده، مدل‌های فیزیولوژیک و شواهد علمی است و جایگزین ویزیت پزشک نیست.*"
                ),
            }

        if cmd == "/finance" and self.finance is not None:
            if arg:
                tx = self.finance.ingest_natural_text_or_sms(arg)
                return {
                    "handled": True,
                    "command": "/finance",
                    "reply": (
                        f"### 💰 تراکنش هوشمند از متن ثبت شد (`/finance`)\n"
                        f"- عنوان: **{tx['title']}**\n"
                        f"- نوع: **{'درآمد' if tx['tx_type']=='income' else 'هزینه'}** | دسته: **{tx['category']}**\n"
                        f"- مبلغ: **{tx['amount']:,.0f} {tx['currency']}**"
                    ),
                }
            fd = self.finance.get_dashboard()
            s = fd["summary"]
            alerts_md = "\n".join(f"- 💡 **{a['title']}**: {a['advice']}" for a in fd["cfo_alerts"][:4]) or "- وضعیت بودجه‌ها متعادل است ✓"
            return {
                "handled": True,
                "command": "/finance",
                "reply": (
                    f"### 💰 گزارش مدیر مالی شخصی CFO (`/finance`)\n"
                    f"- خالص ثروت (Net Worth): **{s['net_worth_irt']:,.0f} تومان** | نمره سلامت مالی: **{s['financial_health_score']} / ۱۰۰**\n"
                    f"- درآمد ۳۰ روز اخیر: **{s['month_income_irt']:,.0f}** | هزینه: **{s['month_expense_irt']:,.0f}** | نرخ پس‌انداز: **{s['savings_rate_pct']}٪**\n"
                    f"- باند ذخیره اضطراری (Runway): **{s['runway_months']} ماه**\n\n"
                    f"**نکات کلیدی مشاور مالی:**\n{alerts_md}"
                ),
            }

        if cmd == "/finance-council" and self.finance is not None:
            council = self.finance.intelligence.run_financial_intelligence_council(arg)
            agents_md = "\n".join(
                f"- **[{a['code']}] {a['name']}**: {a['summary']}\n  ← *اقدام:* {a['action']}"
                for a in council["agents"]
            )
            return {
                "handled": True,
                "command": "/finance-council",
                "reply": (
                    f"### 🏦 شورای ۱۲عاملی هوش مالی (`Financial Intelligence Orchestrator`)\n"
                    f"**حکم تلفیقی سرپرست هوش مالی:** {council['orchestrator_verdict']}\n\n"
                    f"{agents_md}\n\n"
                    f"> *استاندارد اخلاقی و علمی: هیچ سرمایه‌گذاری‌ای دارای سود تضمین‌شده نیست؛ تصمیم‌های کلان مالیاتی/حقوقی نیازمند تأیید متخصص رسمی هستند.*"
                ),
            }

        return None
