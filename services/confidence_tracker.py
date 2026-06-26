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


def record_usage(tool: str, success: bool, duration_ms: int = 0, intent: str = ""):
    stats = _load()
    if tool not in stats:
        stats[tool] = {"calls": 0, "successes": 0, "failures": 0, "total_time_ms": 0, "intents": {}}
    stats[tool]["calls"] += 1
    stats[tool]["total_time_ms"] += duration_ms
    if success:
        stats[tool]["successes"] += 1
    else:
        stats[tool]["failures"] += 1
    if intent:
        intent_data = stats[tool].setdefault("intents", {})
        intent_entry = intent_data.setdefault(intent[:50], {"calls": 0, "total_time_ms": 0})
        intent_entry["calls"] += 1
        intent_entry["total_time_ms"] += duration_ms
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


def record_verification(tool: str, verified: bool):
    stats = _load()
    if tool not in stats:
        stats[tool] = {"calls": 0, "successes": 0, "failures": 0, "total_time_ms": 0, "verifications": {"passed": 0, "failed": 0}}
    ver = stats[tool].setdefault("verifications", {"passed": 0, "failed": 0})
    if verified:
        ver["passed"] += 1
    else:
        ver["failed"] += 1
    _save(stats)


def get_avg_duration(tool: str, intent: str = "") -> float:
    stats = _load().get(tool)
    if not stats:
        return 0.0
    if intent:
        intent_data = stats.get("intents", {})
        entry = intent_data.get(intent[:50])
        if entry and entry["calls"] > 0:
            return entry["total_time_ms"] / entry["calls"]
    if stats["calls"] > 0:
        return stats["total_time_ms"] / stats["calls"]
    return 0.0


def get_tool_scores() -> list[dict]:
    stats = _load()
    if not stats:
        return []
    scored = []
    for tool, data in stats.items():
        calls = data.get("calls", 0)
        rate = data["successes"] / calls if calls > 0 else 0
        avg_ms = data["total_time_ms"] / calls if calls > 0 else 0
        ver = data.get("verifications", {})
        ver_rate = ver["passed"] / (ver["passed"] + ver["failed"]) if (ver.get("passed", 0) + ver.get("failed", 0)) > 0 else None
        scored.append({
            "tool": tool,
            "calls": calls,
            "success_rate": rate,
            "avg_duration_ms": avg_ms,
            "verification_rate": ver_rate,
        })
    scored.sort(key=lambda x: (-x["success_rate"], -x["calls"]))
    return scored
