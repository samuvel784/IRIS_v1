import json
import re
import time
from datetime import datetime
from pathlib import Path

DATA_DIR = Path(__file__).resolve().parent.parent / "data"
AUTOMATIONS_FILE = DATA_DIR / "automations.json"

VALID_NODE_TYPES = {"action", "condition", "switch", "wait", "verify", "notify"}


def _load() -> list[dict]:
    if AUTOMATIONS_FILE.exists():
        try:
            raw = json.loads(AUTOMATIONS_FILE.read_text(encoding="utf-8"))
            if isinstance(raw, dict) and "data" in raw:
                return raw["data"]
            if isinstance(raw, list):
                return raw
        except Exception:
            pass
    return []


def _save(automations: list[dict]):
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    payload = {
        "version": 1,
        "created": str(datetime.now().isoformat()),
        "updated": str(datetime.now().isoformat()),
        "data": automations,
    }
    AUTOMATIONS_FILE.write_text(json.dumps(payload, indent=2), encoding="utf-8")


def _validate_node(node: dict) -> bool:
    if not isinstance(node, dict):
        return False
    ntype = node.get("type", "")
    if ntype not in VALID_NODE_TYPES:
        return False
    if "id" not in node:
        return False
    if ntype == "action":
        if "tool" not in node:
            return False
    if ntype in ("condition", "switch"):
        if "condition" not in node or "branches" not in node:
            return False
    return True


def _validate_dag(nodes: list[dict]) -> bool:
    if not nodes:
        return False
    node_ids = set()
    for node in nodes:
        if not _validate_node(node):
            return False
        nid = node["id"]
        if nid in node_ids:
            return False
        node_ids.add(nid)
    return True


def _parse_nl_to_dag(text: str) -> dict | None:
    try:
        from google import genai
        from services.secure_config import load_config
        cfg = load_config()
        api_key = cfg.get("gemini_api_key", "")
        if not api_key:
            return None
        client = genai.Client(api_key=api_key)

        prompt = (
            "Convert the following user request into a DAG automation workflow.\n\n"
            "Valid node types: action, condition/switch, wait, verify, notify.\n"
            "Each node must have a unique 'id'.\n"
            "Action nodes need 'tool' and 'params'.\n"
            "Condition/switch nodes need 'condition' (python expression) and "
            "'branches' dict mapping true/false to lists of node ids.\n\n"
            "Return ONLY valid JSON with keys: name, trigger, nodes.\n"
            "Trigger format: {\"type\": \"schedule\"|\"event\"|\"manual\", \"cron\"? : \"...\", \"event\"?: \"...\"}\n\n"
            f"User request: {text[:500]}"
        )
        response = client.models.generate_content(
            model="gemini-2.5-flash-lite",
            contents=prompt,
        )
        raw = response.text.strip()
        raw = re.sub(r"```(?:json)?", "", raw).strip().rstrip("`").strip()
        dag = json.loads(raw)

        if "nodes" not in dag or not isinstance(dag["nodes"], list):
            return None
        if not _validate_dag(dag["nodes"]):
            return None

        return dag
    except Exception:
        return None


def register(text: str) -> str | None:
    dag = _parse_nl_to_dag(text)
    if not dag:
        return None

    automations = _load()
    automation = {
        "id": f"auto_{int(time.time())}",
        "created": str(datetime.now().isoformat()),
        "updated": str(datetime.now().isoformat()),
        "name": dag.get("name", f"Automation {len(automations) + 1}"),
        "trigger": dag.get("trigger", {"type": "manual"}),
        "nodes": dag["nodes"],
        "enabled": True,
        "run_count": 0,
    }
    automations.append(automation)
    _save(automations)
    return automation["id"]


def list_automations() -> list[dict]:
    return [
        {
            "id": a["id"],
            "name": a.get("name", "?"),
            "trigger": a.get("trigger", {}),
            "enabled": a.get("enabled", False),
            "nodes": len(a.get("nodes", [])),
            "run_count": a.get("run_count", 0),
        }
        for a in _load()
    ]


def remove(auto_id: str) -> bool:
    automations = _load()
    before = len(automations)
    automations[:] = [a for a in automations if a["id"] != auto_id]
    if len(automations) < before:
        _save(automations)
        return True
    return False


def get(auto_id: str) -> dict | None:
    for a in _load():
        if a["id"] == auto_id:
            return a
    return None


def execute(auto_id: str, context: dict = None) -> str:
    automation = get(auto_id)
    if not automation:
        return f"Automation '{auto_id}' not found."
    if not automation.get("enabled"):
        return f"Automation '{automation.get('name', auto_id)}' is disabled."

    from services.automation_rules import execute_dag
    result = execute_dag(automation["nodes"], context or {})

    automations = _load()
    for a in automations:
        if a["id"] == auto_id:
            a["run_count"] = a.get("run_count", 0) + 1
            a["updated"] = str(datetime.now().isoformat())
            break
    _save(automations)

    return result


def set_enabled(auto_id: str, enabled: bool) -> bool:
    automations = _load()
    for a in automations:
        if a["id"] == auto_id:
            a["enabled"] = enabled
            a["updated"] = str(datetime.now().isoformat())
            _save(automations)
            return True
    return False
