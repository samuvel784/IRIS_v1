import time
import os
from pathlib import Path

_CONFIDENCE_THRESHOLD = 0.8
_last_suggestion_time = 0
_MIN_INTERVAL = 60


def _check_conditions() -> list[dict]:
    suggestions = []
    try:
        import psutil
        cpu = psutil.cpu_percent(interval=0)
        mem = psutil.virtual_memory().percent
        if cpu > 90 and mem > 85:
            suggestions.append({
                "text": "Boss, system resources are critically high. Shall I terminate resource-heavy processes?",
                "confidence": 0.9,
            })
    except Exception:
        pass

    try:
        dl = os.path.expanduser("~/Downloads")
        if os.path.isdir(dl):
            count = len([f for f in os.listdir(dl) if os.path.isfile(os.path.join(dl, f))])
            if count > 100:
                suggestions.append({
                    "text": f"Boss, your Downloads folder has {count} files. Shall I organize it by type?",
                    "confidence": 0.85,
                })
    except Exception:
        pass

    try:
        desktop = os.path.expanduser("~/Desktop")
        if os.path.isdir(desktop):
            dcount = len([f for f in os.listdir(desktop) if os.path.isfile(os.path.join(desktop, f))])
            if dcount > 50:
                suggestions.append({
                    "text": f"Boss, your Desktop has {dcount} files. Shall I clean it up?",
                    "confidence": 0.8,
                })
    except Exception:
        pass

    return suggestions


def get_proactive_suggestion() -> str | None:
    global _last_suggestion_time
    now = time.time()
    if now - _last_suggestion_time < _MIN_INTERVAL:
        return None

    suggestions = _check_conditions()
    for s in suggestions:
        if s["confidence"] >= _CONFIDENCE_THRESHOLD:
            _last_suggestion_time = now
            return s["text"]
    return None
