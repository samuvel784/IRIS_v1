import os
import glob as glob_mod
from datetime import datetime
from services.db import get_config, set_config


# ── Obsidian ──────────────────────────────────────────────────────────

def _get_vault_path() -> str:
    return get_config("obsidian_vault") or ""


def obsidian_configure(vault_path: str) -> str:
    path = os.path.abspath(vault_path)
    if not os.path.isdir(path):
        return f"Directory does not exist: {path}"
    set_config("obsidian_vault", path)
    return f"Obsidian vault configured: {path}"


def obsidian_create(title: str, content: str = "", folder: str = "") -> str:
    vault = _get_vault_path()
    if not vault:
        return "Obsidian vault not configured. Say 'configure Obsidian vault at [path]'."
    target = os.path.join(vault, folder) if folder else vault
    os.makedirs(target, exist_ok=True)
    safe_name = "".join(c for c in title if c.isalnum() or c in " _-").strip() or "untitled"
    filepath = os.path.join(target, f"{safe_name}.md")
    if os.path.exists(filepath):
        return f"Note already exists: {filepath}"
    frontmatter = f"---\ncreated: {datetime.now().isoformat()}\ntitle: {title}\n---\n\n"
    with open(filepath, "w", encoding="utf-8") as f:
        f.write(frontmatter + content)
    return f"Note created: {filepath}"


def obsidian_list(folder: str = "") -> str:
    vault = _get_vault_path()
    if not vault:
        return "Obsidian vault not configured."
    target = os.path.join(vault, folder) if folder else vault
    if not os.path.isdir(target):
        return f"Folder not found: {target}"
    files = sorted(glob_mod.glob(os.path.join(target, "**/*.md"), recursive=True))
    if not files:
        return f"No notes found in {target}."
    rel = os.path.relpath(target, vault)
    prefix = f" ({rel})" if rel != "." else ""
    lines = [f"Notes in vault{prefix}:"]
    for f in files:
        name = os.path.relpath(f, vault)
        size = os.path.getsize(f)
        lines.append(f"  {name}  ({size} bytes)")
    return "\n".join(lines)


def obsidian_search(query: str) -> str:
    vault = _get_vault_path()
    if not vault:
        return "Obsidian vault not configured."
    results = []
    for root, _, files in os.walk(vault):
        for f in files:
            if not f.endswith(".md"):
                continue
            fp = os.path.join(root, f)
            try:
                with open(fp, "r", encoding="utf-8") as fh:
                    for i, line in enumerate(fh, 1):
                        if query.lower() in line.lower():
                            rel = os.path.relpath(fp, vault)
                            results.append(f"  {rel}:{i}  {line.strip()[:80]}")
                            break
            except Exception:
                pass
    if not results:
        return f"No matches for '{query}'."
    lines = [f"Search results for '{query}':"]
    lines.extend(results[:20])
    if len(results) > 20:
        lines.append(f"  ... and {len(results)-20} more matches.")
    return "\n".join(lines)


# ── Notion ────────────────────────────────────────────────────────────

def _get_notion_token() -> str:
    return get_config("notion_api_token") or ""


def _notion_headers():
    token = _get_notion_token()
    return {
        "Authorization": f"Bearer {token}",
        "Content-Type": "application/json",
        "Notion-Version": "2022-06-28",
    }


def notion_configure(token: str) -> str:
    import requests
    token = token.strip()
    try:
        r = requests.get("https://api.notion.com/v1/users/me", headers={
            "Authorization": f"Bearer {token}",
            "Notion-Version": "2022-06-28",
        }, timeout=10)
        if r.status_code != 200:
            return f"Invalid Notion token. Response: {r.json().get('message', 'error')}"
        set_config("notion_api_token", token)
        bot_name = r.json().get("name", "Bot")
        return f"Notion integration '{bot_name}' connected!"
    except Exception as e:
        return f"Notion error: {e}"


def notion_create_page(title: str, content: str = "", parent_page_id: str = "") -> str:
    import requests
    token = _get_notion_token()
    if not token:
        return "Notion not configured. Say 'configure Notion with [token]'."

    if not parent_page_id:
        me = requests.get("https://api.notion.com/v1/users/me", headers=_notion_headers(), timeout=10)
        if me.status_code != 200:
            return "Could not determine parent page. Provide a parent_page_id."
        parent_page_id = me.json().get("id", "")

    body = {
        "parent": {"page_id": parent_page_id},
        "properties": {
            "title": {"title": [{"text": {"content": title}}]},
        },
        "children": [
            {
                "object": "block",
                "type": "paragraph",
                "paragraph": {
                    "rich_text": [{"type": "text", "text": {"content": content}}],
                },
            }
        ] if content else [],
    }
    try:
        r = requests.post("https://api.notion.com/v1/pages", headers=_notion_headers(), json=body, timeout=15)
        if r.status_code in (200, 201):
            page_id = r.json().get("id", "unknown")[:8]
            return f"Notion page '{title}' created (id: {page_id}...)."
        return f"Notion error: {r.json().get('message', r.status_code)}"
    except Exception as e:
        return f"Notion error: {e}"


def notion_query(database_id: str) -> str:
    import requests
    token = _get_notion_token()
    if not token:
        return "Notion not configured."
    try:
        r = requests.post(
            f"https://api.notion.com/v1/databases/{database_id}/query",
            headers=_notion_headers(), json={}, timeout=15
        )
        if r.status_code != 200:
            return f"Notion error: {r.json().get('message', r.status_code)}"
        results = r.json().get("results", [])
        if not results:
            return "No pages found in the database."
        lines = [f"Database pages ({len(results)}):"]
        for p in results[:20]:
            props = p.get("properties", {})
            title_prop = next((v for v in props.values() if v.get("type") == "title"), {})
            name = ""
            for t in title_prop.get("title", []):
                name += t.get("text", {}).get("content", "")
            lines.append(f"  {name}  (id: {p['id'][:8]}...)")
        return "\n".join(lines)
    except Exception as e:
        return f"Notion error: {e}"


# ── Main dispatcher ───────────────────────────────────────────────────

def notes_app(parameters=None, response=None, player=None, session_memory=None) -> str:
    params = parameters or {}
    action = params.get("action", "").strip().lower()

    if action == "obsidian_configure":
        return obsidian_configure(params.get("vault_path", ""))
    elif action == "obsidian_create":
        return obsidian_create(params.get("title", ""), params.get("content", ""), params.get("folder", ""))
    elif action == "obsidian_list":
        return obsidian_list(params.get("folder", ""))
    elif action == "obsidian_search":
        return obsidian_search(params.get("query", ""))
    elif action == "notion_configure":
        return notion_configure(params.get("token", ""))
    elif action == "notion_create":
        return notion_create_page(params.get("title", ""), params.get("content", ""), params.get("parent_page_id", ""))
    elif action == "notion_query":
        return notion_query(params.get("database_id", ""))
    return "Unknown action. Use: obsidian_configure, obsidian_create, obsidian_list, obsidian_search, notion_configure, notion_create, notion_query"
