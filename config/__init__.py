def get_config() -> dict:
    from services.secure_config import load_config
    return load_config()

def get_os() -> str:
    return get_config().get("os_system", "windows").lower()

def is_windows() -> bool: return get_os() == "windows"
def is_mac()     -> bool: return get_os() == "mac"
def is_linux()   -> bool: return get_os() == "linux"
