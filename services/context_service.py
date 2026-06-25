import json
from pathlib import Path
from datetime import datetime
from threading import Lock

DATA_DIR = Path(__file__).resolve().parent.parent / "data"
CONTEXT_FILE = DATA_DIR / "session_context.json"
MAX_CONTEXT_TURNS = 50
_context_lock = Lock()


def _ensure_dir():
    DATA_DIR.mkdir(parents=True, exist_ok=True)


def save_turn(user_text: str, iris_text: str, tool_calls: list = None):
    _ensure_dir()
    context = _load_raw()
    turn = {
        "timestamp": datetime.now().isoformat(),
        "user": user_text,
        "iris": iris_text,
        "tools": tool_calls or [],
    }
    with _context_lock:
        context.append(turn)
        if len(context) > MAX_CONTEXT_TURNS:
            context = context[-MAX_CONTEXT_TURNS:]
        with open(CONTEXT_FILE, "w", encoding="utf-8") as f:
            json.dump(context, f, indent=2, ensure_ascii=False)


def _load_raw() -> list:
    if CONTEXT_FILE.exists():
        try:
            return json.loads(CONTEXT_FILE.read_text(encoding="utf-8"))
        except Exception:
            return []
    return []


def get_history() -> list:
    """Returns the full conversation history (list of turn dicts)."""
    return _load_raw()


def get_recent_context(turns: int = 5) -> str:
    context = _load_raw()
    recent = context[-turns:] if len(context) > turns else context
    if not recent:
        return ""
    lines = ["[RECENT CONVERSATION HISTORY]"]
    for t in recent:
        if t.get("user"):
            lines.append(f"User: {t['user']}")
        if t.get("iris"):
            lines.append(f"Iris: {t['iris']}")
    return "\n".join(lines)


def format_context_for_prompt() -> str:
    context = _load_raw()
    if not context:
        return ""
    recent = context[-5:]
    parts = ["[CONVERSATION CONTEXT (recent turns)]"]
    for t in recent:
        user = t.get("user", "")
        iris = t.get("iris", "")
        if user:
            parts.append(f"You said: {user}")
        if iris:
            parts.append(f"I said: {iris}")
    return "\n".join(parts)


def build_ambient_block() -> str:
    parts = []
    try:
        from services.watcher_service import get_active_window, get_latest_clipboard
        win = get_active_window()
        if win:
            parts.append(f"User's active window: {win}")
        clip = get_latest_clipboard()
        if clip:
            parts.append(f"Last clipboard: [{clip['category']}] {clip['text'][:60]}")
    except Exception:
        pass
    try:
        from services.ambient_watcher import get_ambient_context
        ambient = get_ambient_context()
        if ambient:
            parts.append(ambient)
    except Exception:
        pass
    try:
        import psutil
        cpu = psutil.cpu_percent(interval=0)
        mem = psutil.virtual_memory().percent
        if cpu > 80 or mem > 80:
            parts.append(f"System load: CPU {cpu}% | RAM {mem}%")
    except Exception:
        pass
    if not parts:
        return ""
    return "[AMBIENT CONTEXT]\n" + "\n".join(parts)


def clear_context():
    _ensure_dir()
    with open(CONTEXT_FILE, "w", encoding="utf-8") as f:
        json.dump([], f)
