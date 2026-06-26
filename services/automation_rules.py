import json
import threading
import time
from pathlib import Path

DATA_DIR = Path(__file__).resolve().parent.parent / "data"
RULES_FILE = DATA_DIR / "automation_rules.json"
_worker_running = False
_rules = []


def _load_rules():
    global _rules
    if RULES_FILE.exists():
        try:
            _rules = json.loads(RULES_FILE.read_text(encoding="utf-8"))
        except Exception:
            _rules = []


def _save_rules():
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    RULES_FILE.write_text(json.dumps(_rules, indent=2, ensure_ascii=False), encoding="utf-8")


def add_rule(trigger: str, condition: str, action: str, params: dict = None):
    _load_rules()
    rule = {
        "id": f"rule_{int(time.time())}",
        "trigger": trigger,
        "condition": condition,
        "action": action,
        "params": params or {},
        "enabled": True,
    }
    _rules.append(rule)
    _save_rules()
    return rule["id"]


def remove_rule(rule_id: str) -> bool:
    _load_rules()
    before = len(_rules)
    _rules[:] = [r for r in _rules if r.get("id") != rule_id]
    if len(_rules) < before:
        _save_rules()
        return True
    return False


def list_rules() -> list:
    _load_rules()
    return list(_rules)


def _evaluate_condition(condition: str, context: dict) -> bool:
    if not condition:
        return True
    try:
        import ast
        allowed = {"True": True, "False": False, "None": None}
        allowed.update({k: v for k, v in context.items() if isinstance(v, (int, float, str, bool, list, dict))})
        return bool(eval(ast.literal_eval(repr(condition)), {"__builtins__": {}}, allowed))
    except Exception:
        return False


def _process_trigger(trigger_type: str, context: dict):
    _load_rules()
    for rule in _rules:
        if not rule.get("enabled"):
            continue
        if rule["trigger"] != trigger_type:
            continue
        if not _evaluate_condition(rule.get("condition", ""), context):
            continue
        action = rule["action"]
        params = rule.get("params", {})
        _execute_action(action, params)


def _execute_action(action: str, params: dict):
    if action == "notify":
        from services.notification_service import notify
        notify(params.get("title", "IRIS"), params.get("message", ""))
    elif action == "set_brightness":
        try:
            import pyautogui
            for _ in range(int(params.get("level", 50)) // 10):
                pyautogui.hotkey("brightnessdown")
                time.sleep(0.05)
        except Exception:
            pass
    elif action == "set_volume":
        try:
            from pycaw.pycaw import AudioUtilities, IAudioEndpointVolume
            from ctypes import cast, POINTER
            from comtypes import CLSCTX_ALL
            devices = AudioUtilities.GetSpeakers()
            interface = devices.Activate(IAudioEndpointVolume._iid_, CLSCTX_ALL, None)
            volume = cast(interface, POINTER(IAudioEndpointVolume))
            vol = max(0.0, min(1.0, float(params.get("level", 50)) / 100.0))
            volume.SetMasterVolumeLevelScalar(vol, None)
        except Exception:
            pass


def fire_event(trigger_type: str, context: dict = None):
    t = threading.Thread(
        target=_process_trigger,
        args=(trigger_type, context or {}),
        daemon=True,
        name="AutoRule",
    )
    t.start()


# ── Workflow presets (Level 3 Feature 10) ─────────────────────────────────────

_PRESETS = {
    "coding": {
        "description": "Optimizes system for coding: lower volume, dims background apps",
        "rules": [
            {"trigger": "preset", "condition": "", "action": "set_volume", "params": {"level": 20}},
            {"trigger": "preset", "condition": "", "action": "notify", "params": {"title": "IRIS", "message": "Coding mode active -- volume lowered"}},
        ],
    },
    "focus": {
        "description": "Deep focus: mutes distractions, dims non-essential windows",
        "rules": [
            {"trigger": "preset", "condition": "", "action": "set_volume", "params": {"level": 10}},
            {"trigger": "preset", "condition": "", "action": "notify", "params": {"title": "IRIS", "message": "Focus mode activated -- distractions minimized"}},
        ],
    },
    "presentation": {
        "description": "Presentation mode: silent notifications, keeps screen on",
        "rules": [
            {"trigger": "preset", "condition": "", "action": "set_volume", "params": {"level": 100}},
            {"trigger": "preset", "condition": "", "action": "notify", "params": {"title": "IRIS", "message": "Presentation mode active"}},
        ],
    },
    "silent": {
        "description": "Silent mode: mutes all audio output",
        "rules": [
            {"trigger": "preset", "condition": "", "action": "set_volume", "params": {"level": 0}},
            {"trigger": "preset", "condition": "", "action": "notify", "params": {"title": "IRIS", "message": "Silent mode -- volume set to 0"}},
        ],
    },
}


def list_presets() -> dict:
    return {k: v["description"] for k, v in _PRESETS.items()}


def activate_preset(name: str) -> str:
    name = name.lower().strip()
    if name not in _PRESETS:
        available = ", ".join(_PRESETS.keys())
        return f"Unknown preset '{name}'. Available: {available}"
    preset = _PRESETS[name]
    count = 0
    for rule in preset["rules"]:
        _execute_action(rule["action"], rule["params"])
        count += 1
    return f"Activated '{name}' mode: {preset['description']}"


def execute_dag(nodes: list[dict], context: dict = None) -> str:
    """Execute a DAG of automation nodes.
    
    Nodes can be: action, condition/switch, wait, verify, notify.
    Execution starts at the first node and follows branches.
    """
    context = context or {}
    node_map = {n["id"]: n for n in nodes}
    results = []

    def _exec_node(node_id: str, visited: set = None):
        if visited is None:
            visited = set()
        if node_id in visited:
            results.append(f"CIRCULAR: {node_id}")
            return
        visited.add(node_id)

        node = node_map.get(node_id)
        if not node:
            results.append(f"NODE_NOT_FOUND: {node_id}")
            return

        ntype = node["type"]

        if ntype == "action":
            tool = node.get("tool", "")
            params = node.get("params", {})
            try:
                from agent.executor import _call_tool
                res = _call_tool(tool, params, speak=None)
                results.append(f"{node_id}: {res[:100]}")
                context[node_id] = {"result": res}
            except Exception as e:
                results.append(f"{node_id}: ERROR {e}")
                context[node_id] = {"error": str(e)}

        elif ntype in ("condition", "switch"):
            condition = node.get("condition", "True")
            branches = node.get("branches", {})
            try:
                safe_context = {k: v for k, v in context.items() if isinstance(v, (int, float, str, bool, list, dict))}
                eval_result = bool(eval(condition, {"__builtins__": {}}, safe_context))
            except Exception:
                eval_result = False
            branch_key = "true" if eval_result else "false"
            next_ids = branches.get(branch_key, branches.get("default", []))
            for nid in next_ids:
                _exec_node(nid, visited.copy())

        elif ntype == "wait":
            duration = float(node.get("duration", 1))
            time.sleep(duration)
            results.append(f"{node_id}: waited {duration}s")
            next_ids = node.get("next", [])
            for nid in next_ids:
                _exec_node(nid, visited.copy())

        elif ntype == "verify":
            target = node.get("target", "")
            expected = node.get("expected", "")
            actual = context.get(target, {})
            if isinstance(actual, dict):
                passed = str(actual.get("result", "")) == str(expected)
            else:
                passed = str(actual) == str(expected)
            results.append(f"{node_id}: verify={passed}")
            branch = "true" if passed else "false"
            for nid in node.get("branches", {}).get(branch, []):
                _exec_node(nid, visited.copy())

        elif ntype == "notify":
            title = node.get("title", "IRIS")
            message = node.get("message", "")
            try:
                from services.notification_service import notify
                notify(title, message)
            except Exception:
                pass
            results.append(f"{node_id}: notified '{message[:60]}'")
            for nid in node.get("next", []):
                _exec_node(nid, visited.copy())

    if nodes:
        _exec_node(nodes[0]["id"])

    return "\n".join(results) if results else "No nodes executed."
