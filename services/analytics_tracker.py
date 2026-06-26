import sqlite3
from pathlib import Path

DATA_DIR = Path(__file__).resolve().parent.parent / "data"
DATA_DIR.mkdir(parents=True, exist_ok=True)
DB_PATH = DATA_DIR / "iris_analytics.db"


class AnalyticsTracker:
    def __init__(self):
        self._db_ok = False
        self._init_db()

    def _get_conn(self):
        conn = sqlite3.connect(str(DB_PATH))
        conn.row_factory = sqlite3.Row
        return conn

    def _init_db(self):
        try:
            conn = self._get_conn()
            conn.execute("""
                CREATE TABLE IF NOT EXISTS analytics (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    event_type TEXT NOT NULL,
                    name TEXT,
                    category TEXT,
                    value REAL,
                    success INTEGER,
                    timestamp TEXT DEFAULT (datetime('now'))
                )
            """)
            conn.commit()
            conn.close()
            self._db_ok = True
        except Exception as e:
            print(f"[Analytics] Init failed: {e}")

    def track_command(self, command_text: str, category: str, response_time_ms: float, success: bool):
        if not self._db_ok:
            return
        try:
            conn = self._get_conn()
            conn.execute(
                "INSERT INTO analytics (event_type, name, category, value, success) VALUES (?, ?, ?, ?, ?)",
                ("command", command_text[:200], category, response_time_ms, 1 if success else 0),
            )
            conn.commit()
            conn.close()
        except Exception as e:
            print(f"[Analytics] track_command failed: {e}")

    def track_tool_usage(self, tool_name: str, duration_ms: float, success: bool):
        if not self._db_ok:
            return
        try:
            conn = self._get_conn()
            conn.execute(
                "INSERT INTO analytics (event_type, name, value, success) VALUES (?, ?, ?, ?)",
                ("tool", tool_name, duration_ms, 1 if success else 0),
            )
            conn.commit()
            conn.close()
        except Exception as e:
            print(f"[Analytics] track_tool failed: {e}")

    def track_error(self, error_type: str, context: str = ""):
        if not self._db_ok:
            return
        try:
            conn = self._get_conn()
            conn.execute(
                "INSERT INTO analytics (event_type, name, category, value, success) VALUES (?, ?, ?, ?, ?)",
                ("error", error_type, context, 0, 0),
            )
            conn.commit()
            conn.close()
        except Exception as e:
            print(f"[Analytics] track_error failed: {e}")

    def get_stats(self) -> dict:
        try:
            conn = self._get_conn()
            total_commands = conn.execute(
                "SELECT COUNT(*) as c FROM analytics WHERE event_type='command'"
            ).fetchone()["c"]
            total_tools = conn.execute(
                "SELECT COUNT(*) as c FROM analytics WHERE event_type='tool'"
            ).fetchone()["c"]
            avg_response = conn.execute(
                "SELECT AVG(value) as avg FROM analytics WHERE event_type='command'"
            ).fetchone()["avg"] or 0.0
            cmd_today = conn.execute(
                "SELECT COUNT(*) as c FROM analytics WHERE event_type='command' AND date(timestamp) = date('now')"
            ).fetchone()["c"]
            top_tools = [dict(r) for r in conn.execute(
                "SELECT name, COUNT(*) as count FROM analytics WHERE event_type='tool' GROUP BY name ORDER BY count DESC LIMIT 5"
            ).fetchall()]
            errors = [dict(r) for r in conn.execute(
                "SELECT name, COUNT(*) as count FROM analytics WHERE event_type='error' GROUP BY name ORDER BY count DESC LIMIT 5"
            ).fetchall()]
            conn.close()
            return {
                "total_commands": total_commands,
                "total_tools": total_tools,
                "avg_response_ms": round(avg_response, 1),
                "commands_today": cmd_today,
                "top_tools": top_tools,
                "top_errors": errors,
            }
        except Exception as e:
            print(f"[Analytics] get_stats failed: {e}")
            return {"total_commands": 0, "total_tools": 0, "avg_response_ms": 0.0,
                    "commands_today": 0, "top_tools": [], "top_errors": []}


_tracker = AnalyticsTracker()


def get_tracker() -> AnalyticsTracker:
    return _tracker
