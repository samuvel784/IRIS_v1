import json
import logging

logger = logging.getLogger(__name__)

CAPABILITY_METADATA = {}

TOOL_CATEGORIES = {
    "system": {"open_app", "computer_settings", "computer_control", "cmd_control",
               "game_updater", "desktop_control", "dashboard_control", "toggle_autostart",
               "get_autostart_status", "get_tool_stats", "shutdown_iris", "battery"},
    "web": {"web_search", "browser_control", "youtube_video", "weather_report", "flight_finder"},
    "files": {"file_controller", "file_processor", "index_knowledge_base", "export_chat"},
    "memory": {"save_memory", "search_memory", "forget_memory", "consolidate_memory",
               "get_episodic_memory", "get_workflow_patterns", "rag_search",
               "get_clipboard_intelligence"},
    "communication": {"send_message", "send_email", "read_email", "telegram_service"},
    "media": {"spotify_service", "set_voice"},
    "productivity": {"code_helper", "dev_agent", "agent_task", "plan_task",
                     "get_plan_status", "notes_app", "calendar_service",
                     "reminder", "math_solver", "bluetooth_devices", "database_service"},
    "vision": {"screen_process", "locate_on_screen", "query_camera_vision"},
    "analytics": {"classify_request", "get_analytics_stats", "query_audit_log",
                  "undo_last_action"},
}

HIGH_RISK_TOOLS = {
    "file_controller", "cmd_control", "computer_control", "shutdown", "lock",
    "forget_memory", "game_updater", "bluetooth_devices",
}

DESTRUCTIVE_ACTIONS = {"delete", "shutdown", "restart", "disconnect", "forget"}

CONFIRMATION_REQUIRED = {
    "file_controller", "cmd_control", "forget_memory",
}


def _load_from_declarations():
    try:
        from config.tool_definitions import TOOL_DECLARATIONS
        for decl in TOOL_DECLARATIONS:
            name = decl.get("name", "")
            if not name:
                continue
            description = decl.get("description", "")
            params = decl.get("parameters", {})
            required = params.get("required", []) if isinstance(params, dict) else []
            category = "other"
            for cat, tools in TOOL_CATEGORIES.items():
                if name in tools:
                    category = cat
                    break
            risk = "high" if name in HIGH_RISK_TOOLS else "normal"
            needs_confirmation = name in CONFIRMATION_REQUIRED
            CAPABILITY_METADATA[name] = {
                "name": name,
                "description": description,
                "category": category,
                "risk": risk,
                "confirmation_required": needs_confirmation,
                "parameters": required,
                "platforms": ["windows"],
            }
    except Exception as e:
        logger.error("Failed to load capability metadata: %s", e)


def get_metadata(tool_name: str) -> dict:
    if not CAPABILITY_METADATA:
        _load_from_declarations()
    return CAPABILITY_METADATA.get(tool_name, {})


def needs_confirmation(tool_name: str) -> bool:
    meta = get_metadata(tool_name)
    return meta.get("confirmation_required", False)


def get_category(tool_name: str) -> str:
    meta = get_metadata(tool_name)
    return meta.get("category", "other")


def format_for_planner() -> str:
    if not CAPABILITY_METADATA:
        _load_from_declarations()
    by_category = {}
    for name, meta in CAPABILITY_METADATA.items():
        cat = meta["category"]
        by_category.setdefault(cat, []).append(name)
    lines = ["[AVAILABLE CAPABILITIES]"]
    for cat in sorted(by_category):
        tools = sorted(by_category[cat])
        lines.append(f"  {cat}: {', '.join(tools)}")
    return "\n".join(lines)


def get_scores(tool: str) -> dict:
    try:
        from services.confidence_tracker import get_avg_duration, get_success_rate
        rate = get_success_rate(tool)
        avg_ms = get_avg_duration(tool)
        return {"success_rate": rate, "avg_duration_ms": avg_ms}
    except Exception:
        return {"success_rate": 1.0, "avg_duration_ms": 0.0}


def get_preferred(intent: str) -> str | None:
    try:
        from services.confidence_tracker import get_tool_scores
        scored = get_tool_scores()
        if not scored:
            return None
        scored = [s for s in scored if s["calls"] >= 2 and s["success_rate"] >= 0.5]
        if not scored:
            return None
        return scored[0]["tool"]
    except Exception:
        return None


def get_all_capabilities() -> dict:
    if not CAPABILITY_METADATA:
        _load_from_declarations()
    return dict(CAPABILITY_METADATA)


_load_from_declarations()
