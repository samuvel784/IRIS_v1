import threading
import time
from pathlib import Path

_AMBIENT_INTERVAL = 30
_ring_buffer = []
_ring_lock = threading.Lock()
_ambient_running = False


def _capture_small_screenshot():
    try:
        import mss
        with mss.mss() as sct:
            monitor = sct.monitors[1]
            region = {
                "top": monitor["top"],
                "left": monitor["left"],
                "width": min(640, monitor["width"]),
                "height": min(360, monitor["height"]),
            }
            shot = sct.grab(region)
            import cv2
            import numpy as np
            img = np.array(shot)
            gray = cv2.cvtColor(img, cv2.COLOR_BGRA2GRAY)
            return gray
    except Exception:
        return None


def _ocr_image(img) -> str:
    try:
        import pytesseract
        text = pytesseract.image_to_string(img, config="--psm 6").strip()
        return text[:200]
    except Exception:
        return ""


def _ambient_loop():
    global _ambient_running
    while _ambient_running:
        try:
            gray = _capture_small_screenshot()
            if gray is not None:
                text = _ocr_image(gray)
            else:
                text = ""

            app_title = ""
            try:
                from services.watcher_service import get_active_window
                app_title = get_active_window()
            except Exception:
                pass

            with _ring_lock:
                _ring_buffer.append({
                    "timestamp": time.time(),
                    "ocr_text": text,
                    "app_title": app_title,
                })
                _ring_buffer[:] = _ring_buffer[-3:]

        except Exception:
            pass
        time.sleep(_AMBIENT_INTERVAL)


def get_ambient_context() -> str:
    with _ring_lock:
        if not _ring_buffer:
            return ""
        latest = _ring_buffer[-1]
        parts = []
        if latest.get("app_title"):
            parts.append(f"Active window: {latest['app_title']}")
        if latest.get("ocr_text"):
            parts.append(f"Screen content: {latest['ocr_text'][:100]}")
        return " | ".join(parts)


def start_ambient_watcher():
    global _ambient_running
    if _ambient_running:
        return
    _ambient_running = True
    t = threading.Thread(target=_ambient_loop, daemon=True, name="AmbientWatcher")
    t.start()


def stop_ambient_watcher():
    global _ambient_running
    _ambient_running = False
