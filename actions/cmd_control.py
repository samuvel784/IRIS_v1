import subprocess
import sys
import os
import tempfile
from pathlib import Path


def cmd_control(parameters=None, player=None, response=None) -> str:
    task = (parameters or {}).get("task", "").strip()
    if not task:
        return "I need a task description, Boss."

    code = _generate_code(task)
    if not code:
        return "I couldn't figure out how to do that, Boss."

    py_path = ""
    with tempfile.NamedTemporaryFile(mode="w", suffix=".py", delete=False, encoding="utf-8") as f:
        f.write(code)
        py_path = f.name

    bat_path = py_path + ".bat"
    try:
        with open(bat_path, "w", encoding="utf-8") as f:
            f.write(f'@echo off\n"{sys.executable}" "{py_path}"\npause\ndel "{py_path}"\ndel "%~f0"\n')
        subprocess.Popen(
            ["cmd", "/c", "start", "IRIS Task", bat_path],
            shell=True, cwd=str(Path.home())
        )
        return "Command running in a new terminal window, Boss."
    except Exception as e:
        try: os.unlink(py_path)
        except Exception:
            pass
        try: os.unlink(bat_path)
        except Exception:
            pass
        return f"Error: {e}"

def _generate_code(task: str) -> str:
    try:
        from google import genai
        from google.genai import types
    except ImportError:
        return _fallback_code(task)

    try:
        from services.secure_config import load_config
        api_key = load_config().get("gemini_api_key", "")
        if not api_key:
            return _fallback_code(task)
    except Exception:
        return _fallback_code(task)

    client = genai.Client(api_key=api_key)
    try:
        resp = client.models.generate_content(
            model="gemini-2.5-flash",
            contents=f"Write Python code to do this task on Windows:\n{task}",
            config=types.GenerateContentConfig(system_instruction=(
                "You are an expert Windows automation engineer. "
                "Write clean, safe, complete Python code using standard library only. "
                "Use pathlib, subprocess, os, shutil as needed. "
                "Return ONLY the Python code. No markdown, no explanation."
            ))
        )
        code = resp.text.strip()
        import re
        code = re.sub(r"```(?:python)?", "", code).strip().rstrip("`").strip()
        return code
    except Exception:
        return _fallback_code(task)


def _fallback_code(task: str) -> str:
    import shlex
    safe = shlex.quote(task)
    return f'''
import subprocess, sys
try:
    r = subprocess.run(["cmd", "/c", {safe}], capture_output=True, text=True, timeout=30)
    print(r.stdout.strip() or "Done.")
except Exception as e:
    print(f"Error: {{e}}")
    sys.exit(1)
'''
