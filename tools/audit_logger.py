import json
import os
import re
import uuid
from datetime import datetime
from typing import Any, Optional

LOG_DIR = os.path.join(os.path.dirname(os.path.dirname(__file__)), "audit_logs")

SENSITIVE_KEYS = {"api_key", "password", "token", "secret", "credential", "auth", "key", "passwd"}
SENSITIVE_PATTERN = re.compile(r"([A-Za-z0-9+/=]{40,}|eyJ[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}|[0-9a-fA-F]{32,})")

def _mask_value(value: Any) -> Any:
    s = str(value)
    if len(s) < 8:
        return s
    if SENSITIVE_PATTERN.search(s):
        return s[:6] + "..." + s[-4:] if len(s) > 12 else "[REDACTED]"
    return s

def mask_args(args: dict) -> dict:
    masked = {}
    for k, v in args.items():
        if k.lower() in SENSITIVE_KEYS:
            masked[k] = "[REDACTED]"
        elif isinstance(v, str):
            masked[k] = _mask_value(v)
        elif isinstance(v, dict):
            masked[k] = mask_args(v)
        else:
            masked[k] = v
    return masked

class AuditLogger:
    def __init__(self, session_id: Optional[str] = None):
        self._session_id = session_id or str(uuid.uuid4())
        os.makedirs(LOG_DIR, exist_ok=True)

    def _log_file(self) -> str:
        return os.path.join(LOG_DIR, f"audit_{datetime.now().strftime('%Y-%m-%d')}.jsonl")

    def _write(self, entry: dict):
        entry["session_id"] = self._session_id
        entry["timestamp"] = datetime.now().isoformat(timespec="milliseconds")
        line = json.dumps(entry, default=str) + "\n"
        with open(self._log_file(), "a", encoding="utf-8") as f:
            f.write(line)

    def log_user_input(self, task_id: str, text: str, source: str = "voice"):
        self._write({"type": "user_input", "task_id": task_id, "text": text[:500], "source": source})

    def log_tool_call(self, task_id: str, tool_name: str, tool_args: dict, risk_level: str):
        self._write({"type": "tool_call", "task_id": task_id, "tool_name": tool_name, "tool_args": mask_args(tool_args), "risk_level": risk_level})

    def log_tool_result(self, task_id: str, tool_name: str, result: Any, success: bool, exit_code: Optional[int] = None, error_message: Optional[str] = None):
        self._write({"type": "tool_result", "task_id": task_id, "tool_name": tool_name, "result": mask_args(result) if isinstance(result, dict) else str(result)[:500], "success": success, "exit_code": exit_code, "error_message": error_message})

    def log_error(self, task_id: str, component: str, message: str, recovery: Optional[str] = None):
        self._write({"type": "error", "task_id": task_id, "component": component, "message": message[:500], "recovery": recovery})

    def query(self, **filters) -> list[dict]:
        results = []
        if not os.path.exists(LOG_DIR):
            return results
        for fname in sorted(os.listdir(LOG_DIR)):
            if not fname.startswith("audit_") or not fname.endswith(".jsonl"):
                continue
            fpath = os.path.join(LOG_DIR, fname)
            try:
                with open(fpath, "r", encoding="utf-8") as f:
                    for line in f:
                        line = line.strip()
                        if line:
                            try:
                                entry = json.loads(line)
                                match = True
                                for key, value in filters.items():
                                    if value is not None and entry.get(key) != value:
                                        match = False
                                        break
                                if match:
                                    results.append(entry)
                            except json.JSONDecodeError:
                                pass
            except OSError:
                pass
        return results

    def get_recent(self, limit: int = 50) -> list[dict]:
        entries = []
        if not os.path.exists(LOG_DIR):
            return entries
        for fname in sorted(os.listdir(LOG_DIR)):
            if not fname.startswith("audit_") or not fname.endswith(".jsonl"):
                continue
            fpath = os.path.join(LOG_DIR, fname)
            try:
                with open(fpath, "r", encoding="utf-8") as f:
                    for line in f:
                        line = line.strip()
                        if line:
                            try:
                                entries.append(json.loads(line))
                            except json.JSONDecodeError:
                                pass
            except OSError:
                pass
        return entries[-limit:]

_audit = AuditLogger()
