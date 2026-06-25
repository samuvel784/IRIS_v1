import os
import platform
import subprocess

_WINDOWS = platform.system() == "Windows"

def get_process_list() -> dict:
    try:
        import psutil
        procs = []
        for p in psutil.process_iter(["pid", "name", "cpu_percent", "memory_percent"]):
            try:
                procs.append({"pid": p.info["pid"], "name": p.info["name"], "cpu": p.info["cpu_percent"], "mem": round(p.info["memory_percent"] or 0, 1)})
            except (psutil.NoSuchProcess, psutil.AccessDenied):
                pass
        procs.sort(key=lambda x: x.get("mem", 0), reverse=True)
        return {"processes": procs[:30], "total": len(procs)}
    except ImportError:
        result = subprocess.run(["tasklist", "/FO", "CSV", "/NH"], capture_output=True, text=True, timeout=10)
        lines = [l.strip().strip('"') for l in result.stdout.split("\n") if l.strip()][:30]
        return {"processes": lines, "note": "Install psutil for detailed info"}

def kill_process(pid: int) -> dict:
    try:
        import psutil
        p = psutil.Process(pid)
        name = p.name()
        p.terminate()
        p.wait(timeout=5)
        return {"success": True, "pid": pid, "name": name}
    except ImportError:
        result = subprocess.run(["taskkill", "/F", "/PID", str(pid)], capture_output=True, text=True, timeout=10)
        if result.returncode == 0:
            return {"success": True, "pid": pid}
        return {"error": result.stderr.strip() or f"Could not kill process {pid}"}
    except psutil.NoSuchProcess:
        return {"error": f"No process with PID {pid}"}

def get_battery_status() -> dict:
    try:
        import psutil
        batt = psutil.sensors_battery()
        if batt:
            return {"percent": batt.percent, "plugged_in": batt.power_plugged, "time_left_minutes": round(batt.secsleft / 60) if batt.secsleft != -1 else "Unknown"}
        return {"note": "No battery detected"}
    except ImportError:
        return {"error": "Install psutil for battery info"}
    except Exception as e:
        return {"error": str(e)}

def find_files(name: str, path: str = None) -> dict:
    import time as _time
    target = path or os.path.expanduser("~")
    results = []
    _deadline = _time.time() + 15  # 15s timeout
    try:
        for root, dirs, files in os.walk(target):
            if _time.time() > _deadline:
                break
            for f in files:
                if name.lower() in f.lower():
                    full = os.path.join(root, f)
                    try:
                        size = os.path.getsize(full)
                    except OSError:
                        size = 0
                    results.append({"name": f, "path": full, "size": _format_size(size)})
                    if len(results) >= 20:
                        break
            if len(results) >= 20:
                break
    except OSError:
        pass
    return {"query": name, "results": results, "count": len(results), "timed_out": _time.time() > _deadline}

def discover_applications() -> dict:
    if not _WINDOWS:
        return {"error": "Unsupported platform"}
    apps = []
    seen = set()
    start_menu = os.path.join(os.path.expanduser("~"), "AppData", "Roaming", "Microsoft", "Windows", "Start Menu", "Programs")
    common_start = os.path.join(os.environ.get("ProgramData", "C:\\ProgramData"), "Microsoft", "Windows", "Start Menu", "Programs")
    for base in [start_menu, common_start]:
        if not os.path.isdir(base):
            continue
        for root, dirs, files in os.walk(base):
            for f in files:
                if f.lower().endswith(".lnk"):
                    name = os.path.splitext(f)[0]
                    if name.lower() not in seen:
                        seen.add(name.lower())
                        apps.append({"name": name, "path": os.path.join(root, f), "source": "start_menu"})
    return {"applications": sorted(apps, key=lambda a: a["name"].lower()), "count": len(apps)}

def search_applications(query: str) -> dict:
    all_apps = discover_applications()
    if "error" in all_apps:
        return all_apps
    q = query.lower()
    results = [a for a in all_apps["applications"] if q in a["name"].lower()]
    return {"query": query, "results": results, "count": len(results)}

def close_application(name: str) -> dict:
    if not _WINDOWS:
        return {"error": "Unsupported platform"}
    try:
        result = subprocess.run(["taskkill", "/im", name], capture_output=True, text=True, timeout=10)
        if result.returncode == 0:
            return {"success": True, "name": name, "message": f"Sent close signal to {name}"}
        return {"error": result.stderr.strip() or f"Could not close {name}"}
    except Exception as e:
        return {"error": str(e)}

def lock_screen() -> dict:
    if not _WINDOWS:
        return {"error": "Unsupported platform"}
    try:
        subprocess.run(["rundll32.exe", "user32.dll,LockWorkStation"], timeout=5)
        return {"success": True}
    except Exception as e:
        return {"error": str(e)}

def get_clipboard() -> dict:
    try:
        import pyperclip
        text = pyperclip.paste()
        return {"text": text[:1000], "length": len(text)}
    except ImportError:
        import ctypes
        user32 = ctypes.windll.user32
        kernel32 = ctypes.windll.kernel32
        CF_UNICODETEXT = 13
        opened = user32.OpenClipboard(None)
        if not opened:
            return {"error": "Could not open clipboard"}
        try:
            handle = user32.GetClipboardData(CF_UNICODETEXT)
            if not handle:
                return {"note": "No text on clipboard"}
            ptr = kernel32.GlobalLock(handle)
            if not ptr:
                return {"error": "Could not lock clipboard handle"}
            try:
                text = ctypes.c_wchar_p(ptr).value
            finally:
                kernel32.GlobalUnlock(handle)
            text = (text or "")[:1000]
            return {"text": text, "length": len(text)}
        except Exception:
            return {"error": "Clipboard access unavailable. Install: pip install pyperclip"}
        finally:
            user32.CloseClipboard()

def set_clipboard(text: str) -> dict:
    try:
        import pyperclip
        pyperclip.copy(text)
        return {"success": True, "length": len(text)}
    except ImportError:
        return {"error": "Clipboard access unavailable. Install: pip install pyperclip"}

def get_active_window() -> dict:
    try:
        import pygetwindow as gw
        win = gw.getActiveWindow()
        if win:
            return {"title": win.title, "x": win.left, "y": win.top, "width": win.width, "height": win.height}
        return {"note": "No active window detected"}
    except ImportError:
        if not _WINDOWS:
            return {"error": "Install: pip install pygetwindow"}
        import ctypes
        user32 = ctypes.windll.user32
        handle = user32.GetForegroundWindow()
        length = user32.GetWindowTextLengthW(handle)
        buf = ctypes.create_unicode_buffer(length + 1)
        user32.GetWindowTextW(handle, buf, length + 1)
        return {"title": buf.value}

def open_file_location(path: str) -> dict:
    if not _WINDOWS:
        return {"error": "Unsupported platform"}
    try:
        subprocess.run(["explorer", "/select,", os.path.abspath(path)], timeout=5)
        return {"success": True, "path": path}
    except Exception as e:
        return {"error": str(e)}

def _format_size(size: int) -> str:
    for unit in ["B", "KB", "MB", "GB"]:
        if size < 1024:
            return f"{size:.1f} {unit}"
        size /= 1024
    return f"{size:.1f} TB"
