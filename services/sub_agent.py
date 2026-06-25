import threading
import time
import uuid
from concurrent.futures import ThreadPoolExecutor


_executor = ThreadPoolExecutor(max_workers=4)
_results = {}
_lock = threading.Lock()


def run_parallel(tasks: list[dict]) -> list[dict]:
    futures = []
    for task in tasks:
        tool = task.get("tool", "web_search")
        params = task.get("parameters", {})
        desc = task.get("description", "")
        future = _executor.submit(_call_tool_wrapper, tool, params, desc)
        futures.append((task, future))

    results = []
    for task, future in futures:
        try:
            result = future.result(timeout=120)
            results.append({"step": task.get("step"), "tool": task["tool"], "status": "ok", "result": result})
        except Exception as e:
            results.append({"step": task.get("step"), "tool": task["tool"], "status": "failed", "error": str(e)})
    return results


def _call_tool_wrapper(tool: str, params: dict, desc: str) -> str:
    from agent.executor import _call_tool
    return _call_tool(tool, params, speak=None) or "Done."


def submit_background(goal: str, callback=None) -> str:
    task_id = str(uuid.uuid4())[:8]
    def _run():
        try:
            from agent.executor import AgentExecutor
            result = AgentExecutor().execute(goal=goal, speak=None)
            with _lock:
                _results[task_id] = {"status": "completed", "result": result}
        except Exception as e:
            with _lock:
                _results[task_id] = {"status": "failed", "error": str(e)}
        if callback:
            try:
                callback(task_id, _results.get(task_id))
            except Exception:
                pass
    t = threading.Thread(target=_run, daemon=True, name=f"SubAgent-{task_id}")
    t.start()
    return task_id


def get_result(task_id: str) -> dict | None:
    with _lock:
        return _results.get(task_id)
