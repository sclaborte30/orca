#!/usr/bin/env python3
"""ORCA Orchestrator — master orchestration agent entry point.

Usage:
  python3 orchestrator.py --plan   <objective>   Build a task DAG
  python3 orchestrator.py --run    <objective>   Plan + execute
  python3 orchestrator.py --status
  python3 orchestrator.py --agents
  python3 orchestrator.py --bench

Modules:
  orchestrator.py   - entry point
  registry.py       - load agents.json, validate schema
  planner.py        - DAG builder, cycle detection, topological order
  scheduler.py      - dispatch tasks (sequential/parallel/hierarchical)
  router.py         - OmniRoute catalog fetch + free-tier model policy
  state.py          - persistent task state (SQLite) + checkpoints
  validator.py      - structured output contract validation
  security.py       - risk classification, secret redaction, path validation
"""

from __future__ import annotations

import argparse
import json
import sys
import uuid
from datetime import datetime, timezone
from pathlib import Path

# Ensure engine package is importable
sys.path.insert(0, str(Path(__file__).resolve().parent))

from registry import load_registry, validate_agent
from planner import Planner, ExecutionMode, Task
from scheduler import Scheduler, make_demo_executor
from router import fetch_catalog, build_free_policy, select_model, check_live_inference
from state import store, PersistentTaskStore

HERE = Path(__file__).resolve().parent.parent  # ~/.hermes/orca (ORCA-scoped workspace)


def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def cmd_status(args):
    """Show ORCA status."""
    try:
        reg = load_registry()
        agents = reg["agents"]
        active = [a for a in agents.values() if a["status"] == "ACTIVE"]
        planned = [a for a in agents.values() if a["status"] == "PLANNED"]
        print("ORCA v1.0.0 — Agent 001 — Master Orchestrator")
        print(f"  Agents: {len(agents)} total | {len(active)} ACTIVE | {len(planned)} PLANNED")
        print(f"  Tasks persisted: {len(store.list_tasks())}")
        try:
            models = fetch_catalog()
            free = [m for m in models if "free" in m["id"].lower()]
            print(f"  OmniRoute catalog: {len(models)} models | free-tagged: {len(free)}")
        except Exception as e:
            print(f"  OmniRoute: unreachable ({e})")
    except Exception as e:
        print(f"ERROR: {e}")


def cmd_agents(args):
    """List registered agents."""
    reg = load_registry()
    for aid, rec in reg["agents"].items():
        print(f"{aid} ({rec['registry_id']}) — {rec['status']} — {rec['agent_type']}")


def cmd_plan(args):
    """Build a task DAG for an objective."""
    objective = args.objective
    if not objective:
        print("ERROR: objective required", file=sys.stderr)
        sys.exit(1)
    planner = Planner(max_delegation_depth=args.depth, max_concurrent=args.workers)
    err, dag = planner.validate_objective(objective, constraints={"min_length": 3})
    if err:
        print(f"PLAN ERROR: {err}", file=sys.stderr)
        sys.exit(1)
    order = dag.topological_order()
    print(f"Plan for: {objective}")
    print(f"  Mode: {dag.execution_mode.value}")
    print(f"  Tasks: {len(dag.tasks)}")
    print(f"  Execution order: {' → '.join(order)}")
    for tid in order:
        t = dag.tasks[tid]
        print(f"    {tid} [{t.assigned_agent}] — {t.objective[:80]}")
        if t.dependencies:
            print(f"        depends_on: {', '.join(sorted(t.dependencies))}")
    # Persist plan
    plan_id = uuid.uuid4().hex[:8]
    Path(HERE / "workflows").mkdir(parents=True, exist_ok=True)
    plan_path = HERE / "workflows" / f"plan-{plan_id}.json"
    plan = {
        "plan_id": plan_id,
        "objective": objective,
        "mode": dag.execution_mode.value,
        "order": order,
        "tasks": {tid: {
            "objective": t.objective,
            "agent": t.assigned_agent,
            "dependencies": sorted(t.dependencies),
            "status": t.status.value,
        } for tid, t in dag.tasks.items()},
    }
    plan_path.write_text(json.dumps(plan, indent=2))
    print(f"Plan saved to {plan_path}")


def cmd_run(args):
    """Plan + execute an objective (live delegation via demo executor)."""
    objective = args.objective
    if not objective:
        print("ERROR: objective required", file=sys.stderr)
        sys.exit(1)
    planner = Planner(max_delegation_depth=args.depth, max_concurrent=args.workers)
    err, dag = planner.validate_objective(objective, constraints={"min_length": 3})
    if err:
        print(f"PLAN ERROR: {err}", file=sys.stderr)
        sys.exit(1)

    executor = make_demo_executor("executed")
    sched = Scheduler(max_concurrent=dag.max_concurrent, max_retries=args.retries)
    results, errors = sched.execute_dag(dag, executor)

    # Persist tasks
    for tid, state in results.items():
        task_record = {
            "task_id": tid,
            "agent_id": dag.tasks[tid].assigned_agent,
            "status": state.get("status") if isinstance(state, dict) else "COMPLETED",
            "objective": dag.tasks[tid].objective,
            "artifacts": state.get("artifacts", []),
            "evidence": state.get("evidence", []),
            "validation": state.get("validation", {}),
            "resource_usage": state.get("resource_usage", {}),
        }
        store.insert_task(task_record)

    print(f"Executed {len(results)} task(s)")
    for tid, r in results.items():
        status = r.get("status") if isinstance(r, dict) else r
        print(f"  {tid}: {status}")
    if errors:
        print(f"Errors: {len(errors)}")
        for e in errors:
            print(f"  {e}")


def cmd_resume(args):
    """Resume an interrupted task."""
    task_id = args.task_id
    if not task_id:
        print("ERROR: TASK_ID required", file=sys.stderr)
        sys.exit(1)
    rec = store.get_task(task_id)
    if not rec:
        print(f"Task {task_id} not found", file=sys.stderr)
        sys.exit(1)
    print(json.dumps(rec, indent=2))


def cmd_bench(args):
    """Run a quick benchmark comparison."""
    from planner import Planner

    planner = Planner(max_delegation_depth=2, max_concurrent=3)
    executor = make_demo_executor()

    results = {}
    for mode_name, mode in [("SEQUENTIAL", __import__("planner").ExecutionMode.SEQUENTIAL),
                            ("PARALLEL", __import__("planner").ExecutionMode.PARALLEL)]:
        dag = planner.decompose_objective(
            "Generate config file and verify syntax and run tests",
            mode=mode,
        )
        sched = Scheduler(max_concurrent=dag.max_concurrent)
        t0 = __import__("time").time()
        res, errs = sched.execute_dag(dag, executor)
        dt = __import__("time").time() - t0
        results[mode_name] = {
            "tasks": len(res),
            "errors": len(errs),
            "seconds": round(dt, 3),
            "peak_concurrency": sched.max_observed_concurrency,
        }

    print("Benchmark (demo executor):")
    for m, r in results.items():
        print(f"  {m}: {r['tasks']} tasks, {r['errors']} errors, {r['seconds']}s, peak={r['peak_concurrency']}")


def main():
    import shlex
    # Support --<command> and positional subcommands per the @ORCA protocol
    # Strip any leading -- from argv[1] and move it as positional
    if len(sys.argv) > 1 and sys.argv[1].startswith("--"):
        sys.argv[1] = sys.argv[1][2:]
    parser = argparse.ArgumentParser(prog="ORCA Orchestrator")
    sub = parser.add_subparsers(dest="command")

    p_plan = sub.add_parser("plan")
    p_plan.add_argument("objective")
    p_plan.add_argument("--depth", type=int, default=2)
    p_plan.add_argument("--workers", type=int, default=3)

    p_run = sub.add_parser("run")
    p_run.add_argument("objective")
    p_run.add_argument("--depth", type=int, default=2)
    p_run.add_argument("--workers", type=int, default=3)
    p_run.add_argument("--retries", type=int, default=2)

    p_resume = sub.add_parser("resume")
    p_resume.add_argument("task_id")

    sub.add_parser("status")
    sub.add_parser("agents")
    sub.add_parser("bench")

    args = parser.parse_args()
    if not args.command:
        parser.print_help()
        return

    handlers = {
        "status": cmd_status,
        "agents": cmd_agents,
        "plan": cmd_plan,
        "run": cmd_run,
        "resume": cmd_resume,
        "bench": cmd_bench,
    }
    handlers[args.command](args)


if __name__ == "__main__":
    main()
