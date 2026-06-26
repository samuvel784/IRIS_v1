import json
import threading
import time
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from pathlib import Path

from services.event_bus import EventType, get_bus as _get_bus

DATA_DIR = Path(__file__).resolve().parent.parent / "data"
RULES_PATH = DATA_DIR / "suggestion_rules.json"
HISTORY_PATH = DATA_DIR / "suggestion_history.json"

_MIN_COOLDOWN = 30
_DEFAULT_COOLDOWN = 120

_state = {
    "running": False,
    "thread": None,
    "stop": threading.Event(),
    "rules": [],
    "history": {},
    "sub_ids": [],
}


@dataclass
class SuggestionRule:
    trigger_type: str = "world"
    condition_fn: callable = lambda ws: False
    title: str = "IRIS"
    message: str = ""
    base_confidence: float = 0.6
    cooldown: float = _DEFAULT_COOLDOWN
    accept_count: int = 0
    reject_count: int = 0
    last_suggested: float = 0.0
    enabled: bool = True

    @property
    def acceptance_rate(self) -> float:
        total = self.accept_count + self.reject_count
        return self.accept_count / total if total > 0 else 1.0

    @property
    def effective_confidence(self) -> float:
        return self.base_confidence * (0.5 + 0.5 * self.acceptance_rate)


_rules_registry: list[SuggestionRule] = []


def _load_history() -> dict:
    if HISTORY_PATH.exists():
        try:
            return json.loads(HISTORY_PATH.read_text(encoding="utf-8"))
        except Exception:
            return {}
    return {}


def _save_history(history: dict):
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    HISTORY_PATH.write_text(json.dumps(history, indent=2), encoding="utf-8")


def _load_rules() -> list[dict]:
    if RULES_PATH.exists():
        try:
            data = json.loads(RULES_PATH.read_text(encoding="utf-8"))
            if isinstance(data, dict) and "data" in data:
                return data["data"]
            if isinstance(data, list):
                return data
        except Exception:
            pass
    return []


def _save_rules(rules: list[dict]):
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    payload = {
        "version": 1,
        "created": str(datetime.now().isoformat()),
        "updated": str(datetime.now().isoformat()),
        "data": rules,
    }
    RULES_PATH.write_text(json.dumps(payload, indent=2), encoding="utf-8")


def register_rule(rule: SuggestionRule):
    _rules_registry.append(rule)


def _world_handler(event_type: str, data: dict):
    if not _state["running"]:
        return
    try:
        from services.context_service import get_world_state
        ws = get_world_state()
        history = _load_history()
        now = time.time()

        for rule in _rules_registry:
            if not rule.enabled:
                continue
            if now - rule.last_suggested < rule.cooldown:
                continue
            if not rule.condition_fn(ws):
                continue
            if rule.effective_confidence < 0.4:
                continue

            rule_key = rule.title + rule.message[:40]
            hist = history.get(rule_key, {"accept": 0, "reject": 0})
            rule.accept_count = hist.get("accept", 0)
            rule.reject_count = hist.get("reject", 0)
            if rule.effective_confidence < 0.4:
                continue

            rule.last_suggested = now
            bus = _get_bus()
            if bus:
                bus.publish(EventType.NOTIFICATION, {
                    "title": rule.title,
                    "message": rule.message[:120],
                    "suggestion": True,
                    "rule_key": rule_key,
                })
    except Exception:
        pass


def record_feedback(rule_key: str, accepted: bool):
    history = _load_history()
    entry = history.setdefault(rule_key, {"accept": 0, "reject": 0})
    if accepted:
        entry["accept"] += 1
    else:
        entry["reject"] += 1
    _save_history(history)

    for rule in _rules_registry:
        key = rule.title + rule.message[:40]
        if key == rule_key:
            if accepted:
                rule.accept_count += 1
            else:
                rule.reject_count += 1
            break


def _build_default_rules():
    from services.context_service import WorldState

    register_rule(SuggestionRule(
        title="Clipboard URL",
        message="I notice you have a URL copied. Would you like me to open it?",
        base_confidence=0.8,
        cooldown=60,
        condition_fn=lambda ws: bool(ws.clipboard.startswith("http")) if hasattr(ws, "clipboard") else False,
    ))

    register_rule(SuggestionRule(
        title="Large Download",
        message="A large file was recently downloaded. Should I organize your Downloads folder?",
        base_confidence=0.7,
        cooldown=300,
        condition_fn=lambda ws: False,
    ))

    register_rule(SuggestionRule(
        title="Battery Low",
        message="Your battery is getting low. Should I enable power saver?",
        base_confidence=0.6,
        cooldown=600,
        condition_fn=lambda ws: ws.battery_percent < 20 and not ws.battery_charging if hasattr(ws, "battery_percent") else False,
    ))

    register_rule(SuggestionRule(
        title="High Load",
        message="System resources are high. Want me to close unused apps?",
        base_confidence=0.5,
        cooldown=300,
        condition_fn=lambda ws: ws.cpu_percent > 80 or ws.mem_percent > 80 if hasattr(ws, "cpu_percent") else False,
    ))


def start():
    if _state["running"]:
        return
    _state["running"] = True
    _state["stop"].clear()

    _build_default_rules()

    bus = _get_bus()
    if bus:
        sid = bus.subscribe(EventType.WORLD_UPDATED, _world_handler)
        _state["sub_ids"].append(sid)

    _state["thread"] = threading.Thread(
        target=_loop, daemon=True, name="SuggestionEngine"
    )
    _state["thread"].start()


def stop():
    _state["running"] = False
    _state["stop"].set()
    bus = _get_bus()
    if bus:
        for sid in _state["sub_ids"]:
            try:
                bus.unsubscribe(sid)
            except Exception:
                pass
    _state["sub_ids"].clear()
    if _state["thread"] and _state["thread"].is_alive():
        _state["thread"].join(timeout=3)


def _loop():
    while not _state["stop"].is_set():
        _state["stop"].wait(30)
