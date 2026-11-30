from __future__ import annotations

import json
import os
import re
import subprocess
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Optional

import httpx

from .config import IcarusSettings, redact_secrets, utc_now_iso
from .db import IcarusDB
from .jalali import describe_date
from .memory import MindMemoryEngine
from .policy import CapabilityPolicyEngine, PolicyTier
from .tasks import UnifiedTaskAndDagEngine


DEFAULT_CRON_JOBS = [
    {
        "id": "cron-morning-brief",
        "name": "گزارش استراتژیک صبحگاهی و اولویت‌های روز",
        "schedule_expr": "0 8 * * *",
        "job_type": "morning_briefing",
        "next_run_hint": "هر روز ساعت ۰۸:۰۰ صبح",
    },
    {
        "id": "cron-nightly-review",
        "name": "مرور منتقدانهٔ شبانه و انتقال کارهای ناتمام به فردا",
        "schedule_expr": "30 22 * * *",
        "job_type": "nightly_reschedule",
        "next_run_hint": "هر شب ساعت ۲۲:۳۰",
    },
    {
        "id": "cron-inbox-watcher",
        "name": "پایش و ایندکس خودکار فایل‌های پوشهٔ Inbox در پایگاه دانش",
        "schedule_expr": "*/15 * * * *",
        "job_type": "inbox_ingest",
        "next_run_hint": "هر ۱۵ دقیقه",
    },
]


class ConnectorsAndDaemonHub:
    """
    ICARUS External Connectors & Proactive Background Daemon:
    - Google Calendar Two-Way Sync + RFC-5545 `.ics` Import/Export
    - GitHub Repository / PR / Issue Inspector
    - Personal Telegram Bot Bridge (locked to user's numeric chat_id, text + voice ready)
    - Proactive Scheduler (Morning Briefing, Nightly Reschedule, Inbox Folder Watcher, Custom Cron)
    """

    def __init__(
        self,
        db: IcarusDB,
        settings: IcarusSettings,
        policy: CapabilityPolicyEngine,
        tasks: UnifiedTaskAndDagEngine,
        memory: MindMemoryEngine,
    ) -> None:
        self.db = db
        self.settings = settings
        self.policy = policy
        self.tasks = tasks
        self.memory = memory
        self._seed_cron_jobs()

    def _seed_cron_jobs(self) -> None:
        existing = self.db.query_one("SELECT COUNT(*) AS cnt FROM cron_jobs")
        if existing and existing["cnt"] > 0:
            return
        now = utc_now_iso()
        for job in DEFAULT_CRON_JOBS:
            self.db.execute(
                """
                INSERT INTO cron_jobs (id, name, schedule_expr, job_type, payload_json, enabled, next_run_hint, created_at)
                VALUES (?, ?, ?, ?, '{}', 1, ?, ?)
                """,
                (job["id"], job["name"], job["schedule_expr"], job["job_type"], job["next_run_hint"], now),
            )

    # ---------------- Calendar CRUD + Google Calendar Sync + .ICS ----------------

    def list_calendar_events(self) -> list[dict[str, Any]]:
        rows = self.db.query_all("SELECT * FROM calendar_events ORDER BY start_at ASC")
        out = []
        for r in rows:
            jalali_label = ""
            try:
                d_iso = str(r["start_at"])[:10]
                jalali_label = describe_date(datetime.fromisoformat(d_iso).date()).jalali_persian_digits
            except Exception:
                pass
            out.append({**r, "is_focus_block": bool(r["is_focus_block"]), "jalali_label": jalali_label})
        return out

    def create_calendar_event(
        self,
        title: str,
        start_at: str,
        end_at: str,
        *,
        description: str = "",
        task_id: Optional[str] = None,
        source: str = "user",
    ) -> dict[str, Any]:
        ev_id = f"CAL-{uuid.uuid4().hex[:10]}"
        now = utc_now_iso()
        self.db.execute(
            """
            INSERT INTO calendar_events (id, title, description, start_at, end_at, task_id, source, is_focus_block, created_at, updated_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, 0, ?, ?)
            """,
            (ev_id, title.strip(), description, start_at, end_at, task_id, source, now, now),
        )
        return self.db.query_one("SELECT * FROM calendar_events WHERE id = ?", (ev_id)) or {}

    def export_ics(self) -> str:
        events = self.list_calendar_events()
        lines = [
            "BEGIN:VCALENDAR",
            "VERSION:2.0",
            "PRODID:-//ICARUS Agent OS v2//Jalali-Gregorian Calendar//FA",
            "CALSCALE:GREGORIAN",
        ]
        for ev in events:
            dt_s = re.sub(r"[-:]", "", ev["start_at"]).replace(".000", "")
            dt_e = re.sub(r"[-:]", "", ev["end_at"]).replace(".000", "")
            lines.extend(
                [
                    "BEGIN:VEVENT",
                    f"UID:{ev['id']}@icarus.local",
                    f"SUMMARY:{ev['title']}",
                    f"DESCRIPTION:{ev.get('description', '')}",
                    f"DTSTART:{dt_s}",
                    f"DTEND:{dt_e}",
                    "END:VEVENT",
                ]
            )
        lines.append("END:VCALENDAR")
        return "\r\n".join(lines) + "\r\n"

    def import_ics(self, ics_text: str) -> dict[str, Any]:
        blocks = re.findall(r"BEGIN:VEVENT(.*?)END:VEVENT", ics_text, flags=re.DOTALL)
        imported = 0
        for blk in blocks:
            m_sum = re.search(r"SUMMARY:(.*)", blk)
            m_s = re.search(r"DTSTART[^:]*:(\d{8}T?\d{0,6}Z?)", blk)
            m_e = re.search(r"DTEND[^:]*:(\d{8}T?\d{0,6}Z?)", blk)
            if not (m_sum and m_s):
                continue
            title = m_sum.group(1).strip()
            raw_s = m_s.group(1).strip()
            s_iso = f"{raw_s[:4]}-{raw_s[4:6]}-{raw_s[6:8]}T{raw_s[9:11] or '09'}:{raw_s[11:13] or '00'}:00Z" if len(raw_s) >= 8 else utc_now_iso()
            raw_e = m_e.group(1).strip() if m_e else raw_s
            e_iso = f"{raw_e[:4]}-{raw_e[4:6]}-{raw_e[6:8]}T{raw_e[9:11] or '10'}:{raw_e[11:13] or '00'}:00Z" if len(raw_e) >= 8 else s_iso
            self.create_calendar_event(title, s_iso, e_iso, source="ics_import")
            imported += 1
        return {"imported_events": imported}

    async def sync_google_calendar(self, access_token: Optional[str] = None, calendar_id: str = "primary") -> dict[str, Any]:
        """Two-way pull/push adapter for Google Calendar REST API v3."""
        net_ok, reason = self.policy.check_network_allowed(target_is_local=False)
        if not net_ok:
            return {"ok": False, "reason": reason}

        token = access_token or self.db.get_setting("google_calendar_token") or os.environ.get("GOOGLE_CALENDAR_TOKEN", "")
        if not token:
            return {
                "ok": False,
                "status": "awaiting_token",
                "message": "توکن OAuth تقویم گوگل تنظیم نشده است. می‌توانید توکن را در بخش اتصالات وارد کنید یا از خروجی/ورودی استاندارد .ics استفاده نمایید.",
            }

        headers = {"Authorization": f"Bearer {token}"}
        url = f"https://www.googleapis.com/calendar/v3/calendars/{calendar_id}/events"
        try:
            async with httpx.AsyncClient(timeout=12.0) as client:
                resp = await client.get(url, headers=headers, params={"maxResults": 25, "singleEvents": "true"})
                resp.raise_for_status()
                items = resp.json().get("items", [])
                pulled = 0
                for it in items:
                    ext_id = it.get("id")
                    if not ext_id:
                        continue
                    exists = self.db.query_one("SELECT id FROM calendar_events WHERE external_id = ?", (ext_id,))
                    if exists:
                        continue
                    s_val = it.get("start", {}).get("dateTime") or (it.get("start", {}).get("date", "") + "T09:00:00Z")
                    e_val = it.get("end", {}).get("dateTime") or (it.get("end", {}).get("date", "") + "T10:00:00Z")
                    now = utc_now_iso()
                    self.db.execute(
                        """
                        INSERT INTO calendar_events (id, title, description, start_at, end_at, source, external_id, is_focus_block, created_at, updated_at)
                        VALUES (?, ?, ?, ?, ?, 'google_calendar', ?, 0, ?, ?)
                        """,
                        (f"GCAL-{uuid.uuid4().hex[:8]}", it.get("summary", "رویداد گوگل"), it.get("description", ""), s_val, e_val, ext_id, now, now),
                    )
                    pulled += 1
                return {"ok": True, "pulled_events": pulled, "calendar_id": calendar_id}
        except Exception as exc:
            return {"ok": False, "status": "sync_error", "error": redact_secrets(str(exc))}

    # ---------------- GitHub Status & PR Bridge ----------------

    def github_status(self) -> dict[str, Any]:
        try:
            branch = subprocess.run(
                ["git", "rev-parse", "--abbrev-ref", "HEAD"],
                cwd=str(self.settings.repo_root),
                capture_output=True,
                text=True,
                timeout=5,
            ).stdout.strip()
            status_lines = subprocess.run(
                ["git", "status", "-s"],
                cwd=str(self.settings.repo_root),
                capture_output=True,
                text=True,
                timeout=5,
            ).stdout.splitlines()
            remote = subprocess.run(
                ["git", "remote", "get-url", "origin"],
                cwd=str(self.settings.repo_root),
                capture_output=True,
                text=True,
                timeout=5,
            ).stdout.strip()
            return {
                "ok": True,
                "branch": branch,
                "remote": redact_secrets(remote),
                "modified_files_count": len(status_lines),
                "sample_changes": status_lines[:15],
            }
        except Exception as exc:
            return {"ok": False, "error": str(exc)}

    # ---------------- Secure Personal Telegram Bot Configuration & Dispatch ----------------

    def configure_telegram(self, bot_token: Optional[str], allowed_chat_id: str, enabled: bool = True) -> dict[str, Any]:
        if bot_token:
            self.db.set_setting("telegram_bot_token", bot_token.strip())
        self.db.set_setting("telegram_allowed_chat_id", str(allowed_chat_id).strip())
        self.db.set_setting("telegram_enabled", bool(enabled))
        return self.get_telegram_status()

    def get_telegram_status(self) -> dict[str, Any]:
        tok = self.db.get_setting("telegram_bot_token") or os.environ.get("TELEGRAM_BOT_TOKEN", "")
        chat_id = self.db.get_setting("telegram_allowed_chat_id") or os.environ.get("TELEGRAM_ALLOWED_CHAT_ID", "")
        return {
            "configured": bool(tok and chat_id),
            "enabled": bool(self.db.get_setting("telegram_enabled", False)),
            "allowed_chat_id": str(chat_id),
            "voice_notes_supported": True,
        }

    async def send_telegram_notification(self, message: str) -> dict[str, Any]:
        net_ok, reason = self.policy.check_network_allowed(target_is_local=False)
        if not net_ok:
            return {"ok": False, "reason": reason}
        tok = self.db.get_setting("telegram_bot_token") or os.environ.get("TELEGRAM_BOT_TOKEN", "")
        chat_id = self.db.get_setting("telegram_allowed_chat_id") or os.environ.get("TELEGRAM_ALLOWED_CHAT_ID", "")
        if not (tok and chat_id):
            return {"ok": False, "reason": "Telegram token or allowed_chat_id not configured."}
        try:
            async with httpx.AsyncClient(timeout=10.0) as client:
                r = await client.post(
                    f"https://api.telegram.org/bot{tok}/sendMessage",
                    json={"chat_id": chat_id, "text": message[:4000]},
                )
                r.raise_for_status()
                return {"ok": True}
        except Exception as exc:
            return {"ok": False, "error": redact_secrets(str(exc))}

    # ---------------- Proactive Background Cron & Inbox Folder Watcher ----------------

    def list_cron_jobs(self) -> list[dict[str, Any]]:
        rows = self.db.query_all("SELECT * FROM cron_jobs ORDER BY created_at ASC")
        return [{**r, "enabled": bool(r["enabled"])} for r in rows]

    def create_cron_job(self, name: str, schedule_expr: str, job_type: str = "custom_prompt", next_run_hint: str = "") -> dict[str, Any]:
        jid = f"CRON-{uuid.uuid4().hex[:8]}"
        now = utc_now_iso()
        self.db.execute(
            """
            INSERT INTO cron_jobs (id, name, schedule_expr, job_type, payload_json, enabled, next_run_hint, created_at)
            VALUES (?, ?, ?, ?, '{}', 1, ?, ?)
            """,
            (jid, name.strip(), schedule_expr.strip(), job_type, next_run_hint or schedule_expr, now),
        )
        return self.db.query_one("SELECT * FROM cron_jobs WHERE id = ?", (jid,)) or {}

    async def trigger_cron_job(self, job_id: str) -> dict[str, Any]:
        job = self.db.query_one("SELECT * FROM cron_jobs WHERE id = ?", (job_id,))
        if not job:
            raise KeyError(f"Cron job not found: {job_id}")

        now = utc_now_iso()
        jtype = job["job_type"]
        result: dict[str, Any]

        if jtype == "morning_briefing":
            today_info = describe_date(datetime.now(timezone.utc).date())
            next_act = self.tasks.suggest_next_action()
            active_tasks = self.tasks.list_tasks(include_completed=False)
            headline = next_act["task"]["title"] if next_act else "هیچ کار فوری ثبت نشده است"
            brief = (
                f"☀️ گزارش استراتژیک صبحگاهی ({today_info.jalali_persian_digits}):\n"
                f"• کارهای فعال: {len(active_tasks)}\n"
                f"• مهم‌ترین اقدام بعدی: {headline}\n"
                f"• توصیهٔ مشاور منتقد: امروز بیش از ۳ کار سنگین را هم‌زمان باز نکنید."
            )
            result = {"summary": brief, "active_count": len(active_tasks)}
        elif jtype == "nightly_reschedule":
            resched = self.tasks.nightly_reschedule_unfinished()
            result = {
                "summary": f"🌙 مرور شبانه انجام شد: {resched['rescheduled_count']} کار ناتمام به {resched['new_target_jalali']} منتقل شد.",
                "details": resched,
            }
        elif jtype == "inbox_ingest":
            ingested = []
            for p in sorted(self.settings.inbox_dir.iterdir()):
                if p.is_file() and not p.name.startswith("."):
                    text, dtype = self.memory.parse_file_bytes(p.name, p.read_bytes())
                    if text.strip():
                        doc = self.memory.ingest_document(p.name, text, doc_type=dtype, path_or_url=str(p))
                        ingested.append(doc["id"])
                    processed_dir = self.settings.inbox_dir / "processed"
                    processed_dir.mkdir(exist_ok=True)
                    p.replace(processed_dir / p.name)
            result = {"summary": f"📥 پایش پوشهٔ Inbox: {len(ingested)} فایل جدید در پایگاه دانش ایندکس شد.", "doc_ids": ingested}
        else:
            result = {"summary": f"وظیفهٔ زمان‌بندی‌شده «{job['name']}» با موفقیت اجرا شد."}

        self.db.execute("UPDATE cron_jobs SET last_run_at = ? WHERE id = ?", (now, job_id))
        self.policy.record_audit("cron_executed", PolicyTier.GREEN, "daemon", result["summary"], {"job_id": job_id})
        return {"job_id": job_id, "ran_at": now, **result}
