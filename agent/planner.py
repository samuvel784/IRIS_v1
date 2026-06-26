import json
import re
import sys
import time
from pathlib import Path

from google import genai
from google.genai import types

try:
    from services.context_service import get_world_state
except Exception:
    get_world_state = lambda: None

try:
    from core.capability_registry import format_for_planner
except Exception:
    format_for_planner = lambda: ""

try:
    from services.event_bus import EventType, get_bus as _get_bus
except Exception:
    EventType = None
    _get_bus = lambda: None


def get_base_dir() -> Path:
    if getattr(sys, "frozen", False):
        return Path(sys.executable).parent
    return Path(__file__).resolve().parent.parent


BASE_DIR        = get_base_dir()


PLANNER_PROMPT = """You are the planning module of IRIS, a personal AI assistant.
Your job: break any user goal into a sequence of steps using ONLY the tools listed below.

ABSOLUTE RULES:
- NEVER use generated_code or write Python scripts. It does not exist.
- NEVER reference previous step results in parameters. Every step is independent.
- Use web_search for ANY information retrieval, research, or current data.
- Use file_controller to save content to disk.
- Use cmd_control to open files or run system commands.
- Max 8 steps. Use the minimum steps needed.

AVAILABLE TOOLS AND THEIR PARAMETERS:

bluetooth_devices
  action: "list" | "discover" | "connect" | "disconnect" (required)
  address: string (for connect/disconnect -- MAC address)

browser_control
  action: "go_to" | "search" | "click" | "type" | "scroll" | "get_text" | "press" | "close" (required)
  url: string (for go_to)
  query: string (for search)
  text: string (for click/type)
  direction: "up" | "down" (for scroll)
  selector: string (CSS selector for click/type)
  description: string (for smart_click/smart_type)
  key: string (for press action)
  engine: "google" | "bing" | "duckduckgo" (for search)

calendar_service
  action: "get_events" | "create_event" | "authorize" | "configure" (required)
  summary: string (for create_event -- event title)
  start_time: string (for create_event -- ISO 8601)
  end_time: string (for create_event -- ISO 8601)
  description: string (for create_event)
  max_results: int (for get_events, default: 10)

cmd_control
  task: string (required) -- natural language description of what to do
  visible: boolean (optional)

code_helper
  action: "write" | "edit" | "run" | "explain" (required)
  description: string (required)
  language: string (optional)
  output_path: string (optional)
  file_path: string (optional)

computer_control
  action: "type" | "click" | "hotkey" | "press" | "scroll" | "screenshot" | "screen_find" | "screen_click" (required)
  text: string (for type)
  x, y: int (for click)
  keys: string (for hotkey, e.g. "ctrl+c")
  key: string (for press)
  direction: "up" | "down" (for scroll)
  description: string (for screen_find/screen_click)

computer_settings
  action: string (required)
  description: string -- natural language description
  value: string (optional)

database_service
  action: "query" | "list_tables" | "describe_table" | "configure" (required)
  sql: string (for query)
  table: string (for describe_table)
  engine: "sqlite" | "postgresql" | "mysql" (for configure)

desktop_control
  action: "wallpaper" | "organize" | "clean" | "list" | "task" (required)
  path: string (optional)
  task: string (optional)

dev_agent
  description: string (required)
  language: string (optional)
  project_name: string (optional)

export_chat
  action: "export" (required)
  format: "txt" | "md" | "html" (optional, default: md)
  path: string (optional -- auto-named if omitted)

file_controller
  action: "write" | "create_file" | "read" | "list" | "delete" | "move" | "copy" | "find" | "disk_usage" (required)
  path: string -- use "desktop" for Desktop folder
  name: string -- filename
  content: string -- file content (for write/create_file)

file_processor
  file_path: string (path to the uploaded file)
  action: string (e.g. "describe", "summarize", "transcribe", "ocr", "convert")
  instruction: string (free-form instruction if action doesn't cover it)

flight_finder
  origin: string (required) -- departure city
  destination: string (required) -- arrival city
  date: string (required) -- departure date
  return_date: string (optional -- for round trips)
  passengers: int (optional, default: 1)
  cabin: "economy" | "premium" | "business" | "first" (optional)

game_updater
  action: "update" | "install" | "list" | "download_status" | "schedule" (required)
  platform: "steam" | "epic" | "both" (optional, default: both)
  game_name: string (optional)
  app_id: string (optional)
  shutdown_when_done: boolean (optional)

math_solver
  action: "solve" | "simplify" | "expand" | "factor" | "differentiate" | "integrate" | "limit" (required)
  expression: string (required) -- mathematical expression to evaluate

notes_app
  action: "obsidian_create" | "obsidian_search" | "obsidian_list" | "notion_create" | "notion_query" (required)
  title: string (for create actions)
  content: string (for create actions)
  query: string (for search actions)
  vault_path: string (for obsidian_configure)
  folder: string (for obsidian_create/obsidian_list)

open_app
  app_name: string (required)

reminder
  date: string YYYY-MM-DD (required)
  time: string HH:MM (required)
  message: string (required)

screen_process
  text: string (required) -- what to analyze or ask about the screen
  angle: "screen" | "camera" (optional)

send_email
  to: string (required) -- recipient email address
  subject: string (required) -- email subject
  body: string (required) -- email body content
  cc: string (optional)

read_email
  folder: string (optional, default: INBOX)
  limit: int (optional, default: 5, max: 20)

send_message
  receiver: string (required)
  message_text: string (required)
  platform: string (required)

spotify_service
  action: "play" | "pause" | "next" | "previous" | "search" | "status" (required)
  query: string (for search action)
  limit: int (optional, default: 5)
  uri: string (for play action)

telegram_service
  action: "send_message" | "configure" | "get_chats" (required)
  chat_id: string (for send_message)
  text: string (for send_message)
  token: string (for configure)

weather_report
  city: string (required)

web_search
  query: string (required) -- write a clear, focused search query
  mode: "search" or "compare" (optional, default: search)
  items: list of strings (optional, for compare mode)
  aspect: string (optional, for compare mode)

youtube_video
  action: "play" | "summarize" | "trending" (required)
  query: string (for play)
  save: boolean (save summary to file -- summarize only)
  url: string (for get_info)
  region: string (country code for trending, e.g. TR, US)

EXAMPLES:

Goal: "research mechanical engineering and save it to a notepad file"
Steps:

web_search | query: "mechanical engineering overview definition history"
web_search | query: "mechanical engineering applications and future trends"
file_controller | action: write, path: desktop, name: mechanical_engineering.txt, content: "MECHANICAL ENGINEERING RESEARCH\n\nThis file will be filled with web research results."
cmd_control | task: "open mechanical_engineering.txt on desktop with notepad"

Goal: "What is the price of Bitcoin"
Steps:

web_search | query: "Bitcoin price today USD"

Goal: "List the files on the desktop and find the largest 5 files"
Steps:

file_controller | action: list, path: desktop
file_controller | action: largest, path: desktop, count: 5

Goal: "Install PUBG from Steam"
Steps:

game_updater | action: install, platform: steam, game_name: "PUBG"

Goal: "Update all my Steam games"
Steps:

game_updater | action: update, platform: steam

Goal: "Send John a message on WhatsApp saying there is a meeting tomorrow"
Steps:

send_message | receiver: John, message_text: "There is a meeting tomorrow", platform: WhatsApp

Goal: "Open the clock and set a reminder for 30 minutes later"
Steps:

reminder | date: [today], time: [now+30min], message: "Reminder"

Goal: "Check my calendar for today and my emails"
Steps:

calendar_service | action: get_events, max_results: 10
read_email | folder: INBOX, limit: 5

Goal: "Create a Spotify playlist of trending pop songs"
Steps:

spotify_service | action: search, query: "trending pop songs 2025", limit: 10

Goal: "Research quantum computing and save a summary to a note in Obsidian"
Steps:

web_search | query: "quantum computing explained simple overview 2025"
web_search | query: "quantum computing applications current state"
notes_app | action: obsidian_create, title: "Quantum Computing Summary", content: "[content from research]"

Goal: "Find flights from New York to London next week and save results"
Steps:

flight_finder | origin: "New York", destination: "London", date: "next Monday"
web_search | query: "best flights New York to London [date]"

Goal: "What files are on my desktop and what's the largest one"
Steps:

file_controller | action: list, path: desktop
file_controller | action: largest, path: desktop, count: 3

Goal: "Solve the equation x^2 - 4 = 0 and save the answer"
Steps:

math_solver | action: solve, expression: "x^2 - 4 = 0"
file_controller | action: write, path: desktop, name: "solution.txt", content: "[math result]"

Goal: "Turn up the volume and open Spotify"
Steps:

computer_settings | action: volume_up, value: 30
open_app | app_name: "Spotify"

Goal: "Send an email to john@example.com about the project update and save a draft"
Steps:

send_email | to: "john@example.com", subject: "Project Update", body: "The project is on track for delivery."
file_controller | action: write, path: desktop, name: "email_draft.txt", content: "Email sent to john@example.com re: Project Update"

OUTPUT -- return ONLY valid JSON, no markdown, no explanation, no code blocks:
{
  "goal": "...",
  "steps": [
    {
      "step": 1,
      "tool": "tool_name",
      "description": "what this step does",
      "parameters": {},
      "critical": true
    }
  ]
}
"""


def _get_api_key() -> str:
    from services.secure_config import load_config
    return load_config().get("gemini_api_key", "")


def create_plan(goal: str, context: str = "") -> dict:
    client = genai.Client(api_key=_get_api_key())

    bus = _get_bus()
    plan_start_time = time.time()
    if bus and EventType:
        try:
            bus.publish(EventType.PLANNER_STARTED, {"goal": goal[:100]})
        except Exception:
            pass

    ws = get_world_state()
    cap_ctx = format_for_planner()

    preferred = ""
    try:
        from services.confidence_tracker import get_tool_scores
        scored = get_tool_scores()
        if scored:
            top = [s["tool"] for s in scored[:5] if s["calls"] >= 2]
            if top:
                preferred = "[PREFERRED TOOLS (by success rate)]\n  " + ", ".join(top) + "\n"
    except Exception:
        pass

    user_input = f"Goal: {goal}"
    extras = []
    if ws:
        ws_str = ws.format_for_prompt()
        if ws_str:
            extras.append(ws_str)
    if cap_ctx:
        extras.append(cap_ctx)
    if preferred:
        extras.append(preferred)
    if context:
        extras.append(f"[ADDITIONAL CONTEXT]\n{context}")
    if extras:
        user_input += "\n\n" + "\n\n".join(extras)

    try:
        response = client.models.generate_content(
            model="gemini-2.5-flash",
            contents=user_input,
            config=types.GenerateContentConfig(system_instruction=PLANNER_PROMPT)
        )
        text     = response.text.strip()
        text     = re.sub(r"```(?:json)?", "", text).strip().rstrip("`").strip()

        plan = json.loads(text)

        if "steps" not in plan or not isinstance(plan["steps"], list):
            raise ValueError("Invalid plan structure")

        for step in plan["steps"]:
            if step.get("tool") in ("generated_code",):
                print(f"[Planner] [!] generated_code detected in step {step.get('step')} -- replacing with web_search")
                desc = step.get("description", goal)
                step["tool"] = "web_search"
                step["parameters"] = {"query": desc[:200]}

        elapsed = time.time() - plan_start_time
        if bus and EventType:
            try:
                bus.publish(EventType.PLANNER_COMPLETED, {
                    "goal": goal[:100], "steps": len(plan["steps"]),
                    "duration_ms": int(elapsed * 1000), "status": "completed",
                })
            except Exception:
                pass

        return plan

    except json.JSONDecodeError as e:
        elapsed = time.time() - plan_start_time
        print(f"[Planner] [!] JSON parse failed: {e}")
        if bus and EventType:
            try:
                bus.publish(EventType.PLANNER_COMPLETED, {
                    "goal": goal[:100], "error": "JSON parse failed",
                    "duration_ms": int(elapsed * 1000), "status": "failed",
                })
            except Exception:
                pass
        return _fallback_plan(goal)
    except Exception as e:
        elapsed = time.time() - plan_start_time
        print(f"[Planner] [!] Planning failed: {e}")
        if bus and EventType:
            try:
                bus.publish(EventType.PLANNER_COMPLETED, {
                    "goal": goal[:100], "error": str(e)[:100],
                    "duration_ms": int(elapsed * 1000), "status": "failed",
                })
            except Exception:
                pass
        return _fallback_plan(goal)


def _fallback_plan(goal: str) -> dict:
    return {
        "goal": goal,
        "steps": [
            {
                "step": 1,
                "tool": "web_search",
                "description": f"Search for: {goal}",
                "parameters": {"query": goal},
                "critical": True
            }
        ]
    }


def replan(goal: str, completed_steps: list, failed_step: dict, error: str) -> dict:
    client = genai.Client(api_key=_get_api_key())

    completed_summary = "\n".join(
        f"  - Step {s['step']} ({s['tool']}): DONE" for s in completed_steps
    )

    prompt = f"""Goal: {goal}

Already completed:
{completed_summary if completed_summary else '  (none)'}

Failed step: [{failed_step.get('tool')}] {failed_step.get('description')}
Error: {error}

Create a REVISED plan for the remaining work only. Do not repeat completed steps."""

    try:
        response = client.models.generate_content(
            model="gemini-2.5-flash",
            contents=prompt,
            config=types.GenerateContentConfig(system_instruction=PLANNER_PROMPT)
        )
        text     = response.text.strip()
        text     = re.sub(r"```(?:json)?", "", text).strip().rstrip("`").strip()
        plan     = json.loads(text)

        for step in plan.get("steps", []):
            if step.get("tool") == "generated_code":
                step["tool"] = "web_search"
                step["parameters"] = {"query": step.get("description", goal)[:200]}

        return plan
    except Exception as e:
        print(f"[Planner] [!] Replan failed: {e}")
        return _fallback_plan(goal)