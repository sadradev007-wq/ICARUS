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
