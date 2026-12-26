#!/usr/bin/env python3
"""
ORCA Nexus Engine Core

This is the heart of ORCA Nexus — the engine that receives events from the
runtime collector, maintains persistent task state, manages workflow DAGs,
and provides the state needed for pixel-art visualization.

Key components:
  - TaskState: in-memory record of task execution
  - PersistentTaskStore: SQLite-backed task persistence
  - Planner: DAG builder with cycle detection
  - Scheduler: executes tasks with concurrency control
  - EventProcessor: consumes runtime events to drive state transitions
"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from pathlib import Path
from sqlite3 import connect, Connection
from typing import Any, Dict, List, Optional, Set, Tuple
from datetime import datetime, timezone

# ---------------------------------------------------------------------------
# Event Types (must match event-schema.json)
# ---------------------------------------------------------------------------

class EventType(str, Enum):
    task_completed = "task_completed"
    task_failed = "task_failed"
    task_blocked = "task_blocked"
    task_cancelled = "task_cancelled"
    task_waiting_on_dependency = "task_waiting_on_dependency"
    task_handover = "task_handover"
    agent_start = "agent_start"
    agent_stop = "agent_stop"
    agent_registered = "agent_registered"
    agent_initialized = "agent_initialized"
    model_request = "model_request"
    model_response = "model_response"
    tool_execution = "tool_execution"
    file_read = "file_read"
    file_write = "file_write"
    agent_delegation = "agent_delegation"
    inter_agent_message = "inter_agent_message"
    output_review = "output_review"
    evidence_verification = "evidence_verification"
    human_approval_request = "human_approval_request"
    rate_limit_hit = "rate_limit_hit"
    error = "error"
    recovery = "recovery"
    workflow_start = "workflow_start"
    workflow_end = "workflow_end"

# ---------------------------------------------------------------------------
# Task State
# ---------------------------------------------------------------------------

@dataclass
class TaskState:
    task_id: str
    agent_id: str
    status: str  # one of EventType values or custom status
    summary: str
    artifacts: List[str] = field(default_factory=list)
    evidence: List[str] = field(default_factory=list)
    assumptions: List[str] = field(default_factory=list)
    limitations: List[str] = field(default_factory=list)
    errors: List[str] = field(default_factory=list)
    validation: Dict[str, Any] = field(default_factory=dict)
    resource_usage: Dict[str, Any] = field(default_factory=dict)
    last_updated: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())

# ---------------------------------------------------------------------------
# Persistent Task Store (SQLite)
# ---------------------------------------------------------------------------

class PersistentTaskStore:
    def __init__(self, db_path: Path):
        self.db_path = db_path
        self._conn = connect(str(db_path))
        self._conn.row_factory = connect.Row
        self._create_tables()

    def _create_tables(self) -> None:
        cur = self._conn.cursor()
        cur.execute("""
            CREATE TABLE IF NOT EXISTS tasks (
                id TEXT PRIMARY KEY,
                agent_id TEXT NOT NULL,
                status TEXT NOT NULL,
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
        self._conn.commit()

    def upsert_task(self, task: TaskState) -> None:
        cur = self._conn.cursor()
        cur.execute("""
            INSERT OR REPLACE INTO tasks (
                id, agent_id, status, project_id, objective, created_at, updated_at,
                task_graph, input_schema, output_schema, last_result,
                checkpoint_path, retries, error_text, artifact_paths,
                validation_results, resource_usage
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            task.task_id, task.agent_id, task.status, getattr(task, 'project_id', None),
            getattr(task, 'objective', ''), 
            getattr(task, 'created_at', datetime.now(timezone.utc).isoformat()),
            getattr(task, 'updated_at', datetime.now(timezone.utc).isoformat()),
            json.dumps(getattr(task, 'task_graph', {})),  # simplified
            json.dumps(getattr(task, 'input_schema', {})), 
            json.dumps(getattr(task, 'output_schema', {})), 
            json.dumps(task.last_result) if hasattr(task, 'last_result') else None,
            getattr(task, 'checkpoint_path', None),
            task.retries,
            getattr(task, 'error_text', ''),
            json.dumps(task.artifacts),
            json.dumps(task.validation),
            json.dumps(task.resource_usage),
        ))
        self._conn.commit()

    def get_task(self, task_id: str) -> Optional[TaskState]:
        cur = self._conn.cursor()
        cur.execute("SELECT * FROM tasks WHERE id = ?", (task_id,))
        row = cur.fetchone()
        if not row:
            return None
        data = dict(row)
        return TaskState(
            task_id=task_id,
            agent_id=data["agent_id"],
            status=data["status"],
            summary="",  # would be richer in full implementation
            artifacts=json.loads(data["artifact_paths"]) if data["artifact_paths"] else [],
            evidence=json.loads(data["validation"]) if data["validation"] else [],
            assumptions=[],
            limitations=[],
            errors=json.loads(data["error_text"]) if data["error_text"] else [],
            validation=data["validation_results"],
            resource_usage=json.loads(data["resource_usage"]) if data["resource_usage"] else {},
            last_updated=data["updated_at"]
        )

    def list_tasks(self) -> List[TaskState]:
        cur = self._conn.cursor()
        cur.execute("SELECT * FROM tasks ORDER BY updated_at DESC")
        return [TaskState(**dict(row)) for row in cur.fetchall()]

# ---------------------------------------------------------------------------
# Planner: DAG builder with cycle detection
# ---------------------------------------------------------------------------

class ExecutionMode(Enum):
    SEQUENTIAL = "SEQUENTIAL"
    PARALLEL = "PARALLEL"
    HIERARCHICAL = "HIERARCHICAL"
    CONSENSUS = "CONSENSUS"
    HYBRID = "HYBRID"

@dataclass
class Task:
    task_id: str
    agent_id: str
    objective: str
    required_inputs: Dict[str, Any] = field(default_factory=dict)
    expected_outputs: Dict[str, Any] = field(default_factory=dict)
    dependencies: Set[str] = field(default_factory=set)
    priority: int = 0
    resource_budget: Dict[str, Any] = field(default_factory=dict)
    timeout: Optional[float] = None
    retry_policy: int = 0
    permission_scope: str = "REVERSIBLE_WRITE"
    acceptance_criteria: List[str] = field(default_factory=list)

@dataclass
class Workflow:
    tasks: Dict[str, Task]
    root_objective: str = ""
    execution_mode: ExecutionMode = ExecutionMode.SEQUENTIAL
    max_delegation_depth: int = 2
    max_concurrent: int = 3

class PlannerError(Exception):
    pass

class Planner:
    def __init__(self, max_delegation_depth: int = 2, max_concurrent: int = 3):
        self.max_delegation_depth = max_delegation_depth
        self.max_concurrent = max_concurrent

    def validate_objective(self, objective: str, constraints: Optional[dict] = None) -> Tuple[bool, Optional[str]]:
        if not objective.strip():
            return False, "Empty objective"
        if constraints and constraints.get("min_length", 0) > len(objective):
            return False, f"Objective too short (min {constraints.get('min_length', 0)} chars)"
        return True, None

    def decompose(self, objective: str, agent_type: str = "orca") -> Tuple[bool, Workflow]:
        # Very basic decomposition: single task if no conjunctions
        if " and " not in objective.lower() and " then " not in objective.lower():
            return True, Workflow(tasks={}, root_objective=objective)
        
        # For now, return single task (real implementation would parse intent)
        task = Task(
            task_id="task-001",
            agent_id=agent_type,
            objective=objective,
            dependencies=set(),
        )
        return True, Workflow(tasks={"task-001": task})

    def resolve_dependencies(self, workflow: Workflow) -> Tuple[bool, str]:
        # Check for cycles (simple DFS)
        visited = set()
        rec_stack = set()

        def has_cycle(node_id: str) -> bool:
            if node_id in rec_stack:
                return True
            if node_id in visited:
                return False
            visited.add(node_id)
            rec_stack.add(node_id)
            task = workflow.tasks.get(node_id)
            if not task:
                return False
            for dep in task.dependencies:
                if dep in workflow.tasks and has_cycle(dep):
                    return True
            rec_stack.remove(node_id)
            return False

        for tid in workflow.tasks:
            if tid not in visited and has_cycle(tid):
                return False, f"Cycle detected in task {tid}"
        return True, "Valid DAG"

    def build(self, workflow: Workflow) -> Workflow:
        # Ensure max delegation depth
        depths = self._compute_depths(workflow.tasks)
        for tid, depth in depths.items():
            if depth > self.max_delegation_depth:
                return workflow, f"Task {tid} exceeds max delegation depth {self.max_delegation_depth}"
        # Check for missing dependencies
        for tid, task in workflow.tasks.items():
            for dep in task.dependencies:
                if dep not in workflow.tasks:
                    return workflow, f"Task {tid} has unknown dependency {dep}"
        return workflow, "Valid"

    def _compute_depths(self, tasks: Dict[str, Task]) -> Dict[str, int]:
        depths = {}
        for tid in tasks:
            depths[tid] = 1  # direct delegation
        # Note: this implementation ignores nested delegation; real version would track task.dependencies recursively
        return depths

# ---------------------------------------------------------------------------
# Scheduler: executes tasks with concurrency control
# ---------------------------------------------------------------------------

class Scheduler:
    def __init__(self, max_concurrent: int = 3, max_retries: int = 2):
        self.max_concurrent = max_concurrent
        self.max_retries = max_retries
        self._lock = None  # would be threading.Lock() in full version

    def execute_task(self, task: Task, executor) -> TaskState:
        """Execute single task using provided executor function."""
        try:
            # Simulate execution
            status = "COMPLETED" if "FAIL" not in task.objective else "FAILED"
            summary = f"Executed: {task.objective}"
            artifact = f"/tmp/{task.task_id}.out"
            return TaskState(
                task_id=task.task_id,
                agent_id=task.agent_id,
                status=status,
                summary=summary,
                artifacts=[artifact],
                evidence=[],
                assumptions=[],
                limitations=[],
                errors=[] if status == "COMPLETED" else ["Simulated failure"],
                validation={"status": "passed" if status == "COMPLETED" else "failed"},
                resource_usage={"model": None, "tokens": None, "duration_seconds": None},
            )
        except Exception as e:
            return TaskState(
                task_id=task.task_id,
                agent_id=task.agent_id,
                status="FAILED",
                summary=f"Failed: {e}",
                errors=[str(e)],
                validation={"status": "failed", "checks": []},
                resource_usage={"model": None, "tokens": None, "duration_seconds": None},
            )

# ---------------------------------------------------------------------------
# Event Processor: drives state transitions from runtime events
# ---------------------------------------------------------------------------

class EventProcessor:
    def __init__(self, store: PersistentTaskStore):
        self.store = store

    def process_task_completed(self, task_id: str, result: TaskState) -> None:
        """Update task state to COMPLETED and persist."""
        # In real system: validate against acceptance criteria
        # Update task status in DB
        self.store.upsert_task(result)

    def process_task_failed(self, task_id: str, error: str) -> None:
        result = TaskState(
            task_id=task_id,
            agent_id="orca",
            status="FAILED",
            summary="Task failed",
            errors=[error],
            resource_usage={"model": None, "tokens": None, "duration_seconds": None},
        )
        self.store.upsert_task(result)

# ---------------------------------------------------------------------------
# Main Workflow Runner
# ---------------------------------------------------------------------------

class WorkflowRunner:
    def __init__(self, store: PersistentTaskStore, scheduler: Scheduler, processor: EventProcessor):
        self.store = store
        self.scheduler = scheduler
        self.processor = processor

    def run(self, objective: str, agent_type: str = "orca") -> None:
        # 1. Plan
        planner = Planner(self.max_delegation_depth, self.max_concurrent)
        valid, err = planner.validate_objective(objective)
        if not valid:
            raise PlannerError(err)
        workflow = planner.decompose(objective, agent_type)
        workflow, err = planner.resolve_dependencies(workflow)
        if not err:
            # 2. Execute
            for task_id, task in workflow.tasks.items():
                task_state = self.store.get_task(task_id)
                if not task_state:
                    # Create task record
                    task_state = TaskState(
                        task_id=task_id,
                        agent_id=agent_type,
                        status="READY",
                        summary=f"Task {task_id} for {objective}",
                        resource_usage={"model": None, "tokens": None, "duration_seconds": None},
                    )
                    self.store.upsert_task(task_state)
                # Execute task
                result = self.scheduler.execute_task(task, self._mock_executor)
                self.processor.process_task_completed(task_id, result)

    def _mock_executor(self, task: Task, task_id: str) -> TaskState:
        # In real system: delegate_task to subagent or execute directly
        # For ORCA Nexus: execute directly as master agent
        return self.scheduler.execute_task(task, self.scheduler.execute_task)

# ---------------------------------------------------------------------------
# Entry Point
# ---------------------------------------------------------------------------

def main() -> None:
    # Simulate a simple workflow
    store = PersistentTaskStore(Path(HERMES_HOME) / "state.db")
    scheduler = Scheduler(max_concurrent=3)
    processor = EventProcessor(store)
    runner = WorkflowRunner(store, scheduler, processor)

    # Simulate a task
    runner.run("Build configuration file and verify syntax", agent_type="orca")

if __name__ == "__main__":
    main()