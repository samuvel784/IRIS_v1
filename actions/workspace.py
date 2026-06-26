import json
import subprocess
import sys
from datetime import datetime
from pathlib import Path

CAPABILITY = {
    "name": "workspace",
    "description": "Manage workspace profiles: launch a saved workspace, save current state, list available profiles.",
    "category": "system",
    "version": "1.0",
    "risk": "low",
    "requires_confirmation": False,
}

WORKSPACES_DIR = Path(__file__).resolve().parent.parent / "config" / "workspaces"


def _list_profiles() -> list[dict]:
    if not WORKSPACES_DIR.is_dir():
        return []
    profiles = []
    for f in sorted(WORKSPACES_DIR.glob("*.json")):
        try:
            raw = json.loads(f.read_text(encoding="utf-8"))
            if isinstance(raw, dict) and "data" in raw:
                profiles.append(raw["data"])
            else:
                profiles.append({"name": f.stem})
        except Exception:
            profiles.append({"name": f.stem})
    return profiles


def _load_profile(name: str) -> dict | None:
    path = WORKSPACES_DIR / f"{name.lower()}.json"
    if not path.exists():
        for f in WORKSPACES_DIR.glob("*.json"):
            try:
                raw = json.loads(f.read_text(encoding="utf-8"))
                data = raw.get("data", raw)
                if data.get("name", "").lower() == name.lower():
                    return data
            except Exception:
                pass
        return None
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
        return raw.get("data", raw)
    except Exception:
        return None


def _open_app(app_name: str):
    try:
        subprocess.Popen(["start", app_name], shell=True)
    except Exception:
        pass


def _set_setting(action: str, value):
    try:
        from actions.computer_settings import computer_settings
        computer_settings({"action": action, "value": str(value)})
    except Exception:
        pass


def workspace(parameters: dict = None, player=None, **kwargs) -> str:
    parameters = parameters or {}
    action = parameters.get("action", "list").lower().strip()

    if action == "list":
        profiles = _list_profiles()
        if not profiles:
            return "No workspace profiles found."
        names = [p.get("name", "?") for p in profiles]
        return f"Available workspaces: {', '.join(names)}"

    if action in ("launch", "apply"):
        name = parameters.get("name", "")
        if not name:
            return "Please specify a workspace name to launch."
        profile = _load_profile(name)
        if not profile:
            available = ", ".join(p.get("name", "?") for p in _list_profiles())
            return f"Workspace '{name}' not found. Available: {available}"

        results = []
        for app in profile.get("apps", []):
            _open_app(app)
            results.append(f"Opened {app}")

        for setting_key, val in profile.get("settings", {}).items():
            _set_setting(setting_key, val)
            results.append(f"Set {setting_key} to {val}")

        for cmd in profile.get("commands", []):
            try:
                subprocess.Popen(cmd, shell=True)
                results.append(f"Ran: {cmd}")
            except Exception as e:
                results.append(f"Failed: {cmd} ({e})")

        return f"Workspace '{profile.get('name', name)}' activated. {' | '.join(results)}"

    if action == "save":
        name = parameters.get("name", "")
        if not name:
            return "Please specify a name for the new workspace."

        apps = []
        try:
            import psutil
            for proc in psutil.process_iter(["name"]):
                try:
                    n = proc.info["name"]
                    if n and n not in apps:
                        apps.append(n)
                except Exception:
                    pass
            apps = apps[:15]
        except Exception:
            pass

        profile = {
            "version": 1,
            "created": str(datetime.now().isoformat()),
            "updated": str(datetime.now().isoformat()),
            "data": {
                "name": name,
                "apps": apps,
                "settings": {},
                "commands": [],
            },
        }

        path = WORKSPACES_DIR / f"{name.lower().replace(' ', '_')}.json"
        path.write_text(json.dumps(profile, indent=2), encoding="utf-8")
        return f"Workspace '{name}' saved with {len(apps)} running apps."

    return f"Unknown workspace action: '{action}'. Try: list, launch, save"
