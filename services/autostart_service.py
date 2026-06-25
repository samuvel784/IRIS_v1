import os
import sys


def _startup_path() -> str:
    return os.path.join(os.environ.get("APPDATA", ""), "Microsoft", "Windows", "Start Menu", "Programs", "Startup")


def is_autostart_enabled() -> bool:
    target = os.path.join(_startup_path(), "IRIS.lnk")
    return os.path.exists(target)


def enable_autostart():
    target = _startup_path()
    exe = sys.executable
    script = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "main.py"))
    if not os.path.exists(script):
        script = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "run_iris.bat"))
    try:
        import pythoncom
        from win32com.client import Dispatch
        pythoncom.CoInitialize()
        ws = Dispatch("WScript.Shell")
        shortcut = ws.CreateShortcut(os.path.join(target, "IRIS.lnk"))
        shortcut.TargetPath = exe
        shortcut.Arguments = f'"{script}"'
        shortcut.WorkingDirectory = os.path.dirname(script)
        shortcut.Description = "I.R.I.S. AI Assistant"
        shortcut.Save()
        return True
    except ImportError:
        return False
    except Exception:
        return False


def disable_autostart():
    target = os.path.join(_startup_path(), "IRIS.lnk")
    try:
        if os.path.exists(target):
            os.remove(target)
            return True
    except Exception:
        print("[WARN] autostart_service.py:44 except Exception:")
        pass
    return False
