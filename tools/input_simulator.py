import ctypes
import ctypes.wintypes
import platform
import time
from typing import Optional

_WINDOWS = platform.system() == "Windows"
user32 = None
kernel32 = None

if _WINDOWS:
    user32 = ctypes.windll.user32
    kernel32 = ctypes.windll.kernel32

MOUSEEVENTF_MOVE = 0x0001
MOUSEEVENTF_LEFTDOWN = 0x0002
MOUSEEVENTF_LEFTUP = 0x0004
MOUSEEVENTF_RIGHTDOWN = 0x0008
MOUSEEVENTF_RIGHTUP = 0x0010
MOUSEEVENTF_MIDDLEDOWN = 0x0020
MOUSEEVENTF_MIDDLEUP = 0x0040
MOUSEEVENTF_WHEEL = 0x0800
MOUSEEVENTF_ABSOLUTE = 0x8000

KEYEVENTF_KEYDOWN = 0x0000
KEYEVENTF_KEYUP = 0x0002

SM_XVIRTUALSCREEN = 76
SM_YVIRTUALSCREEN = 77
SM_CXVIRTUALSCREEN = 78
SM_CYVIRTUALSCREEN = 79

VK_MAP = {
    "enter": 0x0D, "escape": 0x1B, "tab": 0x09, "backspace": 0x08,
    "delete": 0x2E, "insert": 0x2D, "home": 0x24, "end": 0x23,
    "pageup": 0x21, "pagedown": 0x22, "up": 0x26, "down": 0x28,
    "left": 0x25, "right": 0x27, "space": 0x20, "control": 0x11,
    "ctrl": 0x11, "alt": 0x12, "shift": 0x10, "win": 0x5B,
    "f1": 0x70, "f2": 0x71, "f3": 0x72, "f4": 0x73, "f5": 0x74,
    "f6": 0x75, "f7": 0x76, "f8": 0x77, "f9": 0x78, "f10": 0x79,
    "f11": 0x7A, "f12": 0x7B,
}

VK_ALPHA = {chr(ord('a') + i): 0x41 + i for i in range(26)}
VK_NUMS = {str(i): 0x30 + i for i in range(10)}
VK_SHIFT_CHARS = {
    '~': 0xC0, '!': 0x31, '@': 0x32, '#': 0x33, '$': 0x34,
    '%': 0x35, '^': 0x36, '&': 0x37, '*': 0x38, '(': 0x39,
    ')': 0x30, '_': 0xBD, '+': 0xBB, '{': 0xDB, '}': 0xDD,
    ':': 0xBA, '"': 0xDE, '<': 0xBC, '>': 0xBE, '?': 0xBF,
    '|': 0xDC,
}
VK_UNSHIFTED = {
    '`': 0xC0, '-': 0xBD, '=': 0xBB, '[': 0xDB, ']': 0xDD,
    '\\': 0xDC, ';': 0xBA, '\'': 0xDE, ',': 0xBC, '.': 0xBE,
    '/': 0xBF,
}


def _normalize_coords(x: int, y: int) -> tuple[int, int]:
    if not user32:
        return 0, 0
    vx = user32.GetSystemMetrics(SM_XVIRTUALSCREEN)
    vy = user32.GetSystemMetrics(SM_YVIRTUALSCREEN)
    vw = user32.GetSystemMetrics(SM_CXVIRTUALSCREEN)
    vh = user32.GetSystemMetrics(SM_CYVIRTUALSCREEN)
    abs_x = int((x - vx) * 65535 / max(vw, 1))
    abs_y = int((y - vy) * 65535 / max(vh, 1))
    return abs_x, abs_y


def get_mouse_position() -> dict:
    if not _WINDOWS:
        return {"error": "Unsupported platform"}
    point = ctypes.wintypes.POINT()
    user32.GetCursorPos(ctypes.byref(point))
    return {"x": point.x, "y": point.y}


def move_mouse(x: int, y: int) -> dict:
    if not _WINDOWS:
        return {"error": "Unsupported platform"}
    abs_x, abs_y = _normalize_coords(x, y)
    user32.mouse_event(MOUSEEVENTF_MOVE | MOUSEEVENTF_ABSOLUTE, abs_x, abs_y, 0, 0)
    return {"success": True, "x": x, "y": y}


def click(x: Optional[int] = None, y: Optional[int] = None) -> dict:
    if not _WINDOWS:
        return {"error": "Unsupported platform"}
    if x is not None and y is not None:
        move_mouse(x, y)
        time.sleep(0.05)
    user32.mouse_event(MOUSEEVENTF_LEFTDOWN, 0, 0, 0, 0)
    time.sleep(0.02)
    user32.mouse_event(MOUSEEVENTF_LEFTUP, 0, 0, 0, 0)
    pos = get_mouse_position()
    return {"success": True, "clicked_at": pos}


def double_click(x: Optional[int] = None, y: Optional[int] = None) -> dict:
    if not _WINDOWS:
        return {"error": "Unsupported platform"}
    click(x, y)
    time.sleep(0.05)
    click(x, y)
    return {"success": True}


def right_click(x: Optional[int] = None, y: Optional[int] = None) -> dict:
    if not _WINDOWS:
        return {"error": "Unsupported platform"}
    if x is not None and y is not None:
        move_mouse(x, y)
        time.sleep(0.05)
    user32.mouse_event(MOUSEEVENTF_RIGHTDOWN, 0, 0, 0, 0)
    time.sleep(0.02)
    user32.mouse_event(MOUSEEVENTF_RIGHTUP, 0, 0, 0, 0)
    return {"success": True}


def scroll(delta: int) -> dict:
    if not _WINDOWS:
        return {"error": "Unsupported platform"}
    user32.mouse_event(MOUSEEVENTF_WHEEL, 0, 0, delta * 120, 0)
    return {"success": True, "delta": delta}


def press_key(key: str) -> dict:
    if not _WINDOWS:
        return {"error": "Unsupported platform"}
    if _is_iris_focused():
        return {"error": "Refusing to press keys into IRIS's own window"}
    key_lower = key.lower().strip()
    vk = VK_MAP.get(key_lower)
    if vk is not None:
        user32.keybd_event(vk, 0, KEYEVENTF_KEYDOWN, 0)
        time.sleep(0.03)
        user32.keybd_event(vk, 0, KEYEVENTF_KEYUP, 0)
        return {"success": True, "key": key}
    if len(key_lower) == 1:
        char = key_lower[0]
        needs_shift = char in VK_SHIFT_CHARS or (char.isalpha() and key[0].isupper())
        if char in VK_ALPHA:
            vk = VK_ALPHA[char]
        elif char in VK_NUMS:
            vk = VK_NUMS[char]
        elif char in VK_UNSHIFTED:
            vk = VK_UNSHIFTED[char]
        elif char in VK_SHIFT_CHARS:
            vk = VK_SHIFT_CHARS[char]
        else:
            vk = ord(char.upper())
        if needs_shift:
            user32.keybd_event(0x10, 0, KEYEVENTF_KEYDOWN, 0)
            time.sleep(0.01)
        user32.keybd_event(vk, 0, KEYEVENTF_KEYDOWN, 0)
        time.sleep(0.03)
        user32.keybd_event(vk, 0, KEYEVENTF_KEYUP, 0)
        if needs_shift:
            time.sleep(0.01)
            user32.keybd_event(0x10, 0, KEYEVENTF_KEYUP, 0)
        return {"success": True, "key": key}
    return {"error": f"Unknown key: {key}"}


def _is_iris_focused() -> bool:
    if not user32:
        return False
    hwnd = user32.GetForegroundWindow()
    length = user32.GetWindowTextLengthW(hwnd)
    buf = ctypes.create_unicode_buffer(length + 1)
    user32.GetWindowTextW(hwnd, buf, length + 1)
    title = buf.value
    return "I.R.I.S" in title or "IRIS" in title


def _press_char(char: str):
    if not user32:
        return
    needs_shift = char in VK_SHIFT_CHARS or (char.isalpha() and char.isupper())
    c = char.lower() if char.isalpha() else char
    if c in VK_ALPHA:
        vk = VK_ALPHA[c]
    elif c in VK_NUMS:
        vk = VK_NUMS[c]
    elif c in VK_UNSHIFTED:
        vk = VK_UNSHIFTED[c]
    elif c in VK_SHIFT_CHARS:
        vk = VK_SHIFT_CHARS[c]
    else:
        vk = ord(c.upper())
    if needs_shift:
        user32.keybd_event(0x10, 0, KEYEVENTF_KEYDOWN, 0)
        time.sleep(0.005)
    user32.keybd_event(vk, 0, KEYEVENTF_KEYDOWN, 0)
    time.sleep(0.005)
    user32.keybd_event(vk, 0, KEYEVENTF_KEYUP, 0)
    if needs_shift:
        time.sleep(0.005)
        user32.keybd_event(0x10, 0, KEYEVENTF_KEYUP, 0)

def type_text(text: str, interval: float = 0.01) -> dict:
    if not _WINDOWS:
        return {"error": "Unsupported platform"}
    if _is_iris_focused():
        return {"error": "Refusing to type into IRIS's own window"}
    MAX_TYPE_LENGTH = 500
    if len(text) > MAX_TYPE_LENGTH:
        return {"error": f"Text too long ({len(text)} chars, max {MAX_TYPE_LENGTH})"}
    for char in text:
        _press_char(char)
        time.sleep(interval)
    return {"success": True, "typed": text[:60], "chars": min(len(text), MAX_TYPE_LENGTH)}


def drag(x1: int, y1: int, x2: int, y2: int) -> dict:
    if not _WINDOWS:
        return {"error": "Unsupported platform"}
    move_mouse(x1, y1)
    time.sleep(0.05)
    user32.mouse_event(MOUSEEVENTF_LEFTDOWN, 0, 0, 0, 0)
    time.sleep(0.02)
    steps = 20
    for i in range(1, steps + 1):
        t = i / steps
        xi = int(x1 + (x2 - x1) * t)
        yi = int(y1 + (y2 - y1) * t)
        move_mouse(xi, yi)
        time.sleep(0.005)
    user32.mouse_event(MOUSEEVENTF_LEFTUP, 0, 0, 0, 0)
    return {"success": True, "from": {"x": x1, "y": y1}, "to": {"x": x2, "y": y2}}
