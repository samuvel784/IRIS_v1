import json
import threading
import time
from datetime import datetime
from pathlib import Path

DATA_DIR = Path(__file__).resolve().parent.parent / "data"
SESSION_LOG_PATH = DATA_DIR / "session_log.jsonl"
CONSOLIDATED_PATH = DATA_DIR / "consolidated_memory.json"
SUMMARY_PATH = DATA_DIR / "session_summaries.jsonl"
ACTIVITY_LOG_PATH = DATA_DIR / "activity_timeline.jsonl"
MAX_SESSIONS = 50
LOCK = threading.Lock()

_activity_subscribers = []


# ---------------------------------------------------------------------------
# Episodic Memory – log each session
# ---------------------------------------------------------------------------

def log_session_start() -> str:
    sid = datetime.now().strftime("session_%Y%m%d_%H%M%S")
    entry = {
        "type": "session_start",
        "session_id": sid,
        "timestamp": datetime.now().isoformat(),
    }
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    with LOCK:
        with open(SESSION_LOG_PATH, "a", encoding="utf-8") as f:
            f.write(json.dumps(entry, ensure_ascii=False) + "\n")
    return sid


def log_session_end(session_id: str, summary: str = ""):
    entry = {
        "type": "session_end",
        "session_id": session_id,
        "timestamp": datetime.now().isoformat(),
        "summary": summary[:500],
    }
    with LOCK:
        with open(SESSION_LOG_PATH, "a", encoding="utf-8") as f:
            f.write(json.dumps(entry, ensure_ascii=False) + "\n")


def log_interaction(session_id: str, user_text: str, iris_text: str, tools_used: list[str]):
    entry = {
        "type": "interaction",
        "session_id": session_id,
        "timestamp": datetime.now().isoformat(),
        "user": user_text[:300],
        "iris": iris_text[:300],
        "tools": tools_used,
    }
    with LOCK:
        with open(SESSION_LOG_PATH, "a", encoding="utf-8") as f:
            f.write(json.dumps(entry, ensure_ascii=False) + "\n")


def get_recent_sessions(n: int = 5) -> list[dict]:
    if not SESSION_LOG_PATH.exists():
        return []
    with LOCK:
        lines = SESSION_LOG_PATH.read_text(encoding="utf-8").strip().splitlines()
    summaries = []
    current = None
    for line in reversed(lines[-500:]):
        try:
            entry = json.loads(line)
            if entry.get("type") == "session_end":
                current = entry
            elif entry.get("type") == "session_start" and current:
                current["start"] = entry.get("timestamp", "")
                summaries.append(current)
                current = None
                if len(summaries) >= n:
                    break
        except (json.JSONDecodeError, KeyError):
            continue
    return summaries


# ---------------------------------------------------------------------------
# Memory Consolidation – summarize and prune old memory entries
# ---------------------------------------------------------------------------

def consolidate_memory():
    """Merge small/old memory entries into consolidated summaries."""
    try:
        from memory.memory_manager import load_memory, save_memory
    except ImportError:
        return
    memory = load_memory()
    if not memory:
        return

    consolidated = {}
    if CONSOLIDATED_PATH.exists():
        try:
            consolidated = json.loads(CONSOLIDATED_PATH.read_text(encoding="utf-8"))
        except (json.JSONDecodeError, Exception):
            consolidated = {}

    now = datetime.now()
    today = now.strftime("%Y-%m-%d")

    for category, items in list(memory.items()):
        if not isinstance(items, dict):
            continue
        to_consolidate = []
        for key, entry in list(items.items()):
            if not isinstance(entry, dict):
                continue
            updated = entry.get("updated", "2000-01-01")
            if updated < "2020-01-01":
                del items[key]
                continue
            age_days = (now - datetime.strptime(updated[:10], "%Y-%m-%d")).days
            if age_days > 14 and len(items) > 5:
                to_consolidate.append((key, entry))

        if to_consolidate and category not in consolidated:
            consolidated[category] = []
        for key, entry in to_consolidate:
            consolidated[category].append(f"{key}: {entry.get('value', '')}")
            del items[key]

    if any(v for v in consolidated.values()):
        cat_summaries = {}
        for cat, entries in consolidated.items():
            if entries:
                cat_summaries[cat] = "; ".join(entries[:20])
        if cat_summaries:
            memory.setdefault("notes", {})["consolidated_memory"] = {
                "value": json.dumps(cat_summaries, ensure_ascii=False)[:500],
                "updated": today,
            }

    save_memory(memory)
    with LOCK:
        CONSOLIDATED_PATH.write_text(
            json.dumps(consolidated, indent=2, ensure_ascii=False),
            encoding="utf-8",
        )
    return memory


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------

def get_episodic_context() -> str:
    sessions = get_recent_sessions(3)
    if not sessions:
        return ""
    lines = ["Recent sessions:"]
    for s in sessions:
        summary = s.get("summary", "")
        if summary:
            lines.append(f"- {s.get('session_id', '?')}: {summary[:200]}")
    return "\n".join(lines)


def _activity_event_handler(event_type: str, data):
    if event_type in ("tool.started", "tool.completed", "tool.failed",
                      "task.started", "task.completed", "task.failed",
                      "planner.started", "planner.completed"):
        log_action(event_type, data)


def init_activity_tracking():
    try:
        from services.event_bus import EventType, get_bus
        bus = get_bus()
        for et in (EventType.TOOL_STARTED, EventType.TOOL_COMPLETED, EventType.TOOL_FAILED,
                   EventType.TASK_STARTED, EventType.TASK_COMPLETED, EventType.TASK_FAILED,
                   EventType.PLANNER_STARTED, EventType.PLANNER_COMPLETED):
            bus.subscribe(et, _activity_event_handler)
    except Exception:
        pass


def log_action(action: str, data=None) -> dict:
    entry = {
        "type": action,
        "timestamp": datetime.now().isoformat(),
        "data": data or {},
    }
    with LOCK:
        DATA_DIR.mkdir(parents=True, exist_ok=True)
        with open(ACTIVITY_LOG_PATH, "a", encoding="utf-8") as f:
            f.write(json.dumps(entry, ensure_ascii=False) + "\n")
    return entry


def get_activity_timeline(limit: int = 50) -> list[dict]:
    if not ACTIVITY_LOG_PATH.exists():
        return []
    with LOCK:
        lines = ACTIVITY_LOG_PATH.read_text(encoding="utf-8").strip().splitlines()
    entries = []
    for line in reversed(lines[-limit:]):
        try:
            entries.append(json.loads(line))
        except (json.JSONDecodeError, Exception):
            continue
    return entries


def get_consolidated_context() -> str:
    if not CONSOLIDATED_PATH.exists():
        return ""
    try:
        data = json.loads(CONSOLIDATED_PATH.read_text(encoding="utf-8"))
        if not data:
            return ""
        parts = []
        for cat, entries in data.items():
            if entries:
                parts.append(f"{cat}: {'; '.join(entries[:5])}")
        if parts:
            return "Consolidated knowledge:\n" + "\n".join(parts)
    except (json.JSONDecodeError, Exception):
        pass
    return ""


def search_timeline(query: str = "", tool: str = "", status: str = "", limit: int = 50) -> list[dict]:
    entries = get_activity_timeline(limit=500)
    results = []
    query_lower = query.lower().strip()
    for entry in entries:
        data = entry.get("data", {})
        entry_type = entry.get("type", "")
        if tool and tool not in data.get("name", ""):
            continue
        if status and status not in entry_type:
            continue
        if query_lower:
            match = False
            for val in (entry.get("type", ""), str(data)):
                if query_lower in val.lower():
                    match = True
                    break
            if not match:
                continue
        results.append(entry)
        if len(results) >= limit:
            break
    return results


def get_timeline(limit: int = 50, since: str = "") -> list[dict]:
    entries = get_activity_timeline(limit=limit)
    if since:
        try:
            from datetime import datetime
            since_dt = datetime.fromisoformat(since)
            entries = [e for e in entries if e.get("timestamp", "") >= since]
        except Exception:
            pass
    return entries


def export_timeline(fmt: str = "json") -> str:
    entries = get_activity_timeline(limit=200)
    if fmt == "json":
        return json.dumps(entries, indent=2, ensure_ascii=False)
    elif fmt == "csv":
        lines = ["timestamp,type,tool,status"]
        for e in entries:
            ts = e.get("timestamp", "")
            et = e.get("type", "")
            data = e.get("data", {})
            tool_name = data.get("name", "") if isinstance(data, dict) else ""
            lines.append(f"{ts},{et},{tool_name},")
        return "\n".join(lines)
    lines = [f"[{e.get('timestamp','')[:19]}] {e.get('type','')}: {str(e.get('data',{}))[:120]}"
             for e in entries]
    return "\n".join(lines)
