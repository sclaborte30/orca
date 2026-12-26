"""Scheduler — executes task DAGs with configurable concurrency.

Supports modes: DIRECT, SINGLE, SEQUENTIAL, PARALLEL, HIERARCHICAL,
CONSENSUS, HYBRID. Enforces max_concurrent workers and dependency ordering.
"""

from __future__ import annotations

import threading
import time
import traceback
from concurrent.futures import ThreadPoolExecutor, as_completed
from typing import Any, Dict, List, Optional, Tuple

from planner import Task, TaskDAG, ExecutionMode, TaskStatus

# Import state store for persistence
from state import store, TaskState


class Scheduler:
    """Scheduler that dispatches task DAGs and manages execution."""

    def __init__(self, max_concurrent: int = 3, max_retries: int = 2):
        self.max_concurrent = max_concurrent
        self.max_retries = max_retries
        self._lock = threading.Lock()
        # Track execution
        self.running = 0
        self.max_observed_concurrency = 0
        self.task_timestamps: Dict[str, Tuple[float, float]] = {}

    def _record_start(self, task_id: str, name: str) -> None:
        with self._lock:
            self.task_timestamps[task_id] = (time.time(), name)

    def _record_end(self, task_id: str) -> float:
        with self._lock:
            if task_id in self.task_timestamps:
                start, name = self.task_timestamps.pop(task_id)
                self.max_observed_concurrency = max(
                    self.max_observed_concurrency,
                    self._count_active()
                )
                return time.time() - start
        return 0.0

    def _count_active(self) -> int:
        return len(self.task_timestamps)

    def schedule(self, dag: TaskDAG, executor) -> Tuple[Dict[str, Any], List[str]]:
        """Schedule the DAG using topological order.

        executor(task, task_id) -> TaskState (result). Returns
        (results_by_id, errors).

        Supports execution modes:
          DIRECT/SINGLE: execute one task
          SEQUENTIAL: execute in topological order
          PARALLEL: execute independent tasks concurrently (up to max_concurrent)
          HIERARCHICAL: execute task groups hierarchically (max depth 2)
          CONSENSUS: spawn concurrent "voting" tasks
          HYBRID: mix modes based on task dependencies

        executor must be callable as executor(task: Task, task_id: str) -> TaskState.
        """
        results: Dict[str, Any] = {}
        errors: List[str] = []

        # Topological order ensures dependencies first
        order = dag.topological_order()

        # Determine mode behavior
        mode = dag.execution_mode

        if mode in (ExecutionMode.DIRECT, ExecutionMode.SINGLE):
            # Execute only the single root task
            for tid in order:
                task = dag.tasks[tid]
                try:
                    state = executor(task, tid)
                    results[tid] = state.to_dict() if hasattr(state, "to_dict") else state
                except Exception as e:
                    errors.append(f"{tid}: {e}")
            return results, errors

        if mode in (ExecutionMode.SEQUENTIAL, ExecutionMode.HIERARCHICAL):
            # Sequential: execute in order
            for tid in order:
                task = dag.tasks[tid]
                # Wait for dependencies to complete (they did by order)
                try:
                    state = executor(task, tid)
                    results[tid] = state.to_dict() if hasattr(state, "to_dict") else state
                except Exception as e:
                    errors.append(f"{tid}: {e}")
            return results, errors

        if mode in (ExecutionMode.PARALLEL, ExecutionMode.CONSENSUS):
            # Parallel: execute all ready tasks concurrently (up to max_concurrent)
            with ThreadPoolExecutor(max_workers=dag.max_concurrent) as pool:
                futures = {}
                # schedule tasks that have no uncompleted dependencies
                remaining = set(order)
                indegree: Dict[str, int] = {t: 0 for t in order}
                for tid in order:
                    for dep in dag.tasks[tid].dependencies:
                        if dep in dag.tasks:
                            indegree[tid] += 1

                ready = [t for t in order if indegree[t] == 0]
                # Simple approach: submit all ready tasks, then as each completes
                # submit tasks that became ready
                def submit_ready(ready_set):
                    for t in list(ready_set):
                        task = dag.tasks[t]
                        fut = pool.submit(executor, task, t)
                        futures[t] = fut

                submit_ready(set(ready))
                # Then continuously submit newly ready tasks
                while futures:
                    done = [t for t, f in futures.items() if f.done()]
                    if not done:
                        # wait a bit
                        time.sleep(0.01)
                        continue
                    for t in done:
                        try:
                            state = futures[t].result()
                            results[t] = state.to_dict() if hasattr(state, "to_dict") else state
                        except Exception as e:
                            errors.append(f"{t}: {e}")
                        # update indegree of dependents
                        for other in dag.tasks:
                            if t in dag.tasks[other].dependencies:
                                indegree[other] -= 1
                                if indegree[other] == 0 and other not in futures and other not in results:
                                    task = dag.tasks[other]
                                    fut = pool.submit(executor, task, other)
                                    futures[other] = fut
                    # clean up done futures
                    for t in list(futures.keys()):
                        if futures[t].done():
                            del futures[t]
                    # Re-check for any remaining tasks
                    for t in order:
                        if t not in results and t not in futures and t not in [x for x in order if x in futures]:
                            if all(d in results for d in dag.tasks[t].dependencies if d in dag.tasks):
                                if t not in futures:
                                    task = dag.tasks[t]
                                    fut = pool.submit(executor, task, t)
                                    futures[t] = fut

            return results, errors

        if mode == ExecutionMode.HYBRID:
            # Hybrid: use sequential for dependent chains, parallel for independent
            # Simple implementation: use parallel with dependency gating
            return self.schedule(
                TaskDAG(
                    tasks=dag.tasks,
                    root_objective=dag.root_objective,
                    execution_mode=ExecutionMode.PARALLEL,
                    max_delegation_depth=dag.max_delegation_depth,
                    max_concurrent=dag.max_concurrent,
                ),
                executor,
            )

        return {}, ["Unknown execution mode: " + str(mode)]

    # Public API for common commands
    def run_task(self, task_id: str, task: Task, executor) -> TaskState:
        """Execute a single task (for DIRECT/SINGLE modes)."""
        state = executor(task, task_id)
        return state

    def execute_dag(self, dag: TaskDAG, executor) -> Tuple[Dict[str, Any], List[str]]:
        return self.schedule(dag, executor)


# ---------------------------------------------------------------------------
# Built-in executors for testing/demo purposes
# ---------------------------------------------------------------------------

def make_demo_executor(result_value: str = "completed"):
    """Create a simple executor that returns a TaskState with given status."""
    import time

    def executor(task: Task, task_id: str) -> TaskState:
        # Simulate execution with status based on task id or objective
        status = TaskStatus.COMPLETED
        if "FAIL" in task.objective:
            status = TaskStatus.FAILED
        summary = f"{result_value}: {task.objective}"
        state = TaskState(
            task_id=task_id,
            agent_id=task.assigned_agent or "orca",
            status=status.value,
            summary=summary,
            artifacts=[f"/tmp/{task_id}.out"] if status == TaskStatus.COMPLETED else [],
            evidence=[f"demo-executor:{task_id}"] if status == TaskStatus.COMPLETED else [],
            assumptions=[],
            limitations=[] if status == TaskStatus.COMPLETED else ["demo failure"],
            errors=[] if status == TaskStatus.COMPLETED else [f"demo failure for {task_id}"],
            validation={"status": "passed" if status == TaskStatus.COMPLETED else "failed",
                         "checks": [] if status == TaskStatus.COMPLETED else ["demo_check"]},
            resource_usage={"model": None, "tokens": None, "duration_seconds": None},
        )
        return state

    return executor


if __name__ == "__main__":
    from planner import Planner

    planner = Planner()
    dag = planner.decompose_objective("Build the config, run tests, verify output")
    print(f"DAG: {len(dag.tasks)} tasks")
    for t in dag.tasks.values():
        print(f"  {t.id}: {t.objective}")

    sched = Scheduler(max_concurrent=2)
    executor = make_demo_executor()
    results, errors = sched.execute_dag(dag, executor)
    print(f"Results: {len(results)}, errors: {len(errors)}")
    for tid, r in results.items():
        print(f"  {tid}: {r.get('status') if isinstance(r, dict) else r}")
    for e in errors:
        print(f"  ERROR: {e}")
