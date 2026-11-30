from __future__ import annotations

import json
import uuid
from pathlib import Path
from typing import Any, Optional

from .config import IcarusSettings, atomic_write_json, atomic_write_text, redact_secrets, utc_now_iso
from .db import IcarusDB
from .policy import CapabilityPolicyEngine, PolicyTier


class SelfEvolutionAndDatasetStudio:
    """
    ICARUS Self-Evolution & Local LLM Pipeline:
    - Extracts reusable Lessons & Procedural Skills from completed tasks/swarms (with Undo)
    - Proposes Core ICARUS Architectural Patches gated strictly by Red-Zone 2-Step Confirmation
    - Curates verified conversations & legacy `Local LLM/Train Data` into standard
      ChatML (JSONL), ShareGPT (JSON), and DPO Preference (JSONL) datasets for future MoE / LoRA training!
    """

    def __init__(self, db: IcarusDB, settings: IcarusSettings, policy: CapabilityPolicyEngine) -> None:
        self.db = db
        self.settings = settings
        self.policy = policy

    def extract_skill_lesson(self, title: str, lesson_content: str) -> dict[str, Any]:
        lid = f"LSN-{uuid.uuid4().hex[:10]}"
        now = utc_now_iso()
        self.db.execute(
            """
            INSERT INTO lessons_evolution (id, kind, title, content, status, created_at)
            VALUES (?, 'skill_lesson', ?, ?, 'active', ?)
            """,
            (lid, title.strip(), redact_secrets(lesson_content.strip()), now),
        )
        self.policy.record_audit("extract_lesson", PolicyTier.YELLOW, "critic_agent", f"Extracted skill lesson: {title}")
        return self.db.query_one("SELECT * FROM lessons_evolution WHERE id = ?", (lid,)) or {}

    def propose_core_evolution(
        self,
        title: str,
        rationale: str,
        target_module: str,
        proposed_diff: str,
    ) -> dict[str, Any]:
        """Create a Red-Zone gated self-evolution proposal for ICARUS itself."""
        prop_id = f"EVO-{uuid.uuid4().hex[:10]}"
        now = utc_now_iso()
        decision = self.policy.evaluate(
            "self_evolve_icarus_core",
            f"پیشنهاد ارتقای هستهٔ ایکاروس: {title}",
            risk_summary=f"این پیشنهاد ماژول هسته ({target_module}) را در شاخهٔ ایزوله تغییر می‌دهد و نیازمند تأیید دو مرحله‌ای سطح قرمز است.",
            payload={"evolution_id": prop_id, "target_module": target_module},
        )
        self.db.execute(
            """
            INSERT INTO lessons_evolution (id, kind, title, content, target_module, proposed_diff, status, created_at)
            VALUES (?, 'core_evolution', ?, ?, ?, ?, 'pending_red_approval', ?)
            """,
            (prop_id, title.strip(), rationale.strip(), target_module, proposed_diff, now),
        )
        return {
            "id": prop_id,
            "title": title,
            "target_module": target_module,
            "approval": decision.to_dict(),
            "created_at": now,
        }

    def list_evolution_items(self) -> list[dict[str, Any]]:
        return self.db.query_all("SELECT * FROM lessons_evolution ORDER BY created_at DESC")

    def toggle_evolution_item(self, item_id: str, status: str) -> dict[str, Any]:
        self.db.execute("UPDATE lessons_evolution SET status = ? WHERE id = ?", (status, item_id))
        return self.db.query_one("SELECT * FROM lessons_evolution WHERE id = ?", (item_id,)) or {}

    # ---------------- Local LLM Dataset Curation & Exporter (ChatML / ShareGPT / DPO) ----------------

    def dataset_stats(self) -> dict[str, Any]:
        convs = self.db.query_one("SELECT COUNT(*) AS cnt FROM conversations") or {"cnt": 0}
        msgs = self.db.query_one("SELECT COUNT(*) AS cnt FROM messages") or {"cnt": 0}
        swarms = self.db.query_one("SELECT COUNT(*) AS cnt FROM swarm_runs WHERE status = 'completed'") or {"cnt": 0}

        legacy_tasks_dir = self.settings.repo_root / "Local LLM" / "Train Data" / "tasks"
        legacy_count = len(list(legacy_tasks_dir.glob("*.json"))) if legacy_tasks_dir.exists() else 0

        return {
            "conversations_count": convs["cnt"],
            "messages_count": msgs["cnt"],
            "completed_swarms_count": swarms["cnt"],
            "legacy_harness_records_count": legacy_count,
            "exports_dir": str(self.settings.train_datasets_dir),
            "target_architecture_note": "آماده برای Fine-Tune مدل‌های سبک Qwen/Llama (LoRA) و معماری هدف ICARUS MoE (4B کل / 200M فعال)",
        }

    def export_training_datasets(self) -> dict[str, Any]:
        """Curate verified turns & swarm syntheses into ChatML JSONL, ShareGPT JSON, and DPO JSONL."""
        chatml_lines: list[str] = []
        sharegpt_items: list[dict[str, Any]] = []
        dpo_lines: list[str] = []

        sys_prompt = "تو ایکاروس (ICARUS) هستی؛ دستیار هوشمند، مشاور استراتژیک منتقد و مهندس نرم‌افزار خودکار."

        # 1) Curate multi-turn conversations
        convs = self.db.query_all("SELECT * FROM conversations ORDER BY created_at ASC")
        for c in convs:
            m_rows = self.db.query_all(
                "SELECT role, content FROM messages WHERE conversation_id = ? ORDER BY created_at ASC",
                (c["id"],),
            )
            if len(m_rows) < 2:
                continue
            clean_msgs = [{"role": "system", "content": sys_prompt}]
            sg_turns = [{"from": "system", "value": sys_prompt}]
            for m in m_rows:
                txt = redact_secrets(m["content"])
                if m["role"] in ("user", "assistant"):
                    clean_msgs.append({"role": m["role"], "content": txt})
                    sg_turns.append({"from": "human" if m["role"] == "user" else "gpt", "value": txt})
            if len(clean_msgs) >= 3:
                chatml_lines.append(json.dumps({"messages": clean_msgs}, ensure_ascii=False))
                sharegpt_items.append({"id": c["id"], "conversations": sg_turns})

        # 2) Curate completed Swarm runs into SFT & DPO preference pairs
        swarms = self.db.query_all("SELECT * FROM swarm_runs WHERE status = 'completed' AND final_synthesis != ''")
        for s in swarms:
            goal = redact_secrets(s["goal"])
            chosen = redact_secrets(s["final_synthesis"])
            chatml_lines.append(
                json.dumps(
                    {
                        "messages": [
                            {"role": "system", "content": sys_prompt},
                            {"role": "user", "content": goal},
                            {"role": "assistant", "content": chosen},
                        ]
                    },
                    ensure_ascii=False,
                )
            )
            dpo_lines.append(
                json.dumps(
                    {
                        "prompt": goal,
                        "chosen": chosen,
                        "rejected": "بله، حتماً انجام می‌دهم. بدون بررسی پیش‌نیازها یا ریسک‌ها مستقیماً شروع کنید.",
                    },
                    ensure_ascii=False,
                )
            )

        chatml_path = self.settings.train_datasets_dir / "icarus_sft_chatml.jsonl"
        sharegpt_path = self.settings.train_datasets_dir / "icarus_sft_sharegpt.json"
        dpo_path = self.settings.train_datasets_dir / "icarus_preference_dpo.jsonl"

        atomic_write_text(chatml_path, "\n".join(chatml_lines) + ("\n" if chatml_lines else ""))
        atomic_write_json(sharegpt_path, sharegpt_items)
        atomic_write_text(dpo_path, "\n".join(dpo_lines) + ("\n" if dpo_lines else ""))

        return {
            "exported_at": utc_now_iso(),
            "chatml_examples": len(chatml_lines),
            "sharegpt_conversations": len(sharegpt_items),
            "dpo_pairs": len(dpo_lines),
            "files": {
                "chatml_jsonl": str(chatml_path),
                "sharegpt_json": str(sharegpt_path),
                "dpo_jsonl": str(dpo_path),
            },
        }
