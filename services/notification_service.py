import threading
import queue


_notify_queue = queue.Queue()
_worker_started = False
_notify_handler = None

_toaster = None


def set_notify_handler(handler):
    global _notify_handler
    _notify_handler = handler


def _worker():
    global _toaster
    while True:
        title, message, duration = _notify_queue.get()
        try:
            if _notify_handler:
                _notify_handler(title, message, duration)
            try:
                from services.remote_api import broadcast
                broadcast({"type": "notification", "title": title, "message": message, "duration": duration})
            except Exception:
                pass
            if not _notify_handler:
                if _toaster is None:
                    from win10toast import ToastNotifier
                    _toaster = ToastNotifier()
                _toaster.show_toast(title, message, duration=duration, threaded=False)
        except Exception:
            try:
                import subprocess
                subprocess.run(["msg", "*", "/TIME:10", f"{title}: {message}"], timeout=5)
            except Exception:
                pass
        _notify_queue.task_done()


def notify(title: str, message: str, duration: int = 8):
    global _worker_started
    if not _worker_started:
        _worker_started = True
        t = threading.Thread(target=_worker, daemon=True, name="NotifyWorker")
        t.start()
    _notify_queue.put((title, message, duration))
