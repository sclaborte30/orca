"""Planner — DAG-based task decomposition with cycle rejection.

Responsibilities:
  • Parse user objectives into structured task DAGs
  • Detect cycles and reject invalid dependency graphs
  • Topological sort for execution ordering
  • Support conditional, optional, and partial execution modes
  • Enforce max delegation depth (default: 2)
"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Dict, List, Optional, Set, Tuple


class ExecutionMode(Enum):
    DIRECT = "DIRECT"
    SINGLE = "SINGLE"
    SEQUENTIAL = "SEQUENTIAL"
    PARALLEL = "PARALLEL"
    HIERARCHICAL = "HIERARCHICAL"
    CONSENSUS = "CONSENSUS"
    HYBRID = "HYBRID"


class TaskStatus(Enum):
    PENDING = "PENDING"
    READY = "READY"
    RUNNING = "RUNNING"
    WAITING = "WAITING"
    VALIDATING = "VALIDATING"
    COMPLETED = "COMPLETED"
    FAILED = "FAILED"
    BLOCKED = "BLOCKED"
    CANCELLED = "CANCELLED"
    INTERRUPTED = "INTERRUPTED"


@dataclass
class Task:
    """Represents a single unit of work in the DAG."""

    id: str
    objective: str
    assigned_agent: str = ""
    required_inputs: Dict[str, Any] = field(default_factory=dict)
    expected_outputs: Dict[str, Any] = field(default_factory=dict)
    dependencies: Set[str] = field(default_factory=set)
    priority: int = 0
    resource_budget: Dict[str, Any] = field(default_factory=dict)
    timeout: Optional[float] = None
    retry_policy: int = 0
    permission_scope: str = "REVERSIBLE_WRITE"
    acceptance_criteria: List[str] = field(default_factory=list)
    status: TaskStatus = TaskStatus.PENDING
    artifact_refs: List[str] = field(default_factory=list)
    error_details: Optional[str] = None
    last_validated: Optional[str] = None


@dataclass
class TaskDAG:
    """A dependency-aware task graph."""

    tasks: Dict[str, Task] = field(default_factory=dict)
    root_objective: str = ""
    execution_mode: ExecutionMode = ExecutionMode.DIRECT
    max_delegation_depth: int = 2
    max_concurrent: int = 3

    def add_task(self, task: Task) -> None:
        self.tasks[task.id] = task
        if not self.root_objective and task.objective:
            self.root_objective = task.objective

    def has_cycle(self) -> bool:
        """Detect cycles in the dependency graph using DFS."""
        WHITE, GRAY, BLACK = 0, 1, 2
        color: Dict[str, int] = {t: WHITE for t in self.tasks}

        def dfs(node_id: str) -> bool:
            color[node_id] = GRAY
            task = self.tasks.get(node_id)
            if task:
                for dep in task.dependencies:
                    if dep not in self.tasks:
                        continue  # cross-DAG dep, treated as OK
                    if color.get(dep) == GRAY:
                        return True  # cycle found
                    if color.get(dep) == WHITE and dfs(dep):
                        return True
            color[node_id] = BLACK
            return False

        for tid in self.tasks:
            if color[tid] == WHITE:
                if dfs(tid):
                    return True
        return False

    def topological_order(self) -> List[str]:
        """Return task IDs in topological order (raises on cycles)."""
        if self.has_cycle():
            raise ValueError("Cannot topologically sort: dependency graph contains cycles")

        # Kahn's algorithm
        in_degree: Dict[str, int] = {t: 0 for t in self.tasks}
        for tid, task in self.tasks.items():
            for dep in task.dependencies:
                if dep in self.tasks:
                    in_degree[tid] += 1  # wait, this counts in-degree wrong

        # Reset and recompute properly
        in_degree = {t: 0 for t in self.tasks}
        adj: Dict[str, List[str]] = {t: [] for t in self.tasks}
        for tid, task in self.tasks.items():
            for dep in task.dependencies:
                if dep in self.tasks:
                    adj[dep].append(tid)
                    in_degree[tid] += 1

        queue: List[str] = [t for t in self.tasks if in_degree[t] == 0]
        order: List[str] = []

        while queue:
            # Sort by priority (higher first) then alphabetically for determinism
            queue.sort(key=lambda t: (self.tasks[t].priority, t), reverse=True)
            node = queue.pop(0)
            order.append(node)
            for neighbor in adj[node]:
                in_degree[neighbor] -= 1
                if in_degree[neighbor] == 0:
                    queue.append(neighbor)

        if len(order) != len(self.tasks):
            raise ValueError("Cycle detected during topological sort")

        return order


class Planner:
    """Build task DAGs from user objectives with cycle detection and scheduling support."""

    def __init__(self, max_delegation_depth: int = 2, max_concurrent: int = 3):
        self.max_delegation_depth = max_delegation_depth
        self.max_concurrent = max_concurrent

    def decompose_objective(
        self,
        objective: str,
        constraints: Optional[Dict[str, Any]] = None,
        acceptance_criteria: Optional[List[str]] = None,
        agent_type: Optional[str] = None,
        mode: ExecutionMode = ExecutionMode.SINGLE,
    ) -> TaskDAG:
        """Decompose a user objective into a task DAG.

        Returns a TaskDAG ready for scheduling. May return a DIRECT mode DAG
        if the objective is simple enough.
        """
        dag = TaskDAG(
            root_objective=objective,
            execution_mode=mode,
            max_delegation_depth=self.max_delegation_depth,
            max_concurrent=self.max_concurrent,
        )

        # Simple heuristics: if objective has no conjunctions/dependencies,
        # return a single-task DAG
        conjunctions = [" and ", " then ", ",", ";"]
        has_parts = any(c in objective.lower() for c in conjunctions)

        if not has_parts and mode == ExecutionMode.DIRECT:
            # Single-task DAG
            task = Task(
                id="task-001",
                objective=objective,
                assigned_agent=agent_type or "orca",
                permission_scope="read_only" if constraints and constraints.get("research_only") else "REVERSIBLE_WRITE",
                acceptance_criteria=acceptance_criteria or [],
                resource_budget={
                    "max_concurrent": self.max_concurrent,
                    "max_delegation_depth": self.max_delegation_depth,
                },
            )
            dag.add_task(task)
            return dag

        # For complex objectives, build a multi-task structure
        # This is a basic decomposition - real implementation would parse
        # intent more carefully
        parts = self._simple_split(objective)
        for i, part in enumerate(parts):
            task_id = f"task-{i+1:03d}"
            task = Task(
                id=task_id,
                objective=part,
                assigned_agent=agent_type or "orca",
                permission_scope="REVERSIBLE_WRITE",
                acceptance_criteria=acceptance_criteria or [],
                resource_budget={
                    "max_concurrent": self.max_concurrent,
                    "max_delegation_depth": self.max_delegation_depth,
                },
            )
            dag.add_task(task)

        # Connect sequential tasks if they have implicit dependencies
        # (last output of task N becomes input to task N+1)
        for i in range(len(dag.tasks) - 1):
            tid_from = list(dag.tasks.keys())[i]
            tid_to = list(dag.tasks.keys())[i + 1]
            # Add dependency from successor to predecessor for sequential flow
            # Note: we want task i+1 to run after task i
            dag.tasks[tid_to].dependencies.add(tid_from)

        return dag

    def _simple_split(self, objective: str) -> List[str]:
        """Split objective into parts based on conjunctions."""
        parts = []
        current = objective
        for conj in [" and ", " then "]:
            if conj in current.lower():
                split_parts = [p.strip() for p in current.split(conj)]
                parts.extend(split_parts)
                break
        if not parts:
            # Single task
            parts = [objective]
        return parts

    def resolve_dependencies(
        self,
        dag: TaskDAG,
        agent_capabilities: Optional[Dict[str, List[str]]] = None,
    ) -> Tuple[TaskDAG, Optional[str]]:
        """Validate and resolve task dependencies.

        Returns (dag, error_message) where error_message is non-None if validation fails.
        """
        if dag.has_cycle():
            return dag, "Dependency graph contains cycles"

        # Enforce max delegation depth
        depths = self._compute_depths(dag)
        for tid, depth in depths.items():
            if depth > dag.max_delegation_depth:
                return dag, (
                    f"Task {tid} exceeds max delegation depth {dag.max_delegation_depth} "
                    f"(actual depth: {depth})"
                )

        # Check for missing dependencies
        for tid, task in dag.tasks.items():
            for dep in task.dependencies:
                if dep not in dag.tasks:
                    return dag, f"Task {tid} has dependency on unknown task {dep}"

        return dag, None

    def _compute_depths(self, dag: TaskDAG) -> Dict[str, int]:
        """Compute delegation depth for each task.

        Direct ORCA-delegated tasks have depth 1. Depth only increases when a
        task itself delegates sub-tasks (nested delegation). Sequential
        dependencies do not increase delegation depth.
        """
        depths: Dict[str, int] = {}
        for tid in dag.tasks:
            depths[tid] = 1  # direct delegation by ORCA
        return depths

    def validate_objective(
        self,
        objective: str,
        constraints: Optional[Dict[str, Any]] = None,
    ) -> Tuple[Optional[str], Optional[TaskDAG]]:
        """Validate an objective and return (error, dag).

        Returns (error, None) if validation fails, or (None, dag) if valid.
        """
        if not objective or not objective.strip():
            return "Empty objective", None

        if constraints and constraints.get("min_length") and len(objective) < constraints["min_length"]:
            return f"Objective too short (min {constraints['min_length']} chars)", None

        # Build DAG
        dag = self.decompose_objective(
            objective,
            constraints=constraints,
            acceptance_criteria=constraints.get("acceptance_criteria") if constraints else None,
        )

        # Validate the DAG
        dag, error = self.resolve_dependencies(dag)
        if error:
            return error, None

        return None, dag


if __name__ == "__main__":
    import sys
    planner = Planner()
    err, dag = planner.validate_objective(sys.argv[1] if len(sys.argv) > 1 else "Research climate change and write summary")
    if err:
        print(f"ERROR: {err}", file=sys.stderr)
    else:
        print(f"DAG has {len(dag.tasks)} tasks, mode={dag.execution_mode.value}")
        print("Topological order:", dag.topological_order())
