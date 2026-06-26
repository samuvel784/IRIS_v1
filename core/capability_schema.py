"""Standard capability metadata schema.

Every discovered tool, action, plugin, or driver exposes a CAPABILITY dict
at module level following this shape. Tool Discovery, Capability Registry,
Planner, Dashboard, and future Drivers all consume the same metadata.
"""

CAPABILITY_SCHEMA = {
    "name": "",
    "description": "",
    "category": "",
    "version": "1.0",
    "risk": "normal",
    "requires_confirmation": False,
    "supports_verification": False,
    "supports_async": False,
    "estimated_duration": 0.0,
}

VALID_CATEGORIES = {
    "system", "web", "files", "memory", "communication",
    "media", "productivity", "vision", "analytics", "other",
}

VALID_RISKS = {"low", "normal", "high", "critical"}


def validate(cap: dict) -> bool:
    if not isinstance(cap, dict):
        return False
    for key in ("name", "description"):
        if key not in cap or not isinstance(cap.get(key), str):
            return False
    cat = cap.get("category", "other")
    if cat not in VALID_CATEGORIES:
        return False
    risk = cap.get("risk", "normal")
    if risk not in VALID_RISKS:
        return False
    return True


def merge(base: dict, override: dict) -> dict:
    result = dict(CAPABILITY_SCHEMA)
    result.update(base)
    result.update(override)
    return result
