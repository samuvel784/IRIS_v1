import platform
import psutil
import datetime

TOOL_NAME = "system_info"
TOOL_DESCRIPTION = "Returns detailed system information: OS, CPU, RAM, disk, battery, and uptime."
TOOL_PARAMETERS = {
    "category": {
        "type": "STRING",
        "description": "Info type: all | os | cpu | memory | disk | battery | uptime (default: all)"
    }
}
TOOL_REQUIRED = []


def handle(parameters: dict, player=None, speak=None) -> str:
    category = parameters.get("category", "all").lower()
    lines = []

    if category in ("all", "os"):
        uname = platform.uname()
        lines.append(f"OS: {uname.system} {uname.release} ({uname.version})")
        lines.append(f"Machine: {uname.machine}")
        lines.append(f"Processor: {uname.processor or platform.processor()}")

    if category in ("all", "cpu"):
        lines.append(f"CPU: {psutil.cpu_count(logical=False)} physical, {psutil.cpu_count()} logical cores")
        lines.append(f"CPU Usage: {psutil.cpu_percent(interval=0.5)}%")
        lines.append(f"CPU Frequency: {psutil.cpu_freq().current:.0f} MHz")

    if category in ("all", "memory"):
        mem = psutil.virtual_memory()
        lines.append(f"RAM: {mem.used // (1024**3)}GB / {mem.total // (1024**3)}GB ({mem.percent}%)")

    if category in ("all", "disk"):
        disk = psutil.disk_usage('/')
        lines.append(f"Disk: {disk.used // (1024**3)}GB / {disk.total // (1024**3)}GB ({disk.percent}%)")

    if category in ("all", "battery"):
        bat = psutil.sensors_battery()
        if bat:
            lines.append(f"Battery: {bat.percent}% {'(charging)' if bat.power_plugged else '(discharging)'}")
        else:
            lines.append("Battery: N/A (desktop)")

    if category in ("all", "uptime"):
        uptime = datetime.datetime.now() - datetime.datetime.fromtimestamp(psutil.boot_time())
        days = uptime.days
        hours = uptime.seconds // 3600
        minutes = (uptime.seconds % 3600) // 60
        lines.append(f"Uptime: {days}d {hours}h {minutes}m")

    return "\n".join(lines) if lines else f"Unknown category: {category}"
