import sqlite3
from pathlib import Path
from services.db import get_config, set_config


def _get_sqlite_path(name: str) -> str:
    base = Path(__file__).resolve().parent.parent / "data"
    base.mkdir(parents=True, exist_ok=True)
    return str(base / f"{name}.db")


def _connect(config_name: str) -> tuple:
    cfg = get_config(f"db_{config_name}")
    if not cfg:
        return None, f"No database configuration found for '{config_name}'."
    import json
    try:
        conf = json.loads(cfg)
    except Exception:
        return None, "Invalid database configuration."

    engine = conf.get("engine", "sqlite")

    if engine == "sqlite":
        path = conf.get("path", _get_sqlite_path(config_name))
        conn = sqlite3.connect(path)
        conn.row_factory = sqlite3.Row
        return conn, None

    elif engine == "postgresql":
        try:
            import psycopg2
            conn = psycopg2.connect(
                host=conf.get("host", "localhost"),
                port=conf.get("port", 5432),
                dbname=conf.get("database", ""),
                user=conf.get("user", ""),
                password=conf.get("password", ""),
            )
            return conn, None
        except ImportError:
            return None, "PostgreSQL support requires psycopg2: pip install psycopg2-binary"
        except Exception as e:
            return None, f"PostgreSQL connection error: {e}"

    elif engine == "mysql":
        try:
            import mysql.connector
            conn = mysql.connector.connect(
                host=conf.get("host", "localhost"),
                port=conf.get("port", 3306),
                database=conf.get("database", ""),
                user=conf.get("user", ""),
                password=conf.get("password", ""),
            )
            return conn, None
        except ImportError:
            return None, "MySQL support requires mysql-connector-python"
        except Exception as e:
            return None, f"MySQL connection error: {e}"

    return None, f"Unsupported engine: {engine}"


def configure(config_name: str, engine: str, **kwargs) -> str:
    import json
    conf = {"engine": engine}
    conf.update(kwargs)
    if engine == "sqlite" and "path" not in kwargs:
        conf["path"] = _get_sqlite_path(config_name)
    set_config(f"db_{config_name}", json.dumps(conf))
    return f"Database '{config_name}' configured ({engine})."


def list_tables(config_name: str) -> str:
    conn, err = _connect(config_name)
    if err:
        return err
    try:
        cur = conn.execute(
            "SELECT name FROM sqlite_master WHERE type='table' ORDER BY name"
        )
        tables = [r["name"] for r in cur.fetchall()]
        conn.close()
        if not tables:
            return f"No tables found in '{config_name}'."
        return f"Tables in '{config_name}':\n  " + "\n  ".join(tables)
    except sqlite3.OperationalError:
        try:
            cur = conn.execute(
                "SELECT table_name FROM information_schema.tables "
                "WHERE table_schema='public' ORDER BY table_name"
            )
            tables = [r[0] for r in cur.fetchall()]
            conn.close()
            if not tables:
                return f"No tables found in '{config_name}'."
            return f"Tables in '{config_name}':\n  " + "\n  ".join(tables)
        except Exception as e:
            conn.close()
            return f"Could not list tables: {e}"
    except Exception as e:
        conn.close()
        return f"Error: {e}"


def describe_table(config_name: str, table: str) -> str:
    conn, err = _connect(config_name)
    if err:
        return err
    try:
        cur = conn.execute(f"PRAGMA table_info({table})")
        cols = cur.fetchall()
        conn.close()
        if not cols:
            return f"Table '{table}' not found or has no columns."
        lines = [f"Columns of '{table}':"]
        for c in cols:
            pk = " PK" if c["pk"] else ""
            nullable = "" if c["notnull"] else " NULL"
            lines.append(f"  {c['name']}  {c['type']}{nullable}{pk}")
        return "\n".join(lines)
    except sqlite3.OperationalError:
        try:
            cur = conn.execute(
                "SELECT column_name, data_type, is_nullable, column_default "
                "FROM information_schema.columns WHERE table_name = %s "
                "ORDER BY ordinal_position", (table,)
            )
            cols = cur.fetchall()
            conn.close()
            lines = [f"Columns of '{table}':"]
            for c in cols:
                nullable = "" if c[2] == "NO" else " NULL"
                lines.append(f"  {c[0]}  {c[1]}{nullable}")
            return "\n".join(lines)
        except Exception as e:
            conn.close()
            return f"Error: {e}"
    except Exception as e:
        conn.close()
        return f"Error: {e}"


def query(config_name: str, sql: str) -> str:
    conn, err = _connect(config_name)
    if err:
        return err
    try:
        cur = conn.execute(sql)
        if sql.strip().upper().startswith(("SELECT", "PRAGMA", "WITH")):
            rows = cur.fetchall()
            if not rows:
                conn.close()
                return "Query returned no results."
            col_names = [d[0] for d in cur.description]
            lines = [" | ".join(col_names)]
            lines.append("-" * len(lines[0]))
            for row in rows[:30]:
                vals = [str(v)[:40] if v is not None else "NULL" for v in row]
                lines.append(" | ".join(vals))
            if len(rows) > 30:
                lines.append(f"... and {len(rows) - 30} more rows.")
            conn.close()
            return "\n".join(lines)
        else:
            conn.commit()
            affected = cur.rowcount
            conn.close()
            return f"Query OK. {affected} rows affected."
    except Exception as e:
        conn.close()
        return f"Query error: {e}"


def database_service(parameters: dict, response=None, player=None, session_memory=None) -> str:
    params = parameters or {}
    action = params.get("action", "").strip().lower()
    config_name = params.get("database", "default").strip()

    if action == "configure":
        return configure(
            config_name,
            params.get("engine", "sqlite"),
            host=params.get("host", ""),
            port=params.get("port", ""),
            database=params.get("db_name", ""),
            user=params.get("user", ""),
            password=params.get("password", ""),
        )
    elif action == "query":
        return query(config_name, params.get("sql", ""))
    elif action == "list_tables":
        return list_tables(config_name)
    elif action == "describe_table":
        return describe_table(config_name, params.get("table", ""))
    return "Unknown action. Use: query, list_tables, describe_table, configure"
