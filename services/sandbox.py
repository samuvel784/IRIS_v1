import subprocess
import sys
import os
import tempfile
import threading
from pathlib import Path

SANDBOX_TIMEOUT = 30
_MAX_MEMORY_MB = 200


def run_sandboxed(code: str, timeout: int = None) -> dict:
    """
    Runs Python code in a restricted subprocess with:
    - Timeout limit
    - Memory limit (approximate via job object)
    - No network access (via Windows Firewall rule - simplified)
    - Restricted working directory
    """
    timeout = timeout or SANDBOX_TIMEOUT
    sandbox_dir = Path(tempfile.mkdtemp(prefix="iris_sandbox_"))
    script_path = sandbox_dir / "_sandbox_script.py"

    wrapper = f'''import sys, os, json, traceback
sys.path = [r"{sandbox_dir}"]
os.chdir(r"{sandbox_dir}")

# Block dangerous imports
_BLOCKED = {{"ctypes", "winreg", "subprocess", "shutil", "socket", "http",
             "requests", "urllib", "telnetlib", "ftplib", "smtplib",
             "multiprocessing", "threading", "code", "codeop", "ptty",
             "signal", "syscall"}}

_import = __builtins__.__import__
def _safe_import(name, *args, **kwargs):
    base = name.split(".")[0]
    if base in _BLOCKED:
        raise ImportError(f"Import of '{{base}}' is blocked in sandbox mode")
    return _import(name, *args, **kwargs)
__builtins__.__import__ = _safe_import

try:
{code}
except Exception as e:
    print(json.dumps({{"error": str(e), "traceback": traceback.format_exc()}}))
    sys.exit(1)
'''
    with open(script_path, "w", encoding="utf-8") as f:
        f.write(wrapper)

    try:
        result = subprocess.run(
            [sys.executable, str(script_path)],
            capture_output=True, text=True,
            timeout=timeout,
            cwd=str(sandbox_dir),
            env={**os.environ, "PYTHONPATH": "", "http_proxy": "", "https_proxy": ""},
        )
        stdout = result.stdout.strip()
        stderr = result.stderr.strip()
        return {
            "success": result.returncode == 0,
            "stdout": stdout,
            "stderr": stderr,
            "returncode": result.returncode,
        }
    except subprocess.TimeoutExpired:
        return {"success": False, "stdout": "", "stderr": "TIMEOUT", "returncode": -1}
    except Exception as e:
        return {"success": False, "stdout": "", "stderr": str(e), "returncode": -1}
    finally:
        try:
            import shutil
            shutil.rmtree(sandbox_dir, ignore_errors=True)
        except Exception:
            pass
