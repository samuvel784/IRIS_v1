import json
from pathlib import Path

DATA_DIR = Path(__file__).resolve().parent.parent / "data"
STATS_FILE = DATA_DIR / "tool_stats.json"


def _load() -> dict:
    if STATS_FILE.exists():
        try:
            return json.loads(STATS_FILE.read_text(encoding="utf-8"))
        except Exception:
            return {}
    return {}


def _save(data: dict):
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    STATS_FILE.write_text(json.dumps(data, indent=2), encoding="utf-8")


def record_usage(tool: str, success: bool, duration_ms: int = 0):
    stats = _load()
    if tool not in stats:
        stats[tool] = {"calls": 0, "successes": 0, "failures": 0, "total_time_ms": 0}
    stats[tool]["calls"] += 1
    stats[tool]["total_time_ms"] += duration_ms
    if success:
        stats[tool]["successes"] += 1
    else:
        stats[tool]["failures"] += 1
    _save(stats)


def get_success_rate(tool: str) -> float:
    stats = _load().get(tool)
    if not stats or stats["calls"] == 0:
        return 1.0
    return stats["successes"] / stats["calls"]


def get_tool_preference(tool_a: str, tool_b: str) -> str:
    rate_a = get_success_rate(tool_a)
    rate_b = get_success_rate(tool_b)
    return tool_a if rate_a >= rate_b else tool_b


def get_stats_summary() -> str:
    stats = _load()
    if not stats:
        return "No tool usage data yet."
    lines = ["[TOOL USAGE STATISTICS]"]
    for tool, data in sorted(stats.items(), key=lambda x: x[1]["calls"], reverse=True):
        rate = (data["successes"] / data["calls"] * 100) if data["calls"] > 0 else 0
        avg_ms = data["total_time_ms"] / data["calls"] if data["calls"] > 0 else 0
        lines.append(f"  {tool}: {data['calls']} calls, {rate:.0f}% success, {avg_ms:.0f}ms avg")
    return "\n".join(lines)


def get_best_tool_for(task_keywords: str) -> str | None:
    stats = _load()
    if not stats:
        return None
    scored = []
    for tool, data in stats.items():
        if data["calls"] < 2:
            continue
        rate = data["successes"] / data["calls"]
        scored.append((rate, data["calls"], tool))
    scored.sort(key=lambda x: (-x[0], -x[1]))
    return scored[0][2] if scored else None
