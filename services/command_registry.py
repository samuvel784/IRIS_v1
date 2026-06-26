import re
import logging
from datetime import datetime

logger = logging.getLogger(__name__)

_registry = []
_handler_map = {}


def register(pattern: str, handler: callable, description: str = ""):
    compiled = re.compile(pattern, re.IGNORECASE)
    _registry.append((compiled, handler, description))


def resolve(text: str) -> tuple:
    cleaned = text.strip().lower()
    for compiled, handler, desc in _registry:
        m = compiled.search(cleaned)
        if m:
            try:
                result = handler(text, m)
                return (True, result, desc)
            except Exception as e:
                logger.error("Command handler error: %s", e)
                return (False, str(e), desc)
    return (False, None, None)


def list_commands() -> list:
    return [(p.pattern, d) for p, _, d in _registry]


def match_intent(name: str) -> bool:
    cleaned = name.strip().lower()
    for compiled, handler, desc in _registry:
        if compiled.search(cleaned):
            return True
    return False


def _handle_time(text, m):
    now = datetime.now()
    return now.strftime("It's %I:%M %p on %A, %B %d, %Y.")


def _handle_date(text, m):
    now = datetime.now()
    return now.strftime("Today is %A, %B %d, %Y.")


def _handle_volume_up(text, m):
    try:
        from actions.computer_settings import computer_settings
        computer_settings({"action": "volume_up"})
        return "Volume increased."
    except Exception as e:
        return f"Could not adjust volume: {e}"


def _handle_volume_down(text, m):
    try:
        from actions.computer_settings import computer_settings
        computer_settings({"action": "volume_down"})
        return "Volume decreased."
    except Exception as e:
        return f"Could not adjust volume: {e}"


def _handle_mute(text, m):
    try:
        from actions.computer_settings import computer_settings
        computer_settings({"action": "mute"})
        return "Muted."
    except Exception as e:
        return f"Could not mute: {e}"


def _handle_screenshot(text, m):
    try:
        from actions.computer_control import computer_control
        computer_control({"action": "screenshot"})
        return "Screenshot taken."
    except Exception as e:
        return f"Could not screenshot: {e}"


def _handle_battery(text, m):
    try:
        import psutil
        batt = psutil.sensors_battery()
        if batt:
            status = "charging" if batt.power_plugged else "on battery"
            return f"Battery is at {batt.percent}% ({status})."
        return "No battery detected."
    except Exception as e:
        return f"Could not read battery: {e}"


def _handle_lock(text, m):
    try:
        from actions.computer_settings import computer_settings
        computer_settings({"action": "lock"})
        return "Computer locked."
    except Exception as e:
        return f"Could not lock: {e}"


def _handle_shutdown(text, m):
    try:
        from actions.computer_settings import computer_settings
        computer_settings({"action": "shutdown"})
        return "Shutting down."
    except Exception as e:
        return f"Could not shutdown: {e}"


def _handle_system_status(text, m):
    try:
        from services.system_health import get_snapshot
        snap = get_snapshot()
        return (
            f"CPU: {snap.cpu_percent:.0f}%, "
            f"Memory: {snap.mem_percent:.0f}%, "
            f"Queue: {snap.queue_size} tasks, "
            f"Latency: {snap.avg_latency_ms:.0f}ms, "
            f"Load: {snap.load_level}."
        )
    except Exception as e:
        return f"Could not read system status: {e}"


register(r"\b(?:what|tell|the)\s*(?:time|clock|hour)\b", _handle_time, "Tell current time")
register(r"\b(?:what|today's|current)\s*date\b", _handle_date, "Tell current date")
register(r"volume\s+(up|increase)", _handle_volume_up, "Increase volume")
register(r"volume\s+(down|decrease)", _handle_volume_down, "Decrease volume")
register(r"(mute|unmute)", _handle_mute, "Mute/unmute")
register(r"(screenshot|grab\s*screen|print\s*screen)", _handle_screenshot, "Take screenshot")
register(r"(battery|power)\s*(level|status|percentage|info)?", _handle_battery, "Check battery")
register(r"(lock|secure)\s*(computer|pc|screen|system)?", _handle_lock, "Lock computer")
register(r"(shutdown|shut\s*down|power\s*off)\s*(computer|pc|system)?", _handle_shutdown, "Shutdown computer")
register(r"(system\s*status|how.*system|health|status|performance)", _handle_system_status, "Check system status")
