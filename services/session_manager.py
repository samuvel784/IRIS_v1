import json
import threading
from pathlib import Path
from datetime import datetime

SESSIONS_DIR = Path(__file__).resolve().parent.parent / "data" / "sessions"
INDEX_PATH = SESSIONS_DIR / "index.json"
_lock = threading.Lock()

_current_session_id = ""
_current_date = ""


def _today() -> str:
    return datetime.now().strftime("%Y-%m-%d")


def _ensure_dir():
    SESSIONS_DIR.mkdir(parents=True, exist_ok=True)


def _daily_path(date_str: str = None) -> Path:
    return SESSIONS_DIR / f"{date_str or _today()}.json"


def _load_index() -> dict:
    _ensure_dir()
    if INDEX_PATH.exists():
        try:
            return json.loads(INDEX_PATH.read_text(encoding="utf-8"))
        except Exception:
            return {}
    return {}


def _save_index(idx: dict):
    _ensure_dir()
    with _lock:
        INDEX_PATH.write_text(json.dumps(idx, indent=2), encoding="utf-8")


def _load_daily(date_str: str = None) -> list:
    path = _daily_path(date_str or _today())
    if path.exists():
        try:
            return json.loads(path.read_text(encoding="utf-8"))
        except Exception:
            return []
    return []


def _save_daily(sessions: list, date_str: str = None):
    path = _daily_path(date_str or _today())
    with _lock:
        path.write_text(json.dumps(sessions, indent=2, ensure_ascii=False), encoding="utf-8")


def create_session() -> str:
    global _current_session_id, _current_date
    _ensure_dir()
    sid = datetime.now().strftime("session_%Y%m%d_%H%M%S")
    _current_session_id = sid
    _current_date = _today()

    sessions = _load_daily(_current_date)
    sessions.append({
        "session_id": sid,
        "start": datetime.now().isoformat(),
        "end": "",
        "turns": [],
    })
    _save_daily(sessions, _current_date)

    idx = _load_index()
    idx[_current_date] = idx.get(_current_date, 0) + 1
    _save_index(idx)

    return sid


def append_turn(user_text: str, iris_text: str, tools: list = None):
    if not _current_session_id or not _current_date:
        return
    sessions = _load_daily(_current_date)
    for s in sessions:
        if s["session_id"] == _current_session_id:
            turns = s["turns"]
            if turns and turns[-1].get("user") == user_text and not turns[-1].get("iris"):
                turns[-1]["iris"] = iris_text
                turns[-1]["tools"] = tools or []
            else:
                turns.append({
                    "timestamp": datetime.now().isoformat(),
                    "user": user_text,
                    "iris": iris_text,
                    "tools": tools or [],
                })
            break
    _save_daily(sessions, _current_date)

    idx = _load_index()
    day_count = sum(len(s["turns"]) for s in sessions)
    idx[_current_date] = day_count
    _save_index(idx)


def end_session(summary: str = ""):
    global _current_session_id, _current_date
    if not _current_session_id or not _current_date:
        return
    sessions = _load_daily(_current_date)
    for s in sessions:
        if s["session_id"] == _current_session_id:
            s["end"] = datetime.now().isoformat()
            s["summary"] = summary[:300]
            break
    _save_daily(sessions, _current_date)


def list_days() -> list:
    idx = _load_index()
    return sorted(idx.items(), key=lambda x: x[0], reverse=True)


def load_day(date_str: str) -> list:
    return _load_daily(date_str)


def current_session_id() -> str:
    return _current_session_id


def current_date() -> str:
    return _current_date
