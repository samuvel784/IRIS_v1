import json
from datetime import datetime
from pathlib import Path

ENABLED = True
ROTATE_SIZE_MB = 10
KEEP_ROTATED = 5

LOG_DIR = Path(__file__).resolve().parent.parent / "logs"
LOG_FILE = LOG_DIR / "audit.jsonl"
_lock = __import__("threading").Lock()


def _rotate():
    if LOG_FILE.exists() and LOG_FILE.stat().st_size < ROTATE_SIZE_MB * 1024 * 1024:
        return
    for i in range(KEEP_ROTATED - 1, 0, -1):
        old = LOG_DIR / f"audit.{i}.jsonl"
        new = LOG_DIR / f"audit.{i + 1}.jsonl"
        if old.exists():
            old.rename(new)
    src = LOG_FILE
    dst = LOG_DIR / "audit.1.jsonl"
    if src.exists():
        src.rename(dst)
    overflow = LOG_DIR / f"audit.{KEEP_ROTATED + 1}.jsonl"
    if overflow.exists():
        overflow.unlink()


def log_entry(entry_type: str, name: str, args: dict, result: str,
              success: bool, duration_ms: int = 0, consented: bool | None = None):
    if not ENABLED:
        return
    entry = {
        "time": datetime.now().isoformat(),
        "type": entry_type,
        "name": name,
        "args": args,
        "result": str(result)[:500],
        "success": success,
        "duration_ms": duration_ms,
        "consented": consented,
    }
    with _lock:
        LOG_DIR.mkdir(parents=True, exist_ok=True)
        _rotate()
        with open(LOG_FILE, "a", encoding="utf-8") as f:
            f.write(json.dumps(entry, ensure_ascii=False) + "\n")


def query_audit(tool_name: str = "", keyword: str = "", limit: int = 50) -> list[dict]:
    files = []
    if LOG_FILE.exists():
        files.append(LOG_FILE)
    for i in range(1, KEEP_ROTATED + 1):
        p = LOG_DIR / f"audit.{i}.jsonl"
        if p.exists():
            files.append(p)
    results = []
    for fp in reversed(files):
        for line in reversed(fp.read_text(encoding="utf-8").strip().splitlines()):
            if not line:
                continue
            try:
                entry = json.loads(line)
            except json.JSONDecodeError:
                continue
            if tool_name and entry.get("name") != tool_name:
                continue
            if keyword and keyword.lower() not in json.dumps(entry).lower():
                continue
            results.append(entry)
            if len(results) >= limit:
                return results
    return results
