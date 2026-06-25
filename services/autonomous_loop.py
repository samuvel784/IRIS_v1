import threading
import time

_AUTONOMOUS_INTERVAL = 30
_autonomous_running = False


def _autonomous_loop(ui_ref, write_log_fn):
    from services.proactive_engine import get_proactive_suggestion
    while _autonomous_running:
        time.sleep(_AUTONOMOUS_INTERVAL)
        try:
            suggestion = get_proactive_suggestion()
            if suggestion:
                write_log_fn(f"IRIS: {suggestion}")
        except Exception:
            pass


def start_autonomous_loop(ui_ref, write_log_fn):
    global _autonomous_running
    if _autonomous_running:
        return
    _autonomous_running = True
    t = threading.Thread(
        target=_autonomous_loop,
        args=(ui_ref, write_log_fn),
        daemon=True,
        name="AutonomousLoop",
    )
    t.start()


def stop_autonomous_loop():
    global _autonomous_running
    _autonomous_running = False
