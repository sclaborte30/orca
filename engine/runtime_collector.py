#!/usr/bin/env python3
"""
ORCA Nexus Runtime Adapter

This service connects the Hermes telemetry and spawn-ledger data sources to the 
ORCA Nexus visualization infrastructure. It runs as a background process and 
produces normalized event records for the visualization layer.

Key features:
  - Reads from telemetry.db and spawn-ledger.json
  - Produces events matching ORCA Nexus event schema
  - Redacts secrets from all outputs
  - Maintains checkpoint for idempotent processing
  - Emits JSON lines to stdout for easy consumption
"""

import json
import os
import re
import sqlite3
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

# ---------------------------------------------------------------------------
# Configuration
# ---------------------------------------------------------------------------
def _resolve_hermes_home() -> str:
    """Return the true Hermes root (~/.hermes), robust to profile-scoped env vars."""
    real = os.environ.get("HERMES_REAL_HOME")
    if real:
        if real.rstrip("/").endswith(".hermes"):
            return real
        return str(Path(real) / ".hermes")
    h = os.environ.get("HERMES_HOME")
    if h:
        # HERMES_HOME inside a Hermes session points at the profile dir, not the root
        if "profiles" in h:
            return str(Path(h).parents[2])
        return h
    return str(Path.home() / ".hermes")

HERMES_HOME = _resolve_hermes_home()
TELEMETRY_DB = Path(HERMES_HOME) / "telemetry" / "telemetry.db"
SPAWN_LEDGER = Path(HERMES_HOME) / "spawn-ledger.json"
EVENT_CHECKPOINT = Path(HERMES_HOME) / ".orca_event_checkpoint.json"

POLL_INTERVAL = float(os.environ.get("ORCA_EVENT_POLL_INTERVAL", "1.0"))
MAX_EVENTS_PER_CYCLE = int(os.environ.get("ORCA_EVENT_MAX_PER_CYCLE", "100"))

# ---------------------------------------------------------------------------
# State: checkpoint tracking
# ---------------------------------------------------------------------------

def load_checkpoint() -> Dict[str, Any]:
    """Load the last-emitted event checkpoint."""
    if EVENT_CHECKPOINT.exists():
        try:
            return json.loads(EVENT_CHECKPOINT.read_text())
        except Exception:
            pass
    return {"last_spawn_pid": None, "last_telemetry_ts": None, "task_ids": []}

def save_checkpoint(cp: Dict[str, Any]) -> None:
    EVENT_CHECKPOINT.parent.mkdir(parents=True, exist_ok=True)
    EVENT_CHECKPOINT.write_text(json.dumps(cp, indent=2))

# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def secret_redact(value: Any) -> Any:
    """Redact known secret patterns from any string value."""
    if isinstance(value, str):
        value = re.sub(r'sk-[A-Za-z0-9_-]{20,}', '<redacted>', value)
        value = re.sub(r'xox[baprs]-[A-Za-z0-9-]{20,}', '<redacted>', value)
    elif isinstance(value, dict):
        return {k: secret_redact(v) for k, v in value.items()}
    elif isinstance(value, list):
        return [secret_redact(v) for v in value]
    return value

def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()

# ---------------------------------------------------------------------------
# Event extraction
# ---------------------------------------------------------------------------

def extract_telemetry_events() -> List[Dict]:
    """Extract LLM-call events from Hermes telemetry DB."""
    if not TELEMETRY_DB.exists():
        return []
    rows = []
    with sqlite3.connect(str(TELEMETRY_DB)) as conn:
        conn.row_factory = sqlite3.Row
        cur = conn.cursor()
        cur.execute("SELECT session_id, ts, model, provider, tokens_in, tokens_out, latency_ms, cost_usd FROM llm_calls")
        rows = [dict(r) for r in cur.fetchall()]
    events = []
    for r in rows[:MAX_EVENTS_PER_CYCLE]:
        ev = {
            "event_id": f"telemetry-{r['session_id']}-{r['ts']}",
            "schema_version": "1.0.0",
            "timestamp": r["ts"],
            "event_type": "model_response",
            "agent_id": None,
            "agent_instance_id": None,
            "session_id": r["session_id"],
            "task_id": None,
            "model": secret_redact(r["model"]) if r["model"] else None,
            "provider": secret_redact(r["provider"]) if r["provider"] else None,
            "input_tokens": r["tokens_in"],
            "output_tokens": r["tokens_out"],
            "latency_ms": r["latency_ms"],
            "error_code": None,
            "artifact_reference": None,
            "sanitized_message": None,
            "telemetry_source": "hermes_telemetry_db",
        }
        events.append(ev)
    return events

def extract_spawn_events(last_pid: Optional[int] = None) -> List[Dict]:
    """Extract spawn events from spawn-ledger.json."""
    if not SPAWN_LEDGER.exists():
        return []
    with open(SPAWN_LEDGER) as f:
        entries = json.load(f)
    new = [e for e in entries if last_pid is None or e.get("pid", 0) > last_pid]
    events = []
    for e in new[:MAX_EVENTS_PER_CYCLE]:
        ev = {
            "event_id": f"spawn-{e['pid']}",
            "schema_version": "1.0.0",
            "timestamp": datetime.fromtimestamp(e["create_time"], tz=timezone.utc).isoformat(),
            "event_type": "agent_start",
            "agent_id": "orca" if "orca" in str(e.get("profile", "")) or "orca" in str(e.get("hermes_home", "")) else None,
            "agent_instance_id": f"spawn:{e['pid']}",
            "session_id": None,
            "task_id": None,
            "tool_name": None,
            "model": None,
            "provider": None,
            "input_tokens": None,
            "output_tokens": None,
            "latency_ms": None,
            "error_code": None,
            "artifact_reference": None,
            "sanitized_message": f"Spawn pid={e['pid']} purpose={e['purpose']}",
            "telemetry_source": "spawn_ledger",
        }
        events.append(ev)
    return events

def extract_orca_state_events() -> List[Dict]:
    """Extract task state events from ORCA state.db."""
    if not (Path(HERMES_HOME) / "orca" / "state.db").exists():
        return []
    db_path = Path(HERMES_HOME) / "orca" / "state.db"
    events = []
    try:
        with sqlite3.connect(str(db_path)) as conn:
            conn.row_factory = sqlite3.Row
            cur = conn.cursor()
            cur.execute("SELECT name FROM pragma_table_info('tasks')")
            cols = {row["name"] for row in cur.fetchall()}
            required = {"task_id", "status"}
            if not required.issubset(cols):
                return []
            sel = ["task_id", "status"]
            for opt in ("updated_at", "agent_id", "last_result"):
                if opt in cols:
                    sel.append(opt)
            cur.execute(f"SELECT {', '.join(sel)} FROM tasks")
            rows = [dict(r) for r in cur.fetchall()]
    except sqlite3.DatabaseError:
        return []
    for r in rows[:MAX_EVENTS_PER_CYCLE]:
        ev = {
            "event_id": f"orca_task-{r['task_id']}",
            "schema_version": "1.0.0",
            "timestamp": r.get("updated_at") or now_iso(),
            "event_type": f"task_{r['status']}",
            "agent_id": r.get("agent_id") or "orca",
            "agent_instance_id": f"orca_task:{r['task_id']}",
            "session_id": None,
            "task_id": r["task_id"],
            "tool_name": None,
            "model": None,
            "provider": None,
            "input_tokens": None,
            "output_tokens": None,
            "latency_ms": None,
            "error_code": None,
            "artifact_reference": r.get("last_result"),
            "sanitized_message": f"Task {r['task_id']}: {r['status']}",
            "telemetry_source": "orcat_state_db",
        }
        events.append(ev)
    return events

# ---------------------------------------------------------------------------
# Main collector
# ---------------------------------------------------------------------------

def collect_events() -> List[Dict]:
    """Collect new events from all sources."""
    cp = load_checkpoint()
    events = []

    # 1. Spawn events
    spawn_events = extract_spawn_events(cp.get("last_spawn_pid"))
    events.extend(spawn_events)

    # 2. Telemetry events
    tel_events = extract_telemetry_events()
    events.extend(tel_events)

    # 3. ORCA state events
    orca_events = extract_orca_state_events()
    events.extend(orca_events)

    # Deduplicate by event_id
    seen = set()
    deduped = []
    for ev in events:
        eid = ev.get("event_id", "")
        if eid and eid not in seen:
            seen.add(eid)
            deduped.append(ev)
        elif not eid:
            deduped.append(ev)

    # Save checkpoint
    new_last_spawn = cp.get("last_spawn_pid") or 0
    for ev in spawn_events:
        pid = int(ev["event_id"].split("-")[1]) if "-" in ev["event_id"] else 0
        if pid > new_last_spawn:
            new_last_spawn = pid
    save_checkpoint({
        "last_spawn_pid": new_last_spawn,
        "last_telemetry_ts": tel_events[-1].get("timestamp") if tel_events else cp.get("last_telemetry_ts"),
        "task_ids": cp.get("task_ids", []) + [e["event_id"] for e in orca_events if e["event_id"]],
    })

    return deduped

# ---------------------------------------------------------------------------
# Main loop
# ---------------------------------------------------------------------------

def main() -> None:
    """Background adapter: collect events and emit JSON lines."""
    print(json.dumps({"type": "adapter_start", "source": "orca_nexus_runtime_collector"}))
    sys.stdout.flush()
    while True:
        try:
            new_events = collect_events()
            for ev in new_events:
                sys.stdout.write(json.dumps(ev) + "\n")
                sys.stdout.flush()
        except KeyboardInterrupt:
            print(json.dumps({"type": "adapter_stop"}))
            break
        except Exception as e:
            print(json.dumps({"type": "error", "message": str(e)}), file=sys.stderr)
        finally:
            time.sleep(POLL_INTERVAL)

if __name__ == "__main__":
    main()