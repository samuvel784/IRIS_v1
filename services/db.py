import sqlite3
import json
import time
from pathlib import Path

DATA_DIR = Path(__file__).resolve().parent.parent / "data"
DATA_DIR.mkdir(parents=True, exist_ok=True)
DB_PATH = DATA_DIR / "iris_core.db"


def _conn():
    conn = sqlite3.connect(str(DB_PATH))
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("PRAGMA busy_timeout=3000")
    return conn


def _init():
    conn = _conn()
    conn.executescript("""
        CREATE TABLE IF NOT EXISTS oauth_tokens (
            service TEXT PRIMARY KEY,
            access_token TEXT NOT NULL,
            refresh_token TEXT,
            token_type TEXT DEFAULT 'Bearer',
            expiry REAL DEFAULT 0,
            scope TEXT DEFAULT '',
            created_at REAL DEFAULT (julianday('now'))
        );
        CREATE TABLE IF NOT EXISTS app_config (
            key TEXT PRIMARY KEY,
            value TEXT NOT NULL,
            updated_at REAL DEFAULT (julianday('now'))
        );
        CREATE TABLE IF NOT EXISTS cache (
            cache_key TEXT PRIMARY KEY,
            value TEXT NOT NULL,
            expiry REAL DEFAULT 0,
            created_at REAL DEFAULT (julianday('now'))
        );
    """)
    conn.commit()
    conn.close()


_init()


def get_oauth_token(service: str) -> dict | None:
    conn = _conn()
    row = conn.execute(
        "SELECT * FROM oauth_tokens WHERE service = ?", (service,)
    ).fetchone()
    conn.close()
    if row:
        return dict(row)
    return None


def save_oauth_token(service: str, access_token: str, refresh_token: str = "",
                     token_type: str = "Bearer", expiry: float = 0, scope: str = ""):
    conn = _conn()
    conn.execute("""
        INSERT OR REPLACE INTO oauth_tokens
        (service, access_token, refresh_token, token_type, expiry, scope)
        VALUES (?, ?, ?, ?, ?, ?)
    """, (service, access_token, refresh_token, token_type, expiry, scope))
    conn.commit()
    conn.close()


def delete_oauth_token(service: str):
    conn = _conn()
    conn.execute("DELETE FROM oauth_tokens WHERE service = ?", (service,))
    conn.commit()
    conn.close()


def get_config(key: str, default: str = "") -> str:
    conn = _conn()
    row = conn.execute(
        "SELECT value FROM app_config WHERE key = ?", (key,)
    ).fetchone()
    conn.close()
    return row["value"] if row else default


def set_config(key: str, value: str):
    conn = _conn()
    conn.execute("""
        INSERT OR REPLACE INTO app_config (key, value)
        VALUES (?, ?)
    """, (key, value))
    conn.commit()
    conn.close()


def cache_get(key: str) -> str | None:
    conn = _conn()
    row = conn.execute(
        "SELECT value, expiry FROM cache WHERE cache_key = ?", (key,)
    ).fetchone()
    conn.close()
    if row and (row["expiry"] == 0 or time.time() < row["expiry"]):
        return row["value"]
    return None


def cache_set(key: str, value: str, ttl: int = 300):
    expiry = time.time() + ttl if ttl > 0 else 0
    conn = _conn()
    conn.execute("""
        INSERT OR REPLACE INTO cache (cache_key, value, expiry)
        VALUES (?, ?, ?)
    """, (key, value, expiry))
    conn.commit()
    conn.close()
