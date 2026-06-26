import json
import time
from dataclasses import dataclass, field, replace
from pathlib import Path
from datetime import datetime
from threading import Lock

from services.event_bus import EventType, get_bus as _get_event_bus

DATA_DIR = Path(__file__).resolve().parent.parent / "data"
CONTEXT_FILE = DATA_DIR / "session_context.json"
MAX_CONTEXT_TURNS = 50
_context_lock = Lock()

# Track whether session_manager should be used instead of flat file
_use_session_mgr = False


def set_use_session_mgr(val: bool):
    global _use_session_mgr
    _use_session_mgr = val


def _ensure_dir():
    DATA_DIR.mkdir(parents=True, exist_ok=True)


def save_turn(user_text: str, iris_text: str, tool_calls: list = None):
    if _use_session_mgr:
        from services.session_manager import append_turn
        append_turn(user_text, iris_text, tool_calls)
        return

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
    if _use_session_mgr:
        from services.session_manager import current_date, load_day
        date_str = current_date()
        if date_str:
            sessions = load_day(date_str)
            turns = []
            for s in sessions:
                turns.extend(s.get("turns", []))
            return turns[-MAX_CONTEXT_TURNS:]
        return []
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


@dataclass
class WorldState:
    active_window: str = ""
    clipboard: str = ""
    clipboard_category: str = ""
    battery_percent: float = 0.0
    battery_charging: bool = False
    running_apps: list = field(default_factory=list)
    wifi_ssid: str = ""
    cpu_percent: float = 0.0
    mem_percent: float = 0.0
    timestamp: float = 0.0

    def format_for_prompt(self) -> str:
        parts = []
        if self.active_window:
            parts.append(f"User's active window: {self.active_window}")
        if self.clipboard:
            text = self.clipboard[:80]
            parts.append(f"Clipboard [{self.clipboard_category}]: {text}")
        if self.battery_percent > 0:
            bolt = "⚡" if self.battery_charging else ""
            parts.append(f"Battery: {self.battery_percent}%{bolt}")
        if self.cpu_percent > 0:
            parts.append(f"CPU: {self.cpu_percent}%")
        if self.mem_percent > 0:
            parts.append(f"RAM: {self.mem_percent}%")
        if self.running_apps:
            parts.append(f"Running: {', '.join(self.running_apps[:8])}")
        if self.wifi_ssid:
            parts.append(f"WiFi: {self.wifi_ssid}")
        if not parts:
            return ""
        return "[WORLD STATE]\n" + "\n".join(parts)

_world_state_cache = {"data": None, "ts": 0.0}
_WORLD_STATE_TTL = 2.0


def get_world_state() -> WorldState:
    now = time.time()
    cached = _world_state_cache["data"]
    if cached and (now - _world_state_cache["ts"]) < _WORLD_STATE_TTL:
        return replace(cached, timestamp=now)

    ws = WorldState(timestamp=now)
    try:
        from services.watcher_service import get_active_window, get_latest_clipboard
        win = get_active_window()
        if win:
            ws.active_window = win
        clip = get_latest_clipboard()
        if clip:
            ws.clipboard = clip.get("text", "")
            ws.clipboard_category = clip.get("category", "text")
    except Exception:
        pass
    try:
        from services.ambient_watcher import get_ambient_context
        ambient = get_ambient_context()
        if ambient:
            ws.wifi_ssid = ambient.get("wifi_ssid", ws.wifi_ssid)
    except Exception:
        pass
    try:
        import psutil
        ws.cpu_percent = psutil.cpu_percent(interval=0)
        ws.mem_percent = psutil.virtual_memory().percent
        batt = psutil.sensors_battery()
        if batt:
            ws.battery_percent = batt.percent
            ws.battery_charging = batt.power_plugged
    except Exception:
        pass
    try:
        import subprocess, re
        out = subprocess.check_output(
            "powershell -Command \"Get-Process | Where-Object {$_.MainWindowTitle -ne ''} | Select-Object -ExpandProperty ProcessName -First 15\"",
            shell=True, timeout=3, text=True
        )
        apps = [p.strip() for p in out.strip().splitlines() if p.strip()]
        if apps:
            ws.running_apps = apps
    except Exception:
        pass

    _world_state_cache["data"] = ws
    _world_state_cache["ts"] = now
    try:
        _get_event_bus().publish(EventType.WORLD_UPDATED, {
            "timestamp": now, "cpu": ws.cpu_percent, "mem": ws.mem_percent,
            "battery": ws.battery_percent, "window": ws.active_window,
        })
    except Exception:
        pass
    return ws


def clear_context():
    _ensure_dir()
    with open(CONTEXT_FILE, "w", encoding="utf-8") as f:
        json.dump([], f)
