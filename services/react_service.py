import json
import re
import sys
from pathlib import Path


REACT_PROMPT = """You are IRIS's real-time reasoning module.

Given an observation and a goal, decide the next action to take.

Choose ONE action:
1. call_tool("tool_name", {params}) -- call a tool with parameters
2. respond("message") -- respond to the user with a message
3. wait -- wait for more input

Return ONLY valid JSON, no markdown:
{
  "action": "call_tool" | "respond" | "wait",
  "tool": "tool_name",
  "parameters": {},
  "message": "response text",
  "reasoning": "why you chose this action"
}
"""

TOOL_DESCRIPTIONS = {
    "web_search": "Search the web. Params: query (str)",
    "file_controller": "Manage files. Params: action (str), path (str), etc.",
    "browser_control": "Control browser. Params: action (str), url (str), etc.",
    "computer_settings": "System settings. Params: action (str), value (str)",
    "computer_control": "Direct input. Params: action (str)",
    "code_helper": "Write/run code. Params: action (str), description (str)",
    "reminder": "Set a reminder. Params: date, time, message",
    "send_message": "Send a message. Params: receiver, message_text, platform",
    "open_app": "Open an app. Params: app_name (str)",
    "youtube_video": "YouTube actions. Params: action (str), query (str)",
    "flight_finder": "Search flights. Params: origin, destination, date",
    "weather_report": "Get weather. Params: city (str)",
    "screen_process": "Analyze screen/camera. Params: text (str)",
    "desktop_control": "Desktop actions. Params: action (str)",
    "game_updater": "Steam/Epic game management. Params: action (str), game_name (str)",
    "cmd_control": "Run system commands. Params: task (str)",
    "save_memory": "Save user info. Params: category, key, value",
    "file_processor": "Process uploaded files. Params: file_path, action",
}


def get_base_dir() -> Path:
    if getattr(sys, "frozen", False):
        return Path(sys.executable).parent
    return Path(__file__).resolve().parent.parent


def react_step(observation: str, goal: str, available_tools: list[str]) -> dict:
    try:
        from services.secure_config import load_config
        api_key = load_config().get("gemini_api_key", "")
        if not api_key:
            return {"action": "respond", "message": "API key not configured, Boss."}
    except Exception:
        return {"action": "respond", "message": "API key not configured, Boss."}

    from google import genai
    from google.genai import types
    client = genai.Client(api_key=api_key)

    tool_list = "\n".join(f"- {t}: {TOOL_DESCRIPTIONS.get(t, '')}" for t in available_tools)
    prompt = f"""Goal: {goal}

Current observation/result: {observation}

Available tools:
{tool_list}

What should I do next?"""

    try:
        resp = client.models.generate_content(
            model="gemini-2.5-flash-lite",
            contents=prompt,
            config=types.GenerateContentConfig(system_instruction=REACT_PROMPT)
        )
        text = resp.text.strip()
        text = re.sub(r"```(?:json)?", "", text).strip().rstrip("`").strip()
        return json.loads(text)
    except Exception as e:
        return {"action": "respond", "message": f"Reasoning error: {e}"}
