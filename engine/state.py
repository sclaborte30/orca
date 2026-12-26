"""Main orchestration engine.

Modules:
  orchestrator.py   - entry point: plan → schedule → execute → validate
  registry.py       - load agents.json, validate schema
  planner.py        - DAG builder, cycle detection, topological order
  scheduler.py      - dispatch tasks (sequential/parallel/hierarchical)
  router.py         - OmniRoute catalog fetch + free-tier model policy
  state.py          - persistent task state (SQLite) + checkpoints
  validator.py      - structured output contract validation
  security.py       - risk classification, secret redaction, path validation
"""

from __future__ import annotations

import json
import sqlite3
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Set, Tuple

# ORCA-scoped home: state must live under ~/.hermes/orca/, never in the main
# Hermes state DB (~/.hermes/state.db), which belongs to Hermes itself.
HERE = Path(__file__).resolve().parent.parent  # ~/.hermes/orca


# ---------------------------------------------------------------------------
# State persistence
# ---------------------------------------------------------------------------

class TaskState:
    """In-memory task record; persisted to SQLite via state.db."""

    def __init__(self, task_id: str, agent_id: str, status: str, summary: str,
                 artifacts: List[str], evidence: List[str], assumptions: List[str],
                 limitations: List[str], errors: List[str], validation: Dict[str, List],
                 resource_usage: Dict[str, Any]):
        self.task_id = task_id
        self.agent_id = agent_id
        self.status = status
        self.summary = summary
        self.artifacts = artifacts
        self.evidence = evidence
        self.assumptions = assumptions
        self.limitations = limitations
        self.errors = errors
        self.validation = validation
        self.resource_usage = resource_usage
        self.last_updated = datetime.now(timezone.utc).isoformat()

    def to_dict(self):
        return {
            "task_id": self.task_id,
            "agent_id": self.agent_id,
            "status": self.status,
            "summary": self.summary,
            "artifacts": self.artifacts,
            "evidence": self.evidence,
            "assumptions": self.assumptions,
            "limitations": self.limitations,
            "errors": self.errors,
            "validation": self.validation,
            "resource_usage": self.resource_usage,
            "last_updated": self.last_updated,
        }


class PersistentTaskStore:
    """SQLite-backed task store with checkpoint support."""

    def __init__(self, db_path: Path = HERE / "state.db"):
        self.db_path = db_path
        self._conn = sqlite3.connect(str(self.db_path))
        self._conn.row_factory = sqlite3.Row
        self._create_tables()

    def _create_tables(self):
        cur = self._conn.cursor()
        cur.execute("""
            CREATE TABLE IF NOT EXISTS tasks (
                id TEXT PRIMARY KEY,
                agent_id TEXT NOT NULL,
                status TEXT NOT NULL DEFAULT 'PENDING',
                project_id TEXT,
                objective TEXT,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL,
                task_graph JSON NOT NULL,
                input_schema JSON NOT NULL,
                output_schema JSON NOT NULL,
                last_result TEXT,
                checkpoint_path TEXT,
                retries INTEGER DEFAULT 0,
                error_text TEXT,
                artifact_paths TEXT,
                validation_results TEXT,
                resource_usage JSON NOT NULL,
                status_history TEXT NOT NULL DEFAULT ''
            )
        """)
        cur.execute("CREATE INDEX IF NOT EXISTS idx_task_status ON tasks(status)")
        cur.execute("CREATE INDEX IF NOT EXISTS idx_task_taskid ON tasks(id, status)")
        self._conn.commit()

    def insert_task(self, task: Dict[str, Any]) -> None:
        cur = self._conn.cursor()
        cur.execute(
            """
            INSERT OR REPLACE INTO tasks (id, agent_id, status, project_id, objective, created_at, updated_at,
                               task_graph, input_schema, output_schema, last_result,
                               checkpoint_path, retries, error_text, artifact_paths,
                               validation_results, resource_usage)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                task["task_id"],
                task["agent_id"],
                task.get("status", "PENDING"),
                task.get("project_id", ""),
                task.get("objective", ""),
                task.get("created_at", datetime.now(timezone.utc).isoformat()),
                task.get("updated_at", datetime.now(timezone.utc).isoformat()),
                json.dumps(task.get("dependencies", [])),
                json.dumps(task.get("input_schema", {})),
                json.dumps(task.get("output_schema", {})),
                task.get("last_result", ""),
                task.get("checkpoint_path", ""),
                task.get("retries", 0),
                task.get("error_text", ""),
                json.dumps(task.get("artifacts", [])),
                json.dumps(task.get("validation", {})),
                json.dumps(task.get("resource_usage", {})),
            ),
        )
        self._conn.commit()

    def update_task(self, task: Dict[str, Any]) -> None:
        cur = self._conn.cursor()
        fields = ["updated_at=?"]
        values: List[Any] = [datetime.now(timezone.utc).isoformat()]
        if "status" in task:
            fields.append("status=?")
            values.append(task["status"])
        if "last_result" in task:
            fields.append("last_result=?")
            values.append(task.get("last_result", ""))
        if "error_text" in task:
            fields.append("error_text=?")
            values.append(task.get("error_text", ""))
        values.append(task["id"])
        cur.execute(f"UPDATE tasks SET {', '.join(fields)} WHERE id=?", tuple(values))
        self._conn.commit()

    def get_task(self, task_id: str) -> Optional[Dict]:
        cur = self._conn.cursor()
        cur.execute("SELECT * FROM tasks WHERE id=?", (task_id,))
        row = cur.fetchone()
        if not row:
            return None
        return dict(row)

    def list_tasks(self, limit: int = 100) -> List[Dict]:
        cur = self._conn.cursor()
        cur.execute("SELECT * FROM tasks ORDER BY updated_at DESC LIMIT ?", (limit,))
        rows = [dict(r) for r in cur.fetchall()]
        return rows

    def save_checkpoint(self, task_id: str, checkpoint_path: str) -> None:
        cur = self._conn.cursor()
        cur.execute(
            "INSERT OR REPLACE INTO tasks (id, checkpoint_path, last_result, retries, error_text) VALUES (?, ?, ?, ?, ?)",
            (task_id, checkpoint_path, "", 0, "")
        )
        self._conn.commit()

    def close(self):
        self._conn.close()


store = PersistentTaskStore(HERE / "state.db")