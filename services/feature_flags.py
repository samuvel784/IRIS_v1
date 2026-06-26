import json
import threading
from datetime import datetime
from pathlib import Path

_FLAGS_PATH = Path(__file__).resolve().parent.parent / "config" / "features.json"
_lock = threading.Lock()
_cache = {}


def _load():
    global _cache
    try:
        raw = json.loads(_FLAGS_PATH.read_text(encoding="utf-8"))
        _cache = raw.get("data", {}) if isinstance(raw, dict) else {}
    except Exception:
        _cache = {}


def _save():
    try:
        now = datetime.now().isoformat()
        data = {
            "version": 1,
            "updated": now,
            "data": _cache,
        }
        _FLAGS_PATH.write_text(json.dumps(data, indent=2), encoding="utf-8")
    except Exception as e:
        print(f"[FeatureFlags] Save error: {e}")


def is_enabled(feature: str) -> bool:
    with _lock:
        if not _cache:
            _load()
        return _cache.get(feature, False)


def set_enabled(feature: str, enabled: bool):
    with _lock:
        if not _cache:
            _load()
        _cache[feature] = enabled
        _save()


def list_features() -> dict:
    with _lock:
        if not _cache:
            _load()
        return dict(_cache)


def reset():
    with _lock:
        _cache = {}
        _load()
