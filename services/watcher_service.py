import threading
import time

_clipboard_last = ""
_on_clipboard = None
_on_idle = None
_idle_seconds = 0
_last_activity = 0
_watchers_running = False

# Active window tracker
_last_window = ""
_window_lock = threading.Lock()

# Clipboard history
_CLIPBOARD_HISTORY = []
_MAX_CLIP_HISTORY = 50
_INTERESTING_PATTERNS = {
    "URL": ("Interesting link", lambda t: t.startswith("http")),
    "FILE_PATH": ("File path", lambda t: True),
    "CODE": ("Code snippet", lambda t: len(t) > 30),
}
_on_clipboard_intel = None


def set_clipboard_callback(callback):
    global _on_clipboard
    _on_clipboard = callback


def set_clipboard_intel_callback(callback):
    global _on_clipboard_intel
    _on_clipboard_intel = callback


def set_idle_callback(callback, idle_seconds=120):
    global _on_idle, _idle_seconds
    _on_idle = callback
    _idle_seconds = idle_seconds


def _clipboard_category(text: str) -> str:
    if not text:
        return "TEXT"
    if text.startswith("http://") or text.startswith("https://"):
        return "URL"
    import re
    if re.match(r"^[A-Za-z]:\\", text):
        return "FILE_PATH"
    if any(text.endswith(ext) for ext in [".py",".js",".ts",".html",".css",".rs",".go",".java",".cpp",".h"]):
        return "CODE"
    return "TEXT"


def _clipboard_watcher():
    global _clipboard_last
    try:
        import pyperclip
    except ImportError:
        return
    while _watchers_running:
        try:
            current = pyperclip.paste()
            if current and current != _clipboard_last and len(current) > 20:
                _clipboard_last = current
                _CLIPBOARD_HISTORY.insert(0, {
                    "text": current[:100],
                    "category": _clipboard_category(current),
                    "timestamp": time.time(),
                })
                _CLIPBOARD_HISTORY[:] = _CLIPBOARD_HISTORY[:_MAX_CLIP_HISTORY]
                if _on_clipboard:
                    try:
                        _on_clipboard(current)
                    except Exception as e:
                        print(f"[Watcher] clipboard callback error: {e}")
                if _on_clipboard_intel:
                    cat = _clipboard_category(current)
                    pattern = _INTERESTING_PATTERNS.get(cat)
                    if pattern and pattern[1](current):
                        try:
                            _on_clipboard_intel(cat, current[:200])
                        except Exception:
                            pass
        except Exception:
            pass
        time.sleep(2)


def _idle_watcher():
    global _last_activity
    try:
        import psutil
    except ImportError:
        return
    notified = False
    while _watchers_running:
        try:
            try:
                import ctypes
                from ctypes import wintypes
                user32 = ctypes.windll.user32
                class LASTINPUTINFO(ctypes.Structure):
                    _fields_ = [("cbSize", wintypes.UINT), ("dwTime", wintypes.DWORD)]
                lii = LASTINPUTINFO()
                lii.cbSize = ctypes.sizeof(LASTINPUTINFO)
                if user32.GetLastInputInfo(ctypes.byref(lii)):
                    idle_ms = ctypes.windll.kernel32.GetTickCount() - lii.dwTime
                    idle_sec = idle_ms // 1000
                else:
                    idle_sec = 0
            except Exception:
                idle_sec = 0

            if idle_sec >= _idle_seconds and _on_idle and not notified:
                notified = True
                try:
                    _on_idle(idle_sec)
                except Exception as e:
                    print(f"[Watcher] idle callback error: {e}")
            elif idle_sec < 5:
                notified = False
        except Exception:
            pass
        time.sleep(30)


def _get_active_window_title() -> str:
    try:
        import ctypes
        buf = ctypes.create_unicode_buffer(512)
        ctypes.windll.user32.GetWindowTextW(
            ctypes.windll.user32.GetForegroundWindow(), buf, 512
        )
        return buf.value
    except Exception:
        return ""


def _window_tracker_loop():
    global _last_window
    while _watchers_running:
        try:
            title = _get_active_window_title()
            if title and title != _last_window:
                with _window_lock:
                    _last_window = title
                try:
                    from services.automation_rules import fire_event
                    fire_event("window_change", {"title": title})
                except Exception:
                    pass
        except Exception:
            pass
        time.sleep(2)


def get_active_window() -> str:
    with _window_lock:
        return _last_window


def get_clipboard_intelligence() -> dict:
    recent = _CLIPBOARD_HISTORY[:10]
    cats = {}
    for entry in recent:
        cat = entry.get("category", "TEXT")
        cats[cat] = cats.get(cat, 0) + 1
    urls = [e["text"] for e in recent if e["category"] == "URL"]
    files = [e["text"] for e in recent if e["category"] == "FILE_PATH"]
    return {
        "categories": cats,
        "total_copies": len(recent),
        "recent_urls": urls[:3],
        "recent_files": files[:3],
    }


def get_latest_clipboard() -> dict | None:
    if _CLIPBOARD_HISTORY:
        return _CLIPBOARD_HISTORY[0]
    return None


def get_clipboard_history(n: int = 5) -> list[dict]:
    return _CLIPBOARD_HISTORY[:n]


def start_watchers():
    global _watchers_running, _clipboard_last
    if _watchers_running:
        return
    _watchers_running = True
    try:
        import pyperclip
        _clipboard_last = pyperclip.paste() or ""
    except Exception:
        pass
    t1 = threading.Thread(target=_clipboard_watcher, daemon=True, name="ClipWatcher")
    t1.start()
    t2 = threading.Thread(target=_idle_watcher, daemon=True, name="IdleWatcher")
    t2.start()
    t3 = threading.Thread(target=_window_tracker_loop, daemon=True, name="WindowTracker")
    t3.start()


def stop_watchers():
    global _watchers_running
    _watchers_running = False
