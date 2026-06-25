import ctypes
from ctypes import wintypes
from PyQt6.QtCore import QAbstractNativeEventFilter
from PyQt6.QtWidgets import QApplication

_user32 = ctypes.windll.user32

_MOD_ALT = 0x0001
_MOD_CONTROL = 0x0002

_ID_TOGGLE_UI = 1
_ID_TOGGLE_MUTE = 2
_ID_TOGGLE_PTT = 3

_on_toggle_ui = None
_on_toggle_mute = None
_on_toggle_ptt = None
_native_filter = None


def _reg(hotkey_id: int, mod: int, vk: int) -> bool:
    return bool(_user32.RegisterHotKey(None, hotkey_id, mod, vk))


def _unreg(hotkey_id: int):
    _user32.UnregisterHotKey(None, hotkey_id)


def set_callbacks(toggle_ui=None, toggle_mute=None, toggle_ptt=None):
    global _on_toggle_ui, _on_toggle_mute, _on_toggle_ptt
    _on_toggle_ui = toggle_ui
    _on_toggle_mute = toggle_mute
    _on_toggle_ptt = toggle_ptt


class _WinHotkeyFilter(QAbstractNativeEventFilter):
    def nativeEventFilter(self, eventType, message):
        if eventType == "windows_generic_MSG":
            msg = ctypes.cast(int(message), ctypes.POINTER(wintypes.MSG)).contents
            if msg.message == 0x0312:  # WM_HOTKEY
                hid = msg.wParam
                if hid == _ID_TOGGLE_UI and _on_toggle_ui:
                    _on_toggle_ui()
                elif hid == _ID_TOGGLE_MUTE and _on_toggle_mute:
                    _on_toggle_mute()
                elif hid == _ID_TOGGLE_PTT and _on_toggle_ptt:
                    _on_toggle_ptt()
        return False, 0


def start():
    global _native_filter
    VK_J, VK_M, VK_T = 0x4A, 0x4D, 0x54
    mod = _MOD_CONTROL | _MOD_ALT
    _reg(_ID_TOGGLE_UI, mod, VK_J)
    _reg(_ID_TOGGLE_MUTE, mod, VK_M)
    if _on_toggle_ptt:
        _reg(_ID_TOGGLE_PTT, mod, VK_T)
    _native_filter = _WinHotkeyFilter()
    app = QApplication.instance()
    if app:
        app.installNativeEventFilter(_native_filter)


def stop():
    _unreg(_ID_TOGGLE_UI)
    _unreg(_ID_TOGGLE_MUTE)
    _unreg(_ID_TOGGLE_PTT)
    app = QApplication.instance()
    if app and _native_filter:
        app.removeNativeEventFilter(_native_filter)
