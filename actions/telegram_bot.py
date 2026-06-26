import requests
from services.db import get_config, set_config

BOT_TOKEN_KEY = "telegram_bot_token"
API_BASE = "https://api.telegram.org/bot"


def _is_configured() -> bool:
    return bool(get_config(BOT_TOKEN_KEY))


def configure(token: str) -> str:
    token = token.strip()
    try:
        r = requests.get(f"{API_BASE}{token}/getMe", timeout=10)
        if r.status_code != 200:
            return f"Invalid bot token. Response: {r.json().get('description', 'error')}"
        data = r.json()
        if not data.get("ok"):
            return "Invalid bot token. Create one at @BotFather on Telegram."
        bot_name = data["result"].get("first_name", "Bot")
        set_config(BOT_TOKEN_KEY, token)
        return f"Telegram bot @{data['result'].get('username', '')} connected successfully!"
    except Exception as e:
        return f"Could not validate token: {e}"


def send_message(chat_id: str, text: str) -> str:
    if not _is_configured():
        return "Telegram bot not configured. Say 'set my Telegram bot token' to configure."
    token = get_config(BOT_TOKEN_KEY)
    try:
        r = requests.post(f"{API_BASE}{token}/sendMessage", json={
            "chat_id": chat_id,
            "text": text,
        }, timeout=15)
        data = r.json()
        if data.get("ok"):
            return f"Message sent to Telegram chat {chat_id}."
        desc = data.get("description", "unknown error")
        if "chat not found" in desc.lower():
            return ("Chat not found. First, message your bot on Telegram, "
                    "then ask me 'get my Telegram chat ID'.")
        return f"Telegram error: {desc}"
    except Exception as e:
        return f"Telegram error: {e}"


def get_updates() -> str:
    if not _is_configured():
        return "Telegram bot not configured."
    token = get_config(BOT_TOKEN_KEY)
    try:
        r = requests.get(f"{API_BASE}{token}/getUpdates", timeout=15)
        data = r.json()
        if not data.get("ok"):
            return f"Failed to get updates: {data.get('description', 'error')}"
        results = data.get("result", [])
        if not results:
            return "No recent messages. Message your bot first to get your chat ID."
        chats = {}
        for upd in results:
            msg = upd.get("message", {})
            chat = msg.get("chat", {})
            cid = chat.get("id", "")
            name = chat.get("first_name", "") or chat.get("title", "")
            if cid and cid not in chats:
                chats[cid] = {"name": name, "text": msg.get("text", "")[:50]}
        lines = [f"Recent chats ({len(chats)}):"]
        for cid, info in chats.items():
            lines.append(f"  {info['name']}: {cid}  (last: \"{info['text']}\")")
        return "\n".join(lines)
    except Exception as e:
        return f"Telegram error: {e}"


def telegram_service(parameters: dict, response=None, player=None, session_memory=None) -> str:
    params = parameters or {}
    action = params.get("action", "").strip().lower()
    if action == "configure":
        return configure(params.get("token", ""))
    elif action == "send_message":
        return send_message(
            params.get("chat_id", ""),
            params.get("text", ""),
        )
    elif action == "get_chats" or action == "get_updates":
        return get_updates()
    return "Unknown action. Use: configure, send_message, get_chats"
