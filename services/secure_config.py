import ctypes
import ctypes.wintypes
import json
from pathlib import Path

CRYPTPROTECT_UI_FORBIDDEN = 0x01

class _DATA_BLOB(ctypes.Structure):
    _fields_ = [("cbData", ctypes.wintypes.DWORD), ("pbData", ctypes.POINTER(ctypes.c_byte))]

_crypt32 = ctypes.windll.crypt32
_crypt32.CryptProtectData.argtypes = [
    ctypes.POINTER(_DATA_BLOB), ctypes.wintypes.LPCWSTR,
    ctypes.POINTER(_DATA_BLOB), ctypes.c_void_p,
    ctypes.c_void_p, ctypes.wintypes.DWORD,
    ctypes.POINTER(_DATA_BLOB),
]
_crypt32.CryptProtectData.restype = ctypes.wintypes.BOOL

_crypt32.CryptUnprotectData.argtypes = [
    ctypes.POINTER(_DATA_BLOB), ctypes.POINTER(ctypes.wintypes.LPCWSTR),
    ctypes.POINTER(_DATA_BLOB), ctypes.c_void_p,
    ctypes.c_void_p, ctypes.wintypes.DWORD,
    ctypes.POINTER(_DATA_BLOB),
]
_crypt32.CryptUnprotectData.restype = ctypes.wintypes.BOOL

_kernel32 = ctypes.windll.kernel32
_kernel32.LocalFree.argtypes = [ctypes.c_void_p]
_kernel32.LocalFree.restype = ctypes.c_void_p

CONFIG_DIR = Path(__file__).resolve().parent.parent / "config"
ENC_FILE = CONFIG_DIR / "api_keys.enc"
JSON_FILE = CONFIG_DIR / "api_keys.json"


def _make_blob(data: bytes) -> _DATA_BLOB:
    buf = (ctypes.c_byte * len(data)).from_buffer_copy(data)
    return _DATA_BLOB(len(data), buf)


def _blob_to_bytes(blob: _DATA_BLOB) -> bytes:
    data = (ctypes.c_byte * blob.cbData).from_address(ctypes.addressof(blob.pbData.contents))
    return bytes(data)


def encrypt_config(data: dict) -> bytes:
    plain = json.dumps(data, indent=2).encode("utf-16-le")
    in_blob = _make_blob(plain)
    out_blob = _DATA_BLOB()
    if not _crypt32.CryptProtectData(
        ctypes.byref(in_blob), "IRIS API Keys",
        None, None, None, CRYPTPROTECT_UI_FORBIDDEN,
        ctypes.byref(out_blob)
    ):
        raise RuntimeError("DPAPI encryption failed")
    result = _blob_to_bytes(out_blob)
    _kernel32.LocalFree(out_blob.pbData)
    return result


def decrypt_config(encrypted: bytes) -> dict | None:
    in_blob = _make_blob(encrypted)
    out_blob = _DATA_BLOB()
    if not _crypt32.CryptUnprotectData(
        ctypes.byref(in_blob), None,
        None, None, None, CRYPTPROTECT_UI_FORBIDDEN,
        ctypes.byref(out_blob)
    ):
        return None
    data = _blob_to_bytes(out_blob)
    _kernel32.LocalFree(out_blob.pbData)
    try:
        return json.loads(data.decode("utf-16-le"))
    except (json.JSONDecodeError, UnicodeDecodeError):
        return None


def load_config() -> dict:
    if ENC_FILE.exists():
        raw = ENC_FILE.read_bytes()
        data = decrypt_config(raw)
        if data is not None:
            return data
        print("[SecureConfig] [!] Decryption failed. Falling back to plain JSON.")

    if JSON_FILE.exists():
        with open(JSON_FILE, "r", encoding="utf-8") as f:
            data = json.load(f)

        try:
            encrypted = encrypt_config(data)
            ENC_FILE.write_bytes(encrypted)
            JSON_FILE.rename(JSON_FILE.with_suffix(".json.bak"))
        except Exception as e:
            print(f"[SecureConfig] [!] Could not encrypt: {e}")

        return data

    return {}


def save_config(data: dict):
    try:
        encrypted = encrypt_config(data)
        ENC_FILE.write_bytes(encrypted)
    except Exception as e:
        print(f"[SecureConfig] [!] Encryption failed, saving as plain JSON: {e}")
        with open(JSON_FILE, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2)
