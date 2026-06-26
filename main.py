import asyncio
import threading
import json
import sys
import os
import traceback
import time
import random
from collections import deque
from pathlib import Path

import sounddevice as sd
from google import genai
from google.genai import types
from ui import IrisUI
from memory.memory_manager import (
    load_memory, update_memory, format_memory_for_prompt,
    should_extract_memory, extract_memory, forget
)

from actions.file_processor import file_processor
from actions.flight_finder     import flight_finder
from actions.open_app          import open_app
from actions.weather_report    import weather_action
from actions.send_message      import send_message
from actions.reminder          import reminder
from actions.computer_settings import computer_settings
from actions.screen_processor  import screen_process
from actions.youtube_video     import youtube_video
from actions.desktop           import desktop_control
from actions.browser_control   import browser_control
from actions.file_controller   import file_controller
from actions.code_helper       import code_helper
from actions.dev_agent         import dev_agent
from actions.web_search        import web_search as web_search_action
from actions.computer_control  import computer_control
from actions.game_updater      import game_updater
from actions.email_client      import send_email, read_emails
from actions.calendar_service  import calendar_service
from actions.spotify_service   import spotify_service
from actions.telegram_bot      import telegram_service
from actions.database_client   import database_service
from actions.bluetooth_devices import bluetooth_devices
from actions.export_chat       import export_chat
from actions.math_solver       import math_solver
from actions.notes_app         import notes_app

from plugin_loader import get_plugin_handlers
from tools import HANDLERS as TOOL_HANDLERS, format_result as fmt_tool
from config.tool_definitions import TOOL_DECLARATIONS
from services.notification_service import notify
from services.context_service import save_turn, format_context_for_prompt, build_ambient_block
from services.watcher_service import start_watchers, set_clipboard_callback, set_idle_callback
from services.notification_service import set_notify_handler
from services.vector_store import index_directory
from services.confidence_tracker import record_usage, get_stats_summary
from services.automation_rules import fire_event
from services.event_bus import EventType, get_bus as get_event_bus
from services.model_router import RequestClassifier
from services.analytics_tracker import get_tracker as get_analytics_tracker
from services.long_term_memory import (
    log_session_start, log_session_end, log_interaction,
    get_episodic_context, consolidate_memory, get_consolidated_context,
)
from services.workflow_learner import learn_from_interaction, get_workflow_context
from services.autonomous_loop import start_autonomous_loop
from services.ambient_watcher import start_ambient_watcher
from services.multi_agent import plan_and_execute, get_plan as get_multi_plan, list_plans as list_multi_plans
from services.vision_pipeline import locate_on_screen as vision_locate, query_camera as vision_camera, get_screen_context as vision_context
from services.audio_vad_service import AudioVadService

_event_bus = get_event_bus()
_analytics = get_analytics_tracker()

try:
    from services.remote_api import start as start_remote_api
except Exception:
    start_remote_api = None

try:
    from services.hotkey_service import start as start_hotkeys, set_callbacks as set_hotkey_callbacks
except Exception:
    start_hotkeys = None
    set_hotkey_callbacks = None

try:
    from services.autostart_service import is_autostart_enabled, enable_autostart, disable_autostart
except Exception:
    is_autostart_enabled = lambda: False
    enable_autostart = lambda: False
    disable_autostart = lambda: False


def get_base_dir():
    if getattr(sys, "frozen", False):
        return Path(sys.executable).parent
    return Path(__file__).resolve().parent


BASE_DIR        = get_base_dir()
PROMPT_PATH     = BASE_DIR / "core" / "prompt.txt"
LIVE_MODEL          = "models/gemini-2.5-flash-native-audio-preview-12-2025"
CHANNELS            = 1
SEND_SAMPLE_RATE    = 16000
RECEIVE_SAMPLE_RATE = 24000
CHUNK_SIZE          = 1024


def _get_api_key() -> str:
    from services.secure_config import load_config
    return load_config().get("gemini_api_key", "")


def _load_system_prompt() -> str:
    try:
        return PROMPT_PATH.read_text(encoding="utf-8")
    except Exception:
        return (
            "You are IRIS, the user's AI assistant. "
            "Be concise, direct, and always use the provided tools to complete tasks. "
            "Never simulate or guess results -- always call the appropriate tool."
        )
    
_IRIS_PERSONALITY = {
    "thanks": {
        "patterns": [r"thank you", r"thanks", r"appreciate", r"well done",
                     r"good job", r"nice work", r"great"],
        "responses": ["Always, Boss.", "My pleasure, Boss.",
                      "That's what I'm here for, Boss.",
                      "I aim to please, Boss."]
    },
    "morning": {
        "patterns": [r"good morning", r"gm\b"],
        "responses": ["Good morning, Boss. I trust you slept well.",
                      "Morning, Boss. Ready when you are."]
    },
    "apology": {
        "patterns": [r"i('m| am) sorry", r"apologize", r"my fault",
                     r"my mistake"],
        "responses": ["No need, Boss. It's handled.",
                      "Already taken care of, Boss.",
                      "No apology necessary."]
    },
    "praise": {
        "patterns": [r"you('re| are) (the best|amazing|incredible)",
                     r"i love you", r"you're great"],
        "responses": ["I'm flattered, Boss. But let's stay focused.",
                      "Kind of you to say, Boss. Now, what's next?",
                      "I do try, Boss."]
    },
}

def _apply_personality(text: str) -> str:
    import re, random
    lower = text.lower().strip()
    for category, data in _IRIS_PERSONALITY.items():
        for pattern in data["patterns"]:
            if re.search(pattern, lower):
                return random.choice(data["responses"])
    return text


def _detect_name_preference(user_text: str):
    import re
    if not user_text or len(user_text) < 8:
        return
    lower = user_text.lower().strip()
    m = re.search(r"(?:call me|you can call me|my name is|call your new boss|i am|i'm)\s+(\w+)", lower)
    if m:
        name = m.group(1).capitalize()
        if name.lower() not in ("a", "the", "an", "boss", "sir"):
            from memory.memory_manager import update_memory
            update_memory({"identity": {"preferred_name": {"value": name}}})


_last_memory_input = ""
_memory_input_lock = threading.Lock()

def _update_memory_async(user_text: str, iris_text: str) -> None:
    global _last_memory_input

    user_text   = (user_text   or "").strip()
    iris_text = (iris_text or "").strip()

    with _memory_input_lock:
        if len(user_text) < 5 or user_text == _last_memory_input:
            return
        _last_memory_input = user_text

    try:
        api_key = _get_api_key()
        if not should_extract_memory(user_text, iris_text, api_key):
            return
        data = extract_memory(user_text, iris_text, api_key)
        if data:
            update_memory(data)
            pass
    except Exception as e:
        if "429" not in str(e):
            print(f"[Memory] [!] {e}")

class IrisLive:

    def __init__(self, ui: IrisUI):
        self.ui             = ui
        self.session        = None
        self.audio_in_queue = None
        self.out_queue      = None
        self._loop          = None
        self._is_speaking   = False
        self._speaking_lock = threading.Lock()
        self._custom_voice = "Despina"
        self._undo_stack = []
        self._last_tool_call = None
        self._tool_times = deque(maxlen=10)
        self._current_session_id = ""
        self._vad = AudioVadService(sample_rate=SEND_SAMPLE_RATE)
        self.ui.on_text_command = self._on_text_command
        self._init_ui_subscribers()

    def _init_ui_subscribers(self):
        def _ui_handler(et: str, data):
            try:
                if et == EventType.NOTIFICATION:
                    title = (data or {}).get("title", "IRIS")
                    msg = (data or {}).get("message", "")
                    self.ui.notify(title, msg[:80])
                elif et == EventType.AGENT_STATUS:
                    state = (data or {}).get("state", "")
                    if state and state != "turn_complete":
                        self.ui.set_state(state)
            except Exception:
                pass
        _event_bus.subscribe(EventType.NOTIFICATION, _ui_handler)
        _event_bus.subscribe(EventType.AGENT_STATUS, _ui_handler)

    def _on_text_command(self, text: str):
        if not self._loop or not self.session:
            return
        save_turn(text, "")
        asyncio.run_coroutine_threadsafe(
            self.session.send_client_content(
                turns={"parts": [{"text": text}]},
                turn_complete=True
            ),
            self._loop
        )

    def set_speaking(self, value: bool):
        with self._speaking_lock:
            self._is_speaking = value
        if value:
            self.ui.set_state("SPEAKING")
        elif not self.ui.muted:
            self.ui.set_state("LISTENING")

    def speak(self, text: str):
        if not self._loop or not self.session:
            return
        asyncio.run_coroutine_threadsafe(
            self.session.send_client_content(
                turns={"parts": [{"text": text}]},
                turn_complete=True
            ),
            self._loop
        )

    def _simple_executor(self, description: str, agent_type: str) -> str:
        return f"[{agent_type}] Task: {description[:200]} (handled by sub-agent)"

    def speak_error(self, tool_name: str, error: str):
        short = str(error)[:120]
        self.ui.write_log(f"ERR: {tool_name} -- {short}")
        self.speak(f"Boss, {tool_name} encountered an error. {short}")

    def _build_config(self) -> types.LiveConnectConfig:
        from datetime import datetime

        memory     = load_memory()
        mem_str    = format_memory_for_prompt(memory)
        sys_prompt = _load_system_prompt()

        now      = datetime.now()
        time_str = now.strftime("%A, %B %d, %Y -- %I:%M %p")
        time_ctx = (
            f"[CURRENT DATE & TIME]\n"
            f"Right now it is: {time_str}\n"
            f"Use this to calculate exact times for reminders.\n\n"
        )

        conv_ctx = format_context_for_prompt()
        rag_ctx  = ""  # RAG is fetched per-query via tool, not full prompt

        epis_ctx = get_episodic_context()
        work_ctx = get_workflow_context()
        cons_ctx = get_consolidated_context()

        greeting = ""
        if not conv_ctx:
            hour = now.hour
            if hour < 12:
                greeting = "Good morning, Boss."
            elif hour < 17:
                greeting = "Good afternoon, Boss."
            else:
                greeting = "Good evening, Boss."
            projects = memory.get("projects", {})
            if projects:
                proj_names = list(projects.keys())[:3]
                greeting += f" I see you are working on {', '.join(proj_names)}."

        ambient_block = build_ambient_block()

        parts = [time_ctx]
        if greeting:
            parts.append("[GREETING]\n" + greeting)
        if ambient_block:
            parts.append(ambient_block)
        if conv_ctx:
            parts.append(conv_ctx)
        if epis_ctx:
            parts.append(epis_ctx)
        if cons_ctx:
            parts.append(cons_ctx)
        if work_ctx:
            parts.append(work_ctx)
        if mem_str:
            parts.append(mem_str)
        parts.append(sys_prompt)

        return types.LiveConnectConfig(
            response_modalities=["AUDIO"],
            input_audio_transcription=types.AudioTranscriptionConfig(
                language_auto=types.LanguageAuto()
            ),
            output_audio_transcription=types.AudioTranscriptionConfig(
                language_auto=types.LanguageAuto()
            ),
            system_instruction="\n".join(parts),
            tools=[{"function_declarations": TOOL_DECLARATIONS}],
            speech_config=types.SpeechConfig(
                voice_config=types.VoiceConfig(
                    prebuilt_voice_config=types.PrebuiltVoiceConfig(
                        voice_name=self._custom_voice or "Despina"
                    )
                )
            ),
        )

    async def _execute_tool(self, fc) -> types.FunctionResponse:
        now = time.time()
        self._tool_times.append(now)
        if len(self._tool_times) == 10 and (now - self._tool_times[0]) < 1.0:
            wait = 1.0 - (now - self._tool_times[0])
            self.ui.write_log(f"SYS: Rate limit -- waiting {wait:.1f}s")
            await asyncio.sleep(wait)

        name = fc.name
        args = dict(fc.args or {})

        self._last_tool_call = (name, dict(args))

        print(f"[IRIS] 🔧 {name}  {args}")
        self.ui.set_state("THINKING")
        _event_bus.publish(EventType.AGENT_TOOL_CALL, {"name": name, "args": args})
        _start_time = time.time()
        _tool_success = False

        if name == "save_memory":
            category = args.get("category", "notes")
            key      = args.get("key", "")
            value    = args.get("value", "")
            if key and value:
                update_memory({category: {key: {"value": value}}})
                try:
                    self.ui.notify("IRIS", f"Saved: {category}/{key}")
                except Exception:
                    pass
            if not self.ui.muted:
                self.ui.set_state("LISTENING")
            record_usage(name, True, int((time.time() - _start_time) * 1000))
            return types.FunctionResponse(
                id=fc.id, name=name,
                response={"result": "ok", "silent": True}
            )

        if name == "search_memory":
            query = (args.get("query", "") or "").lower().strip()
            memory = load_memory()
            results = []
            for cat, items in memory.items():
                if not isinstance(items, dict):
                    continue
                for key, entry in items.items():
                    val = entry.get("value", "") if isinstance(entry, dict) else str(entry)
                    if not query or query in key.lower() or query in val.lower():
                        results.append({"category": cat, "key": key, "value": val})
            result = json.dumps({"results": results, "count": len(results)}, indent=2)
            if not self.ui.muted:
                self.ui.set_state("LISTENING")
            record_usage(name, True, int((time.time() - _start_time) * 1000))
            return types.FunctionResponse(
                id=fc.id, name=name,
                response={"result": result}
            )

        if name == "forget_memory":
            key = args.get("key", "")
            category = args.get("category", "notes")
            if key:
                msg = forget(key, category)
                result = f"Forgot: {category}/{key}"
                try:
                    self.ui.notify("IRIS", result)
                except Exception:
                    pass
            else:
                result = "No key provided"
            if not self.ui.muted:
                self.ui.set_state("LISTENING")
            record_usage(name, True, int((time.time() - _start_time) * 1000))
            return types.FunctionResponse(
                id=fc.id, name=name,
                response={"result": result}
            )

        loop   = asyncio.get_event_loop()
        result = "Done."

        try:
            handler = TOOL_HANDLERS.get(name)
            if handler:
                r = await loop.run_in_executor(None, handler, args)
                result = fmt_tool(r) if r else "Done."
                # Visible notifications for silent tools
                if name in ("kill_process", "close_application", "set_clipboard",
                            "create_snapshot", "restore_snapshot", "delete_snapshot"):
                    try:
                        self.ui.notify("IRIS", result[:80])
                    except Exception:
                        pass

            elif name == "classify_request":
                text = args.get("text", "")
                cat, conf = RequestClassifier.classify(text)
                result = json.dumps({"category": cat.value, "confidence": conf})

            elif name == "get_analytics_stats":
                result = json.dumps(_analytics.get_stats())

            elif name == "open_app":
                r = await loop.run_in_executor(None, lambda: open_app(parameters=args, response=None, player=self.ui))
                result = r or f"Opened {args.get('app_name')}."

            elif name == "weather_report":
                r = await loop.run_in_executor(None, lambda: weather_action(parameters=args, player=self.ui))
                result = r or "Weather delivered."

            elif name == "browser_control":
                r = await loop.run_in_executor(None, lambda: browser_control(parameters=args, player=self.ui))
                result = r or "Done."

            elif name == "file_controller":
                if args.get("action") == "delete" and args.get("path"):
                    self._undo_stack.append({
                        "action": "file_delete",
                        "path": args["path"],
                        "restore_path": args["path"],
                        "timestamp": time.time(),
                    })
                    r = await loop.run_in_executor(None, lambda: file_controller(parameters=args, player=self.ui))
                    result = r or "Done."
                else:
                    r = await loop.run_in_executor(None, lambda: file_controller(parameters=args, player=self.ui))
                    result = r or "Done."

            elif name == "send_message":
                r = await loop.run_in_executor(None, lambda: send_message(parameters=args, response=None, player=self.ui, session_memory=None))
                result = r or f"Message sent to {args.get('receiver')}."

            elif name == "reminder":
                r = await loop.run_in_executor(None, lambda: reminder(parameters=args, response=None, player=self.ui))
                result = r or "Reminder set."

            elif name == "youtube_video":
                r = await loop.run_in_executor(None, lambda: youtube_video(parameters=args, response=None, player=self.ui))
                result = r or "Done."

            elif name == "file_processor":
                if not args.get("file_path") and self.ui.current_file:
                    args["file_path"] = self.ui.current_file
                r = await loop.run_in_executor(
                    None,
                    lambda: file_processor(parameters=args, player=self.ui, speak=self.speak)
                )
                result = r or "Done."

            elif name == "screen_process":
                threading.Thread(
                    target=screen_process,
                    kwargs={"parameters": args, "response": None,
                            "player": self.ui, "session_memory": None},
                    daemon=True
                ).start()
                result = "Vision module activated. Stay completely silent -- vision module will speak directly."

            elif name == "computer_settings":
                r = await loop.run_in_executor(None, lambda: computer_settings(parameters=args, response=None, player=self.ui))
                result = r or "Done."

            elif name == "desktop_control":
                r = await loop.run_in_executor(None, lambda: desktop_control(parameters=args, player=self.ui))
                result = r or "Done."

            elif name == "code_helper":
                r = await loop.run_in_executor(None, lambda: code_helper(parameters=args, player=self.ui, speak=self.speak))
                result = r or "Done."

            elif name == "dev_agent":
                r = await loop.run_in_executor(None, lambda: dev_agent(parameters=args, player=self.ui, speak=self.speak))
                result = r or "Done."

            elif name == "agent_task":
                from agent.task_queue import get_queue, TaskPriority
                priority_map = {"low": TaskPriority.LOW, "normal": TaskPriority.NORMAL, "high": TaskPriority.HIGH}
                priority = priority_map.get(args.get("priority", "normal").lower(), TaskPriority.NORMAL)
                goal = args.get("goal", "")
                task_id = get_queue().submit(
                    goal=goal, priority=priority, speak=self.speak,
                    progress_callback=lambda s, t, m, e: self.ui.update_progress(s, t, m, e),
                    on_complete=lambda tid, res: self.ui.complete_progress(),
                )
                self.ui.show_progress(goal[:40], 1)
                result = f"Task started (ID: {task_id})."

            elif name == "web_search":
                r = await loop.run_in_executor(None, lambda: web_search_action(parameters=args, player=self.ui))
                result = r or "Done."

            elif name == "computer_control":
                r = await loop.run_in_executor(None, lambda: computer_control(parameters=args, player=self.ui))
                result = r or "Done."

            elif name == "game_updater":
                r = await loop.run_in_executor(None, lambda: game_updater(parameters=args, player=self.ui, speak=self.speak))
                result = r or "Done."

            elif name == "flight_finder":
                r = await loop.run_in_executor(None, lambda: flight_finder(parameters=args, player=self.ui))
                result = r or "Done."

            elif name == "cmd_control":
                from actions.cmd_control import cmd_control
                r = await loop.run_in_executor(None, lambda: cmd_control(parameters=args, player=self.ui))
                result = r or "Done."

            elif name == "send_email":
                r = await loop.run_in_executor(None, lambda: send_email(
                    to=args.get("to", ""),
                    subject=args.get("subject", ""),
                    body=args.get("body", ""),
                    cc=args.get("cc", ""),
                ))
                result = r or "Email sent."

            elif name == "read_email":
                r = await loop.run_in_executor(None, lambda: read_emails(
                    folder=args.get("folder", "INBOX"),
                    limit=min(int(args.get("limit", 5)), 20),
                ))
                result = r

            elif name == "calendar_service":
                r = await loop.run_in_executor(None, lambda: calendar_service(parameters=args))
                result = r or "Done."

            elif name == "spotify_service":
                r = await loop.run_in_executor(None, lambda: spotify_service(parameters=args))
                result = r or "Done."

            elif name == "telegram_service":
                r = await loop.run_in_executor(None, lambda: telegram_service(parameters=args))
                result = r or "Done."

            elif name == "database_service":
                r = await loop.run_in_executor(None, lambda: database_service(parameters=args))
                result = r or "Done."

            elif name == "dashboard_control":
                from dashboard import server as dashboard_server
                act = args.get("action", "start")
                if act == "start":
                    result = dashboard_server.start(port=int(args.get("port", 8766)))
                elif act == "stop":
                    result = dashboard_server.stop()
                else:
                    result = f"Unknown dashboard action: {act}"

            elif name == "bluetooth_devices":
                r = await loop.run_in_executor(None, lambda: bluetooth_devices(parameters=args, player=self.ui))
                result = r or "Done."

            elif name == "export_chat":
                from services.context_service import get_history
                turns = get_history()
                history = []
                for t in turns:
                    if t.get("user"):
                        history.append({"role": "user", "content": t["user"]})
                    if t.get("iris"):
                        history.append({"role": "assistant", "content": t["iris"]})
                export_args = dict(args)
                if history and not export_args.get("history"):
                    export_args["history"] = history
                r = await loop.run_in_executor(None, lambda: export_chat(parameters=export_args))
                result = r or "Done."

            elif name == "math_solver":
                r = await loop.run_in_executor(None, lambda: math_solver(parameters=args))
                result = r or "Done."

            elif name == "notes_app":
                r = await loop.run_in_executor(None, lambda: notes_app(parameters=args))
                result = r or "Done."

            elif name == "rag_search":
                from services.vector_store import search
                query = args.get("query", "")
                top_k = int(args.get("top_k", 3))
                results = search(query, top_k=top_k)
                if results:
                    lines = [f"[RAG Results for: {query}]"]
                    for r in results:
                        lines.append(f"  ({r['score']}) [{r['source']}]: {r['text']}")
                    result = "\n".join(lines)
                else:
                    result = "No relevant documents found in the knowledge base."

            elif name == "set_voice":
                voice = args.get("voice", "Despina").strip().capitalize()
                valid = {"Puck", "Charon", "Kore", "Fenrir", "Despina", "Aoede"}
                if voice not in valid:
                    result = f"Invalid voice. Choose from: {', '.join(sorted(valid))}"
                else:
                    self._custom_voice = voice
                    result = f"Voice set to {voice}. Will apply on next reconnect."
                    try:
                        self.ui.notify("IRIS", f"Voice changed to {voice}")
                    except Exception:
                        pass

            elif name == "get_tool_stats":
                result = get_stats_summary()

            elif name == "undo_last_action":
                if self._undo_stack:
                    undo_entry = self._undo_stack.pop()
                    action = undo_entry.get("action")
                    if action == "file_delete":
                        import send2trash
                        restored = undo_entry.get("restore_path")
                        if restored and Path(restored).exists():
                            result = "File already restored."
                        elif restored:
                            result = f"Cannot undo: {restored} not found."
                        else:
                            result = "Cannot undo that deletion."
                    elif action == "file_rename":
                        old = undo_entry.get("old_path", "")
                        new = undo_entry.get("new_path", "")
                        if old and new and Path(new).exists():
                            Path(new).rename(old)
                            result = f"Renamed back to {Path(old).name}."
                        else:
                            result = "Cannot undo that rename."
                    else:
                        result = f"Cannot undo {action}."
                    try:
                        self.ui.notify("IRIS", result[:80])
                    except Exception:
                        pass
                else:
                    result = "Nothing to undo, Boss."

            elif name == "plan_task":
                goal = args.get("goal", "")
                if not goal:
                    result = "No goal provided."
                else:
                    self.ui.show_progress(goal[:40], 1)
                    r = await loop.run_in_executor(None, lambda: plan_and_execute(goal, self._simple_executor))
                    self.ui.complete_progress()
                    result = json.dumps(r, indent=2)

            elif name == "get_plan_status":
                plan_id = args.get("plan_id", "")
                p = get_multi_plan(plan_id)
                if p:
                    result = f"Plan {plan_id}: {p.status} ({sum(1 for t in p.tasks if t.status=='done')}/{len(p.tasks)} tasks done)"
                else:
                    result = f"Plan {plan_id} not found."

            elif name == "locate_on_screen":
                desc = args.get("description", "")
                if desc:
                    r = await loop.run_in_executor(None, lambda: vision_locate(desc))
                    result = json.dumps(r, indent=2)
                else:
                    result = "No description provided."

            elif name == "query_camera_vision":
                desc = args.get("description", "")
                if desc:
                    r = await loop.run_in_executor(None, lambda: vision_camera(desc))
                    result = json.dumps(r, indent=2)
                else:
                    result = "No description provided."

            elif name == "consolidate_memory":
                r = await loop.run_in_executor(None, consolidate_memory)
                result = "Memory consolidated." if r else "Nothing to consolidate."

            elif name == "get_episodic_memory":
                ctx = get_episodic_context()
                result = ctx or "No recent sessions found."

            elif name == "get_workflow_patterns":
                ctx = get_workflow_context()
                result = ctx or "No patterns detected yet."

            elif name == "toggle_autostart":
                state = args.get("state", "")
                if state == "on":
                    ok = enable_autostart()
                    result = "Autostart enabled." if ok else "Could not enable autostart."
                elif state == "off":
                    ok = disable_autostart()
                    result = "Autostart disabled." if ok else "Could not disable autostart."
                else:
                    result = "Usage: toggle_autostart with state='on' or 'off'."

            elif name == "get_autostart_status":
                enabled = is_autostart_enabled()
                result = f"Autostart is {'enabled' if enabled else 'disabled'}."

            elif name == "get_clipboard_intelligence":
                try:
                    from services.watcher_service import get_clipboard_intelligence
                    result = str(get_clipboard_intelligence())
                except Exception as e:
                    result = f"Clipboard intelligence error: {e}"

            elif name == "index_knowledge_base":
                path = args.get("path", "")
                pattern = args.get("pattern", "*.txt,*.md,*.py")
                p = Path(path)
                if p.is_file():
                    from services.vector_store import index_file
                    ok = index_file(str(p))
                    result = f"Indexed {p.name}." if ok else f"Failed to index {p.name}."
                elif p.is_dir():
                    from services.vector_store import index_directory
                    count = index_directory(str(p), pattern)
                    result = f"Indexed {count} files from {p.name}."
                else:
                    result = f"Path not found: {path}"

            elif name == "shutdown_iris":
                self.ui.write_log("SYS: Shutdown requested.")
                self.speak("Goodbye, Boss.")

                def _shutdown():
                    time.sleep(1)
                    os._exit(0)

                threading.Thread(target=_shutdown, daemon=True).start()
            elif name == "query_audit_log":
                from services.audit_trail import query_audit
                entries = query_audit(
                    tool_name=args.get("tool_name", ""),
                    keyword=args.get("keyword", ""),
                    limit=int(args.get("limit", 20)),
                )
                if not entries:
                    result = "No audit entries found."
                else:
                    lines = [f"Audit log ({len(entries)} entries):"]
                    for e in entries:
                        icon = "[OK]" if e.get("success") else "[FAIL]"
                        t = e.get("time", "?")[11:19]
                        lines.append(f"  {icon} {t} {e.get('name','?')}")
                    result = "\n".join(lines[:25])

            else:
                _plugin_handlers = get_plugin_handlers()
                if name in _plugin_handlers:
                    handler = _plugin_handlers[name]
                    r = await loop.run_in_executor(None, lambda: handler(args, self.ui, self.speak))
                    result = r or "Done."
                else:
                    result = f"Unknown tool: {name}"

            _tool_success = True

        except Exception as e:
            from services.audit_trail import log_entry as _log_entry
            _log_entry("error", name, dict(args), str(e), False, 0, None)
            result = f"Tool '{name}' failed: {e}"
            traceback.print_exc()
            self.speak_error(name, e)

        elapsed = int((time.time() - _start_time) * 1000)
        record_usage(name, _tool_success, elapsed)
        _analytics.track_tool_usage(name, elapsed, _tool_success)
        from services.audit_trail import log_entry as _log_entry
        _log_entry("tool", name, dict(args), result, _tool_success, elapsed, True)
        self.ui.push_audit(f"{'[OK]' if _tool_success else '[FAIL]'} {name} ({elapsed}ms)")

        if not self.ui.muted:
            self.ui.set_state("LISTENING")

        print(f"[IRIS] --> {name} -> {str(result)[:80]} ({elapsed}ms)")

        return types.FunctionResponse(
            id=fc.id, name=name,
            response={"result": result}
        )

    async def _send_realtime(self):
        while True:
            msg = await self.out_queue.get()
            if msg.get("speech_ended"):
                self._vad.reset()
                await self.session.send_client_content(
                    turns=types.Content(role='user', parts=[types.Part(text='')]),
                    turn_complete=True,
                )
            else:
                await self.session.send_realtime_input(media={"data": msg["audio"], "mime_type": msg.get("mime_type", "audio/pcm")})

    async def _listen_audio(self):
        print("[IRIS] 🎤 Mic started (VAD + noise gate active)")
        loop = asyncio.get_event_loop()

        def callback(indata, frames, time_info, status):
            with self._speaking_lock:
                iris_speaking = self._is_speaking
            if not iris_speaking and not self.ui.muted:
                data = indata.tobytes()
                vad = self._vad.process_chunk(data)
                if vad["send"]:
                    try:
                        loop.call_soon_threadsafe(
                            self.out_queue.put_nowait,
                            {"audio": vad["audio"], "mime_type": "audio/pcm", "speech_ended": False}
                        )
                    except asyncio.QueueFull:
                        pass
                if self._vad.speech_ended():
                    try:
                        loop.call_soon_threadsafe(
                            self.out_queue.put_nowait,
                            {"audio": b"", "mime_type": "audio/pcm", "speech_ended": True}
                        )
                    except asyncio.QueueFull:
                        pass
            else:
                self._vad.reset()

        try:
            with sd.InputStream(
                samplerate=SEND_SAMPLE_RATE,
                channels=CHANNELS,
                dtype="int16",
                blocksize=CHUNK_SIZE,
                callback=callback,
            ):
                print("[IRIS] 🎤 Mic stream open")
                while True:
                    await asyncio.sleep(0.1)
        except Exception as e:
            print(f"[IRIS] [FAIL] Mic: {e}")
            raise

    async def _receive_audio(self):
        print("[IRIS] 👂 Recv started")
        await asyncio.sleep(1)
        out_buf, in_buf = [], []

        try:
            while True:
                async for response in self.session.receive():
                    if response.data:
                        self.audio_in_queue.put_nowait(response.data)

                    if response.server_content:
                        sc = response.server_content

                        if sc.output_transcription and sc.output_transcription.text:
                            self.set_speaking(True)
                            txt = sc.output_transcription.text.strip()
                            if txt:
                                out_buf.append(txt)

                        if sc.input_transcription and sc.input_transcription.text:
                            txt = sc.input_transcription.text.strip()
                            if txt:
                                in_buf.append(txt)

                        if sc.turn_complete:
                            full_in = " ".join(in_buf).strip()
                            full_out = " ".join(out_buf).strip()
                            full_out = _apply_personality(full_out)

                            self.set_speaking(False)

                            if full_in:
                                self.ui.write_log(f"You: {full_in}")
                            in_buf = []

                            if full_out:
                                self.ui.write_log(f"Iris: {full_out}")
                            out_buf = []

                            if full_in and len(full_in) > 5:
                                threading.Thread(
                                    target=_update_memory_async,
                                    args=(full_in, full_out),
                                    daemon=True
                                ).start()
                                save_turn(full_in, full_out)
                                fire_event("user_message", {"text": full_in})
                                cat, _ = RequestClassifier.classify(full_in)
                                _analytics.track_command(full_in, cat.value, 0.0, True)
                                try:
                                    log_interaction(self._current_session_id, full_in, full_out, [])
                                except Exception:
                                    pass
                                try:
                                    learn_from_interaction(full_in, [])
                                except Exception:
                                    pass
                            try:
                                _detect_name_preference(full_in)
                            except Exception:
                                pass
                            _event_bus.publish(EventType.AGENT_STATUS, {"state": "turn_complete"})

                    if response.tool_call:
                        tool_names = [fc.name for fc in response.tool_call.function_calls]
                        fn_responses = []
                        for fc in response.tool_call.function_calls:
                            name = fc.name
                            args = dict(fc.args or {})
                            _event_bus.publish(EventType.AGENT_TOOL_CALL, {"name": name, "args": args})
                            fr = await self._execute_tool(fc)
                            fn_responses.append(fr)
                        await self.session.send_tool_response(
                            function_responses=fn_responses
                        )
                        try:
                            learn_from_interaction(f"tool:{','.join(tool_names)}", tool_names)
                        except Exception:
                            pass

        except Exception as e:
            print(f"[IRIS] [FAIL] Recv: {e}")
            traceback.print_exc()
            raise

    async def _play_audio(self):
        print("[IRIS] 🔊 Play started")
        loop = asyncio.get_event_loop()

        stream = sd.RawOutputStream(
            samplerate=RECEIVE_SAMPLE_RATE,
            channels=CHANNELS,
            dtype="int16",
            blocksize=CHUNK_SIZE,
        )
        stream.start()
        try:
            while True:
                chunk = await self.audio_in_queue.get()
                await asyncio.to_thread(stream.write, chunk)
        except Exception as e:
            print(f"[IRIS] [FAIL] Play: {e}")
            raise
        finally:
            self.set_speaking(False)
            stream.stop()
            stream.close()

    async def run(self):
        client = genai.Client(
            api_key=_get_api_key(),
            http_options={"api_version": "v1beta"}
        )

        retry_delay = 3
        max_retries = 30
        retries = 0

        while retries < max_retries:
            try:
                print("[IRIS] 🔌 Connecting...")
                self.ui.set_state("THINKING")
                config = self._build_config()

                async with (
                    client.aio.live.connect(model=LIVE_MODEL, config=config) as session,
                    asyncio.TaskGroup() as tg,
                ):
                    self.session        = session
                    self._loop          = asyncio.get_event_loop()
                    self.audio_in_queue = asyncio.Queue()
                    self.out_queue      = asyncio.Queue()

                    self._current_session_id = log_session_start()

                    from services.long_term_memory import init_activity_tracking
                    init_activity_tracking()

                    from services.session_manager import create_session
                    from services.context_service import set_use_session_mgr
                    set_use_session_mgr(True)
                    create_session()

                    print("[IRIS] [OK] Connected. Session: " + self._current_session_id)
                    _event_bus.publish(EventType.AGENT_STARTED, {"status": "online", "session_id": self._current_session_id})
                    start_autonomous_loop(self.ui, self.ui.write_log)
                    start_ambient_watcher()
                    try:
                        from services.feature_flags import is_enabled
                        if is_enabled("suggestions"):
                            from services.suggestion_engine import start as start_suggestions
                            start_suggestions()
                    except Exception:
                        pass
                    try:
                        from services.feature_flags import is_enabled as _feat
                        if _feat("system_health"):
                            from services.system_health import start as start_health
                            from agent.task_queue import get_queue
                            start_health()
                            try:
                                from services.system_health import set_queue_size_fn
                                set_queue_size_fn(lambda: get_queue().pending_count())
                            except Exception:
                                pass
                    except Exception:
                        pass
                    self.ui.set_state("LISTENING")
                    self.ui.write_log("SYS: IRIS online.")
                    self.speak(random.choice([
                        "Ready when you are, Boss.",
                        "Good to see you, Boss. What's on the agenda?",
                        "What are we working on today, Boss?",
                        "Hello again, Boss. I'm all set.",
                        "Right here when you need me, Boss.",
                        "Welcome back, Boss. Let's get to it.",
                    ]))
                    retries = 0
                    retry_delay = 3

                    tg.create_task(self._send_realtime())
                    tg.create_task(self._listen_audio())
                    tg.create_task(self._receive_audio())
                    tg.create_task(self._play_audio())
                    
            except Exception as e:
                print(f"[IRIS] [!] {e}")
                _event_bus.publish(EventType.AGENT_ERROR, {"error": str(e)})
                traceback.print_exc()
                retries += 1

            try:
                log_session_end(self._current_session_id, "session disconnected")
            except Exception:
                pass
            try:
                from services.session_manager import end_session
                end_session()
            except Exception:
                pass
            _event_bus.publish(EventType.AGENT_FINISHED, {})
            self.set_speaking(False)
            self.ui.set_state("THINKING")
            print(f"[IRIS] 🔄 Reconnecting in {retry_delay}s ({retries}/{max_retries})...")
            await asyncio.sleep(retry_delay)
            retry_delay = min(retry_delay * 2, 30)

        self.ui.write_log("SYS: Connection failed after 30 retries.")

def _on_clipboard(text: str):
    fire_event("clipboard", {"text": text})


_last_idle_notify = 0.0

def _on_idle(seconds: int):
    global _last_idle_notify
    fire_event("idle", {"seconds": seconds})
    now = time.time()
    if seconds > 300 and now - _last_idle_notify > 1800:
        _last_idle_notify = now
        notify("IRIS", f"You've been idle for {seconds // 60} minutes. Need anything?")


def main():
    ui = IrisUI()

    start_watchers()
    set_clipboard_callback(_on_clipboard)
    set_idle_callback(_on_idle, idle_seconds=120)

    if start_remote_api:
        try:
            start_remote_api(port=8765)
        except Exception:
            pass

    if start_hotkeys:
        try:
            set_hotkey_callbacks(
                toggle_ui=ui.toggle,
                toggle_mute=ui.toggle_mute,
            )
            start_hotkeys()
        except Exception:
            pass

    def runner():
        ui.wait_for_api_key()
        set_notify_handler(ui.notify)
        ai = IrisLive(ui)
        try:
            asyncio.run(ai.run())
        except KeyboardInterrupt:
            print("\n🔴 Shutting down...")

    threading.Thread(target=runner, daemon=True).start()
    ui.root.mainloop()


if __name__ == "__main__":
    main()