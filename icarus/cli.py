from __future__ import annotations

import argparse
import asyncio
import json
import sys
from typing import Optional

import uvicorn

from .config import IcarusSettings
from .server import IcarusKernel


def main(argv: Optional[list[str]] = None) -> int:
    parser = argparse.ArgumentParser(
        prog="icarus",
        description="ICARUS v2 — Unified Autonomous Agent OS & Strategic Personal Companion CLI",
    )
    sub = parser.add_subparsers(dest="command")

    up_p = sub.add_parser("up", help="Start the unified ICARUS Command Center Web PWA + 9Router Gateway")
    up_p.add_argument("--host", default="0.0.0.0", help="Bind host (default: 0.0.0.0)")
    up_p.add_argument("--port", type=int, default=8000, help="Bind port (default: 8000)")

    sub.add_parser("status", help="Show system status, Jalali date, active tasks, and audit chain integrity")
    sub.add_parser("doctor", help="Run non-inference health diagnostics across all OmniRouter tiers")

    sw_p = sub.add_parser("swarm", help="Launch a multi-agent Swarm mission from the terminal (1..500 ephemeral sub-agents)")
    sw_p.add_argument("goal", help="Mission goal")
    sw_p.add_argument("--agents", type=int, default=24, help="Number of ephemeral sub-agents (1..500)")
    sw_p.add_argument("--local-only", action="store_true", help="Confidential local-only execution")

    tk_p = sub.add_parser("tasks", help="List or add tasks in the unified Task Engine")
    tk_p.add_argument("--add", help="Quick-add a new task (supports Persian natural dates)")
    tk_p.add_argument("--priority", default="high", choices=["critical", "high", "normal", "low"])

    sub.add_parser("curate", help="Export verified runs to ChatML, ShareGPT, and DPO training datasets")

    args = parser.parse_args(argv)
    if not args.command:
        parser.print_help()
        return 0

    if args.command == "up":
        uvicorn.run("icarus.server:app", host=args.host, port=args.port, reload=False)
        return 0

    kernel = IcarusKernel(IcarusSettings())

    if args.command == "status":
        audit = kernel.policy.verify_audit_chain()
        snap = kernel.tasks.get_public_snapshot("v2")
        print(
            json.dumps(
                {
                    "version": "2.0.0",
                    "execution_mode": kernel.policy.execution_mode,
                    "offline_shield": kernel.policy.offline_shield,
                    "sandbox": kernel.sandbox.detect_backend(),
                    "audit_chain": audit,
                    "tasks_summary": snap["counts"],
                },
                ensure_ascii=False,
                indent=2,
            )
        )
        return 0

    if args.command == "doctor":
        rep = asyncio.run(kernel.router.doctor_check())
        print(json.dumps(rep, ensure_ascii=False, indent=2))
        return 0

    if args.command == "swarm":
        res = asyncio.run(
            kernel.swarm.launch_swarm(
                args.goal,
                subagent_count=args.agents,
                local_only=args.local_only,
            )
        )
        print(
            json.dumps(
                {
                    "run_id": res["id"],
                    "status": res["status"],
                    "total_spawned": res["total_spawned"],
                    "total_destroyed": res["total_destroyed"],
                    "project_id": res["project_id"],
                    "synthesis": res["final_synthesis"],
                },
                ensure_ascii=False,
                indent=2,
            )
        )
        return 0

    if args.command == "tasks":
        if args.add:
            created = kernel.tasks.create_task(args.add, priority=args.priority)
            print(json.dumps(created, ensure_ascii=False, indent=2))
        else:
            print(json.dumps(kernel.tasks.list_tasks(include_completed=False), ensure_ascii=False, indent=2))
        return 0

    if args.command == "curate":
        exported = kernel.evolution.export_training_datasets()
        print(json.dumps(exported, ensure_ascii=False, indent=2))
        return 0

    return 0


if __name__ == "__main__":
    sys.exit(main())
