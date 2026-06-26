import threading
import time
from collections import deque
from dataclasses import dataclass, field

from services.event_bus import EventType, get_bus as _get_bus

_SAMPLE_WINDOW = 60
_REPORT_INTERVAL = 5.0

_latency_samples = deque(maxlen=100)


@dataclass
class HealthSnapshot:
    cpu_percent: float = 0.0
    mem_percent: float = 0.0
    thread_count: int = 0
    queue_size: int = 0
    avg_latency_ms: float = 0.0
    rate_limit_remaining: int = 60
    load_level: str = "low"
    timestamp: float = 0.0


_state = {
    "running": False,
    "thread": None,
    "stop": threading.Event(),
    "last": HealthSnapshot(),
    "queue_fn": lambda: 0,
}


def _get_load(cpu: float, mem: float, queue: int, latency: float) -> str:
    if cpu > 80 or mem > 80 or queue > 5 or latency > 5000:
        return "high"
    if cpu > 50 or mem > 60 or queue > 2 or latency > 2000:
        return "medium"
    return "low"


def _collect() -> HealthSnapshot:
    snap = HealthSnapshot(timestamp=time.time())

    try:
        import psutil
        snap.cpu_percent = psutil.cpu_percent(interval=0)
        snap.mem_percent = psutil.virtual_memory().percent
        snap.thread_count = threading.active_count()
    except Exception:
        pass

    snap.queue_size = _state["queue_fn"]()

    if _latency_samples:
        snap.avg_latency_ms = sum(_latency_samples) / len(_latency_samples)

    snap.rate_limit_remaining = max(0, 60 - len(list(
        t for t in _latency_samples if t > time.time() - 60
    )))

    snap.load_level = _get_load(
        snap.cpu_percent, snap.mem_percent,
        snap.queue_size, snap.avg_latency_ms,
    )

    return snap


def _loop():
    while not _state["stop"].is_set():
        snap = _collect()
        _state["last"] = snap
        try:
            bus = _get_bus()
            if bus:
                bus.publish(EventType.SYSTEM_METRIC, {
                    "message": (
                        f"CPU:{snap.cpu_percent:.0f}% MEM:{snap.mem_percent:.0f}% "
                        f"QUEUE:{snap.queue_size} LAT:{snap.avg_latency_ms:.0f}ms "
                        f"LOAD:{snap.load_level}"
                    ),
                    "load_level": snap.load_level,
                    "cpu": snap.cpu_percent,
                    "mem": snap.mem_percent,
                    "queue": snap.queue_size,
                    "latency": snap.avg_latency_ms,
                })
        except Exception:
            pass
        _state["stop"].wait(_REPORT_INTERVAL)


def record_latency(duration_ms: float):
    _latency_samples.append(duration_ms)


def get_snapshot() -> HealthSnapshot:
    return _state["last"]


def get_load_level() -> str:
    return _state["last"].load_level


def start():
    if _state["running"]:
        return
    _state["running"] = True
    _state["stop"].clear()
    _state["thread"] = threading.Thread(
        target=_loop, daemon=True, name="SystemHealth"
    )
    _state["thread"].start()


def stop():
    _state["running"] = False
    _state["stop"].set()
    if _state["thread"] and _state["thread"].is_alive():
        _state["thread"].join(timeout=3)


def set_queue_size_fn(fn):
    _state["queue_fn"] = fn
