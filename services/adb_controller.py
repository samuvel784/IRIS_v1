import subprocess
import tempfile
import os
import xml.etree.ElementTree as ET
import re
import base64
import time

_APP_MAP = {
    "whatsapp": "com.whatsapp",
    "telegram": "org.telegram.messenger",
    "instagram": "com.instagram.android",
    "youtube": "com.google.android.youtube",
    "chrome": "com.android.chrome",
    "gmail": "com.google.android.gm",
    "maps": "com.google.android.apps.maps",
    "photos": "com.google.android.apps.photos",
    "spotify": "com.spotify.music",
    "dialer": "com.google.android.dialer",
    "phone": "com.google.android.dialer",
    "messages": "com.google.android.apps.messaging",
    "settings": "com.android.settings",
    "camera": "com.android.camera2",
    "clock": "com.google.android.deskclock",
    "calculator": "com.google.android.calculator",
    "playstore": "com.android.vending",
    "play store": "com.android.vending",
    "twitter": "com.twitter.android",
    "x": "com.twitter.android",
    "facebook": "com.facebook.katana",
    "linkedin": "com.linkedin.android",
    "snapchat": "com.snapchat.android",
    "reddit": "com.reddit.frontpage",
    "netflix": "com.netflix.mediaclient",
    "discord": "com.discord",
    "outlook": "com.microsoft.office.outlook",
    "zoom": "us.zoom.videomeetings",
    "whatsapp business": "com.whatsapp.w4b",
    "calendar": "com.google.android.calendar",
    "keep": "com.google.android.keep",
    "drive": "com.google.android.apps.docs",
    "sheets": "com.google.android.apps.sheets",
    "docs": "com.google.android.apps.docs",
    "meet": "com.google.android.apps.meetings",
    "duo": "com.google.android.apps.tachyon",
    "teams": "com.microsoft.teams",
    "uber": "com.ubercab",
    "swiggy": "in.swiggy.android",
    "zomato": "com.application.zomato",
    "amazon": "com.amazon.mShop.android.shopping",
    "flipkart": "com.flipkart.android",
}

_connected = False


def _adb(var_args: str) -> tuple[int, str, str]:
    try:
        r = subprocess.run(
            f"adb {var_args}",
            shell=True, capture_output=True, text=True, timeout=15
        )
        return r.returncode, r.stdout.strip(), r.stderr.strip()
    except FileNotFoundError:
        return -1, "", "adb not found"
    except subprocess.TimeoutExpired:
        return -2, "", "command timed out"


def _ensure_connected() -> str | None:
    global _connected
    if not _connected:
        code, out, err = _adb("devices")
        if "device" not in out or "offline" in out:
            return "Phone not connected. Say 'connect to my phone at [IP]' first."
        _connected = True
    return None


def _get_bounds(xml: str, **kwargs) -> dict | None:
    try:
        root = ET.fromstring(xml)
    except ET.ParseError:
        return None
    for node in root.iter():
        bounds = node.get("bounds", "")
        for key, val in kwargs.items():
            attr = node.get(key, "")
            if val.lower() in attr.lower():
                m = re.match(r"\[(\d+),(\d+)\]\[(\d+),(\d+)\]", bounds)
                if m:
                    x1, y1, x2, y2 = int(m[1]), int(m[2]), int(m[3]), int(m[4])
                    return {"x": (x1 + x2) // 2, "y": (y1 + y2) // 2,
                            "x1": x1, "y1": y1, "x2": x2, "y2": y2,
                            "text": node.get("text", ""),
                            "content_desc": node.get("content-desc", "")}
    return None


def _dump_ui() -> str | None:
    code, _, _ = _adb("shell uiautomator dump /sdcard/ui.xml")
    if code != 0:
        return None
    time.sleep(0.5)
    code, xml, _ = _adb("shell cat /sdcard/ui.xml")
    if code != 0:
        return None
    return xml


def _tap(x: int, y: int) -> bool:
    code, _, _ = _adb(f"shell input tap {x} {y}")
    return code == 0


def _type(text: str) -> bool:
    safe = text.replace(" ", "%s").replace("'", "\\'")
    code, _, _ = _adb(f'shell input text "{safe}"')
    if code != 0:
        for ch in text:
            if ch == " ":
                _adb("shell input keyevent 62")
            elif ch.isalnum():
                _adb(f'shell input text "{ch}"')
            else:
                _adb(f'shell input text "{ch}"')
            time.sleep(0.02)
    return code == 0


def _press_key(key_code: int) -> bool:
    code, _, _ = _adb(f"shell input keyevent {key_code}")
    return code == 0


def _wait(ms: int):
    time.sleep(ms / 1000)


def _keyevent(key: str) -> int:
    return {"enter": 66, "back": 4, "home": 3, "del": 67, "tab": 61}[key.lower()]


def is_available() -> dict:
    code, out, err = _adb("version")
    if code != 0 or not out:
        return {"success": False, "error": "ADB not found. Install from: https://developer.android.com/studio/releases/platform-tools", "fix": "winget install Google.ADB"}
    return {"success": True, "version": out.split()[-1] if out else "unknown"}


def connect(ip: str, port: int = 5555) -> dict:
    global _connected
    code, out, err = _adb(f"connect {ip}:{port}")
    if "connected" in out or "already" in out:
        _connected = True
        return {"success": True, "result": f"Connected to {ip}:{port}"}
    return {"success": False, "error": f"Failed to connect: {out} {err}", "fix": "Ensure Wireless Debugging is ON and pairing was done with 'adb pair'"}


def disconnect() -> dict:
    global _connected
    _connected = False
    code, out, err = _adb("disconnect")
    return {"success": True, "result": "Phone disconnected."}


def status() -> dict:
    err = _ensure_connected()
    if err:
        return {"success": False, "error": err}
    bat = get_battery()
    out = {"connected": True}
    if bat["success"]:
        out["battery"] = bat["result"]
    code, out2, _ = _adb("shell getprop ro.product.model")
    if code == 0 and out2:
        out["device"] = out2.strip()
    return {"success": True, "result": out}


def send_sms(number: str, message: str) -> dict:
    err = _ensure_connected()
    if err:
        return {"success": False, "error": err}
    safe_msg = message.replace("'", "\\'")
    code, out, err = _adb(f'shell am start -a android.intent.action.SENDTO -d sms:{number} --es sms_body "{safe_msg}" --ez exit_on_sent true')
    if code != 0:
        return {"success": False, "error": f"SMS failed: {err}"}
    _wait(500)
    _press_key(66)
    return {"success": True, "result": f"SMS sent to {number}"}


def make_call(number: str) -> dict:
    err = _ensure_connected()
    if err:
        return {"success": False, "error": err}
    code, out, err = _adb(f'shell am start -a android.intent.action.CALL -d tel:{number}')
    if code != 0:
        return {"success": False, "error": f"Call failed: {err}"}
    return {"success": True, "result": f"Calling {number}..."}


def open_app(app_name: str) -> dict:
    err = _ensure_connected()
    if err:
        return {"success": False, "error": err}
    pkg = _APP_MAP.get(app_name.strip().lower())
    if not pkg:
        code, out, _ = _adb(f'shell pm list packages | findstr {app_name.lower()[:5]}')
        if code == 0 and out:
            out = out.replace("package:", "").strip()
            lines = [l for l in out.split("\n") if l.strip()]
            if lines:
                pkg = lines[0]
    if not pkg:
        return {"success": False, "error": f"App '{app_name}' not found in lookup or installed packages.",
                "fix": "Say 'search apps for [keyword]' to find the package name."}
    code, out, err = _adb(f"shell monkey -p {pkg} 1")
    if code != 0 or "error" in out.lower():
        return {"success": False, "error": f"Failed to open {app_name} ({pkg}): {out[:200]}"}
    return {"success": True, "result": f"Opened {app_name} on phone."}


def search_apps(query: str) -> dict:
    err = _ensure_connected()
    if err:
        return {"success": False, "error": err}
    code, out, _ = _adb(f"shell pm list packages")
    if code != 0:
        return {"success": False, "error": "Could not list packages"}
    matches = []
    for line in out.split("\n"):
        pkg = line.replace("package:", "").strip()
        if query.lower() in pkg.lower():
            human = None
            for name, p in _APP_MAP.items():
                if p == pkg:
                    human = name
                    break
            matches.append({"package": pkg, "name": human or pkg.split(".")[-1]})
    return {"success": True, "result": matches[:20]}


def get_contacts(name: str = "") -> dict:
    err = _ensure_connected()
    if err:
        return {"success": False, "error": err}
    code, out, _ = _adb(f'shell content query --uri content://contacts/phones')
    if code != 0 or not out:
        return {"success": False, "error": "Could not access contacts. Grant contacts permission via ADB: adb shell appops set com.android.shell READ_CONTACTS allow"}
    contacts = []
    for line in out.split("\n"):
        parts = line.split(",")
        contact_info = {}
        for p in parts:
            if "=" in p:
                k, v = p.split("=", 1)
                if "name" in k.lower():
                    contact_info["name"] = v.strip()
                if "number" in k.lower() or "phone" in k.lower():
                    contact_info["number"] = v.strip()
        if contact_info:
            contacts.append(contact_info)
    if name:
        contacts = [c for c in contacts if name.lower() in c.get("name", "").lower()]
    return {"success": True, "result": contacts[:50]}


def take_screenshot() -> dict:
    err = _ensure_connected()
    if err:
        return {"success": False, "error": err}
    code, data, err = _adb("exec-out screencap -p")
    if code != 0 or not data:
        return {"success": False, "error": f"Screenshot failed: {err}"}
    import base64
    if isinstance(data, str):
        data_bytes = data.encode("latin-1")
    else:
        data_bytes = data
    b64 = base64.b64encode(data_bytes).decode()
    return {"success": True, "result": {"base64": b64[:500] + "..." if len(b64) > 500 else b64,
                                        "size": len(b64),
                                        "mime": "image/png"}}


def get_battery() -> dict:
    err = _ensure_connected()
    if err:
        return {"success": False, "error": err}
    code, out, _ = _adb("shell dumpsys battery")
    if code != 0:
        return {"success": False, "error": "Could not read battery"}
    level = "unknown"
    status = "unknown"
    for line in out.split("\n"):
        if "level" in line:
            level = line.split(":")[-1].strip()
        if "status" in line:
            s = line.split(":")[-1].strip()
            status_map = {"1": "unknown", "2": "charging", "3": "discharging", "4": "not charging", "5": "full"}
            status = status_map.get(s, s)
    return {"success": True, "result": f"{level}% ({status})"}


def get_notifications() -> dict:
    err = _ensure_connected()
    if err:
        return {"success": False, "error": err}
    code, out, _ = _adb("shell dumpsys notification --noredact")
    if code != 0:
        return {"success": False, "error": "Could not read notifications"}
    notifs = []
    current = {}
    for line in out.split("\n"):
        if "NotificationRecord" in line:
            if current.get("title") or current.get("text"):
                notifs.append(current)
            current = {}
        if "tickerText" in line and "=" in line:
            current["text"] = line.split("=", 1)[-1].strip().strip('"')
        if "mTitle" in line or "title" in line.lower():
            parts = line.split("=")
            if len(parts) > 1:
                current["title"] = parts[-1].strip().strip('"')
    if current.get("title") or current.get("text"):
        notifs.append(current)
    return {"success": True, "result": notifs[:15]}


def type_text(text: str) -> dict:
    err = _ensure_connected()
    if err:
        return {"success": False, "error": err}
    ok = _type(text)
    return {"success": ok, "result": "Typed." if ok else "Could not type."}


def tap_label(label: str) -> dict:
    err = _ensure_connected()
    if err:
        return {"success": False, "error": err}
    xml = _dump_ui()
    if not xml:
        return {"success": False, "error": "Could not dump phone UI."}
    el = _get_bounds(xml, text=label)
    if not el:
        el = _get_bounds(xml, **{"content-desc": label})
    if not el:
        return {"success": False, "error": f"Could not find '{label}' on screen.",
                "report": f"Screen elements found. Try one of these visible labels instead."}
    _tap(el["x"], el["y"])
    return {"success": True, "result": f"Tapped '{label}'."}


def send_whatsapp(contact: str, message: str) -> dict:
    err = _ensure_connected()
    if err:
        return {"success": False, "error": err}
    steps = []
    def _step(desc, fn):
        steps.append(desc)
        return fn()

    r = _step("open WhatsApp", lambda: open_app("whatsapp"))
    if not r["success"]:
        return {"success": False, "error": r["error"], "step": "open_app", "steps_done": steps}
    _wait(1500)

    xml = _dump_ui()
    if not xml:
        return {"success": False, "error": "Could not dump UI after opening WhatsApp.", "step": "ui_dump", "steps_done": steps}
    el = _get_bounds(xml, **{"content-desc": "New chat"}) or _get_bounds(xml, text="New chat") or _get_bounds(xml, **{"content-desc": "Search"})
    if not el:
        return {"success": False, "error": "Could not find search/new chat button.", "step": "find_search", "steps_done": steps,
                "report": "WhatsApp opened but new chat button not found. The UI may have changed."}
    _tap(el["x"], el["y"])
    _wait(800)

    _type(contact)
    _wait(1000)

    xml = _dump_ui()
    if not xml:
        return {"success": False, "error": "Could not dump UI after searching contact.", "step": "ui_dump_2", "steps_done": steps}
    el = _get_bounds(xml, text=contact)
    if not el:
        root = ET.fromstring(xml)
        for node in root.iter():
            txt = node.get("text", "")
            if contact.lower() in txt.lower():
                bounds = node.get("bounds", "")
                m = re.match(r"\[(\d+),(\d+)\]\[(\d+),(\d+)\]", bounds)
                if m:
                    el = {"x": (int(m[1]) + int(m[3])) // 2, "y": (int(m[2]) + int(m[4])) // 2}
                    break
    if not el:
        return {"success": False, "error": f"Contact '{contact}' not found in WhatsApp.", "step": "find_contact", "steps_done": steps,
                "report": "The contact name may not match exactly. Say 'list my contacts' to see available names."}
    _tap(el["x"], el["y"])
    _wait(1000)

    xml = _dump_ui()
    if not xml:
        return {"success": False, "error": "Could not dump UI after selecting contact.", "step": "ui_dump_3", "steps_done": steps}
    el = _get_bounds(xml, **{"resource-id": "com.whatsapp:id/entry"})
    if not el:
        el = _get_bounds(xml, text="Type a message") or _get_bounds(xml, **{"content-desc": "Type a message"})
    if el:
        _tap(el["x"], el["y"])
        _wait(300)
    _type(message)
    _wait(500)

    xml = _dump_ui()
    if xml:
        el = _get_bounds(xml, **{"content-desc": "Send"}) or _get_bounds(xml, **{"resource-id": "com.whatsapp:id/send"})
        if el:
            _tap(el["x"], el["y"])
            return {"success": True, "result": f"WhatsApp message sent to {contact}.", "steps_done": steps}

    return {"success": False, "error": "Could not find send button.", "step": "send", "steps_done": steps,
            "report": "Message was typed but send button not found. You may need to tap Send manually."}


def send_message(app: str, contact: str, message: str) -> dict:
    if app.lower() in ("whatsapp", "wa"):
        return send_whatsapp(contact, message)
    err = _ensure_connected()
    if err:
        return {"success": False, "error": err}
    r = open_app(app)
    if not r["success"]:
        return r
    _wait(1500)
    return send_whatsapp(contact, message)
