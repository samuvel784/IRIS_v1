import importlib
import inspect
import pkgutil
import sys
from pathlib import Path

from core.capability_schema import CAPABILITY_SCHEMA, validate as validate_cap

DISCOVERY_PATHS = ["actions", "tools", "plugins", "drivers", "skills"]

HANDLERS = {}
_CAPABILITIES = {}
_LOADED = False

_MODULE_TO_HANDLER = {
    "screen_processor": "screen_process",
    "weather_report": "weather_action",
    "desktop": "desktop_control",
    "database_client": "database_service",
    "telegram_bot": "telegram_service",
    "email_client": "handle_email",
}


def _get_base_dir() -> Path:
    if getattr(sys, "frozen", False):
        return Path(sys.executable).parent
    return Path(__file__).resolve().parent.parent


def _load_module(module_name: str, package_dir: Path) -> dict | None:
    try:
        spec = importlib.util.spec_from_file_location(
            module_name,
            package_dir / f"{module_name}.py",
        )
        if not spec or not spec.loader:
            return None
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        return mod
    except Exception:
        return None


def _infer_capability(mod, name: str) -> dict:
    cap = dict(CAPABILITY_SCHEMA)
    cap["name"] = name

    if hasattr(mod, "CAPABILITY") and isinstance(mod.CAPABILITY, dict):
        override = mod.CAPABILITY
        if validate_cap(override):
            cap.update(override)
            return cap

    cap["description"] = getattr(mod, "__doc__", "") or f"{name} tool"

    func_name = _MODULE_TO_HANDLER.get(name, name)
    if hasattr(mod, func_name) and callable(getattr(mod, func_name)):
        fn = getattr(mod, func_name)
        sig = inspect.signature(fn)
        has_player = any(
            p.name == "player" for p in sig.parameters.values()
        )
        cap["supports_async"] = inspect.iscoroutinefunction(fn)

    if name in ("file_controller", "cmd_control", "forget_memory"):
        cap["risk"] = "high"
        cap["requires_confirmation"] = True

    return cap


def _register(mod, name: str):
    handler = None

    if hasattr(mod, "CAPABILITY") and "handler" in mod.CAPABILITY:
        handler = mod.CAPABILITY["handler"]
    elif hasattr(mod, name) and callable(getattr(mod, name)):
        handler = getattr(mod, name)
    elif name in _MODULE_TO_HANDLER:
        func_name = _MODULE_TO_HANDLER[name]
        if hasattr(mod, func_name) and callable(getattr(mod, func_name)):
            handler = getattr(mod, func_name)
    elif hasattr(mod, "handle") and callable(mod.handle):
        handler = mod.handle
    elif hasattr(mod, "run") and callable(mod.run):
        handler = mod.run

    if handler:
        HANDLERS[name] = handler
        _CAPABILITIES[name] = _infer_capability(mod, name)


def discover(force: bool = False):
    global _LOADED
    if _LOADED and not force:
        return
    _LOADED = True
    HANDLERS.clear()
    _CAPABILITIES.clear()

    base = _get_base_dir()

    for pkg_name in DISCOVERY_PATHS:
        pkg_dir = base / pkg_name
        if not pkg_dir.is_dir():
            continue

        for entry in sorted(pkg_dir.iterdir()):
            if entry.name.startswith("_"):
                continue
            if entry.suffix == ".py":
                mod_name = entry.stem
                mod = _load_module(mod_name, pkg_dir)
                if mod:
                    _register(mod, mod_name)
            elif entry.is_dir() and (entry / "__init__.py").exists():
                try:
                    pkg = importlib.import_module(f"{pkg_name}.{entry.name}")
                    for attr_name in dir(pkg):
                        if not attr_name.startswith("_"):
                            obj = getattr(pkg, attr_name)
                            if callable(obj) and not inspect.isclass(obj):
                                HANDLERS[attr_name] = obj
                except Exception:
                    pass


def get_handler(tool_name: str):
    if not _LOADED:
        discover()
    return HANDLERS.get(tool_name)


def get_capabilities() -> dict:
    if not _LOADED:
        discover()
    return dict(_CAPABILITIES)


def get_capability(name: str) -> dict:
    caps = get_capabilities()
    return caps.get(name, {})


def register_path(path: str):
    if path not in DISCOVERY_PATHS:
        DISCOVERY_PATHS.append(path)


def known_tools() -> list[str]:
    if not _LOADED:
        discover()
    return sorted(HANDLERS.keys())
