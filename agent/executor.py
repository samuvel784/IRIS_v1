import json
import re
import sys
import threading
import time
import subprocess
import tempfile
import os
from pathlib import Path
from typing import Callable

from google import genai
from google.genai import types

from agent.planner       import create_plan, replan
from agent.error_handler import analyze_error, generate_fix, ErrorDecision

try:
    from services.event_bus import EventType, get_bus as _get_bus
except Exception:
    EventType = None
    _get_bus = lambda: None

try:
    from core.verifier import verify, can_verify
except Exception:
    verify = lambda *a: {"verified": True, "method": "none"}
    can_verify = lambda n: False

try:
    from core.capability_registry import needs_confirmation
except Exception:
    needs_confirmation = lambda n: False

try:
    from core.tool_discovery import discover, get_handler
except Exception:
    def discover(**kw): return None
    get_handler = lambda n: None

try:
    from services.model_router import IntentEngine, IntentResult
except Exception:
    IntentEngine = None
    IntentResult = None

try:
    from services.system_health import get_load_level
except Exception:
    get_load_level = lambda: "low"

_current_intent = None


def get_base_dir() -> Path:
    if getattr(sys, "frozen", False):
        return Path(sys.executable).parent
    return Path(__file__).resolve().parent.parent


BASE_DIR        = get_base_dir()


def _get_api_key() -> str:
    from services.secure_config import load_config
    return load_config().get("gemini_api_key", "")

def _run_generated_code(description: str, speak: Callable | None = None) -> str:
    if speak:
        speak("Writing custom code for this task, Boss.")

    home      = Path.home()
    desktop   = home / "Desktop"
    downloads = home / "Downloads"
    documents = home / "Documents"

    if not desktop.exists():
        try:
            import winreg
            key     = winreg.OpenKey(winreg.HKEY_CURRENT_USER,
                r"Software\Microsoft\Windows\CurrentVersion\Explorer\Shell Folders")
            desktop = Path(winreg.QueryValueEx(key, "Desktop")[0])
        except Exception:
            pass

    client = genai.Client(api_key=_get_api_key())

    try:
        response = client.models.generate_content(
            model="gemini-2.5-flash",
            contents=f"Write Python code to accomplish this task:\n\n{description}",
            config=types.GenerateContentConfig(system_instruction=(
                "You are an expert Python developer. "
                "Write clean, complete, working Python code. "
                "Use standard library + common packages. "
                "Install missing packages with subprocess + pip if needed. "
                "Return ONLY the Python code. No explanation, no markdown, no backticks.\n\n"
                f"SYSTEM PATHS:\n"
                f"  Desktop   = r'{desktop}'\n"
                f"  Downloads = r'{downloads}'\n"
                f"  Documents = r'{documents}'\n"
                f"  Home      = r'{home}'\n"
            ))
        )
        code = response.text.strip()
        code = re.sub(r"```(?:python)?", "", code).strip().rstrip("`").strip()

        with tempfile.NamedTemporaryFile(
            mode="w", suffix=".py", delete=False, encoding="utf-8"
        ) as f:
            f.write(code)
            tmp_path = f.name

        result = subprocess.run(
            [sys.executable, tmp_path],
            capture_output=True, text=True,
            timeout=120, cwd=str(Path.home())
        )

        try:
            os.unlink(tmp_path)
        except Exception:
            pass

        output = result.stdout.strip()
        error  = result.stderr.strip()

        if result.returncode == 0 and output:
            return output
        elif result.returncode == 0:
            return "Task completed successfully."
        elif error:
            raise RuntimeError(f"Code error: {error[:400]}")
        return "Completed."

    except subprocess.TimeoutExpired:
        raise RuntimeError("Generated code timed out after 120 seconds.")
    except RuntimeError:
        raise
    except Exception as e:
        raise RuntimeError(f"Generated code failed: {e}")

def _inject_context(params: dict, tool: str, step_results: dict, goal: str = "") -> dict:
    if not step_results:
        return params

    params = dict(params)

    if tool == "file_controller" and params.get("action") in ("write", "create_file"):
        content = params.get("content", "")
        if not content or len(content) < 50:
            all_results = [
                v for v in step_results.values()
                if v and len(v) > 100 and v not in ("Done.", "Completed.")
            ]
            if all_results:
                combined = "\n\n---\n\n".join(all_results)
                translated = _translate_to_goal_language(combined, goal)
                params["content"] = translated

    return params
def _detect_language(text: str) -> str:
    client = genai.Client(api_key=_get_api_key())
    try:
        response = client.models.generate_content(
            model="gemini-2.5-flash-lite",
            contents=(
                f"What language is this text written in? "
                f"Reply with ONLY the language name in English (e.g. Turkish, English, French).\n\n"
                f"Text: {text[:200]}"
            )
        )
        return response.text.strip()
    except Exception:
        return "English"


def _translate_to_goal_language(content: str, goal: str) -> str:
    if not goal:
        return content
    try:
        client = genai.Client(api_key=_get_api_key())

        target_lang = _detect_language(goal)

        prompt = (
            f"You are a professional translator. "
            f"Translate the following text into {target_lang}.\n"
            f"IMPORTANT:\n"
            f"- Translate EVERYTHING, leave nothing in English\n"
            f"- Keep all facts, numbers, and data intact\n"
            f"- Keep the structure and formatting\n"
            f"- Output ONLY the translated text, nothing else\n\n"
            f"Text to translate:\n{content[:4000]}"
        )
        response = client.models.generate_content(
            model="gemini-2.5-flash",
            contents=prompt
        )
        translated = response.text.strip()
        return translated
    except Exception as e:
        print(f"[Executor] [!] Translation failed: {e}")
        return content

def _check_result(result: str | None, tool: str) -> str:
    """Ensure result is a non-empty string and flag obvious errors."""
    if not result:
        return f"{tool} returned no result."
    if result.startswith("ERROR:") or result.startswith("Error:") or result.startswith("error:"):
        print(f"[Executor] [!] {tool} reported: {result[:100]}")
    return result


def _publish(event_type: str, data: dict):
    bus = _get_bus()
    if bus and EventType:
        try:
            bus.publish(event_type, data)
        except Exception:
            pass


# Aliases: tool names that don't match their module/function names
_TOOL_ALIASES = {
    "send_email": lambda params: __import__("actions.email_client", fromlist=["send_email"]).send_email(
        to=params.get("to", ""),
        subject=params.get("subject", ""),
        body=params.get("body", ""),
        cc=params.get("cc", ""),
    ),
    "read_email": lambda params: __import__("actions.email_client", fromlist=["read_emails"]).read_emails(
        folder=params.get("folder", "INBOX"),
        limit=int(params.get("limit", 5)),
    ),
    "weather_report": lambda params: __import__("actions.weather_report", fromlist=["weather_action"]).weather_action(
        parameters=params, player=None,
    ),
}


def _call_tool(tool: str, parameters: dict, speak: Callable | None) -> str:
    _publish(EventType.TOOL_STARTED, {"name": tool, "args": parameters})

    if tool == "generated_code":
        description = parameters.get("description", "")
        if not description:
            raise ValueError("generated_code requires a 'description' parameter.")
        return _run_generated_code(description, speak=speak)

    if tool in _TOOL_ALIASES:
        try:
            return _check_result(_TOOL_ALIASES[tool](parameters), tool)
        except Exception as e:
            return f"ERROR: {tool} failed: {e}"

    handler = get_handler(tool)
    if handler:
        try:
            result = handler(parameters)
            return _check_result(result, tool)
        except TypeError:
            try:
                result = handler(parameters=parameters, player=None, speak=speak)
                return _check_result(result, tool)
            except TypeError:
                try:
                    result = handler(parameters=parameters, player=None)
                    return _check_result(result, tool)
                except Exception as e2:
                    return f"ERROR: {tool} failed: {e2}"
        except Exception as e:
            return f"ERROR: {tool} failed: {e}"

    discover()
    handler = get_handler(tool)
    if handler:
        try:
            return _check_result(handler(parameters), tool)
        except Exception as e:
            return f"ERROR: {tool} failed: {e}"

    print(f"[Executor] [!] Unknown tool '{tool}' -- cannot execute")
    return f"ERROR: Unknown tool '{tool}' in plan. Cannot execute this step."

class AgentExecutor:

    MAX_REPLAN_ATTEMPTS = 2

    def execute(
        self,
        goal:              str,
        speak:             Callable | None        = None,
        cancel_flag:       threading.Event | None = None,
        progress_callback: Callable | None        = None,
    ) -> str:
        discover()

        intent = None
        if IntentEngine:
            intent = IntentEngine.resolve(goal)
            load = get_load_level()
            if load == "high" and intent.requires_llm and intent.confidence >= 0.85:
                intent.routing = "direct_tool"
                intent.requires_llm = False

        global _current_intent
        _current_intent = intent

        if intent and intent.routing == "fast_command":
            try:
                from services.command_registry import resolve as cmd_resolve
                ok, cmd_result, _ = cmd_resolve(goal)
                if ok:
                    _publish(EventType.TASK_COMPLETED, {"goal": goal[:100], "routing": "fast_command"})
                    return str(cmd_result)
            except Exception:
                pass

        replan_attempts = 0
        completed_steps = []
        step_results    = {} 
        plan            = create_plan(goal)

        if progress_callback:
            steps_tmp = plan.get("steps", [])
            progress_callback(0, len(steps_tmp), "Planning...", 0)

        while True:
            steps = plan.get("steps", [])

            if not steps:
                msg = "I couldn't create a valid plan for this task, Boss."
                if speak: speak(msg)
                return msg

            success      = True
            failed_step  = None
            failed_error = ""
            step_times   = []

            for i, step in enumerate(steps):
                if cancel_flag and cancel_flag.is_set():
                    if speak: speak("Task cancelled, Boss.")
                    return "Task cancelled."

                step_num = step.get("step", "?")
                tool     = step.get("tool", "generated_code")
                desc     = step.get("description", "")
                params   = step.get("parameters", {})

                params = _inject_context(params, tool, step_results, goal=goal)

                avg_time = (sum(step_times) / len(step_times)) if step_times else 0
                if progress_callback:
                    progress_callback(i + 1, len(steps), desc[:50], avg_time)

                attempt = 1
                step_ok = False

                if needs_confirmation(tool):
                    destructive_actions = {"delete", "shutdown", "restart", "disconnect"}
                    action = params.get("action", "")
                    if action in destructive_actions:
                        print(f"[Executor] [!] {tool} ({action}) requires confirmation -- skipping")
                        _publish(EventType.TOOL_STARTED, {"name": tool, "args": params})
                        _publish(EventType.TOOL_FAILED, {"name": tool, "reason": "Confirmation required", "action": action})
                        step_results[step_num] = f"ERROR: {tool} ({action}) blocked — confirmation required."
                        completed_steps.append(step)
                        step_ok = True
                        break

                while attempt <= 3:
                    if cancel_flag and cancel_flag.is_set():
                        break
                    try:
                        step_start = time.time()
                        result = _call_tool(tool, params, speak)
                        step_times.append(time.time() - step_start)
                        step_results[step_num] = result
                        completed_steps.append(step)
                        step_ok = True
                        if can_verify(tool):
                            ver = verify(tool, result, params)
                            _publish(EventType.VERIFICATION_COMPLETED, {"tool": tool, **ver})
                        duration_ms = int((time.time() - step_start) * 1000)
                        _publish(EventType.TOOL_COMPLETED, {
                            "name": tool, "result": result[:200] if result else "",
                            "duration_ms": duration_ms, "status": "completed",
                            "intent": _current_intent.original_text[:100] if _current_intent else "",
                        })
                        try:
                            from services.system_health import record_latency
                            record_latency(duration_ms)
                        except Exception:
                            pass
                        break

                    except Exception as e:
                        error_msg = str(e)
                        duration_ms = int((time.time() - step_start) * 1000)
                        _publish(EventType.TOOL_FAILED, {
                            "name": tool, "error": error_msg, "attempt": attempt,
                            "duration_ms": duration_ms, "status": "failed",
                            "intent": _current_intent.original_text[:100] if _current_intent else "",
                        })
                        print(f"[Executor] [FAIL] Step {step_num} attempt {attempt} failed: {error_msg}")

                        recovery = analyze_error(step, error_msg, attempt=attempt)
                        decision = recovery["decision"]
                        user_msg = recovery.get("user_message", "")

                        if speak and user_msg:
                            speak(user_msg)

                        if decision == ErrorDecision.RETRY:
                            attempt += 1
                            import time; time.sleep(2)
                            continue

                        elif decision == ErrorDecision.SKIP:
                            completed_steps.append(step)
                            step_ok = True
                            break

                        elif decision == ErrorDecision.ABORT:
                            msg = f"Task aborted, Boss. {recovery.get('reason', '')}"
                            if speak: speak(msg)
                            return msg

                        else: 
                            fix_suggestion = recovery.get("fix_suggestion", "")
                            if fix_suggestion and tool != "generated_code":
                                try:
                                    fixed_step = generate_fix(step, error_msg, fix_suggestion)
                                    if speak: speak("Trying an alternative approach, Boss.")
                                    res = _call_tool(
                                        fixed_step["tool"],
                                        fixed_step["parameters"],
                                        speak
                                    )
                                    step_results[step_num] = res
                                    completed_steps.append(step)
                                    step_ok = True
                                    break
                                except Exception as fix_err:
                                    print(f"[Executor] [!] Fix failed: {fix_err}")

                            failed_step  = step
                            failed_error = error_msg
                            success      = False
                            break

                if not step_ok and not failed_step:
                    failed_step  = step
                    failed_error = "Max retries exceeded"
                    success      = False

                if not success:
                    break

            if success:
                avg_time = (sum(step_times) / len(step_times)) if step_times else 0
                if progress_callback:
                    progress_callback(len(steps), len(steps), "Generating report...", avg_time)
                return self._summarize(goal, completed_steps, speak)

            if replan_attempts >= self.MAX_REPLAN_ATTEMPTS:
                msg = f"Task failed after {replan_attempts} replan attempts, Boss."
                if speak: speak(msg)
                return msg

            if speak: speak("Adjusting my approach, Boss.")

            replan_attempts += 1
            plan = replan(goal, completed_steps, failed_step, failed_error)

    def _summarize(self, goal: str, completed_steps: list, speak: Callable | None) -> str:
        fallback = f"All done, Boss. Completed {len(completed_steps)} steps for: {goal[:60]}."
        try:
            client    = genai.Client(api_key=_get_api_key())
            steps_str = "\n".join(f"- {s.get('description', '')}" for s in completed_steps)
            prompt    = (
                f'User goal: "{goal}"\n'
                f"Completed steps:\n{steps_str}\n\n"
                "Write a single natural sentence summarizing what was accomplished. "
                "Address the user as 'Boss'. Be direct and positive."
            )
            response = client.models.generate_content(
                model="gemini-2.5-flash-lite",
                contents=prompt
            )
            summary  = response.text.strip()
            if speak: speak(summary)
            return summary
        except Exception:
            if speak: speak(fallback)
            return fallback