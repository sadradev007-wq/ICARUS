from __future__ import annotations

import json
import sqlite3
import threading
from contextlib import contextmanager
from pathlib import Path
from typing import Any, Iterable, Iterator, Optional

from .config import IcarusSettings, atomic_write_json, atomic_write_text, utc_now_iso


SCHEMA_SQL = """
PRAGMA journal_mode = WAL;
PRAGMA synchronous = NORMAL;
PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS kv_settings (
    key TEXT PRIMARY KEY,
    value_json TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS tasks (
    id TEXT PRIMARY KEY,
    title TEXT NOT NULL,
    description TEXT NOT NULL DEFAULT '',
    priority TEXT NOT NULL DEFAULT 'normal',
    status TEXT NOT NULL DEFAULT 'inbox',
    due_at TEXT,
    scheduled_start TEXT,
    scheduled_end TEXT,
    estimated_minutes INTEGER NOT NULL DEFAULT 30,
    project_id TEXT,
    parent_id TEXT,
    dag_node_id TEXT,
    source TEXT NOT NULL DEFAULT 'user',
    local_only INTEGER NOT NULL DEFAULT 0,
    taxonomy_domain_id TEXT,
    taxonomy_topic_id TEXT,
    tags_json TEXT NOT NULL DEFAULT '[]',
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    completed_at TEXT
);

CREATE TABLE IF NOT EXISTS execution_events (
    event_id TEXT PRIMARY KEY,
    task_id TEXT NOT NULL,
    run_id TEXT,
    run_status TEXT NOT NULL,
    proposed_status TEXT NOT NULL,
    summary TEXT NOT NULL,
    state TEXT NOT NULL DEFAULT 'pending',
    created_at TEXT NOT NULL,
    decided_at TEXT,
    decided_by TEXT
);

CREATE TABLE IF NOT EXISTS projects_dag (
    id TEXT PRIMARY KEY,
    title TEXT NOT NULL,
    goal TEXT NOT NULL,
    local_only INTEGER NOT NULL DEFAULT 0,
    status TEXT NOT NULL DEFAULT 'active',
    nodes_json TEXT NOT NULL DEFAULT '[]',
    edges_json TEXT NOT NULL DEFAULT '[]',
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS memories (
    id TEXT PRIMARY KEY,
    scope TEXT NOT NULL DEFAULT 'global',
    project_id TEXT,
    category TEXT NOT NULL DEFAULT 'fact',
    content TEXT NOT NULL,
    source TEXT NOT NULL DEFAULT 'auto',
    local_only INTEGER NOT NULL DEFAULT 0,
    taxonomy_domain_id TEXT,
    taxonomy_topic_id TEXT,
    active INTEGER NOT NULL DEFAULT 1,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS knowledge_docs (
    id TEXT PRIMARY KEY,
    title TEXT NOT NULL,
    path_or_url TEXT NOT NULL DEFAULT '',
    doc_type TEXT NOT NULL DEFAULT 'markdown',
    project_id TEXT,
    local_only INTEGER NOT NULL DEFAULT 0,
    content TEXT NOT NULL,
    taxonomy_domain_id TEXT,
    taxonomy_topic_id TEXT,
    tags_json TEXT NOT NULL DEFAULT '[]',
    vector_json TEXT,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE VIRTUAL TABLE IF NOT EXISTS knowledge_fts USING fts5(
    doc_id UNINDEXED,
    title,
    content,
    tags
);

CREATE TABLE IF NOT EXISTS conversations (
    id TEXT PRIMARY KEY,
    title TEXT NOT NULL,
    project_id TEXT,
    local_only INTEGER NOT NULL DEFAULT 0,
    persona_mode TEXT NOT NULL DEFAULT 'critical_advisor',
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS messages (
    id TEXT PRIMARY KEY,
    conversation_id TEXT NOT NULL,
    role TEXT NOT NULL,
    content TEXT NOT NULL,
    metadata_json TEXT NOT NULL DEFAULT '{}',
    created_at TEXT NOT NULL,
    FOREIGN KEY (conversation_id) REFERENCES conversations(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS calendar_events (
    id TEXT PRIMARY KEY,
    title TEXT NOT NULL,
    description TEXT NOT NULL DEFAULT '',
    start_at TEXT NOT NULL,
    end_at TEXT NOT NULL,
    task_id TEXT,
    source TEXT NOT NULL DEFAULT 'icarus',
    external_id TEXT,
    is_focus_block INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS router_providers (
    id TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    tier INTEGER NOT NULL DEFAULT 1,
    protocol TEXT NOT NULL DEFAULT 'openai',
    base_url TEXT NOT NULL,
    api_key_env TEXT NOT NULL DEFAULT '',
    api_keys_json TEXT NOT NULL DEFAULT '[]',
    models_json TEXT NOT NULL DEFAULT '[]',
    is_local INTEGER NOT NULL DEFAULT 0,
    enabled INTEGER NOT NULL DEFAULT 1,
    daily_quota_tokens INTEGER NOT NULL DEFAULT 1000000,
    used_tokens_today INTEGER NOT NULL DEFAULT 0,
    cooldown_until TEXT,
    priority_order INTEGER NOT NULL DEFAULT 10,
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS swarm_runs (
    id TEXT PRIMARY KEY,
    goal TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'running',
    master_agent TEXT NOT NULL DEFAULT 'Supervisor',
    project_id TEXT,
    local_only INTEGER NOT NULL DEFAULT 0,
    total_spawned INTEGER NOT NULL DEFAULT 0,
    total_destroyed INTEGER NOT NULL DEFAULT 0,
    active_subagents INTEGER NOT NULL DEFAULT 0,
    current_step INTEGER NOT NULL DEFAULT 0,
    total_steps INTEGER NOT NULL DEFAULT 1,
    state_checkpoint_json TEXT NOT NULL DEFAULT '{}',
    final_synthesis TEXT NOT NULL DEFAULT '',
    tokens_saved_rtk INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS ephemeral_agents (
    id TEXT PRIMARY KEY,
    swarm_run_id TEXT NOT NULL,
    parent_master TEXT NOT NULL,
    role TEXT NOT NULL,
    micro_task TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'spawned',
    result_summary TEXT NOT NULL DEFAULT '',
    spawned_at TEXT NOT NULL,
    destroyed_at TEXT,
    FOREIGN KEY (swarm_run_id) REFERENCES swarm_runs(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS checkpoints (
    id TEXT PRIMARY KEY,
    label TEXT NOT NULL,
    tier TEXT NOT NULL DEFAULT 'YELLOW',
    action_type TEXT NOT NULL,
    target_path TEXT,
    backup_payload_json TEXT NOT NULL DEFAULT '{}',
    undone INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS approvals (
    id TEXT PRIMARY KEY,
    tier TEXT NOT NULL,
    action_type TEXT NOT NULL,
    title TEXT NOT NULL,
    risk_summary TEXT NOT NULL,
    payload_json TEXT NOT NULL DEFAULT '{}',
    challenge_token TEXT,
    step_count_required INTEGER NOT NULL DEFAULT 1,
    steps_confirmed INTEGER NOT NULL DEFAULT 0,
    status TEXT NOT NULL DEFAULT 'pending',
    created_at TEXT NOT NULL,
    decided_at TEXT
);

CREATE TABLE IF NOT EXISTS mcp_servers (
    id TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    transport TEXT NOT NULL DEFAULT 'stdio',
    command_or_url TEXT NOT NULL,
    args_json TEXT NOT NULL DEFAULT '[]',
    enabled INTEGER NOT NULL DEFAULT 1,
    discovered_tools_json TEXT NOT NULL DEFAULT '[]',
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS cron_jobs (
    id TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    schedule_expr TEXT NOT NULL,
    job_type TEXT NOT NULL,
    payload_json TEXT NOT NULL DEFAULT '{}',
    enabled INTEGER NOT NULL DEFAULT 1,
    last_run_at TEXT,
    next_run_hint TEXT,
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS lessons_evolution (
    id TEXT PRIMARY KEY,
    kind TEXT NOT NULL DEFAULT 'skill_lesson',
    title TEXT NOT NULL,
    content TEXT NOT NULL,
    target_module TEXT,
    proposed_diff TEXT,
    status TEXT NOT NULL DEFAULT 'active',
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS audit_journal (
    seq INTEGER PRIMARY KEY AUTOINCREMENT,
    event_id TEXT NOT NULL UNIQUE,
    prev_hash TEXT NOT NULL,
    entry_hash TEXT NOT NULL,
    action_type TEXT NOT NULL,
    tier TEXT NOT NULL,
    actor TEXT NOT NULL,
    summary TEXT NOT NULL,
    metadata_json TEXT NOT NULL DEFAULT '{}',
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS task_playbooks (
    task_id TEXT PRIMARY KEY,
    verdict TEXT NOT NULL,
    verdict_label TEXT NOT NULL,
    lane TEXT NOT NULL,
    confidence INTEGER NOT NULL DEFAULT 90,
    rationale TEXT NOT NULL,
    steps_json TEXT NOT NULL DEFAULT '[]',
    can_auto_agent INTEGER NOT NULL DEFAULT 0,
    evidence_stage TEXT NOT NULL DEFAULT 'Plan · not run',
    agent_output TEXT NOT NULL DEFAULT '',
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS todo_checklists (
    session_key TEXT PRIMARY KEY,
    items_json TEXT NOT NULL DEFAULT '[]',
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS hermes_skills (
    id TEXT PRIMARY KEY,
    slug TEXT NOT NULL UNIQUE,
    name TEXT NOT NULL,
    category TEXT NOT NULL DEFAULT 'general',
    description TEXT NOT NULL DEFAULT '',
    body_md TEXT NOT NULL DEFAULT '',
    usage_count INTEGER NOT NULL DEFAULT 1,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

-- ---------------- Health & Bio-Performance OS Tables ----------------

CREATE TABLE IF NOT EXISTS health_daily_logs (
    iso_date TEXT PRIMARY KEY,
    sleep_hours REAL NOT NULL DEFAULT 7.5,
    sleep_quality INTEGER NOT NULL DEFAULT 4,
    water_ml INTEGER NOT NULL DEFAULT 0,
    steps INTEGER NOT NULL DEFAULT 0,
    mood_score INTEGER NOT NULL DEFAULT 4,
    energy_score INTEGER NOT NULL DEFAULT 4,
    stress_level INTEGER NOT NULL DEFAULT 3,
    notes TEXT NOT NULL DEFAULT '',
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS health_vitals (
    id TEXT PRIMARY KEY,
    recorded_at TEXT NOT NULL,
    weight_kg REAL,
    systolic_bp INTEGER,
    diastolic_bp INTEGER,
    heart_rate_bpm INTEGER,
    blood_glucose_mg_dl REAL,
    spo2_pct REAL,
    body_temp_c REAL,
    notes TEXT NOT NULL DEFAULT ''
);

CREATE TABLE IF NOT EXISTS health_meals (
    id TEXT PRIMARY KEY,
    iso_date TEXT NOT NULL,
    meal_type TEXT NOT NULL DEFAULT 'lunch',
    title TEXT NOT NULL,
    calories INTEGER NOT NULL DEFAULT 0,
    protein_g REAL NOT NULL DEFAULT 0,
    carbs_g REAL NOT NULL DEFAULT 0,
    fat_g REAL NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS health_workouts (
    id TEXT PRIMARY KEY,
    iso_date TEXT NOT NULL,
    activity_type TEXT NOT NULL,
    title TEXT NOT NULL,
    duration_minutes INTEGER NOT NULL DEFAULT 30,
    calories_burned INTEGER NOT NULL DEFAULT 200,
    intensity TEXT NOT NULL DEFAULT 'moderate',
    notes TEXT NOT NULL DEFAULT '',
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS health_medications (
    id TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    dosage TEXT NOT NULL DEFAULT '',
    schedule_label TEXT NOT NULL DEFAULT 'صبح همراه صبحانه',
    stock_remaining INTEGER NOT NULL DEFAULT 30,
    last_taken_date TEXT,
    active INTEGER NOT NULL DEFAULT 1,
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS health_lab_results (
    id TEXT PRIMARY KEY,
    test_date TEXT NOT NULL,
    biomarker TEXT NOT NULL,
    value REAL NOT NULL,
    unit TEXT NOT NULL,
    ref_min REAL NOT NULL,
    ref_max REAL NOT NULL,
    status TEXT NOT NULL,
    notes TEXT NOT NULL DEFAULT '',
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS health_medical_history (
    id TEXT PRIMARY KEY,
    record_type TEXT NOT NULL DEFAULT 'condition',
    title TEXT NOT NULL,
    severity_or_status TEXT NOT NULL DEFAULT 'active',
    onset_date TEXT NOT NULL DEFAULT '',
    certainty_level TEXT NOT NULL DEFAULT 'self_reported',
    notes TEXT NOT NULL DEFAULT '',
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS health_strength_sets (
    id TEXT PRIMARY KEY,
    iso_date TEXT NOT NULL,
    exercise_name TEXT NOT NULL,
    muscle_group TEXT NOT NULL DEFAULT 'full_body',
    sets_count INTEGER NOT NULL DEFAULT 3,
    reps INTEGER NOT NULL DEFAULT 10,
    weight_kg REAL NOT NULL DEFAULT 20.0,
    rpe REAL NOT NULL DEFAULT 7.5,
    rest_seconds INTEGER NOT NULL DEFAULT 90,
    estimated_1rm REAL NOT NULL DEFAULT 0.0,
    volume_kg REAL NOT NULL DEFAULT 0.0,
    notes TEXT NOT NULL DEFAULT '',
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS health_mental_logs (
    id TEXT PRIMARY KEY,
    iso_date TEXT NOT NULL,
    mood_score INTEGER NOT NULL DEFAULT 7,
    anxiety_level INTEGER NOT NULL DEFAULT 3,
    burnout_score INTEGER NOT NULL DEFAULT 3,
    focus_quality INTEGER NOT NULL DEFAULT 7,
    mental_energy INTEGER NOT NULL DEFAULT 7,
    hrv_ms REAL,
    sleep_bedtime TEXT NOT NULL DEFAULT '23:30',
    sleep_waketime TEXT NOT NULL DEFAULT '07:00',
    breathwork_minutes INTEGER NOT NULL DEFAULT 0,
    notes TEXT NOT NULL DEFAULT '',
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS health_posture_scans (
    id TEXT PRIMARY KEY,
    recorded_at TEXT NOT NULL,
    scan_type TEXT NOT NULL DEFAULT 'posture_static',
    head_forward_deg REAL NOT NULL DEFAULT 8.0,
    shoulder_symmetry_score INTEGER NOT NULL DEFAULT 88,
    hip_alignment_score INTEGER NOT NULL DEFAULT 90,
    overall_form_score INTEGER NOT NULL DEFAULT 86,
    findings_json TEXT NOT NULL DEFAULT '[]',
    notes TEXT NOT NULL DEFAULT ''
);

CREATE TABLE IF NOT EXISTS health_wearable_streams (
    id TEXT PRIMARY KEY,
    measured_at TEXT NOT NULL,
    source_device TEXT NOT NULL,
    protocol TEXT NOT NULL DEFAULT 'apple_healthkit',
    metric_type TEXT NOT NULL,
    value REAL NOT NULL,
    unit TEXT NOT NULL DEFAULT '',
    metadata_json TEXT NOT NULL DEFAULT '{}'
);

-- ---------------- Personal Finance & Wealth OS Tables ----------------

CREATE TABLE IF NOT EXISTS finance_accounts (
    id TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    account_type TEXT NOT NULL DEFAULT 'card',
    currency TEXT NOT NULL DEFAULT 'IRT',
    balance REAL NOT NULL DEFAULT 0,
    institution TEXT NOT NULL DEFAULT '',
    is_asset INTEGER NOT NULL DEFAULT 1,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS finance_transactions (
    id TEXT PRIMARY KEY,
    tx_date TEXT NOT NULL,
    tx_type TEXT NOT NULL,
    category TEXT NOT NULL,
    amount REAL NOT NULL,
    currency TEXT NOT NULL DEFAULT 'IRT',
    account_id TEXT,
    title TEXT NOT NULL,
    merchant_or_party TEXT NOT NULL DEFAULT '',
    notes TEXT NOT NULL DEFAULT '',
    source TEXT NOT NULL DEFAULT 'manual',
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS finance_budgets (
    category TEXT PRIMARY KEY,
    monthly_limit_irt REAL NOT NULL,
    alert_pct INTEGER NOT NULL DEFAULT 80,
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS finance_bills_debts (
    id TEXT PRIMARY KEY,
    kind TEXT NOT NULL DEFAULT 'bill',
    title TEXT NOT NULL,
    counterparty TEXT NOT NULL DEFAULT '',
    amount_irt REAL NOT NULL,
    due_date TEXT NOT NULL,
    recurrence TEXT NOT NULL DEFAULT 'monthly',
    status TEXT NOT NULL DEFAULT 'pending',
    linked_task_id TEXT,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS finance_investments (
    id TEXT PRIMARY KEY,
    symbol TEXT NOT NULL,
    name TEXT NOT NULL,
    asset_class TEXT NOT NULL DEFAULT 'gold',
    quantity REAL NOT NULL,
    avg_buy_price_irt REAL NOT NULL,
    current_price_irt REAL NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS finance_goals (
    id TEXT PRIMARY KEY,
    title TEXT NOT NULL,
    target_amount_irt REAL NOT NULL,
    current_amount_irt REAL NOT NULL DEFAULT 0,
    target_date TEXT,
    priority TEXT NOT NULL DEFAULT 'high',
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS finance_liabilities (
    id TEXT PRIMARY KEY,
    title TEXT NOT NULL,
    lender TEXT NOT NULL DEFAULT '',
    principal_balance_irt REAL NOT NULL,
    annual_interest_rate_pct REAL NOT NULL DEFAULT 23.0,
    minimum_payment_irt REAL NOT NULL DEFAULT 0,
    remaining_months INTEGER NOT NULL DEFAULT 24,
    due_day INTEGER NOT NULL DEFAULT 5,
    source TEXT NOT NULL DEFAULT 'user_entered',
    data_confidence TEXT NOT NULL DEFAULT 'verified_ledger',
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS finance_insurance_policies (
    id TEXT PRIMARY KEY,
    policy_type TEXT NOT NULL DEFAULT 'health',
    provider TEXT NOT NULL DEFAULT '',
    coverage_amount_irt REAL NOT NULL DEFAULT 0,
    annual_premium_irt REAL NOT NULL DEFAULT 0,
    renewal_date TEXT NOT NULL DEFAULT '',
    notes TEXT NOT NULL DEFAULT '',
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS finance_tax_records (
    id TEXT PRIMARY KEY,
    tax_year TEXT NOT NULL DEFAULT '1405',
    jurisdiction TEXT NOT NULL DEFAULT 'IR',
    income_category TEXT NOT NULL DEFAULT 'freelance_tech',
    gross_amount_irt REAL NOT NULL DEFAULT 0,
    deductible_amount_irt REAL NOT NULL DEFAULT 0,
    exempt_amount_irt REAL NOT NULL DEFAULT 0,
    estimated_tax_irt REAL NOT NULL DEFAULT 0,
    status TEXT NOT NULL DEFAULT 'draft_estimate',
    notes TEXT NOT NULL DEFAULT '',
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS finance_action_approvals (
    id TEXT PRIMARY KEY,
    action_type TEXT NOT NULL,
    summary TEXT NOT NULL,
    payload_json TEXT NOT NULL DEFAULT '{}',
    status TEXT NOT NULL DEFAULT 'pending_approval',
    created_at TEXT NOT NULL,
    decided_at TEXT
);
"""


class IcarusDB:
    """Thread-safe SQLite (WAL + FTS5) unified data store with transparent Markdown/JSON exports."""

    def __init__(self, settings: IcarusSettings) -> None:
        self.settings = settings
        self.settings.ensure_dirs()
        self._lock = threading.RLock()
        self._conn = sqlite3.connect(str(self.settings.db_path), check_same_thread=False)
        self._conn.row_factory = sqlite3.Row
        with self._lock:
            self._conn.executescript(SCHEMA_SQL)
            self._migrate_execution_event_decision_audit()
            self._conn.commit()

    def _migrate_execution_event_decision_audit(self) -> None:
        """Add nullable decision-audit fields to databases created by older versions."""
        columns = {
            row["name"]
            for row in self._conn.execute("PRAGMA table_info(execution_events)").fetchall()
        }
        if "decided_at" not in columns:
            self._conn.execute("ALTER TABLE execution_events ADD COLUMN decided_at TEXT")
        if "decided_by" not in columns:
            self._conn.execute("ALTER TABLE execution_events ADD COLUMN decided_by TEXT")

    def close(self) -> None:
        with self._lock:
            self._conn.close()

    def execute(self, sql: str, params: Iterable[Any] = ()) -> sqlite3.Cursor:
        with self._lock:
            if self._conn.in_transaction:
                raise RuntimeError(
                    "IcarusDB.execute cannot run inside a transaction; use its yielded connection"
                )
            cur = self._conn.execute(sql, tuple(params))
            self._conn.commit()
            return cur

    @contextmanager
    def transaction(self) -> Iterator[sqlite3.Connection]:
        """Run related SQL statements atomically under the database lock.

        Use the yielded connection directly; IcarusDB.execute commits each call.
        Nested transactions are rejected. BEGIN IMMEDIATE reserves the writer.
        """
        with self._lock:
            if self._conn.in_transaction:
                raise RuntimeError("Nested IcarusDB transactions are not supported")
            self._conn.execute("BEGIN IMMEDIATE")
            try:
                yield self._conn
            except BaseException:
                self._conn.rollback()
                raise
            else:
                try:
                    self._conn.commit()
                except BaseException:
                    self._conn.rollback()
                    raise

    def query_all(self, sql: str, params: Iterable[Any] = ()) -> list[dict[str, Any]]:
        with self._lock:
            cur = self._conn.execute(sql, tuple(params))
            return [dict(r) for r in cur.fetchall()]

    def query_one(self, sql: str, params: Iterable[Any] = ()) -> Optional[dict[str, Any]]:
        with self._lock:
            cur = self._conn.execute(sql, tuple(params))
            row = cur.fetchone()
            return dict(row) if row else None

    def get_setting(self, key: str, default: Any = None) -> Any:
        row = self.query_one("SELECT value_json FROM kv_settings WHERE key = ?", (key,))
        if not row:
            return default
        try:
            return json.loads(row["value_json"])
        except json.JSONDecodeError:
            return default

    def set_setting(self, key: str, value: Any) -> None:
        self.execute(
            """
            INSERT INTO kv_settings (key, value_json, updated_at)
            VALUES (?, ?, ?)
            ON CONFLICT(key) DO UPDATE SET value_json = excluded.value_json, updated_at = excluded.updated_at
            """,
            (key, json.dumps(value, ensure_ascii=False), utc_now_iso()),
        )

    def export_snapshots(self) -> dict[str, str]:
        """Export human-readable Markdown & JSON mirrors of tasks, memories, and knowledge."""
        tasks = self.query_all("SELECT * FROM tasks ORDER BY updated_at DESC")
        memories = self.query_all("SELECT * FROM memories WHERE active = 1 ORDER BY updated_at DESC")
        tasks_json_path = self.settings.exports_dir / "tasks" / "tasks_snapshot.json"
        memories_md_path = self.settings.exports_dir / "memories" / "MEMORIES.md"

        atomic_write_json(tasks_json_path, {"exported_at": utc_now_iso(), "tasks": tasks})

        lines = ["# حافظهٔ بلندمدت و استراتژیک ایکاروس (ICARUS Memory Vault)", ""]
        for m in memories:
            scope_lbl = f"[{m['scope']}]" if not m.get("project_id") else f"[{m['scope']}:{m['project_id']}]"
            priv = " 🔒(فقط محلی)" if m.get("local_only") else ""
            lines.append(f"- **{scope_lbl}** ({m['category']}){priv}: {m['content']}  _(ثبت: {m['created_at']})_")
        atomic_write_text(memories_md_path, "\n".join(lines) + "\n")
        return {
            "tasks_json": str(tasks_json_path),
            "memories_markdown": str(memories_md_path),
        }
