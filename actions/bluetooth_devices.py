import subprocess
import re


def _run_powershell(script: str) -> str:
    try:
        r = subprocess.run(
            ["powershell", "-NoProfile", "-Command", script],
            capture_output=True, text=True, timeout=30
        )
        return r.stdout.strip()
    except Exception as e:
        return f"PowerShell error: {e}"


def list_devices() -> str:
    raw = _run_powershell(
        "Get-PnpDevice -Class Bluetooth | Select-Object Status, FriendlyName, InstanceId | Format-Table -HideTableHeaders"
    )
    if not raw or "error" in raw.lower():
        try:
            import bleak
            import asyncio

            async def scan():
                devices = await bleak.BleakScanner.discover(timeout=5)
                if not devices:
                    return "No Bluetooth devices found."
                lines = ["Bluetooth devices:"]
                for d in devices:
                    lines.append(f"  {d.name or 'Unknown'}  [{d.address}]")
                return "\n".join(lines)

            return asyncio.run(scan())
        except ImportError:
            return "No Bluetooth devices found. Install bleak for better discovery: pip install bleak"
    lines = ["Paired Bluetooth devices:"]
    for line in raw.split("\n"):
        line = line.strip()
        if line:
            parts = re.split(r"\s{2,}", line)
            if len(parts) >= 2:
                status = parts[0].strip()
                name = parts[1].strip()
                icon = "\U0001f7e2" if status == "OK" else "\U0001f534"
                lines.append(f"  {icon} {name}  ({status})")
    return "\n".join(lines) if len(lines) > 1 else "No paired Bluetooth devices found."


def discover() -> str:
    try:
        import bleak
        import asyncio

        async def scan():
            devices = await bleak.BleakScanner.discover(timeout=8)
            if not devices:
                return "No Bluetooth devices found nearby."
            lines = ["Nearby Bluetooth devices:"]
            for d in devices:
                rssi = f" ({d.rssi} dBm)" if d.rssi else ""
                lines.append(f"  {d.name or 'Unknown'}  [{d.address}]{rssi}")
            return "\n".join(lines)

        return asyncio.run(scan())
    except ImportError:
        return "Bluetooth discovery requires bleak. Run: pip install bleak"


def connect(address: str) -> str:
    raw = _run_powershell(f"""
        $node = Get-PnpDevice -Class Bluetooth | Where-Object {{ $_.InstanceId -like "*{address}*" }}
        if ($node) {{ Enable-PnpDevice -InstanceId $node.InstanceId -Confirm:$false; "Connected" }}
        else {{ "Device not found" }}
    """)
    if "Connected" in raw:
        return f"Connected to {address}."
    return raw or f"Could not connect to {address}. The device may not be paired."


def disconnect(address: str) -> str:
    raw = _run_powershell(f"""
        $node = Get-PnpDevice -Class Bluetooth | Where-Object {{ $_.InstanceId -like "*{address}*" }}
        if ($node) {{ Disable-PnpDevice -InstanceId $node.InstanceId -Confirm:$false; "Disconnected" }}
        else {{ "Device not found" }}
    """)
    if "Disconnected" in raw:
        return f"Disconnected {address}."
    return raw or f"Could not disconnect {address}."


def bluetooth_devices(parameters=None, response=None, player=None, session_memory=None) -> str:
    params = parameters or {}
    action = params.get("action", "list").strip().lower()
    if action == "list":
        return list_devices()
    elif action == "discover":
        return discover()
    elif action == "connect":
        return connect(params.get("address", ""))
    elif action == "disconnect":
        return disconnect(params.get("address", ""))
    return "Unknown action. Use: list, discover, connect, disconnect"
