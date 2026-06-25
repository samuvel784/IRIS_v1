import ast
import importlib.util
import sys
from pathlib import Path

PLUGINS_DIR = Path(__file__).resolve().parent / "plugins"

_loaded_plugins = []

_DANGEROUS_IMPORTS = {"os", "subprocess", "shutil", "ctypes", "socket", "win32api", "send2trash"}
_DANGEROUS_CALLS = {"exec", "eval", "compile", "__import__"}


def _audit_plugin(source: str, filename: str) -> str | None:
    try:
        tree = ast.parse(source, filename=filename)
    except SyntaxError as e:
        return f"Syntax error: {e}"
    for node in ast.walk(tree):
        if isinstance(node, (ast.Import, ast.ImportFrom)):
            for alias in node.names:
                top = alias.name.split(".")[0]
                if top in _DANGEROUS_IMPORTS:
                    return f"Blocked import '{alias.name}'"
        if isinstance(node, ast.Call):
            if isinstance(node.func, ast.Name) and node.func.id in _DANGEROUS_CALLS:
                return f"Blocked call '{node.func.id}()'"
            if isinstance(node.func, ast.Attribute):
                if node.func.attr in ("system", "popen", "fork", "spawn", "check_output", "run", "Popen"):
                    if isinstance(node.func.value, ast.Name) and node.func.value.id == "subprocess":
                        return f"Blocked 'subprocess.{node.func.attr}()'"
    return None


def discover_plugins():
    plugins_dir = PLUGINS_DIR
    if not plugins_dir.exists():
        return []

    plugin_files = sorted(plugins_dir.glob("*.py"))
    result = []
    for fpath in plugin_files:
        if fpath.name.startswith("_"):
            continue

        source = fpath.read_text(encoding="utf-8")
        audit_err = _audit_plugin(source, fpath.name)
        if audit_err:
            print(f"[Plugins] [NO] {fpath.name}: {audit_err} -- skipping")
            continue

        mod_name = f"iris_plugin_{fpath.stem}"
        spec = importlib.util.spec_from_file_location(mod_name, fpath)
        if not spec or not spec.loader:
            continue
        mod = importlib.util.module_from_spec(spec)
        try:
            spec.loader.exec_module(mod)
        except Exception as e:
            print(f"[Plugins] Failed to load {fpath.name}: {e}")
            continue

        tool_name = getattr(mod, "TOOL_NAME", fpath.stem)
        tool_desc = getattr(mod, "TOOL_DESCRIPTION", "")
        tool_params = getattr(mod, "TOOL_PARAMETERS", {})
        handler = getattr(mod, "handle", None)
        required = getattr(mod, "TOOL_REQUIRED", [])

        if not handler:
            continue

        declaration = {
            "name": tool_name,
            "description": tool_desc,
            "parameters": {
                "type": "OBJECT",
                "properties": tool_params,
                "required": required,
            },
        }
        result.append({
            "name": tool_name,
            "declaration": declaration,
            "handler": handler,
            "file": fpath.name,
        })
    return result


def get_plugin_tool_declarations():
    global _loaded_plugins
    if not _loaded_plugins:
        _loaded_plugins = discover_plugins()
    return [p["declaration"] for p in _loaded_plugins]


def get_plugin_handlers():
    global _loaded_plugins
    if not _loaded_plugins:
        _loaded_plugins = discover_plugins()
    return {p["name"]: p["handler"] for p in _loaded_plugins}


def reload_plugins():
    global _loaded_plugins
    for p in _loaded_plugins:
        mod_name = f"iris_plugin_{Path(p['file']).stem}"
        if mod_name in sys.modules:
            del sys.modules[mod_name]
    _loaded_plugins = discover_plugins()
