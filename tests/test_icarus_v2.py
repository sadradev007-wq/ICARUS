from __future__ import annotations

import json
import tempfile
from datetime import date
from pathlib import Path

from fastapi.testclient import TestClient

from icarus.config import IcarusSettings
from icarus.jalali import (
    build_jalali_month_grid,
    gregorian_to_jalali,
    jalali_to_gregorian,
    parse_persian_natural_date,
)
from icarus.router import parse_react_tool_call, rtk_compress_messages
from icarus.server import create_app


def _make_test_app(tmp_dir: str):
    settings = IcarusSettings(data_dir=Path(tmp_dir) / ".icarus_test_data")
    return create_app(settings=settings, seed_demo=False)


def test_jalali_conversion_and_persian_nlp():
    # 2026-03-21 is 1405/01/01 (Nowruz)
    jy, jm, jd = gregorian_to_jalali(2026, 3, 21)
    assert (jy, jm, jd) == (1405, 1, 1)
    assert jalali_to_gregorian(1405, 1, 1) == (2026, 3, 21)

    # Round-trip across today (2026-11-30 -> 1405/09/09)
    jy2, jm2, jd2 = gregorian_to_jalali(2026, 11, 30)
    assert (jy2, jm2, jd2) == (1405, 9, 9)
    assert jalali_to_gregorian(jy2, jm2, jd2) == (2026, 11, 30)

    grid = build_jalali_month_grid(1405, 9)
    assert grid["total_days"] == 30
    assert 0 <= grid["start_weekday_sat_index"] <= 6

    ref = date(2026, 11, 30)
    assert parse_persian_natural_date("جلسه فردا ساعت ۱۰", reference=ref) == date(2026, 12, 1)
    assert parse_persian_natural_date("تحویل در ۱۴۰۵/۰۹/۱۵", reference=ref) == date(*jalali_to_gregorian(1405, 9, 15))


def test_rtk_token_saver_and_react_tool_parser():
    huge_diff = "diff --git a/app.py b/app.py\n" + ("+ line_added = True    \n\n\n" * 260)
    msgs = [
        {"role": "system", "content": "System instructions"},
        {"role": "tool", "content": huge_diff},
        {"role": "user", "content": "Review this diff"},
    ]
    compressed, saved = rtk_compress_messages(msgs, enabled=True)
    assert saved > 100
    assert len(compressed[1]["content"]) < len(huge_diff)

    fallback_call = parse_react_tool_call('Thinking...\n```json\n{"tool": "search_workspace", "args": {"q": "router",}}\n```')
    assert fallback_call is not None
    assert fallback_call["name"] == "search_workspace"
    assert fallback_call["arguments"]["q"] == "router"


def test_four_tier_policy_checkpoints_undo_and_red_zone():
    with tempfile.TemporaryDirectory() as tmp:
        app = _make_test_app(tmp)
        client = TestClient(app)

        # Save memory (Tier 1 YELLOW -> auto-approved with Undo checkpoint)
        r_mem = client.post("/api/memory", json={"content": "قانون تستی حافظه", "scope": "global"})
        assert r_mem.status_code == 200
        mem_data = r_mem.json()
        chk_id = mem_data["checkpoint_id"]
        assert chk_id.startswith("CHK-")

        # Undo checkpoint -> deactivates memory
        r_undo = client.post(f"/api/security/checkpoints/{chk_id}/undo")
        assert r_undo.status_code == 200
        assert r_undo.json()["status"] == "reverted"
        mems_after = client.get("/api/memory").json()["memories"]
        assert all(m["id"] != mem_data["id"] for m in mems_after)

        # Propose Core Self-Evolution -> Tier 3 RED requires 2-step confirmation!
        r_evo = client.post(
            "/api/evolution/propose-core",
            json={
                "title": "Optimize Swarm Semaphore",
                "rationale": "Reduce latency",
                "target_module": "icarus/swarm.py",
                "proposed_diff": "--- a/icarus/swarm.py\n+++ b/icarus/swarm.py",
            },
        )
        assert r_evo.status_code == 200
        apr_id = r_evo.json()["approval"]["approval_id"]
        approvals = client.get("/api/security/approvals").json()["approvals"]
        apr_row = next(a for a in approvals if a["id"] == apr_id)
        assert apr_row["tier"] == "RED"
        assert apr_row["step_count_required"] == 2

        # Step 1 of 2
        s1 = client.post(f"/api/security/approvals/{apr_id}/confirm", json={"decision": "approve"}).json()
        assert s1["status"] == "pending"
        assert s1["steps_confirmed"] == 1

        # Step 2 of 2 with challenge token
        s2 = client.post(
            f"/api/security/approvals/{apr_id}/confirm",
            json={"decision": "approve", "challenge_token": apr_row["challenge_token"]},
        ).json()
        assert s2["status"] == "approved"

        # Audit chain integrity must be 100% valid
        audit = client.get("/api/security/audit").json()["verification"]
        assert audit["valid"] is True
        assert audit["entries"] >= 4


def test_500_ephemeral_subagents_swarm_and_dag_task_sync():
    with tempfile.TemporaryDirectory() as tmp:
        app = _make_test_app(tmp)
        client = TestClient(app)

        # Launch a full 500-ephemeral-sub-agent swarm!
        r_sw = client.post(
            "/api/swarm/launch",
            json={
                "goal": "طراحی و ممیزی کامل معماری میکروسرویس امن",
                "subagent_count": 500,
                "local_only": True,
                "create_dag": True,
            },
        )
        assert r_sw.status_code == 200
        sw = r_sw.json()
        assert sw["status"] == "completed"
        assert sw["total_spawned"] == 500
        assert sw["total_destroyed"] == 500
        assert sw["active_subagents"] == 0
        assert sw["project_id"].startswith("PRJ-")

        # Check Task Companion v2 API contract & DAG -> Task sync
        v2 = client.get("/api/v2/tasks").json()
        assert v2["schema"] == "icarus.task-api.v2"
        assert v2["counts"]["active_tasks"] >= 1
        n1_task = v2["tasks"][0]

        # Completing N1 task unlocks N2 automatically in Idea Architect DAG!
        client.patch(f"/api/tasks/{n1_task['id']}", json={"status": "completed"})
        dags = client.get("/api/dag").json()["projects"]
        dag = next(d for d in dags if d["id"] == sw["project_id"])
        n2 = next(n for n in dag["nodes"] if n["id"] == "N2")
        assert n2["status"] == "ready"


def test_hybrid_rag_knowledge_map_9router_proxy_and_datasets():
    with tempfile.TemporaryDirectory() as tmp:
        app = _make_test_app(tmp)
        client = TestClient(app)

        # Ingest knowledge doc & search via FTS5 + Cosine
        r_doc = client.post(
            "/api/knowledge/ingest",
            json={
                "title": "راهنمای بهینه‌سازی پایتون و FastAPI",
                "content": "استفاده از SQLite WAL و کش برداری باعث افزایش سرعت کد و سرور پایتون می‌شود.",
                "doc_type": "markdown",
            },
        )
        assert r_doc.status_code == 200
        hits = client.get("/api/knowledge/search", params={"q": "SQLite پایتون"}).json()["results"]
        assert len(hits) >= 1
        assert "FastAPI" in hits[0]["title"]

        # 50-Domain / 1,000-Subtopic Knowledge Map
        kmap = client.get("/api/knowledge/map").json()
        assert kmap["total_domains"] == 50
        assert kmap["total_subtopics"] == 1000
        assert kmap["populated_domains_count"] >= 1

        # OpenAI-compatible 9Router proxy (/v1/models and /v1/chat/completions)
        models_resp = client.get("/v1/models").json()
        assert models_resp["object"] == "list"
        assert any(m["id"] == "icarus-auto" for m in models_resp["data"])

        comp_resp = client.post(
            "/v1/chat/completions",
            json={"model": "icarus-auto", "messages": [{"role": "user", "content": "برنامه امروز را نقد کن"}]},
        ).json()
        assert comp_resp["object"] == "chat.completion"
        assert len(comp_resp["choices"][0]["message"]["content"]) > 20

        # Python Code Interpreter Sandbox
        py_res = client.post("/api/tools/python", json={"code": "print(sum(i * i for i in range(10)))"}).json()
        assert py_res["ok"] is True
        assert "285" in py_res["stdout"]

        # Chat + Auto-Memory + Dataset Export (ChatML / ShareGPT / DPO)
        chat_res = client.post(
            "/api/chat/send",
            json={"message": "یادت بمونه من همیشه تست خودکار قبل از مرج می‌خواهم."},
        ).json()
        assert chat_res["assistant_message"]["metadata"]["captured_memory"] is not None

        ds = client.post("/api/datasets/export").json()
        assert ds["chatml_examples"] >= 1
        assert Path(ds["files"]["chatml_jsonl"]).exists()


def test_patch_apply_undo_offline_shield_calendar_ics_and_spa():
    with tempfile.TemporaryDirectory() as tmp:
        ws_root = Path(tmp) / "sample_project"
        ws_root.mkdir(parents=True, exist_ok=True)
        target_file = ws_root / "hello.py"
        target_file.write_text("x = 1\n", encoding="utf-8")

        app = _make_test_app(tmp)
        client = TestClient(app)

        # Static React PWA index.html served at root
        home = client.get("/")
        assert home.status_code == 200
        assert "ICARUS" in home.text

        # Propose & Apply Patch with Side-by-Side Diff + Undo Checkpoint
        prop = client.post(
            "/api/tools/patch/propose",
            json={
                "relative_path": "hello.py",
                "new_content": "x = 42\ny = 99\n",
                "workspace_dir": str(ws_root),
                "description": "Update hello.py",
            },
        ).json()
        assert prop["added_lines"] == 2
        assert len(prop["side_by_side"]) >= 2

        app_res = client.post("/api/tools/patch/apply", json={"patch_id": prop["patch_id"]}).json()
        assert app_res["applied"] is True
        assert target_file.read_text(encoding="utf-8") == "x = 42\ny = 99\n"

        # Undo restores original file!
        client.post(f"/api/security/checkpoints/{app_res['checkpoint_id']}/undo")
        assert target_file.read_text(encoding="utf-8") == "x = 1\n"

        # Offline Shield blocks outbound web research
        client.post("/api/system/offline-shield", json={"enabled": True})
        web_blocked = client.post("/api/tools/web-research", json={"query_or_url": "https://example.com"}).json()
        assert web_blocked["blocked"] is True

        # Calendar event + .ics export/import + Auto Time-Blocking + Overload Critique
        for idx in range(8):
            client.post(
                "/api/tasks",
                json={"title": f"کار سنگین شماره {idx}", "priority": "critical", "estimated_minutes": 60},
            )
        tb = client.post("/api/calendar/time-block").json()
        assert tb["scheduled_count"] >= 1
        assert tb["critical_advisor_warning"] is not None

        ics_text = client.get("/api/calendar/export.ics").text
        assert "BEGIN:VCALENDAR" in ics_text
        assert "BEGIN:VEVENT" in ics_text

        # Delegate task to ICARUS ("بسپار به ایکاروس")
        first_task_id = client.get("/api/tasks").json()["tasks"][0]["id"]
        del_res = client.post(f"/api/tasks/{first_task_id}/delegate").json()
        assert del_res["ok"] is True
        assert del_res["swarm_run"]["total_destroyed"] == 12


def test_v3_autonomous_harvester_triage_advisor_and_claude_codex_hermes_harness():
    with tempfile.TemporaryDirectory() as tmp:
        ws_scan = Path(tmp) / "repo_scan"
        ws_scan.mkdir(parents=True, exist_ok=True)
        (ws_scan / "service.py").write_text(
            "def auth():\n    # TODO: پیاده‌سازی چرخش توکن امنیتی OAuth\n    return True\n",
            encoding="utf-8",
        )

        app = _make_test_app(tmp)
        client = TestClient(app)

        # Drop an inbox note for autonomous harvester
        inbox_file = Path(tmp) / ".icarus_test_data" / "inbox" / "meeting_notes.md"
        inbox_file.parent.mkdir(parents=True, exist_ok=True)
        inbox_file.write_text(
            "- پژوهش و بنچمارک مدل‌های سبک کدنویسی\n- جلسه هماهنگی فردا با تیم زیرساخت\n",
            encoding="utf-8",
        )

        # 1. Autonomous Harvester scans codebase TODOs + Inbox notes
        harv = client.post(f"/api/triage/harvest?workspace_dir={ws_scan}").json()
        assert harv["harvested_count"] >= 3

        # 2. Brain-Dump multi-task parsing + Strategic Playbook generation
        bd = client.post(
            "/api/triage/brain-dump",
            json={
                "raw_text": "فیکس کردن باگ کش روتر؛ مستندسازی کامل API جدید؛ بررسی بودجه سرورها پس‌فردا"
            },
        ).json()
        assert bd["captured_count"] == 3
        assert all("verdict_label" in item["playbook"] for item in bd["items"])

        # 3. Triage Board + 1-Click Advisor Decisions (auto_execute + schedule_slot + drop)
        board = client.get("/api/triage/board").json()
        assert board["counts"]["inbox_triage"] >= 4
        target_id = bd["items"][0]["id"]
        exec_res = client.post(f"/api/triage/{target_id}/decide", json={"action": "auto_execute"}).json()
        assert exec_res["ok"] is True
        assert exec_res["evidence_stage"] == "Test · verified ✓"

        # 4. Claude Code s11-style Autonomous Auto-Claim Sweep
        sweep = client.post("/api/triage/auto-claim-sweep").json()
        assert sweep["claimed_and_completed_count"] >= 1

        # 5. Slash Commands (/triage, /dag-ulw, /compact) + TodoWrite + Hermes SKILL.md + USER.md
        slash_triage = client.post("/api/chat/send", json={"message": "/triage"}).json()
        assert "حکم مشاور تریاژ" in slash_triage["assistant_message"]["content"]

        slash_ulw = client.post("/api/chat/send", json={"message": "/dag-ulw طراحی کش هیبریدی"}).json()
        assert "Verified ✓" in slash_ulw["assistant_message"]["content"]

        todos_res = client.post(
            "/api/harness/todos",
            json={"items": [{"content": "بازبینی تست‌های امنیتی", "status": "in_progress"}]},
        ).json()
        assert len(todos_res["todos"]) == 1

        sk_res = client.post(
            "/api/harness/skills",
            json={
                "name": "دیباگ سریع Asyncio",
                "description": "الگوی عیب‌یابی تسک‌های قفل‌شده",
                "body_md": "# Asyncio Debug\n1. Inspect event loop.",
            },
        ).json()
        assert (Path(tmp) / ".icarus_test_data" / "skills" / f"{sk_res['slug']}.SKILL.md").exists()

        cat = client.get("/api/harness/catalog").json()
        assert len(cat["slash_commands"]) >= 7
        assert "مشاور استراتژیک منتقد" in cat["user_profile_md"]


def test_health_os_and_personal_finance_wealth_os():
    with tempfile.TemporaryDirectory() as tmp:
        app = _make_test_app(tmp)
        client = TestClient(app)

        # ---------------- 1. Health & Bio-Performance OS ----------------
        client.post("/api/health-os/daily", json={"sleep_hours": 6.0, "add_water_ml": 500, "steps": 9200, "stress_level": 4})
        client.post("/api/health-os/vitals", json={"weight_kg": 75.0, "systolic_bp": 116, "diastolic_bp": 74, "heart_rate_bpm": 62})
        meal = client.post("/api/health-os/meals", json={"meal_type": "lunch", "title": "چلوکباب"}).json()
        assert meal["calories"] == 780
        assert meal["protein_g"] >= 40

        wrk = client.post(
            "/api/health-os/workouts",
            json={"activity_type": "running", "title": "دویدن عصرگاهی", "duration_minutes": 40, "intensity": "high"},
        ).json()
        assert wrk["calories_burned"] > 300

        med = client.post(
            "/api/health-os/medications",
            json={"name": "ویتامین D3", "dosage": "1000 IU", "schedule_label": "ناهار", "stock_remaining": 5},
        ).json()
        taken = client.post(f"/api/health-os/medications/{med['id']}/take").json()
        assert taken["stock_remaining"] == 4

        lab = client.post("/api/health-os/labs", json={"biomarker": "Vitamin D (25-OH)", "value": 19.5}).json()
        assert lab["status"] == "low"

        hd = client.get("/api/health-os/dashboard").json()
        assert 20 <= hd["readiness_score"] <= 100
        assert hd["metabolic"]["bmi"] > 20
        assert any(a["severity"] == "critical" for a in hd["coach_alerts"])

        f_task = client.post(
            "/api/health-os/followup-task",
            json={"title": "پیگیری کمبود ویتامین D", "rationale": "مراجعه به پزشک و تکرار آزمایش"},
        ).json()
        assert f_task["local_only"] is True

        slash_h = client.post("/api/chat/send", json={"message": "/health"}).json()
        assert "گزارش سلامت و انرژی زیستی" in slash_h["assistant_message"]["content"]

        # ---------------- 2. Personal Finance & Wealth OS ----------------
        acc = client.post(
            "/api/finance/accounts",
            json={"name": "کارت ملت", "account_type": "card", "currency": "IRT", "balance": 50_000_000},
        ).json()
        assert acc["balance"] == 50_000_000

        # Smart Persian NLP & Bank SMS Rial->Toman parser
        tx_sms = client.post(
            "/api/finance/transactions/smart-parse",
            json={"raw_text": "بانک ملت\nبرداشت: 8,500,000 ریال خرید سوپرمارکت"},
        ).json()
        assert tx_sms["amount"] == 850_000
        assert tx_sms["category"] == "خوراک و سوپرمارکت"

        tx_inc = client.post(
            "/api/finance/transactions/smart-parse",
            json={"raw_text": "واریز حقوق و پروژه ۲۵ میلیون تومان"},
        ).json()
        assert tx_inc["tx_type"] == "income"
        assert tx_inc["amount"] == 25_000_000

        client.post("/api/finance/budgets", json={"category": "خوراک و سوپرمارکت", "monthly_limit_irt": 700_000})
        bill = client.post(
            "/api/finance/bills",
            json={"kind": "installment", "title": "قسط وام", "counterparty": "بانک سامان", "amount_irt": 4_000_000, "due_date": "2026-12-03"},
        ).json()
        synced_t = client.post(f"/api/finance/bills/{bill['id']}/sync-task").json()
        assert "سررسید مالی" in synced_t["title"]
        settled = client.post(f"/api/finance/bills/{bill['id']}/settle").json()
        assert settled["ok"] is True

        client.post(
            "/api/finance/investments",
            json={"symbol": "GOLD18", "name": "طلای ۱۸ عیار", "asset_class": "gold", "quantity": 10, "avg_buy_price_irt": 5_000_000, "current_price_irt": 5_850_000},
        )
        goal = client.post(
            "/api/finance/goals",
            json={"title": "صندوق اضطراری", "target_amount_irt": 100_000_000, "current_amount_irt": 40_000_000},
        ).json()
        goal_up = client.post(f"/api/finance/goals/{goal['id']}/contribute", json={"add_amount_irt": 10_000_000}).json()
        assert goal_up["current_amount_irt"] == 50_000_000

        fd = client.get("/api/finance/dashboard").json()
        assert fd["summary"]["net_worth_irt"] > 100_000_000
        assert any(b["state"] == "over" for b in fd["budgets"])

        csv_resp = client.get("/api/finance/export.csv")
        assert csv_resp.status_code == 200
        assert "خوراک و سوپرمارکت" in csv_resp.text

        slash_f = client.post("/api/chat/send", json={"message": "/finance"}).json()
        assert "گزارش مدیر مالی شخصی" in slash_f["assistant_message"]["content"]

        # Pro Suite: Habits, Fasting, Health CSV, Multi-Currency Transfer, FIRE/Loan Simulator & Life Pulse
        hab = client.post("/api/health-os/habits/toggle", json={"habit_id": "no-sugar"}).json()
        assert any(h["id"] == "no-sugar" and h["done_today"] is True for h in hab["habits"])
        fast = client.post("/api/health-os/fasting", json={"protocol": "16:8", "action": "start"}).json()
        assert fast["active"] is True and fast["target_hours"] == 16
        h_csv = client.get("/api/health-os/export.csv")
        assert h_csv.status_code == 200 and "Vitamin D" in h_csv.text

        acc_usdt = client.post(
            "/api/finance/accounts",
            json={"name": "کیف‌پول تتر", "account_type": "crypto_fx", "currency": "USDT", "balance": 100.0},
        ).json()
        tr = client.post(
            "/api/finance/transfer",
            json={"from_account_id": acc["id"], "to_account_id": acc_usdt["id"], "amount": 8_220_000},
        ).json()
        assert tr["ok"] is True and tr["credited"] > 90

        sim = client.post(
            "/api/finance/simulate",
            json={"monthly_saving_irt": 20_000_000, "annual_return_pct": 30.0, "years": 5, "loan_principal_irt": 200_000_000, "loan_annual_rate_pct": 23.0, "loan_months": 36},
        ).json()
        assert sim["projected_final_irt"] > sim["starting_net_worth_irt"]
        assert sim["loan"]["monthly_installment_irt"] > 0

        sys_st = client.get("/api/system/state").json()
        assert "life_pulse" in sys_st and sys_st["life_pulse"]["readiness_score"] >= 20


def test_12_pillar_personal_human_health_intelligence_system():
    with tempfile.TemporaryDirectory() as tmp:
        app = _make_test_app(tmp)
        client = TestClient(app)

        # 1. Longitudinal Medical Record with Epistemic Certainty
        hx = client.post(
            "/api/health-os/history",
            json={
                "record_type": "condition",
                "title": "کم‌کاری تیروئید تحت کنترل",
                "certainty_level": "confirmed_diagnosis",
                "notes": "تحت درمان با لووتیروکسین صبحگاهی",
            },
        ).json()
        assert hx["certainty_level"] == "confirmed_diagnosis"

        # 2. Food-Drug Interaction Checker (Levothyroxine + Coffee/Oatmeal)
        client.post(
            "/api/health-os/medications",
            json={"name": "لووتیروکسین 50mcg", "dosage": "۱ قرص", "schedule_label": "صبح ناشتا", "stock_remaining": 25},
        )
        client.post("/api/health-os/meals", json={"meal_type": "breakfast", "title": "اوتمیل و قهوه اسپرسو"})

        # 3. AI Personal Trainer: Strength 1RM, Tonnage & Adaptive Autoregulation under Sleep Deprivation
        s_logged = client.post(
            "/api/health-os/trainer/sets",
            json={"exercise_name": "پرس سینه هالتر", "muscle_group": "سینه", "sets_count": 4, "reps": 6, "weight_kg": 90.0, "rpe": 8.5},
        ).json()
        assert s_logged["estimated_1rm"] == 108.0
        assert s_logged["volume_kg"] == 2160.0

        client.post("/api/health-os/daily", json={"sleep_hours": 5.0, "stress_level": 8})
        adaptive = client.post("/api/health-os/trainer/adaptive-plan", json={"goal": "hypertrophy"}).json()
        assert adaptive["adaptive_plan"]["volume_multiplier"] <= 0.75
        assert "sleep_hours=5.0" in adaptive["adaptive_plan"]["xai_trace"]["inputs_used"]

        # 4. Smart OCR/Text Lab Extractor with mmol/L -> mg/dL Unit Conversion & Clinical Ratios
        parsed_labs = client.post(
            "/api/health-os/labs/smart-parse",
            json={"raw_text": "FBS: 5.5 mmol/L | Triglycerides: 195 mg/dL | HDL: 42 mg/dL | Ferritin: 18 ng/mL"},
        ).json()
        assert parsed_labs["extracted_count"] >= 4
        fbs_item = next(x for x in parsed_labs["extracted_items"] if "FBS" in x["biomarker"])
        assert 95.0 <= fbs_item["value"] <= 102.0  # 5.5 mmol/L * 18.018 = ~99.1 mg/dL
        assert any("TG/HDL" in r["name"] for r in parsed_labs["lab_intelligence"]["derived_clinical_ratios"])
        assert len(parsed_labs["lab_intelligence"]["questions_for_doctor"]) >= 1

        # 5. Sleep Regularity, HRV, Mental/Cognitive & Posture Vision Scan
        mnt = client.post(
            "/api/health-os/mental",
            json={"mood_score": 8, "anxiety_level": 2, "burnout_score": 2, "focus_quality": 9, "mental_energy": 8, "hrv_ms": 64.0, "breathwork_minutes": 10},
        ).json()
        assert mnt["hrv_ms"] == 64.0

        pos = client.post(
            "/api/health-os/posture-scan",
            json={"scan_type": "squat_form", "head_forward_deg": 14.0, "shoulder_symmetry_score": 82, "hip_alignment_score": 88},
        ).json()
        assert pos["overall_form_score"] > 50 and len(pos["findings"]) >= 2

        # 6. Wearables Ingestion & Standard HL7 FHIR R4 Bundle Export
        wrb = client.post(
            "/api/health-os/wearables/ingest",
            json={
                "source_device": "Dexcom G7 CGM",
                "protocol": "cgm",
                "metrics": [{"metric_type": "cgm_glucose", "value": 94.0, "unit": "mg/dL"}],
            },
        ).json()
        assert wrb["ingested_count"] == 1

        fhir = client.get("/api/health-os/fhir-bundle.json").json()
        assert fhir["resourceType"] == "Bundle" and fhir["total"] >= 5

        # 7. Scientific 5-Point Evidence Search & Digital Human Twin Simulator
        ev = client.get("/api/health-os/evidence?q=کراتین").json()
        assert len(ev["items"]) >= 1 and "سطح A" in ev["items"][0]["evidence_strength"]

        twin = client.post(
            "/api/health-os/digital-twin/simulate",
            json={"weeks": 12, "daily_calorie_delta_kcal": -350, "protein_g_per_kg": 2.0, "strength_sessions_per_week": 4, "cardio_minutes_per_week": 150, "sleep_hours_per_night": 7.8},
        ).json()
        assert twin["net_changes"]["fat_mass_delta_kg"] < 0
        assert twin["net_changes"]["vo2max_delta"] > 0

        # 8. Multi-Agent Council + Emergency Red-Flag Triage + /health-council Slash Command
        council = client.post("/api/health-os/council", json={"question": "درد قفسه سینه هنگام دویدن"}).json()
        assert len(council["agents"]) == 8
        assert council["safety_gate"]["status"] == "emergency_alert"

        slash_hc = client.post("/api/chat/send", json={"message": "/health-council بررسی ریکاوری امروز"}).json()
        assert "شورای چندعاملی هوش سلامت" in slash_hc["assistant_message"]["content"]

        # Verify full dashboard includes food-drug trigger on Levothyroxine + Coffee/Oatmeal
        hd = client.get("/api/health-os/dashboard").json()
        interactions = hd["intelligence"]["ai_nutritionist"]["food_drug_interactions"]
        assert any("لووتیروکسین" in ix["medication"] and len(ix["triggered_in_today_meals"]) >= 1 for ix in interactions)


def test_12_agent_universal_financial_intelligence_system():
    with tempfile.TemporaryDirectory() as tmp:
        app = _make_test_app(tmp)
        client = TestClient(app)

        # 1. Liabilities + Debt Avalanche vs Snowball Mathematical Comparison
        client.post(
            "/api/finance/liabilities",
            json={"title": "وام اضطراری نرخ بالا", "lender": "پلتفرم اعتباری", "principal_balance_irt": 90_000_000, "annual_interest_rate_pct": 36.0, "remaining_months": 24},
        )
        client.post(
            "/api/finance/liabilities",
            json={"title": "وام کوچک نرخ پایین", "lender": "صندوق قرض‌الحسنه", "principal_balance_irt": 12_000_000, "annual_interest_rate_pct": 4.0, "remaining_months": 18},
        )
        debt_cmp = client.post("/api/finance/debt-strategies", json={"extra_monthly_payment_irt": 4_000_000}).json()
        assert debt_cmp["avalanche"]["total_interest_irt"] <= debt_cmp["snowball"]["total_interest_irt"]
        assert debt_cmp["interest_saved_by_avalanche_irt"] >= 0

        # 2. Best / Base / Worst Inflation-Adjusted Real Purchasing Power Scenarios (Fisher Equation)
        scen = client.post(
            "/api/finance/scenarios",
            json={"monthly_saving_irt": 25_000_000, "monthly_expense_today_irt": 35_000_000, "years": 10, "inflation_pct": 32.0, "base_nominal_return_pct": 39.0},
        ).json()
        assert scen["scenarios"]["best_case"]["future_real_purchasing_power_irt"] > scen["scenarios"]["base_case"]["future_real_purchasing_power_irt"]
        assert scen["scenarios"]["base_case"]["future_real_purchasing_power_irt"] > scen["scenarios"]["worst_case"]["future_real_purchasing_power_irt"]

        # 3. Tax & Insurance Organizers with Non-Legal-Advice Guardrail
        tax = client.post(
            "/api/finance/tax",
            json={"tax_year": "1405", "jurisdiction": "IR", "gross_amount_irt": 900_000_000, "deductible_amount_irt": 150_000_000, "exempt_amount_irt": 240_000_000},
        ).json()
        assert tax["estimated_tax_irt"] > 0
        ins = client.post(
            "/api/finance/insurance",
            json={"policy_type": "health", "provider": "بیمه البرز", "coverage_amount_irt": 600_000_000, "annual_premium_irt": 15_000_000},
        ).json()
        assert ins["coverage_amount_irt"] == 600_000_000

        # 4. Fraud, Scam, Ponzi & Phishing Detector
        scam = client.post(
            "/api/finance/fraud-check",
            json={"offer_text": "سود تضمینی ماهانه ۱۵ درصد دلاری بدون ریسک + نصب فایل APK ابلاغیه و ارسال ۱۲ کلمه seed phrase"},
        ).json()
        assert scam["risk_level"] == "critical" and scam["risk_score"] >= 80 and len(scam["red_flags"]) >= 2

        # 5. Mandatory Explicit User Authorization Gate (Pending -> Approved)
        prop = client.post(
            "/api/finance/approvals",
            json={"action_type": "rebalance_portfolio", "summary": "بازتوازن ۱۵٪ به صندوق طلا", "payload": {"bucket": "gold"}},
        ).json()
        assert prop["status"] == "pending_approval"
        decided = client.post(f"/api/finance/approvals/{prop['id']}/decide", json={"decision": "approve"}).json()
        assert decided["status"] == "approved_executed"

        # 6. Financial Literacy Progress & Longitudinal Backup Export
        edu = client.post("/api/finance/education/edu-fraud-ponzi/complete").json()
        assert "edu-fraud-ponzi" in edu["completed_education_ids"]
        bkp = client.get("/api/finance/backup.json").json()
        assert "intelligence" in bkp["dashboard"]
        assert len(bkp["dashboard"]["intelligence"]["risk_and_stress"]["stress_tests"]) == 4

        # 7. 12-Agent Financial Intelligence Orchestrator (API + /finance-council Slash Command)
        council = client.post("/api/finance/council", json={"query": "پیشنهاد سود تضمینی ماهانه ۱۰ درصد دلاری"}).json()
        assert len(council["agents"]) == 11  # Agents B through L coordinated by Orchestrator A = 12 agents total
        assert council["fraud_check"]["risk_level"] == "critical"

        slash_fc = client.post("/api/chat/send", json={"message": "/finance-council بررسی ریسک تورم و بدهی"}).json()
        assert "شورای ۱۲عاملی هوش مالی" in slash_fc["assistant_message"]["content"]


def test_harness_execution_event_ingestion_is_authenticated_and_idempotent(monkeypatch):
    monkeypatch.delenv("ICARUS_HARNESS_EVENT_TOKEN", raising=False)
    with tempfile.TemporaryDirectory() as tmp:
        client = TestClient(_make_test_app(tmp))
        task = client.post("/api/tasks", json={"title": "Review semantic cache"}).json()
        task_id = task["id"]
        payload = {
            "schema": "icarus.execution-event.v1",
            "event_id": "E-" + "1" * 32,
            "task_id": task_id,
            "run_id": "2" * 32,
            "run_status": "completed",
            "proposed_status": "completed",
            "summary": "Completed with token sk-abcdefghijklmnop",
            "created_at": "2026-12-02T04:00:00Z",
        }
        endpoint = f"/api/tasks/{task_id}/execution-events"

        assert client.post(endpoint, json=payload).status_code == 503
        monkeypatch.setenv("ICARUS_HARNESS_EVENT_TOKEN", "t" * 40)
        assert client.post(
            endpoint, json=payload, headers={"Authorization": "Bearer wrong-token"}
        ).status_code == 401

        headers = {"Authorization": "Bearer " + "t" * 40}
        first = client.post(endpoint, json=payload, headers=headers)
        assert first.status_code == 202
        assert first.json()["created"] is True
        assert first.json()["duplicate"] is False

        retry = client.post(endpoint, json=payload, headers=headers)
        assert retry.status_code == 202
        assert retry.json()["created"] is False
        assert retry.json()["duplicate"] is True
        assert retry.json()["event_id"] == payload["event_id"]

        changed_retry = {**payload, "summary": "A different result for the same run"}
        assert client.post(endpoint, json=changed_retry, headers=headers).status_code == 409

        snapshot = client.get("/api/v2/tasks").json()
        assert snapshot["counts"]["pending_execution_events"] == 1
        pending = snapshot["pending_execution_events"][0]
        assert pending["run_id"] == payload["run_id"]
        assert "sk-abcdefghijklmnop" not in pending["summary"]
        assert "[REDACTED]" in pending["summary"]

        current_task = next(
            item for item in client.get("/api/tasks?include_completed=true").json()["tasks"]
            if item["id"] == task_id
        )
        assert current_task["status"] == "next"

        second_task = client.post("/api/tasks", json={"title": "Another task"}).json()
        reused_run = {
            **payload,
            "event_id": "E-" + "3" * 32,
            "task_id": second_task["id"],
        }
        assert client.post(
            f"/api/tasks/{second_task['id']}/execution-events",
            json=reused_run,
            headers=headers,
        ).status_code == 409

        invalid_mapping = {
            **payload,
            "event_id": "E-" + "4" * 32,
            "run_id": "5" * 32,
            "proposed_status": "in_progress",
        }
        assert client.post(endpoint, json=invalid_mapping, headers=headers).status_code == 422



def test_harness_execution_event_rejects_non_active_tasks(monkeypatch):
    monkeypatch.setenv("ICARUS_HARNESS_EVENT_TOKEN", "t" * 40)
    with tempfile.TemporaryDirectory() as tmp:
        client = TestClient(_make_test_app(tmp))
        task = client.post("/api/tasks", json={"title": "Already completed"}).json()
        task_id = task["id"]
        completed = client.patch(f"/api/tasks/{task_id}", json={"status": "completed"})
        assert completed.status_code == 200

        payload = {
            "schema": "icarus.execution-event.v1",
            "event_id": "E-" + "6" * 32,
            "task_id": task_id,
            "run_id": "7" * 32,
            "run_status": "completed",
            "proposed_status": "completed",
            "summary": "A late Harness result must not reopen or re-complete a task.",
            "created_at": "2026-12-07T04:00:00Z",
        }
        response = client.post(
            f"/api/tasks/{task_id}/execution-events",
            json=payload,
            headers={"Authorization": "Bearer " + "t" * 40},
        )
        assert response.status_code == 409
        assert client.get("/api/v2/tasks").json()["counts"]["pending_execution_events"] == 0
        current = next(
            item for item in client.get("/api/tasks?include_completed=true").json()["tasks"]
            if item["id"] == task_id
        )
        assert current["status"] == "completed"



def test_execution_event_insert_rechecks_task_status_after_preflight_read():
    with tempfile.TemporaryDirectory() as tmp:
        app = _make_test_app(tmp)
        kernel = app.state.kernel
        task = kernel.tasks.create_task("Race-safe Harness event", status="next")
        original_query_one = kernel.db.query_one
        transitioned = False

        def query_one_with_completion_race(sql, params=()):
            nonlocal transitioned
            if sql.strip().startswith("SELECT id, status FROM tasks") and not transitioned:
                stale_active_row = original_query_one(sql, params)
                transitioned = True
                kernel.tasks.update_task(task["id"], {"status": "completed"})
                return stale_active_row
            return original_query_one(sql, params)

        kernel.db.query_one = query_one_with_completion_race
        try:
            try:
                kernel.tasks.record_execution_event(
                    task_id=task["id"],
                    event_id="E-" + "a" * 32,
                    run_id="b" * 32,
                    run_status="completed",
                    proposed_status="completed",
                    summary="Finished after task completion",
                    created_at="2026-12-08T04:00:00Z",
                )
            except ValueError as exc:
                assert "Only active tasks" in str(exc)
            else:
                raise AssertionError("A late event must not be inserted for a completed task")
        finally:
            kernel.db.query_one = original_query_one

        assert kernel.tasks.get_task(task["id"])["status"] == "completed"
        assert kernel.db.query_one(
            "SELECT event_id FROM execution_events WHERE run_id = ?", ("b" * 32,)
        ) is None



def test_harness_event_id_collision_does_not_create_second_suggestion(monkeypatch):
    monkeypatch.setenv("ICARUS_HARNESS_EVENT_TOKEN", "t" * 40)
    with tempfile.TemporaryDirectory() as tmp:
        client = TestClient(_make_test_app(tmp))
        first_task = client.post("/api/tasks", json={"title": "First task"}).json()
        second_task = client.post("/api/tasks", json={"title": "Second task"}).json()
        event_id = "E-" + "c" * 32
        headers = {"Authorization": "Bearer " + "t" * 40}

        def payload(task_id, run_id):
            return {
                "schema": "icarus.execution-event.v1",
                "event_id": event_id,
                "task_id": task_id,
                "run_id": run_id,
                "run_status": "completed",
                "proposed_status": "completed",
                "summary": "Completed run summary",
                "created_at": "2026-12-09T04:00:00Z",
            }

        first = client.post(
            f"/api/tasks/{first_task['id']}/execution-events",
            json=payload(first_task["id"], "d" * 32),
            headers=headers,
        )
        assert first.status_code == 202

        collision = client.post(
            f"/api/tasks/{second_task['id']}/execution-events",
            json=payload(second_task["id"], "e" * 32),
            headers=headers,
        )
        assert collision.status_code == 409
        snapshot = client.get("/api/v2/tasks").json()
        assert snapshot["counts"]["pending_execution_events"] == 1
        assert snapshot["pending_execution_events"][0]["task_id"] == first_task["id"]
        assert second_task["id"] in {task["id"] for task in snapshot["tasks"]}
