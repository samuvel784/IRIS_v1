import time
import pyautogui

pyautogui.FAILSAFE = True
pyautogui.PAUSE = 0.08

_APP_WINDOW_TITLES = {
    "whatsapp": "WhatsApp",
    "telegram": "Telegram",
    "messenger": "Messenger",
    "discord": "Discord",
    "signal": "Signal",
}

_APP_WEB_URLS = {
    "whatsapp": "web.whatsapp.com",
    "telegram": "web.telegram.org",
    "messenger": "messenger.com",
    "discord": "discord.com/app",
    "instagram": "instagram.com/direct",
}

_PLATFORM_ALIASES = {
    "wp": "whatsapp", "wapp": "whatsapp",
    "ig": "instagram", "insta": "instagram",
    "tg": "telegram",
}


def _normalize(platform: str) -> str:
    p = platform.strip().lower()
    return _PLATFORM_ALIASES.get(p, p)


def _window_title(platform: str) -> str | None:
    return _APP_WINDOW_TITLES.get(_normalize(platform))


def _web_url(platform: str) -> str | None:
    return _APP_WEB_URLS.get(_normalize(platform))


# ── Window helpers ───────────────────────────────────────────────

def _find_window(title_fragment: str) -> bool:
    try:
        import pygetwindow as gw
        wins = gw.getWindowsWithTitle(title_fragment)
        if not wins:
            return False
        w = wins[0]
        if w.isMinimized:
            w.restore()
        w.activate()
        time.sleep(0.5)
        return True
    except Exception:
        return False


def _launch(app_name: str) -> bool:
    try:
        pyautogui.press("win")
        time.sleep(0.4)
        pyautogui.write(app_name, interval=0.04)
        time.sleep(0.6)
        pyautogui.press("enter")
        time.sleep(2.0)
        return True
    except Exception:
        return False


# ── Desktop (pywinauto → keystroke fallback) ─────────────────────

def _send_desktop(platform: str, receiver: str, message: str) -> dict:
    title = _window_title(platform)
    if not title:
        return {"ok": False, "result": f"No desktop app known for {platform}.", "step": "no_desktop_app"}

    if not _find_window(title):
        if not _launch(platform):
            return {"ok": False, "result": f"Could not open '{platform}'. It may not be installed.", "step": "launch"}
        time.sleep(1.5)
        if not _find_window(title):
            return {"ok": False, "result": f"'{platform}' window not found after launching. It may not be installed.", "step": "find_window"}

    pwa = _try_pywinauto(title, receiver, message)
    if pwa["ok"]:
        return pwa

    return _send_keystrokes(receiver, message)


def _try_pywinauto(window_title: str, receiver: str, message: str) -> dict:
    try:
        from pywinauto import Application
        app = Application(backend="uia").connect(title=window_title, timeout=5)
        win = app.window(title=window_title)

        edits = win.descendants(control_type="Edit")
        if len(edits) >= 1:
            edits[0].click_input()
            time.sleep(0.2)
            edits[0].type_keys(receiver, with_spaces=True)
            time.sleep(0.8)
            edits[0].type_keys("{ENTER}")
            time.sleep(0.6)

            if len(edits) >= 2:
                edits[-1].click_input()
                time.sleep(0.2)
                edits[-1].type_keys(message, with_spaces=True)
                time.sleep(0.2)
                edits[-1].type_keys("{ENTER}")
                return {"ok": True, "result": f"Message sent to {receiver} via {window_title}.", "step": ""}

        return {"ok": False, "result": "pywinauto could not find UI elements.", "step": "pywinauto_elements"}
    except Exception as e:
        return {"ok": False, "result": f"pywinauto error: {e}", "step": "pywinauto_error"}


def _send_keystrokes(receiver: str, message: str) -> dict:
    try:
        pyautogui.hotkey("ctrl", "f")
        time.sleep(0.4)
        pyautogui.hotkey("ctrl", "a")
        pyautogui.write(receiver, interval=0.04)
        time.sleep(0.8)
        pyautogui.press("enter")
        time.sleep(0.6)

        for _ in range(5):
            pyautogui.press("tab")
            time.sleep(0.15)

        pyautogui.hotkey("ctrl", "a")
        pyautogui.write(message, interval=0.03)
        time.sleep(0.2)
        pyautogui.press("enter")
        return {"ok": True, "result": f"Message sent to {receiver}.", "step": ""}
    except Exception as e:
        return {"ok": False, "result": f"Keystroke error: {e}", "step": "keystroke_send"}


# ── Web (Playwright) ─────────────────────────────────────────────

def _send_web(platform: str, receiver: str, message: str) -> dict:
    url = _web_url(platform)
    if not url:
        return {"ok": False, "result": f"No web version known for {platform}.", "step": "no_web_url"}

    try:
        from actions.browser_control import browser_control
        result = browser_control({
            "action": "send_message",
            "platform": platform,
            "receiver": receiver,
            "message": message,
            "url": url,
        })
        if "sent" in result.lower():
            return {"ok": True, "result": result, "step": ""}
        return {"ok": False, "result": result, "step": "web_send"}
    except Exception as e:
        return {"ok": False, "result": f"Web error: {e}", "step": "web_exception"}


# ── Smart orchestrator ───────────────────────────────────────────

def _send_smart(platform: str, receiver: str, message: str, player=None) -> str:
    norm = _normalize(platform)

    desktop = _send_desktop(norm, receiver, message)
    if desktop["ok"]:
        if player:
            player.write_log(f"[msg] Desktop: {desktop['result']}")
        return desktop["result"]

    fallback_reason = desktop["result"]
    notification = (
        f"Couldn't send via {norm.title()} desktop — {fallback_reason}. "
        f"Trying web version instead..."
    )
    if player:
        player.write_log(f"[msg] {notification}")
        player.write_log(f"[msg] {notification}")

    web = _send_web(norm, receiver, message)
    if web["ok"]:
        return f"{norm.title()} desktop wasn't accessible. {web['result']}"

    return (
        f"Failed to send message via both desktop and web. "
        f"Desktop: {fallback_reason}. Web: {web['result']}."
    )


# ── Public API ───────────────────────────────────────────────────

def send_message(parameters: dict, response=None, player=None, session_memory=None) -> str:
    params = parameters or {}
    receiver = params.get("receiver", "").strip()
    message_text = params.get("message_text", "").strip()
    platform = params.get("platform", "whatsapp").strip().lower()

    if not receiver:
        return "Please specify who to send the message to."
    if not message_text:
        return "Please specify what message to send."

    if player:
        player.write_log(f"[msg] Sending to {receiver} via {platform}...")

    result = _send_smart(platform, receiver, message_text, player=player)

    if player:
        player.write_log(f"[msg] {result}")

    return result
