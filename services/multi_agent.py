import json
import re
import threading
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import dataclass, field
from typing import Any, Callable

_EXECUTOR = ThreadPoolExecutor(max_workers=4)
_PLAN_CACHE: dict[str, dict] = {}
_PLAN_LOCK = threading.Lock()


@dataclass
class SubTask:
    id: str
    description: str
    agent_type: str  # "code", "search", "file", "web", "general"
    depends_on: list[str] = field(default_factory=list)
    result: Any = None
    status: str = "pending"  # pending, running, done, failed
    error: str = ""


@dataclass
class Plan:
    id: str
    goal: str
    tasks: list[SubTask] = field(default_factory=list)
    status: str = "created"
    created_at: float = field(default_factory=time.time)


# ---------------------------------------------------------------------------
# Planner – decompose complex requests into sub-tasks
# ---------------------------------------------------------------------------

_AGENT_ROUTER: dict[str, str] = {
    "write code": "code",
    "create file": "code",
    "modify code": "code",
    "fix bug": "code",
    "search": "search",
    "find": "search",
    "look up": "search",
    "google": "search",
    "web search": "search",
    "browse": "search",
    "open file": "file",
    "read file": "file",
    "list files": "file",
    "delete": "file",
    "move": "file",
    "copy": "file",
    "rename": "file",
    "download": "web",
    "fetch url": "web",
    "check website": "web",
    "scrape": "web",
}


def _route_to_agent(description: str) -> str:
    desc_lower = description.lower()
    for keyword, agent_type in _AGENT_ROUTER.items():
        if keyword in desc_lower:
            return agent_type
    return "general"


def decompose_goal(goal: str) -> list[str]:
    """Split a complex goal into simpler sub-steps using heuristics."""
    goal_lower = goal.lower()

    # Check for explicit numbered lists
    lines = goal.strip().split("\n")
    steps = []
    for line in lines:
        line = line.strip()
        if not line:
            continue
        if re.match(r"^\d+[.)]\s", line):
            steps.append(re.sub(r"^\d+[.)]\s", "", line))
        elif line.startswith("- ") or line.startswith("* "):
            steps.append(line[2:])
        elif " and " in line and len(line) > 30:
            parts = [p.strip() for p in re.split(r"\band\b", line) if len(p.strip()) > 10]
            steps.extend(parts)
        else:
            if not steps or len(steps) >= 3:
                steps.append(line)

    if not steps:
        steps = [goal]

    # If only 1 step, split by sentence
    if len(steps) == 1 and len(steps[0]) > 40:
        sentences = re.split(r"(?<=[.!?])\s+", steps[0])
        if len(sentences) >= 2:
            steps = sentences

    return steps[:5]  # max 5 sub-tasks


def _build_subtasks(goal: str) -> list[SubTask]:
    steps = decompose_goal(goal)
    tasks = []
    prev_id = None
    for i, step in enumerate(steps):
        task_id = f"step_{i}"
        agent_type = _route_to_agent(step)
        dep = [prev_id] if prev_id is not None and agent_type == "code" else []
        tasks.append(SubTask(id=task_id, description=step, agent_type=agent_type, depends_on=dep))
        prev_id = task_id
    return tasks


# ---------------------------------------------------------------------------
# Plan execution
# ---------------------------------------------------------------------------

def create_plan(goal: str) -> Plan:
    plan_id = f"plan_{int(time.time())}"
    plan = Plan(id=plan_id, goal=goal)
    plan.tasks = _build_subtasks(goal)
    with _PLAN_LOCK:
        _PLAN_CACHE[plan_id] = plan
    print(f"[MultiAgent] Created plan {plan_id}: {len(plan.tasks)} tasks")
    return plan


def execute_plan(plan: Plan, execute_fn: Callable) -> dict:
    """Execute plan tasks respecting dependencies."""
    if not plan.tasks:
        return {"status": "no_tasks", "plan_id": plan.id}

    plan.status = "running"
    results = []
    completed: dict[str, Any] = {}

    def _can_run(task: SubTask) -> bool:
        return all(dep in completed for dep in task.depends_on)

    while True:
        ready = [t for t in plan.tasks if t.status == "pending" and _can_run(t)]
        if not ready:
            break

        futures = {}
        for task in ready:
            task.status = "running"
            future = _EXECUTOR.submit(execute_fn, task.description, task.agent_type)
            futures[future] = task

        for future in as_completed(futures):
            task = futures[future]
            try:
                task.result = future.result()
                task.status = "done"
                completed[task.id] = task.result
                results.append({
                    "task_id": task.id,
                    "description": task.description,
                    "result": str(task.result)[:500],
                })
            except Exception as e:
                task.status = "failed"
                task.error = str(e)
                results.append({
                    "task_id": task.id,
                    "description": task.description,
                    "error": str(e),
                })

    # Check for remaining pending (blocked by failures)
    for task in plan.tasks:
        if task.status == "pending":
            task.status = "failed"
            task.error = "Blocked by failed dependency"

    plan.status = "completed"
    success = sum(1 for t in plan.tasks if t.status == "done")
    failed = sum(1 for t in plan.tasks if t.status == "failed")

    return {
        "status": "completed",
        "plan_id": plan.id,
        "total_tasks": len(plan.tasks),
        "success": success,
        "failed": failed,
        "results": results,
        "goal": plan.goal,
    }


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------

def plan_and_execute(goal: str, execute_fn: Callable) -> dict:
    """Convenience: create plan + execute in one call."""
    plan = create_plan(goal)
    return execute_plan(plan, execute_fn)


def get_plan(plan_id: str) -> Plan | None:
    with _PLAN_LOCK:
        return _PLAN_CACHE.get(plan_id)


def list_plans() -> list[dict]:
    with _PLAN_LOCK:
        return [
            {"id": p.id, "goal": p.goal[:80], "status": p.status, "tasks": len(p.tasks)}
            for p in _PLAN_CACHE.values()
        ]
