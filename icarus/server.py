from __future__ import annotations

import asyncio
import hmac
import json
import os
import time
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Literal, Optional

from fastapi import FastAPI, File, Form, Header, HTTPException, Request, UploadFile, WebSocket, WebSocketDisconnect
from fastapi.responses import FileResponse, HTMLResponse, PlainTextResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, ConfigDict, Field, model_validator

from .config import IcarusSettings, utc_now_iso
from .connectors import ConnectorsAndDaemonHub
from .db import IcarusDB
from .evolution import SelfEvolutionAndDatasetStudio
from .finance import PersonalFinanceAndWealthEngine
from .harness_loop import SLASH_COMMANDS_CATALOG, ClaudeCodexHermesHarness
from .health import HealthAndBioPerformanceEngine
from .intake_advisor import OMH_LANES, AutonomousIntakeAndAdvisor
from .jalali import build_jalali_month_grid, describe_date, gregorian_to_jalali
from .memory import MindMemoryEngine
from .policy import AdaptiveSandbox, CapabilityPolicyEngine
from .router import OmniRouter
from .swarm import MASTER_AGENTS, EphemeralSwarmOrchestrator
from .tasks import UnifiedTaskAndDagEngine
from .tools import BodyToolsAndMcpHub


class IcarusKernel:
    """Single cohesive runtime kernel wiring Brain, Mind, Body, Policy, Swarm & Evolution."""

    def __init__(self, settings: Optional[IcarusSettings] = None, *, seed_demo: bool = True) -> None:
        self.settings = settings or IcarusSettings()
        self.db = IcarusDB(self.settings)
        self.policy = CapabilityPolicyEngine(self.db, self.settings)
        self.sandbox = AdaptiveSandbox(self.settings)
        self.router = OmniRouter(self.db, self.settings, self.policy)
        self.memory = MindMemoryEngine(self.db, self.settings, self.policy)
        self.tasks = UnifiedTaskAndDagEngine(self.db, self.settings, self.policy, self.memory)
        self.tools = BodyToolsAndMcpHub(self.db, self.settings, self.policy, self.sandbox)
        self.swarm = EphemeralSwarmOrchestrator(
            self.db, self.settings, self.policy, self.router, self.memory, self.tasks
        )
        self.connectors = ConnectorsAndDaemonHub(
            self.db, self.settings, self.policy, self.tasks, self.memory
        )
        self.evolution = SelfEvolutionAndDatasetStudio(self.db, self.settings, self.policy)
        self.health = HealthAndBioPerformanceEngine(self.db, self.settings, self.policy, self.tasks)
        self.finance = PersonalFinanceAndWealthEngine(self.db, self.settings, self.policy, self.tasks)
        self.advisor = AutonomousIntakeAndAdvisor(
            self.db, self.settings, self.policy, self.router, self.memory, self.tasks, self.swarm
        )
        self.harness = ClaudeCodexHermesHarness(
            self.db, self.settings, self.policy, self.router, self.memory, self.advisor, self.swarm,
            health=self.health, finance=self.finance,
        )
        self._ws_clients: set[WebSocket] = set()
        self.swarm.subscribe(self.broadcast_event)

        if seed_demo:
            self._seed_initial_workspace_if_empty()
            self.health.seed_demo_if_empty()
            self.finance.seed_demo_if_empty()

    async def broadcast_event(self, payload: dict[str, Any]) -> None:
        dead: list[WebSocket] = []
        msg = json.dumps(payload, ensure_ascii=False)
        for ws in list(self._ws_clients):
            try:
                await ws.send_text(msg)
            except Exception:
                dead.append(ws)
        for d in dead:
            self._ws_clients.discard(d)

    def _seed_initial_workspace_if_empty(self) -> None:
        if self.db.get_setting("workspace_seeded_v2"):
            if not self.db.get_setting("workspace_seeded_v3"):
                self.advisor.ingest_brain_dump(
                    "نوشتن تست‌های امنیتی و بنچمارک برای درگاه 9Router\n"
                    "بررسی نهایی معماری کش برداری و تصمیم درباره ظرفیت روزانه فردا\n"
                    "پژوهش و مقایسه بهترین مدل‌های سبک فارسی زیر ۴ میلیارد پارامتر برای سیستم من",
                    source="chief_of_staff_seed",
                )
                self.harness.write_todos(
                    [
                        {"content": "تریاژ خودکار کارهای ورودی و تفکیک مسیرهای OMH", "status": "completed"},
                        {"content": "اجرای خودکار کارهای واگذارپذیر به ایجنت با گیت شواهد (Evidence Gate)", "status": "in_progress"},
                        {"content": "همگام‌سازی برنامهٔ عمیق روزانه در تقویم شمسی", "status": "pending"},
                    ]
                )
                self.db.set_setting("workspace_seeded_v3", True)
            return

        # Seed core strategic memories
        self.memory.save_memory(
            "لحن مورد انتظار من از ایکاروس: مشاور استراتژیک، تحلیل‌گر عمیق و منتقد دقیق فرضیه‌ها همراه با خودمختاری بالا.",
            scope="global",
            category="persona_rule",
            source="system_seed",
        )
        self.memory.save_memory(
            "بهینه‌سازی منابع برای سخت‌افزار سبک (CPU / تا ۶ گیگابایت VRAM) با فشرده‌سازی توکن RTK و SQLite FTS5 اولویت دائمی است.",
            scope="global",
            category="hardware_profile",
            source="system_seed",
        )

        # Seed knowledge documents
        self.memory.ingest_document(
            "معماری هستهٔ نسل دوم ایکاروس (ICARUS v2 OS)",
            (
                "ایکاروس یک سیستم‌عامل عامل‌محور شخصی با سه لایهٔ مغز (OmniRouter با الهام از 9Router و ذخیرهٔ ۲۰ تا ۴۰ درصد توکن)، "
                "ذهن (حافظهٔ دولایه + RAG هیبریدی + طبقه‌بندی ۱۰۰۰ زیرشاخهٔ فارسی) و بدن (لشکر ۵ ایجنت اصلی با قابلیت ساخت و انهدام "
                "تا ۵۰۰ ایجنت فرعی موقت، مفسر کد پایتون، کدنویسی با Diff و تقویم دوزبانهٔ شمسی/میلادی) است."
            ),
            doc_type="markdown",
            tags=["معماری", "ICARUS", "Swarm-500"],
        )

        # Seed an Idea Architect DAG project (which automatically populates ready tasks in Left Drawer!)
        self.tasks.architect_project_dag(
            "راه‌اندازی استودیوی هوشمند مهندسی و مدیریت شخصی",
            "یکپارچه‌سازی روتر مدل‌ها، لشکر ۵۰۰ ایجنتی و تقویم شمسی متصل به گوگل",
        )
        self.tasks.create_task(
            "تنظیم کلیدهای OpenRouter / Gemini یا بررسی Ollama محلی در هاب 9Router",
            description="از تب هاب مسیریاب هوشمند، سرویس‌دهندهٔ دلخواه را متصل کنید یا با موتور داخلی کار کنید.",
            priority="critical",
            status="in_progress",
            estimated_minutes=20,
            tags=["راه‌اندازی", "9Router"],
        )

        self.evolution.extract_skill_lesson(
            "مدیریت لشکر ۵۰۰ ایجنت فرعی روی سخت‌افزار سبک",
            "استفاده از دسته‌های موجی ناهمگام (Semaphore Waves) و انهدام فوری زیرعامل‌ها پس از برداشت نتیجه، مصرف RAM را زیر ۵۰ مگابایت نگه می‌دارد.",
        )

        # Seed Hermes/Codex Incoming Triage Radar items so Chief-of-Staff immediately advises on new work!
        self.advisor.ingest_brain_dump(
            "نوشتن تست‌های امنیتی و بنچمارک برای درگاه 9Router\n"
            "بررسی نهایی معماری کش برداری و تصمیم درباره ظرفیت روزانه فردا\n"
            "پژوهش و مقایسه بهترین مدل‌های سبک فارسی زیر ۴ میلیارد پارامتر برای سیستم من",
            source="chief_of_staff_seed",
        )
        self.harness.write_todos(
            [
                {"content": "تریاژ خودکار کارهای ورودی و تفکیک مسیرهای OMH", "status": "completed"},
                {"content": "اجرای خودکار کارهای واگذارپذیر به ایجنت با گیت شواهد (Evidence Gate)", "status": "in_progress"},
                {"content": "همگام‌سازی برنامهٔ عمیق روزانه در تقویم شمسی", "status": "pending"},
            ]
        )

        self.db.set_setting("workspace_seeded_v2", True)
        self.db.set_setting("workspace_seeded_v3", True)


# ---------------- Request Models ----------------


class ModeReq(BaseModel):
    mode: str


class ToggleReq(BaseModel):
    enabled: bool


class TaskCreateReq(BaseModel):
    title: str
    description: str = ""
    priority: str = "normal"
    status: str = "next"
    due_at: Optional[str] = None
    estimated_minutes: int = 35
    project_id: Optional[str] = None
    local_only: bool = False
    tags: list[str] = Field(default_factory=list)


class TaskPatchReq(BaseModel):
    title: Optional[str] = None
    description: Optional[str] = None
    priority: Optional[str] = None
    status: Optional[str] = None
    due_at: Optional[str] = None
    snooze_days: Optional[int] = None


class HarnessExecutionEventReq(BaseModel):
    """Authenticated, immutable result suggestion from the external Coding Harness."""

    model_config = ConfigDict(extra="forbid")

    schema_: Literal["icarus.execution-event.v1"] = Field(alias="schema")
    event_id: str = Field(pattern=r"^E-[a-f0-9]{32}$")
    task_id: str = Field(min_length=3, max_length=128)
    run_id: str = Field(pattern=r"^[a-f0-9]{32}$")
    run_status: Literal["completed", "step_limit"]
    proposed_status: Literal["completed", "in_progress"]
    summary: str = Field(max_length=1000)
    created_at: datetime

    @model_validator(mode="after")
    def validate_status_and_timestamp(self) -> "HarnessExecutionEventReq":
        expected = "completed" if self.run_status == "completed" else "in_progress"
        if self.proposed_status != expected:
            raise ValueError("proposed_status does not match run_status")
        if self.created_at.tzinfo is None or self.created_at.utcoffset() is None:
            raise ValueError("created_at must include a timezone")
        return self


class DagCreateReq(BaseModel):
    title: str
    goal: str
    local_only: bool = False


class CalendarEventReq(BaseModel):
    title: str
    start_at: str
    end_at: str
    description: str = ""
    task_id: Optional[str] = None


class ChatSendReq(BaseModel):
    message: str
    conversation_id: Optional[str] = None
    project_id: Optional[str] = None
    preferred_provider_id: Optional[str] = None
    preferred_model: Optional[str] = None
    local_only: bool = False
    image_note: Optional[str] = None
    auto_python_code: Optional[str] = None


class SwarmLaunchReq(BaseModel):
    goal: str
    subagent_count: int = Field(default=24, ge=1, le=500)
    project_id: Optional[str] = None
    local_only: bool = False
    create_dag: bool = True


class MemoryCreateReq(BaseModel):
    content: str
    scope: str = "global"
    project_id: Optional[str] = None
    category: str = "fact"
    local_only: bool = False


class MemoryPatchReq(BaseModel):
    content: Optional[str] = None
    active: Optional[bool] = None


class DocIngestReq(BaseModel):
    title: str
    content: str
    doc_type: str = "markdown"
    project_id: Optional[str] = None
    local_only: bool = False
    tags: list[str] = Field(default_factory=list)


class PatchProposeReq(BaseModel):
    relative_path: str
    new_content: str
    workspace_dir: Optional[str] = None
    description: str = ""


class PatchApplyReq(BaseModel):
    patch_id: str
    red_approval_id: Optional[str] = None


class PythonRunReq(BaseModel):
    code: str


class WebResearchReq(BaseModel):
    query_or_url: str
    local_only: bool = False


class McpRegisterReq(BaseModel):
    name: str
    transport: str = "stdio"
    command_or_url: str
    args: list[str] = Field(default_factory=list)


class TelegramConfigReq(BaseModel):
    bot_token: Optional[str] = None
    allowed_chat_id: str
    enabled: bool = True


class CronCreateReq(BaseModel):
    name: str
    schedule_expr: str
    job_type: str = "custom_prompt"
    next_run_hint: str = ""


class ApprovalConfirmReq(BaseModel):
    decision: str = "approve"
    challenge_token: Optional[str] = None


class CoreEvolutionProposeReq(BaseModel):
    title: str
    rationale: str
    target_module: str
    proposed_diff: str


class BrainDumpReq(BaseModel):
    raw_text: str
    local_only: bool = False


class TriageDecisionReq(BaseModel):
    action: str  # auto_execute | accept_today | schedule_slot | drop


class TodoWriteReq(BaseModel):
    items: list[dict[str, Any]]
    session_key: str = "global"


class SkillCreateReq(BaseModel):
    name: str
    description: str
    body_md: str
    category: str = "custom"


# ---------------- Health & Finance Request Schemas ----------------

class HealthDailyPatchReq(BaseModel):
    iso_date: Optional[str] = None
    sleep_hours: Optional[float] = None
    sleep_quality: Optional[int] = None
    add_water_ml: int = 0
    water_ml: Optional[int] = None
    steps: Optional[int] = None
    mood_score: Optional[int] = None
    energy_score: Optional[int] = None
    stress_level: Optional[int] = None
    notes: Optional[str] = None


class HealthVitalReq(BaseModel):
    weight_kg: Optional[float] = None
    systolic_bp: Optional[int] = None
    diastolic_bp: Optional[int] = None
    heart_rate_bpm: Optional[int] = None
    blood_glucose_mg_dl: Optional[float] = None
    spo2_pct: Optional[float] = None
    body_temp_c: Optional[float] = None
    notes: str = ""


class HealthMealReq(BaseModel):
    meal_type: str = "lunch"
    title: str
    calories: Optional[int] = None
    protein_g: Optional[float] = None
    carbs_g: Optional[float] = None
    fat_g: Optional[float] = None


class HealthWorkoutReq(BaseModel):
    activity_type: str = "strength"
    title: str
    duration_minutes: int = 30
    calories_burned: Optional[int] = None
    intensity: str = "moderate"
    notes: str = ""


class HealthMedicationReq(BaseModel):
    name: str
    dosage: str = ""
    schedule_label: str = "صبح همراه صبحانه"
    stock_remaining: int = 30


class HealthLabReq(BaseModel):
    biomarker: str
    value: float
    unit: Optional[str] = None
    ref_min: Optional[float] = None
    ref_max: Optional[float] = None
    notes: str = ""


class HealthFollowupReq(BaseModel):
    title: str
    rationale: str


class HealthMedicalHistoryReq(BaseModel):
    record_type: str = "condition"
    title: str
    severity_or_status: str = "active"
    onset_date: str = ""
    certainty_level: str = "self_reported"
    notes: str = ""


class HealthStrengthSetReq(BaseModel):
    exercise_name: str
    muscle_group: str = "full_body"
    sets_count: int = 3
    reps: int = 10
    weight_kg: float = 20.0
    rpe: float = 7.5
    rest_seconds: int = 90
    notes: str = ""


class HealthAdaptivePlanReq(BaseModel):
    goal: str = "hypertrophy"


class HealthLabSmartParseReq(BaseModel):
    raw_text: str
    test_date: Optional[str] = None


class HealthMentalLogReq(BaseModel):
    mood_score: int = 7
    anxiety_level: int = 3
    burnout_score: int = 3
    focus_quality: int = 7
    mental_energy: int = 7
    hrv_ms: Optional[float] = None
    sleep_bedtime: str = "23:30"
    sleep_waketime: str = "07:00"
    breathwork_minutes: int = 0
    notes: str = ""


class HealthPostureScanReq(BaseModel):
    scan_type: str = "posture_static"
    head_forward_deg: float = 8.0
    shoulder_symmetry_score: int = 88
    hip_alignment_score: int = 90
    notes: str = ""


class HealthWearableIngestReq(BaseModel):
    source_device: str = "Apple Watch / HealthKit"
    protocol: str = "apple_healthkit"
    metrics: list[dict[str, Any]]


class HealthDigitalTwinReq(BaseModel):
    weeks: int = 12
    daily_calorie_delta_kcal: int = -300
    protein_g_per_kg: float = 1.8
    strength_sessions_per_week: int = 4
    cardio_minutes_per_week: int = 120
    sleep_hours_per_night: float = 7.5
    daily_breathwork_minutes: int = 10


class HealthCouncilReq(BaseModel):
    question: str = ""


class FinanceAccountReq(BaseModel):
    name: str
    account_type: str = "card"
    currency: str = "IRT"
    balance: float = 0.0
    institution: str = ""
    is_asset: bool = True


class FinanceTxReq(BaseModel):
    tx_type: str = "expense"
    category: str = "خوراک و سوپرمارکت"
    amount: float
    currency: str = "IRT"
    account_id: Optional[str] = None
    title: str
    merchant_or_party: str = ""
    notes: str = ""
    tx_date: Optional[str] = None


class FinanceNaturalTxReq(BaseModel):
    raw_text: str
    account_id: Optional[str] = None


class FinanceBudgetReq(BaseModel):
    category: str
    monthly_limit_irt: float
    alert_pct: int = 80


class FinanceBillDebtReq(BaseModel):
    kind: str = "bill"
    title: str
    counterparty: str = ""
    amount_irt: float
    due_date: str
    recurrence: str = "monthly"


class FinanceInvestmentReq(BaseModel):
    symbol: str
    name: str
    asset_class: str = "gold"
    quantity: float
    avg_buy_price_irt: float
    current_price_irt: float


class FinanceGoalReq(BaseModel):
    title: str
    target_amount_irt: float
    current_amount_irt: float = 0.0
    target_date: Optional[str] = None


class FinanceGoalContributeReq(BaseModel):
    add_amount_irt: float


class FinanceTransferReq(BaseModel):
    from_account_id: str
    to_account_id: str
    amount: float
    note: str = ""


class FinanceSimReq(BaseModel):
    monthly_saving_irt: float = 20_000_000
    annual_return_pct: float = 28.0
    years: int = 5
    loan_principal_irt: float = 200_000_000
    loan_annual_rate_pct: float = 23.0
    loan_months: int = 36


class FinanceCouncilReq(BaseModel):
    query: str = ""


class FinanceLiabilityReq(BaseModel):
    title: str
    lender: str = ""
    principal_balance_irt: float
    annual_interest_rate_pct: float = 23.0
    minimum_payment_irt: float = 0.0
    remaining_months: int = 24
    due_day: int = 5


class FinanceDebtStrategyReq(BaseModel):
    extra_monthly_payment_irt: float = 3_000_000


class FinanceTaxRecordReq(BaseModel):
    tax_year: str = "1405"
    jurisdiction: str = "IR"
    income_category: str = "freelance_software_engineering"
    gross_amount_irt: float
    deductible_amount_irt: float = 0.0
    exempt_amount_irt: float = 240_000_000.0
    notes: str = ""


class FinanceInsuranceReq(BaseModel):
    policy_type: str = "health_supplementary"
    provider: str
    coverage_amount_irt: float
    annual_premium_irt: float
    renewal_date: str = ""
    notes: str = ""


class FinanceWealthScenariosReq(BaseModel):
    monthly_saving_irt: float = 20_000_000
    monthly_expense_today_irt: float = 35_000_000
    years: int = 10
    inflation_pct: float = 32.0
    base_nominal_return_pct: float = 38.0


class FinanceFraudCheckReq(BaseModel):
    offer_text: str


class FinanceApprovalProposeReq(BaseModel):
    action_type: str = "rebalance_portfolio"
    summary: str
    payload: dict[str, Any] = Field(default_factory=dict)


class FinanceApprovalDecideReq(BaseModel):
    decision: str = "approve"


class HealthHabitToggleReq(BaseModel):
    habit_id: str


class HealthFastingReq(BaseModel):
    protocol: str = "16:8"
    action: str = "start"


def _require_harness_event_token(authorization: Optional[str]) -> None:
    """Fail closed unless the caller presents the configured high-entropy bearer token."""
    expected = os.environ.get("ICARUS_HARNESS_EVENT_TOKEN", "")
    if len(expected) < 32:
        raise HTTPException(status_code=503, detail="Harness event ingestion is not configured")
    if not authorization:
        raise HTTPException(status_code=401, detail="Unauthorized")
    parts = authorization.split(None, 1)
    if len(parts) != 2 or parts[0].lower() != "bearer":
        raise HTTPException(status_code=401, detail="Unauthorized")
    supplied = parts[1].strip()
    if not hmac.compare_digest(supplied.encode("utf-8"), expected.encode("utf-8")):
        raise HTTPException(status_code=401, detail="Unauthorized")


def create_app(settings: Optional[IcarusSettings] = None, *, seed_demo: bool = True) -> FastAPI:
    kernel = IcarusKernel(settings=settings, seed_demo=seed_demo)
    app = FastAPI(
        title="ICARUS Autonomous Agent OS",
        version="2.0.0",
        description="Unified Brain/Mind/Body Agent Platform with 9Router Hub, 500-SubAgent Swarm & Jalali OS",
    )
    app.state.kernel = kernel

    # ---------------- System & Governance ----------------

    @app.get("/api/system/state")
    async def get_system_state() -> dict[str, Any]:
        today_utc = datetime.now(timezone.utc).date()
        today_dual = describe_date(today_utc).to_dict()
        snap_v2 = kernel.tasks.get_public_snapshot("v2")
        pending_approvals = kernel.db.query_all("SELECT * FROM approvals WHERE status = 'pending' ORDER BY created_at DESC")
        recent_checkpoints = kernel.db.query_all("SELECT * FROM checkpoints WHERE undone = 0 ORDER BY created_at DESC LIMIT 12")
        triage_board = kernel.advisor.get_enriched_triage_board()
        h_dash = kernel.health.get_dashboard()
        f_dash = kernel.finance.get_dashboard()
        return {
            "version": "3.1.0",
            "today": today_dual,
            "execution_mode": kernel.policy.execution_mode,
            "offline_shield": kernel.policy.offline_shield,
            "rtk_token_saver": bool(kernel.db.get_setting("rtk_token_saver", kernel.settings.rtk_token_saver)),
            "total_rtk_tokens_saved": int(kernel.db.get_setting("total_rtk_tokens_saved", 0)),
            "max_ephemeral_agents": kernel.settings.max_ephemeral_agents,
            "master_agents": MASTER_AGENTS,
            "sandbox": kernel.sandbox.detect_backend(),
            "audit_chain": kernel.policy.verify_audit_chain(),
            "task_counts": snap_v2["counts"],
            "triage_summary": triage_board["counts"],
            "life_pulse": {
                "readiness_score": h_dash["readiness_score"],
                "sleep_hours": h_dash["daily_log"]["sleep_hours"],
                "water_ml": h_dash["daily_log"]["water_ml"],
                "health_alerts_count": len(h_dash["coach_alerts"]),
                "financial_health_score": f_dash["summary"]["financial_health_score"],
                "net_worth_irt": f_dash["summary"]["net_worth_irt"],
                "runway_months": f_dash["summary"]["runway_months"],
                "savings_rate_pct": f_dash["summary"]["savings_rate_pct"],
                "finance_alerts_count": len([a for a in f_dash["cfo_alerts"] if a["severity"] != "positive"]),
            },
            "next_action": kernel.tasks.suggest_next_action(),
            "pending_approvals": pending_approvals,
            "recent_checkpoints": recent_checkpoints,
        }

    @app.post("/api/system/mode")
    async def set_mode(req: ModeReq) -> dict[str, Any]:
        try:
            mode = kernel.policy.set_execution_mode(req.mode)
            return {"ok": True, "execution_mode": mode}
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc))

    @app.post("/api/system/offline-shield")
    async def set_offline_shield(req: ToggleReq) -> dict[str, Any]:
        val = kernel.policy.set_offline_shield(req.enabled)
        return {"ok": True, "offline_shield": val}

    @app.post("/api/system/rtk")
    async def set_rtk(req: ToggleReq) -> dict[str, Any]:
        kernel.db.set_setting("rtk_token_saver", req.enabled)
        return {"ok": True, "rtk_token_saver": req.enabled}

    # ---------------- Schema-Valid Task Companion v1 / v2 + Rich Tasks & DAG ----------------

    @app.get("/api/v1/tasks")
    async def get_tasks_v1() -> dict[str, Any]:
        return kernel.tasks.get_public_snapshot("v1")

    @app.get("/api/v2/tasks")
    async def get_tasks_v2() -> dict[str, Any]:
        return kernel.tasks.get_public_snapshot("v2")

    @app.get("/api/tasks")
    async def list_all_tasks(include_completed: bool = True) -> dict[str, Any]:
        return {
            "tasks": kernel.tasks.list_tasks(include_completed=include_completed),
            "next_action": kernel.tasks.suggest_next_action(),
        }

    @app.post("/api/tasks")
    async def create_task(req: TaskCreateReq) -> dict[str, Any]:
        task = kernel.tasks.create_task(
            req.title,
            description=req.description,
            priority=req.priority,
            status=req.status,
            due_at=req.due_at,
            estimated_minutes=req.estimated_minutes,
            project_id=req.project_id,
            local_only=req.local_only,
            tags=req.tags,
        )
        await kernel.broadcast_event({"type": "tasks_updated", "task_id": task["id"]})
        return task

    @app.patch("/api/tasks/{task_id}")
    async def update_task(task_id: str, req: TaskPatchReq) -> dict[str, Any]:
        try:
            patch = {k: v for k, v in req.model_dump().items() if v is not None}
            updated = kernel.tasks.update_task(task_id, patch)
            await kernel.broadcast_event({"type": "tasks_updated", "task_id": task_id})
            return updated
        except KeyError as exc:
            raise HTTPException(status_code=404, detail=str(exc))

    @app.post("/api/tasks/{task_id}/execution-events", status_code=202)
    async def ingest_harness_execution_event(
        task_id: str,
        req: HarnessExecutionEventReq,
        authorization: Optional[str] = Header(default=None),
    ) -> dict[str, Any]:
        """Accept a pending result suggestion; never changes task status."""
        _require_harness_event_token(authorization)
        if req.task_id != task_id:
            raise HTTPException(status_code=422, detail="Task ID in path and event body must match")
        try:
            event = kernel.tasks.record_execution_event(
                task_id=task_id,
                event_id=req.event_id,
                run_id=req.run_id,
                run_status=req.run_status,
                proposed_status=req.proposed_status,
                summary=req.summary,
                created_at=utc_now_iso(),
            )
        except KeyError as exc:
            raise HTTPException(status_code=404, detail=str(exc))
        except ValueError as exc:
            raise HTTPException(status_code=409, detail=str(exc))
        if event["created"]:
            await kernel.broadcast_event(
                {"type": "execution_event_received", "task_id": task_id, "event_id": event["event_id"]}
            )
        return {"ok": True, **event}

    @app.post("/api/tasks/{task_id}/delegate")
    async def delegate_task_to_icarus(task_id: str) -> dict[str, Any]:
        """One-click 'بسپار به ایکاروس' from the Left Global Drawer!"""
        t = kernel.tasks.get_task(task_id)
        if not t:
            raise HTTPException(status_code=404, detail="Task not found")
        kernel.tasks.update_task(task_id, {"status": "in_progress"})
        swarm_res = await kernel.swarm.launch_swarm(
            f"اجرای خودکار وظیفه: {t['title']} — {t['description']}",
            subagent_count=12,
            project_id=t.get("project_id"),
            local_only=t.get("local_only", False),
            create_dag=False,
        )
        ev_id = f"E-{uuid.uuid4().hex}"
        run_hex = uuid.uuid4().hex
        kernel.db.execute(
            """
            INSERT INTO execution_events (event_id, task_id, run_id, run_status, proposed_status, summary, state, created_at)
            VALUES (?, ?, ?, 'completed', 'completed', ?, 'pending', ?)
            """,
            (ev_id, task_id, run_hex, swarm_res["final_synthesis"][:950], utc_now_iso()),
        )
        await kernel.broadcast_event({"type": "tasks_updated", "task_id": task_id})
        return {"ok": True, "task_id": task_id, "swarm_run": swarm_res, "execution_event_id": ev_id}

    @app.get("/api/dag")
    async def list_dags() -> dict[str, Any]:
        return {"projects": kernel.tasks.list_projects_dag()}

    @app.post("/api/dag")
    async def create_dag(req: DagCreateReq) -> dict[str, Any]:
        dag = kernel.tasks.architect_project_dag(req.title, req.goal, local_only=req.local_only)
        await kernel.broadcast_event({"type": "dag_created", "project_id": dag["id"]})
        return dag

    # ---------------- Jalali / Gregorian Calendar & Time Coach ----------------

    @app.get("/api/calendar/month")
    async def get_jalali_month(jy: Optional[int] = None, jm: Optional[int] = None) -> dict[str, Any]:
        if not jy or not jm:
            now_d = datetime.now(timezone.utc).date()
            jy, jm, _ = gregorian_to_jalali(now_d.year, now_d.month, now_d.day)
        grid = build_jalali_month_grid(int(jy), int(jm))
        events = kernel.connectors.list_calendar_events()
        return {"grid": grid, "events": events}

    @app.get("/api/calendar/events")
    async def list_calendar_events() -> dict[str, Any]:
        return {"events": kernel.connectors.list_calendar_events()}

    @app.post("/api/calendar/events")
    async def add_calendar_event(req: CalendarEventReq) -> dict[str, Any]:
        return kernel.connectors.create_calendar_event(
            req.title, req.start_at, req.end_at, description=req.description, task_id=req.task_id
        )

    @app.post("/api/calendar/time-block")
    async def run_auto_time_block() -> dict[str, Any]:
        return kernel.tasks.auto_time_block_today()

    @app.post("/api/calendar/nightly-review")
    async def run_nightly_review() -> dict[str, Any]:
        return kernel.tasks.nightly_reschedule_unfinished()

    @app.get("/api/calendar/export.ics")
    async def export_calendar_ics() -> PlainTextResponse:
        ics = kernel.connectors.export_ics()
        return PlainTextResponse(content=ics, media_type="text/calendar")

    @app.post("/api/calendar/import-ics")
    async def import_calendar_ics(request: Request) -> dict[str, Any]:
        body = (await request.body()).decode("utf-8", errors="replace")
        return kernel.connectors.import_ics(body)

    @app.post("/api/calendar/google-sync")
    async def google_calendar_sync(payload: Optional[dict[str, Any]] = None) -> dict[str, Any]:
        tok = (payload or {}).get("access_token")
        if tok:
            kernel.db.set_setting("google_calendar_token", tok)
        return await kernel.connectors.sync_google_calendar(access_token=tok)

    # ---------------- Built-in 9Router Hub & OpenAI-Compatible Proxy (`/v1/*`) ----------------

    @app.get("/api/router/providers")
    async def get_router_providers() -> dict[str, Any]:
        return {
            "providers": kernel.router.list_providers(),
            "total_rtk_tokens_saved": int(kernel.db.get_setting("total_rtk_tokens_saved", 0)),
            "rtk_enabled": bool(kernel.db.get_setting("rtk_token_saver", True)),
            "offline_shield": kernel.policy.offline_shield,
        }

    @app.post("/api/router/providers")
    async def save_router_provider(payload: dict[str, Any]) -> dict[str, Any]:
        return kernel.router.upsert_provider(payload)

    @app.get("/api/router/doctor")
    async def run_router_doctor() -> dict[str, Any]:
        return await kernel.router.doctor_check()

    @app.get("/v1/models")
    async def openai_proxy_models() -> dict[str, Any]:
        """9Router-compatible `/v1/models` endpoint so external CLI coding tools can connect to ICARUS."""
        data = []
        for p in kernel.router.list_providers():
            if not p["enabled"]:
                continue
            for m in p["models"]:
                data.append(
                    {
                        "id": f"{p['id']}/{m}",
                        "object": "model",
                        "created": 1735689600,
                        "owned_by": p["name"],
                    }
                )
        data.append(
            {
                "id": "icarus-auto",
                "object": "model",
                "created": 1735689600,
                "owned_by": "ICARUS OmniRouter",
            }
        )
        return {"object": "list", "data": data}

    @app.post("/v1/chat/completions")
    async def openai_proxy_completions(request: Request) -> dict[str, Any]:
        """9Router-compatible `/v1/chat/completions` proxy with RTK compression & multi-tier failover."""
        body = await request.json()
        messages = body.get("messages", [])
        model_spec = str(body.get("model", "icarus-auto"))
        pref_prov = None
        pref_model = None
        if "/" in model_spec and model_spec != "icarus-auto":
            first, rest = model_spec.split("/", 1)
            known_ids = {p["id"] for p in kernel.router.list_providers()}
            if first in known_ids:
                pref_prov, pref_model = first, rest

        res = await kernel.router.complete(
            messages,
            preferred_provider_id=pref_prov,
            preferred_model=pref_model,
            tools=body.get("tools"),
        )
        return {
            "id": f"chatcmpl-{uuid.uuid4().hex[:16]}",
            "object": "chat.completion",
            "created": int(time.time()),
            "model": f"{res['provider_id']}/{res['model']}",
            "choices": [
                {
                    "index": 0,
                    "message": {"role": "assistant", "content": res["content"]},
                    "finish_reason": "stop",
                }
            ],
            "usage": {
                "prompt_tokens": res["tokens_used"] // 2,
                "completion_tokens": res["tokens_used"] // 2,
                "total_tokens": res["tokens_used"],
                "rtk_tokens_saved": res["tokens_saved_rtk"],
            },
        }

    # ---------------- Strategic Command Chat + Live Step Trace ----------------

    @app.get("/api/chat/conversations")
    async def list_conversations() -> dict[str, Any]:
        convs = kernel.db.query_all("SELECT * FROM conversations ORDER BY updated_at DESC LIMIT 30")
        out = []
        for c in convs:
            msgs = kernel.db.query_all(
                "SELECT * FROM messages WHERE conversation_id = ? ORDER BY created_at ASC",
                (c["id"],),
            )
            parsed_msgs = [{**m, "metadata": json.loads(m["metadata_json"] or "{}")} for m in msgs]
            out.append({**c, "local_only": bool(c["local_only"]), "messages": parsed_msgs})
        return {"conversations": out}

    @app.post("/api/chat/send")
    async def chat_send(req: ChatSendReq) -> dict[str, Any]:
        now = utc_now_iso()
        conv_id = req.conversation_id
        if not conv_id:
            conv_id = f"CNV-{uuid.uuid4().hex[:10]}"
            kernel.db.execute(
                """
                INSERT INTO conversations (id, title, project_id, local_only, persona_mode, created_at, updated_at)
                VALUES (?, ?, ?, ?, 'critical_advisor', ?, ?)
                """,
                (conv_id, req.message[:60], req.project_id, int(req.local_only), now, now),
            )

        trace_steps: list[dict[str, Any]] = []

        # Fast-path Slash Command Engine (/triage, /scan, /dag-ulw, /plan, /review, /compact, /skill, /doctor)
        slash_res = await kernel.harness.execute_slash_command(
            req.message, conversation_id=conv_id, local_only=req.local_only
        )
        if slash_res and slash_res.get("handled"):
            u_msg_id = f"MSG-{uuid.uuid4().hex[:12]}"
            kernel.db.execute(
                "INSERT INTO messages (id, conversation_id, role, content, metadata_json, created_at) VALUES (?, ?, 'user', ?, '{}', ?)",
                (u_msg_id, conv_id, req.message, now),
            )
            meta_slash = {
                "provider_id": "icarus-harness-slash",
                "provider_name": f"موتور فرمان هارنس ({slash_res['command']})",
                "model": "claude-codex-hermes-harness",
                "route_profile": "slash_command",
                "tokens_used": 0,
                "tokens_saved_rtk": 0,
                "latency_ms": 4,
                "trace_steps": [{"step": "slash_cmd", "label": f"اجرای فرمان مستقیم {slash_res['command']}", "detail": "Zero-Token Harness Dispatch"}],
            }
            a_msg_id = f"MSG-{uuid.uuid4().hex[:12]}"
            kernel.db.execute(
                "INSERT INTO messages (id, conversation_id, role, content, metadata_json, created_at) VALUES (?, ?, 'assistant', ?, ?, ?)",
                (a_msg_id, conv_id, slash_res["reply"], json.dumps(meta_slash, ensure_ascii=False), utc_now_iso()),
            )
            await kernel.broadcast_event({"type": "tasks_updated"})
            return {
                "conversation_id": conv_id,
                "assistant_message": {
                    "id": a_msg_id,
                    "role": "assistant",
                    "content": slash_res["reply"],
                    "metadata": meta_slash,
                    "created_at": utc_now_iso(),
                },
            }

        # Step 1: Auto-Memory Capture with 1-Click Undo
        captured_mem = kernel.memory.auto_extract_memory_from_turn(
            req.message, project_id=req.project_id, local_only=req.local_only
        )
        if captured_mem:
            trace_steps.append(
                {
                    "step": "memory_auto_save",
                    "label": "ثبت خودکار در حافظهٔ بلندمدت (دارای دکمهٔ لغو)",
                    "detail": captured_mem["content"][:90],
                    "checkpoint_id": captured_mem["checkpoint_id"],
                }
            )

        # Step 2: Hybrid RAG & Memory Retrieval
        rag_hits = kernel.memory.hybrid_search(req.message, project_id=req.project_id, limit=4)
        active_mems = kernel.memory.list_memories(project_id=req.project_id, include_global=True)[:5]
        trace_steps.append(
            {
                "step": "hybrid_rag_lookup",
                "label": f"بازیابی هیبریدی دانش ({len(rag_hits)} سند مرتبط، {len(active_mems)} گزارهٔ حافظه)",
                "detail": "SQLite FTS5 + Cosine Reranker",
            }
        )

        # Step 3: Optional Python Sandbox Execution if requested
        sandbox_out = None
        if req.auto_python_code:
            sandbox_out = kernel.tools.run_code_interpreter(req.auto_python_code)
            trace_steps.append(
                {
                    "step": "python_code_interpreter",
                    "label": "اجرای کد در مفسر ایزوله پایتون",
                    "detail": (sandbox_out.get("stdout") or sandbox_out.get("stderr") or "")[:160],
                }
            )

        # Persist user message
        u_msg_id = f"MSG-{uuid.uuid4().hex[:12]}"
        kernel.db.execute(
            "INSERT INTO messages (id, conversation_id, role, content, metadata_json, created_at) VALUES (?, ?, 'user', ?, '{}', ?)",
            (u_msg_id, conv_id, req.message, now),
        )

        history_rows = kernel.db.query_all(
            "SELECT role, content FROM messages WHERE conversation_id = ? ORDER BY created_at ASC LIMIT 18",
            (conv_id,),
        )
        mem_context = " | ".join(m["content"][:80] for m in active_mems)
        rag_context = " | ".join(f"{h['title']}: {h['snippet'][:100]}" for h in rag_hits)

        sys_prompt = (
            "تو ایکاروس (ICARUS v2) هستی؛ هم‌زمان مهندس نرم‌افزار ارشد و مشاور استراتژیک منتقد زندگی، پروژه‌ها و دانش کاربر. "
            "به فارسی روان و دقیق پاسخ بده، اما کدها و اصطلاحات فنی را به انگلیسی استاندارد بنویس. "
            "فرضیه‌های ضعیف را مؤدبانه و صریح نقد کن و همیشه اقدام بعدی قابل‌اجرا پیشنهاد بده.\n"
            f"حافظهٔ فعال کاربر: {mem_context}\n"
            f"اسناد مرتبط از پایگاه دانش: {rag_context}"
        )
        if sandbox_out:
            sys_prompt += f"\nنتیجهٔ اجرای مفسر پایتون: {sandbox_out.get('stdout', '')}"

        llm_messages = [{"role": "system", "content": sys_prompt}, *history_rows]
        completion = await kernel.router.complete(
            llm_messages,
            preferred_provider_id=req.preferred_provider_id,
            preferred_model=req.preferred_model,
            local_only=req.local_only,
            has_images=bool(req.image_note),
            context_summary=rag_context[:180] or mem_context[:180],
        )

        trace_steps.append(
            {
                "step": "omni_router_dispatch",
                "label": f"مسیریابی هوشمند ({completion['provider_name']} • {completion['model']})",
                "detail": f"{completion['latency_ms']}ms | توکن مصرفی: {completion['tokens_used']} | ذخیره‌شده با RTK: {completion['tokens_saved_rtk']}",
            }
        )

        meta = {
            "provider_id": completion["provider_id"],
            "provider_name": completion["provider_name"],
            "model": completion["model"],
            "route_profile": completion["route_profile"],
            "tokens_used": completion["tokens_used"],
            "tokens_saved_rtk": completion["tokens_saved_rtk"],
            "latency_ms": completion["latency_ms"],
            "trace_steps": trace_steps,
            "captured_memory": captured_mem,
            "rag_hits": rag_hits,
        }
        a_msg_id = f"MSG-{uuid.uuid4().hex[:12]}"
        kernel.db.execute(
            "INSERT INTO messages (id, conversation_id, role, content, metadata_json, created_at) VALUES (?, ?, 'assistant', ?, ?, ?)",
            (a_msg_id, conv_id, completion["content"], json.dumps(meta, ensure_ascii=False), utc_now_iso()),
        )
        kernel.db.execute("UPDATE conversations SET updated_at = ? WHERE id = ?", (utc_now_iso(), conv_id))

        return {
            "conversation_id": conv_id,
            "assistant_message": {
                "id": a_msg_id,
                "role": "assistant",
                "content": completion["content"],
                "metadata": meta,
                "created_at": utc_now_iso(),
            },
        }

    # ---------------- Swarm 500 Ephemeral Sub-Agent Matrix ----------------

    @app.get("/api/swarm/runs")
    async def list_swarm_runs() -> dict[str, Any]:
        return {"master_agents": MASTER_AGENTS, "runs": kernel.swarm.list_runs()}

    @app.get("/api/swarm/runs/{run_id}")
    async def get_swarm_run(run_id: str) -> dict[str, Any]:
        r = kernel.swarm.get_run(run_id)
        if not r:
            raise HTTPException(status_code=404, detail="Swarm run not found")
        return r

    @app.post("/api/swarm/launch")
    async def launch_swarm(req: SwarmLaunchReq) -> dict[str, Any]:
        return await kernel.swarm.launch_swarm(
            req.goal,
            subagent_count=req.subagent_count,
            project_id=req.project_id,
            local_only=req.local_only,
            create_dag=req.create_dag,
        )

    @app.post("/api/swarm/runs/{run_id}/pause")
    async def pause_swarm(run_id: str) -> dict[str, Any]:
        return kernel.swarm.request_pause(run_id)

    @app.post("/api/swarm/runs/{run_id}/resume")
    async def resume_swarm(run_id: str) -> dict[str, Any]:
        return await kernel.swarm.resume_swarm(run_id)

    # ---------------- Memory, Multi-Format RAG & 1,000-Subtopic Knowledge Map ----------------

    @app.get("/api/memory")
    async def get_memories(project_id: Optional[str] = None) -> dict[str, Any]:
        return {"memories": kernel.memory.list_memories(project_id=project_id)}

    @app.post("/api/memory")
    async def add_memory(req: MemoryCreateReq) -> dict[str, Any]:
        return kernel.memory.save_memory(
            req.content,
            scope=req.scope,
            project_id=req.project_id,
            category=req.category,
            source="manual",
            local_only=req.local_only,
        )

    @app.patch("/api/memory/{memory_id}")
    async def edit_memory(memory_id: str, req: MemoryPatchReq) -> dict[str, Any]:
        return kernel.memory.update_or_delete_memory(memory_id, content=req.content, active=req.active)

    @app.get("/api/knowledge/search")
    async def search_knowledge(q: str = "", project_id: Optional[str] = None) -> dict[str, Any]:
        return {"results": kernel.memory.hybrid_search(q, project_id=project_id)}

    @app.post("/api/knowledge/ingest")
    async def ingest_knowledge(req: DocIngestReq) -> dict[str, Any]:
        return kernel.memory.ingest_document(
            req.title,
            req.content,
            doc_type=req.doc_type,
            project_id=req.project_id,
            local_only=req.local_only,
            tags=req.tags,
        )

    @app.post("/api/knowledge/upload")
    async def upload_knowledge_file(
        file: UploadFile = File(...),
        local_only: bool = Form(default=False),
    ) -> dict[str, Any]:
        raw = await file.read()
        fname = file.filename or "uploaded_doc.txt"
        text, dtype = kernel.memory.parse_file_bytes(fname, raw)
        if not text.strip():
            raise HTTPException(status_code=400, detail="متنی قابل استخراج در فایل یافت نشد.")
        return kernel.memory.ingest_document(fname, text, doc_type=dtype, local_only=local_only)

    @app.get("/api/knowledge/map")
    async def get_knowledge_map() -> dict[str, Any]:
        return kernel.memory.build_knowledge_map()

    # ---------------- Coding Agent, Diff Patching, Python Sandbox, Web & MCP ----------------

    @app.get("/api/tools/workspace")
    async def inspect_workspace(workspace_dir: Optional[str] = None) -> dict[str, Any]:
        return kernel.tools.inspect_workspace(workspace_dir=workspace_dir)

    @app.post("/api/tools/patch/propose")
    async def propose_patch(req: PatchProposeReq) -> dict[str, Any]:
        return kernel.tools.propose_file_patch(
            req.relative_path,
            req.new_content,
            workspace_dir=req.workspace_dir,
            description=req.description,
        )

    @app.post("/api/tools/patch/apply")
    async def apply_patch(req: PatchApplyReq) -> dict[str, Any]:
        return kernel.tools.apply_file_patch(req.patch_id, force_after_red_approval_id=req.red_approval_id)

    @app.post("/api/tools/python")
    async def run_python_code(req: PythonRunReq) -> dict[str, Any]:
        return kernel.tools.run_code_interpreter(req.code)

    @app.post("/api/tools/web-research")
    async def run_web_research(req: WebResearchReq) -> dict[str, Any]:
        return await kernel.tools.web_research(req.query_or_url, local_only=req.local_only)

    @app.get("/api/mcp/servers")
    async def get_mcp_servers() -> dict[str, Any]:
        return {"servers": kernel.tools.list_mcp_servers()}

    @app.post("/api/mcp/servers")
    async def register_mcp(req: McpRegisterReq) -> dict[str, Any]:
        return kernel.tools.register_mcp_server(req.name, req.transport, req.command_or_url, req.args)

    # ---------------- External Connectors, Cron & Security Center ----------------

    @app.get("/api/connectors/status")
    async def get_connectors_status() -> dict[str, Any]:
        return {
            "telegram": kernel.connectors.get_telegram_status(),
            "github": kernel.connectors.github_status(),
            "google_calendar_configured": bool(kernel.db.get_setting("google_calendar_token")),
        }

    @app.post("/api/connectors/telegram")
    async def save_telegram_config(req: TelegramConfigReq) -> dict[str, Any]:
        return kernel.connectors.configure_telegram(req.bot_token, req.allowed_chat_id, req.enabled)

    @app.get("/api/cron")
    async def get_cron_jobs() -> dict[str, Any]:
        return {"jobs": kernel.connectors.list_cron_jobs()}

    @app.post("/api/cron")
    async def add_cron_job(req: CronCreateReq) -> dict[str, Any]:
        return kernel.connectors.create_cron_job(req.name, req.schedule_expr, req.job_type, req.next_run_hint)

    @app.post("/api/cron/{job_id}/run")
    async def run_cron_now(job_id: str) -> dict[str, Any]:
        return await kernel.connectors.trigger_cron_job(job_id)

    @app.get("/api/security/approvals")
    async def list_approvals() -> dict[str, Any]:
        return {"approvals": kernel.db.query_all("SELECT * FROM approvals ORDER BY created_at DESC LIMIT 40")}

    @app.post("/api/security/approvals/{approval_id}/confirm")
    async def confirm_approval(approval_id: str, req: ApprovalConfirmReq) -> dict[str, Any]:
        try:
            return kernel.policy.confirm_approval(approval_id, decision=req.decision, challenge_token=req.challenge_token)
        except (KeyError, ValueError) as exc:
            raise HTTPException(status_code=400, detail=str(exc))

    @app.get("/api/security/checkpoints")
    async def list_checkpoints() -> dict[str, Any]:
        return {"checkpoints": kernel.db.query_all("SELECT * FROM checkpoints ORDER BY created_at DESC LIMIT 40")}

    @app.post("/api/security/checkpoints/{checkpoint_id}/undo")
    async def undo_checkpoint(checkpoint_id: str) -> dict[str, Any]:
        try:
            res = kernel.policy.undo_checkpoint(checkpoint_id)
            await kernel.broadcast_event({"type": "checkpoint_undone", "checkpoint_id": checkpoint_id})
            return res
        except KeyError as exc:
            raise HTTPException(status_code=404, detail=str(exc))

    @app.get("/api/security/audit")
    async def get_audit_log() -> dict[str, Any]:
        return {
            "verification": kernel.policy.verify_audit_chain(),
            "entries": kernel.db.query_all("SELECT * FROM audit_journal ORDER BY seq DESC LIMIT 60"),
        }

    # ---------------- Self-Evolution & Local LLM Dataset Studio ----------------

    @app.get("/api/evolution")
    async def get_evolution() -> dict[str, Any]:
        return {"items": kernel.evolution.list_evolution_items()}

    @app.post("/api/evolution/propose-core")
    async def propose_core_evo(req: CoreEvolutionProposeReq) -> dict[str, Any]:
        return kernel.evolution.propose_core_evolution(
            req.title, req.rationale, req.target_module, req.proposed_diff
        )

    @app.get("/api/datasets/stats")
    async def get_dataset_stats() -> dict[str, Any]:
        return kernel.evolution.dataset_stats()

    @app.post("/api/datasets/export")
    async def export_datasets() -> dict[str, Any]:
        return kernel.evolution.export_training_datasets()

    # ---------------- Autonomous Chief-of-Staff Triage & Claude/Codex/Hermes Harness ----------------

    @app.get("/api/triage/board")
    async def get_triage_board() -> dict[str, Any]:
        return kernel.advisor.get_enriched_triage_board()

    @app.post("/api/triage/brain-dump")
    async def ingest_brain_dump(req: BrainDumpReq) -> dict[str, Any]:
        res = kernel.advisor.ingest_brain_dump(req.raw_text, local_only=req.local_only)
        await kernel.broadcast_event({"type": "tasks_updated"})
        return res

    @app.post("/api/triage/harvest")
    async def run_auto_harvester(workspace_dir: Optional[str] = None) -> dict[str, Any]:
        res = kernel.advisor.auto_harvest_all_sources(workspace_dir=workspace_dir)
        await kernel.broadcast_event({"type": "tasks_updated"})
        return res

    @app.post("/api/triage/{task_id}/decide")
    async def decide_triage_task(task_id: str, req: TriageDecisionReq) -> dict[str, Any]:
        try:
            res = await kernel.advisor.apply_advisor_decision(task_id, req.action)
            await kernel.broadcast_event({"type": "tasks_updated", "task_id": task_id})
            return res
        except KeyError as exc:
            raise HTTPException(status_code=404, detail=str(exc))

    @app.post("/api/triage/auto-claim-sweep")
    async def run_auto_claim_sweep() -> dict[str, Any]:
        res = await kernel.advisor.run_autonomous_auto_claim_batch(max_tasks=6)
        await kernel.broadcast_event({"type": "tasks_updated"})
        return res

    @app.get("/api/harness/catalog")
    async def get_harness_catalog() -> dict[str, Any]:
        return {
            "slash_commands": SLASH_COMMANDS_CATALOG,
            "omh_lanes": OMH_LANES,
            "todos": kernel.harness.get_todos("global"),
            "skills": kernel.harness.list_skills(),
            "user_profile_md": kernel.harness.build_user_profile_md(),
        }

    @app.post("/api/harness/todos")
    async def save_harness_todos(req: TodoWriteReq) -> dict[str, Any]:
        items = kernel.harness.write_todos(req.items, session_key=req.session_key)
        return {"todos": items}

    @app.post("/api/harness/skills")
    async def create_hermes_skill(req: SkillCreateReq) -> dict[str, Any]:
        return kernel.harness.create_skill(req.name, req.description, req.body_md, category=req.category)

    @app.get("/api/harness/grep")
    async def grep_codebase(q: str) -> dict[str, Any]:
        return {"hits": kernel.harness.grep_workspace(q)}

    # ---------------- Health & Bio-Performance OS Endpoints ----------------

    @app.get("/api/health-os/dashboard")
    async def get_health_dashboard() -> dict[str, Any]:
        return kernel.health.get_dashboard()

    @app.post("/api/health-os/profile")
    async def update_health_profile(patch: dict[str, Any]) -> dict[str, Any]:
        return kernel.health.update_profile(patch)

    @app.post("/api/health-os/daily")
    async def update_health_daily(req: HealthDailyPatchReq) -> dict[str, Any]:
        return kernel.health.update_daily_log(
            iso_date=req.iso_date,
            sleep_hours=req.sleep_hours,
            sleep_quality=req.sleep_quality,
            add_water_ml=req.add_water_ml,
            water_ml=req.water_ml,
            steps=req.steps,
            mood_score=req.mood_score,
            energy_score=req.energy_score,
            stress_level=req.stress_level,
            notes=req.notes,
        )

    @app.post("/api/health-os/vitals")
    async def add_health_vital(req: HealthVitalReq) -> dict[str, Any]:
        return kernel.health.log_vitals(
            weight_kg=req.weight_kg,
            systolic_bp=req.systolic_bp,
            diastolic_bp=req.diastolic_bp,
            heart_rate_bpm=req.heart_rate_bpm,
            blood_glucose_mg_dl=req.blood_glucose_mg_dl,
            spo2_pct=req.spo2_pct,
            body_temp_c=req.body_temp_c,
            notes=req.notes,
        )

    @app.post("/api/health-os/meals")
    async def add_health_meal(req: HealthMealReq) -> dict[str, Any]:
        return kernel.health.log_meal(
            req.meal_type,
            req.title,
            calories=req.calories,
            protein_g=req.protein_g,
            carbs_g=req.carbs_g,
            fat_g=req.fat_g,
        )

    @app.post("/api/health-os/workouts")
    async def add_health_workout(req: HealthWorkoutReq) -> dict[str, Any]:
        return kernel.health.log_workout(
            req.activity_type,
            req.title,
            duration_minutes=req.duration_minutes,
            calories_burned=req.calories_burned,
            intensity=req.intensity,
            notes=req.notes,
        )

    @app.post("/api/health-os/medications")
    async def add_health_medication(req: HealthMedicationReq) -> dict[str, Any]:
        return kernel.health.add_medication(req.name, req.dosage, req.schedule_label, req.stock_remaining)

    @app.post("/api/health-os/medications/{med_id}/take")
    async def take_health_medication(med_id: str) -> dict[str, Any]:
        try:
            return kernel.health.take_medication(med_id)
        except KeyError as exc:
            raise HTTPException(status_code=404, detail=str(exc))

    @app.post("/api/health-os/labs")
    async def add_health_lab(req: HealthLabReq) -> dict[str, Any]:
        return kernel.health.add_lab_result(
            req.biomarker,
            req.value,
            unit=req.unit,
            ref_min=req.ref_min,
            ref_max=req.ref_max,
            notes=req.notes,
        )

    @app.post("/api/health-os/followup-task")
    async def create_health_followup_task(req: HealthFollowupReq) -> dict[str, Any]:
        t = kernel.health.create_followup_task_from_health(req.title, req.rationale)
        await kernel.broadcast_event({"type": "tasks_updated"})
        return t

    @app.post("/api/health-os/habits/toggle")
    async def toggle_health_habit(req: HealthHabitToggleReq) -> dict[str, Any]:
        return {"habits": kernel.health.toggle_habit(req.habit_id)}

    @app.post("/api/health-os/fasting")
    async def update_health_fasting(req: HealthFastingReq) -> dict[str, Any]:
        return kernel.health.update_fasting(req.protocol, req.action)

    @app.get("/api/health-os/export.csv")
    async def export_health_csv() -> PlainTextResponse:
        return PlainTextResponse(
            kernel.health.export_health_csv(),
            media_type="text/csv; charset=utf-8",
            headers={"Content-Disposition": 'attachment; filename="icarus-health-records.csv"'},
        )

    @app.post("/api/health-os/history")
    async def add_health_medical_history(req: HealthMedicalHistoryReq) -> dict[str, Any]:
        return kernel.health.intelligence.add_medical_history(
            record_type=req.record_type,
            title=req.title,
            severity_or_status=req.severity_or_status,
            onset_date=req.onset_date,
            certainty_level=req.certainty_level,
            notes=req.notes,
        )

    @app.post("/api/health-os/trainer/sets")
    async def add_health_strength_set(req: HealthStrengthSetReq) -> dict[str, Any]:
        return kernel.health.intelligence.log_strength_set(
            exercise_name=req.exercise_name,
            muscle_group=req.muscle_group,
            sets_count=req.sets_count,
            reps=req.reps,
            weight_kg=req.weight_kg,
            rpe=req.rpe,
            rest_seconds=req.rest_seconds,
            notes=req.notes,
        )

    @app.post("/api/health-os/trainer/adaptive-plan")
    async def build_health_adaptive_plan(req: HealthAdaptivePlanReq) -> dict[str, Any]:
        snap = kernel.health.get_base_snapshot()
        return kernel.health.intelligence.get_trainer_analytics(goal=req.goal, readiness_score=snap["readiness_score"])

    @app.post("/api/health-os/labs/smart-parse")
    async def smart_parse_health_labs(req: HealthLabSmartParseReq) -> dict[str, Any]:
        return kernel.health.intelligence.parse_lab_report_text(req.raw_text, test_date=req.test_date)

    @app.post("/api/health-os/mental")
    async def add_health_mental_log(req: HealthMentalLogReq) -> dict[str, Any]:
        return kernel.health.intelligence.log_mental_recovery(
            mood_score=req.mood_score,
            anxiety_level=req.anxiety_level,
            burnout_score=req.burnout_score,
            focus_quality=req.focus_quality,
            mental_energy=req.mental_energy,
            hrv_ms=req.hrv_ms,
            sleep_bedtime=req.sleep_bedtime,
            sleep_waketime=req.sleep_waketime,
            breathwork_minutes=req.breathwork_minutes,
            notes=req.notes,
        )

    @app.post("/api/health-os/posture-scan")
    async def add_health_posture_scan(req: HealthPostureScanReq) -> dict[str, Any]:
        return kernel.health.intelligence.log_posture_scan(
            scan_type=req.scan_type,
            head_forward_deg=req.head_forward_deg,
            shoulder_symmetry_score=req.shoulder_symmetry_score,
            hip_alignment_score=req.hip_alignment_score,
            notes=req.notes,
        )

    @app.post("/api/health-os/wearables/ingest")
    async def ingest_health_wearable_stream(req: HealthWearableIngestReq) -> dict[str, Any]:
        return kernel.health.intelligence.ingest_wearable_stream(
            source_device=req.source_device,
            protocol=req.protocol,
            metrics=req.metrics,
        )

    @app.get("/api/health-os/fhir-bundle.json")
    async def export_health_fhir_bundle() -> dict[str, Any]:
        return kernel.health.intelligence.export_fhir_r4_bundle()

    @app.get("/api/health-os/evidence")
    async def search_health_scientific_evidence(q: str = "") -> dict[str, Any]:
        return {"items": kernel.health.intelligence.query_scientific_evidence(q)}

    @app.post("/api/health-os/digital-twin/simulate")
    async def simulate_health_digital_twin(req: HealthDigitalTwinReq) -> dict[str, Any]:
        return kernel.health.intelligence.simulate_digital_twin(
            weeks=req.weeks,
            daily_calorie_delta_kcal=req.daily_calorie_delta_kcal,
            protein_g_per_kg=req.protein_g_per_kg,
            strength_sessions_per_week=req.strength_sessions_per_week,
            cardio_minutes_per_week=req.cardio_minutes_per_week,
            sleep_hours_per_night=req.sleep_hours_per_night,
            daily_breathwork_minutes=req.daily_breathwork_minutes,
        )

    @app.post("/api/health-os/council")
    async def run_health_multi_agent_council(req: HealthCouncilReq) -> dict[str, Any]:
        return kernel.health.intelligence.run_multi_agent_council(req.question)

    @app.post("/api/health-os/privacy")
    async def update_health_privacy_mode(patch: dict[str, Any]) -> dict[str, Any]:
        cur = kernel.db.get_setting("health_privacy_mode", {"strict_local_only": True, "anonymize_exports": True, "allow_cloud_research": False})
        merged = {**cur, **patch}
        kernel.db.set_setting("health_privacy_mode", merged)
        return merged

    # ---------------- Personal Finance & Wealth OS Endpoints ----------------

    @app.get("/api/finance/dashboard")
    async def get_finance_dashboard() -> dict[str, Any]:
        return kernel.finance.get_dashboard()

    @app.post("/api/finance/fx-rates")
    async def update_finance_fx_rates(rates: dict[str, float]) -> dict[str, Any]:
        return {"fx_rates": kernel.finance.update_fx_rates(rates)}

    @app.post("/api/finance/accounts")
    async def create_finance_account(req: FinanceAccountReq) -> dict[str, Any]:
        return kernel.finance.create_account(
            req.name, req.account_type, req.currency, req.balance, institution=req.institution, is_asset=req.is_asset
        )

    @app.post("/api/finance/transactions")
    async def add_finance_tx(req: FinanceTxReq) -> dict[str, Any]:
        try:
            return kernel.finance.add_transaction(
                tx_type=req.tx_type,
                category=req.category,
                amount=req.amount,
                currency=req.currency,
                account_id=req.account_id,
                title=req.title,
                merchant_or_party=req.merchant_or_party,
                notes=req.notes,
                tx_date=req.tx_date,
            )
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc))

    @app.post("/api/finance/transactions/smart-parse")
    async def smart_parse_finance_tx(req: FinanceNaturalTxReq) -> dict[str, Any]:
        try:
            return kernel.finance.ingest_natural_text_or_sms(req.raw_text, account_id=req.account_id)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc))

    @app.post("/api/finance/budgets")
    async def set_finance_budget(req: FinanceBudgetReq) -> dict[str, Any]:
        return kernel.finance.set_budget(req.category, req.monthly_limit_irt, req.alert_pct)

    @app.post("/api/finance/bills")
    async def add_finance_bill(req: FinanceBillDebtReq) -> dict[str, Any]:
        return kernel.finance.add_bill_or_debt(
            kind=req.kind,
            title=req.title,
            counterparty=req.counterparty,
            amount_irt=req.amount_irt,
            due_date=req.due_date,
            recurrence=req.recurrence,
        )

    @app.post("/api/finance/bills/{bill_id}/settle")
    async def settle_finance_bill(bill_id: str) -> dict[str, Any]:
        try:
            return kernel.finance.settle_bill_or_debt(bill_id)
        except KeyError as exc:
            raise HTTPException(status_code=404, detail=str(exc))

    @app.post("/api/finance/bills/{bill_id}/sync-task")
    async def sync_finance_bill_task(bill_id: str) -> dict[str, Any]:
        try:
            t = kernel.finance.sync_bill_to_task_radar(bill_id)
            await kernel.broadcast_event({"type": "tasks_updated"})
            return t
        except KeyError as exc:
            raise HTTPException(status_code=404, detail=str(exc))

    @app.post("/api/finance/investments")
    async def add_finance_investment(req: FinanceInvestmentReq) -> dict[str, Any]:
        return kernel.finance.upsert_investment(
            req.symbol, req.name, req.asset_class, req.quantity, req.avg_buy_price_irt, req.current_price_irt
        )

    @app.post("/api/finance/goals")
    async def add_finance_goal(req: FinanceGoalReq) -> dict[str, Any]:
        return kernel.finance.create_goal(
            req.title, req.target_amount_irt, current_amount_irt=req.current_amount_irt, target_date=req.target_date
        )

    @app.post("/api/finance/goals/{goal_id}/contribute")
    async def contribute_finance_goal(goal_id: str, req: FinanceGoalContributeReq) -> dict[str, Any]:
        try:
            return kernel.finance.contribute_to_goal(goal_id, req.add_amount_irt)
        except KeyError as exc:
            raise HTTPException(status_code=404, detail=str(exc))

    @app.post("/api/finance/transfer")
    async def transfer_finance_funds(req: FinanceTransferReq) -> dict[str, Any]:
        try:
            return kernel.finance.transfer_between_accounts(
                req.from_account_id, req.to_account_id, req.amount, req.note
            )
        except (KeyError, ValueError) as exc:
            raise HTTPException(status_code=400, detail=str(exc))

    @app.post("/api/finance/simulate")
    async def simulate_finance_wealth(req: FinanceSimReq) -> dict[str, Any]:
        return kernel.finance.simulate_wealth_and_loan(
            monthly_saving_irt=req.monthly_saving_irt,
            annual_return_pct=req.annual_return_pct,
            years=req.years,
            loan_principal_irt=req.loan_principal_irt,
            loan_annual_rate_pct=req.loan_annual_rate_pct,
            loan_months=req.loan_months,
        )

    @app.get("/api/finance/export.csv")
    async def export_finance_csv() -> PlainTextResponse:
        csv_body = kernel.finance.export_transactions_csv()
        return PlainTextResponse(
            csv_body,
            media_type="text/csv; charset=utf-8",
            headers={"Content-Disposition": 'attachment; filename="icarus-finance-ledger.csv"'},
        )

    @app.post("/api/finance/profile")
    async def update_finance_intelligence_profile(patch: dict[str, Any]) -> dict[str, Any]:
        return kernel.finance.intelligence.update_financial_profile(patch)

    @app.post("/api/finance/council")
    async def run_finance_intelligence_council(req: FinanceCouncilReq) -> dict[str, Any]:
        return kernel.finance.intelligence.run_financial_intelligence_council(req.query)

    @app.post("/api/finance/liabilities")
    async def add_finance_liability(req: FinanceLiabilityReq) -> dict[str, Any]:
        return kernel.finance.intelligence.add_liability(
            title=req.title,
            lender=req.lender,
            principal_balance_irt=req.principal_balance_irt,
            annual_interest_rate_pct=req.annual_interest_rate_pct,
            minimum_payment_irt=req.minimum_payment_irt,
            remaining_months=req.remaining_months,
            due_day=req.due_day,
        )

    @app.post("/api/finance/debt-strategies")
    async def compare_finance_debt_strategies(req: FinanceDebtStrategyReq) -> dict[str, Any]:
        return kernel.finance.intelligence.compare_debt_strategies(req.extra_monthly_payment_irt)

    @app.post("/api/finance/tax")
    async def add_finance_tax_record(req: FinanceTaxRecordReq) -> dict[str, Any]:
        return kernel.finance.intelligence.add_tax_record(
            tax_year=req.tax_year,
            jurisdiction=req.jurisdiction,
            income_category=req.income_category,
            gross_amount_irt=req.gross_amount_irt,
            deductible_amount_irt=req.deductible_amount_irt,
            exempt_amount_irt=req.exempt_amount_irt,
            notes=req.notes,
        )

    @app.post("/api/finance/insurance")
    async def add_finance_insurance_policy(req: FinanceInsuranceReq) -> dict[str, Any]:
        return kernel.finance.intelligence.add_insurance_policy(
            policy_type=req.policy_type,
            provider=req.provider,
            coverage_amount_irt=req.coverage_amount_irt,
            annual_premium_irt=req.annual_premium_irt,
            renewal_date=req.renewal_date,
            notes=req.notes,
        )

    @app.post("/api/finance/scenarios")
    async def simulate_finance_multi_scenarios(req: FinanceWealthScenariosReq) -> dict[str, Any]:
        snap = kernel.finance.get_base_snapshot()
        return kernel.finance.intelligence.simulate_multi_scenario_wealth(
            starting_net_worth_irt=snap["summary"]["net_worth_irt"],
            monthly_saving_irt=req.monthly_saving_irt,
            monthly_expense_today_irt=req.monthly_expense_today_irt,
            years=req.years,
            inflation_pct=req.inflation_pct,
            base_nominal_return_pct=req.base_nominal_return_pct,
        )

    @app.post("/api/finance/fraud-check")
    async def check_finance_fraud_or_scam(req: FinanceFraudCheckReq) -> dict[str, Any]:
        return kernel.finance.intelligence.evaluate_scam_or_offer(req.offer_text)

    @app.post("/api/finance/approvals")
    async def propose_finance_sensitive_action(req: FinanceApprovalProposeReq) -> dict[str, Any]:
        return kernel.finance.intelligence.propose_sensitive_action(req.action_type, req.summary, req.payload)

    @app.post("/api/finance/approvals/{approval_id}/decide")
    async def decide_finance_sensitive_action(approval_id: str, req: FinanceApprovalDecideReq) -> dict[str, Any]:
        try:
            return kernel.finance.intelligence.decide_sensitive_action(approval_id, req.decision)
        except KeyError as exc:
            raise HTTPException(status_code=404, detail=str(exc))

    @app.post("/api/finance/education/{module_id}/complete")
    async def complete_finance_education_module(module_id: str) -> dict[str, Any]:
        prof = kernel.finance.intelligence._ensure_financial_profile()
        done = list(dict.fromkeys([*(prof.get("completed_education_ids") or []), module_id]))
        return kernel.finance.intelligence.update_financial_profile({"completed_education_ids": done})

    @app.get("/api/finance/backup.json")
    async def export_finance_longitudinal_backup() -> dict[str, Any]:
        return {
            "exported_at": utc_now_iso(),
            "privacy_notice": "Local-first encrypted-ready longitudinal financial export (never includes banking credentials/OTPs).",
            "dashboard": kernel.finance.get_dashboard(),
        }

    # ---------------- Live WebSocket Event Stream ----------------

    @app.websocket("/api/ws")
    @app.websocket("/ws/events")
    async def websocket_stream(ws: WebSocket) -> None:
        await ws.accept()
        kernel._ws_clients.add(ws)
        try:
            await ws.send_text(json.dumps({"type": "connected", "ts": utc_now_iso()}))
            while True:
                msg = await ws.receive_text()
                if msg == "ping":
                    await ws.send_text(json.dumps({"type": "pong", "ts": utc_now_iso()}))
        except WebSocketDisconnect:
            kernel._ws_clients.discard(ws)
        except Exception:
            kernel._ws_clients.discard(ws)

    # ---------------- Static React PWA App Shell Serving ----------------

    static_dir = Path(__file__).resolve().parent / "static"
    assets_dir = static_dir / "assets"
    if assets_dir.exists():
        app.mount("/assets", StaticFiles(directory=str(assets_dir)), name="assets")

    @app.api_route("/{full_path:path}", methods=["GET", "HEAD"], response_model=None)
    async def serve_spa(full_path: str):
        if full_path.startswith("api/") or full_path.startswith("v1/"):
            raise HTTPException(status_code=404, detail="API route not found")
        candidate = (static_dir / full_path).resolve()
        if full_path and candidate.is_file() and str(candidate).startswith(str(static_dir.resolve())):
            return FileResponse(str(candidate))
        index_html = static_dir / "index.html"
        if index_html.exists():
            return FileResponse(str(index_html))
        return HTMLResponse(
            "<!doctype html><html dir='rtl' lang='fa'><head><meta charset='utf-8'><title>ICARUS</title></head>"
            "<body style='background:#090d16;color:#e2e8f0;font-family:sans-serif;padding:2rem'>"
            "<h1>هستهٔ ایکاروس (ICARUS v2) فعال است</h1><p>API در دسترس است: <a href='/docs' style='color:#38bdf8'>/docs</a></p></body></html>"
        )

    return app


app = create_app()
