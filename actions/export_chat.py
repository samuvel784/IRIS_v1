import os
from datetime import datetime


def _format_txt(messages: list) -> str:
    lines = []
    for msg in messages:
        role = msg.get("role", "unknown").upper()
        text = str(msg.get("content", msg.get("text", "")))
        lines.append(f"[{role}]")
        lines.append(text)
        lines.append("")
    return "\n".join(lines)


def _format_md(messages: list) -> str:
    lines = [f"# IRIS Chat Export — {datetime.now().strftime('%Y-%m-%d %H:%M')}", ""]
    for msg in messages:
        role = msg.get("role", "unknown")
        text = str(msg.get("content", msg.get("text", "")))
        prefix = "**You:**" if role in ("user", "human") else "**IRIS:**"
        lines.append(f"{prefix} {text}")
        lines.append("")
    return "\n".join(lines)


def _format_html(messages: list) -> str:
    items = []
    for msg in messages:
        role = msg.get("role", "unknown")
        text = str(msg.get("content", msg.get("text", "")))
        cls = "user" if role in ("user", "human") else "iris"
        items.append(f'    <div class="msg {cls}"><strong>{"You" if cls=="user" else "IRIS"}:</strong> {text}</div>')
    meta = f"Exported {datetime.now().strftime('%Y-%m-%d %H:%M')} | {len(messages)} messages"
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<title>IRIS Chat Export</title>
<style>
  body {{ font-family: 'Segoe UI', sans-serif; background: #0a0a0f; color: #e0e0e0; max-width: 800px; margin: auto; padding: 20px; }}
  h1 {{ color: #00d4ff; }}
  .msg {{ padding: 10px 14px; margin: 8px 0; border-radius: 8px; }}
  .msg.user {{ background: #00d4ff22; border: 1px solid #00d4ff44; }}
  .msg.iris {{ background: #1a1a2a; border: 1px solid #2a2a3a; }}
  .meta {{ color: #666; font-size: 12px; margin-bottom: 20px; }}
</style>
</head>
<body>
<h1>IRIS Chat Export</h1>
<div class="meta">{meta}</div>
{chr(10).join(items)}
</body>
</html>"""


FORMATTERS = {
    "txt": _format_txt,
    "md": _format_md,
    "html": _format_html,
}


def export(messages: list, fmt: str = "md", output_path: str = "") -> str:
    if not messages:
        return "No messages to export."

    fmt = fmt.lower().strip(".")
    formatter = FORMATTERS.get(fmt)
    if not formatter:
        return f"Unsupported format: {fmt}. Use: txt, md, html"

    content = formatter(messages)

    if not output_path:
        ts = datetime.now().strftime("%Y%m%d_%H%M%S")
        output_path = f"chat_export_{ts}.{fmt}"

    output_path = os.path.abspath(output_path)
    os.makedirs(os.path.dirname(output_path) or ".", exist_ok=True)

    try:
        with open(output_path, "w", encoding="utf-8") as f:
            f.write(content)
        return f"Chat exported to {output_path} ({len(content)} bytes, {len(messages)} messages)."
    except Exception as e:
        return f"Failed to write file: {e}"


def export_chat(parameters=None, response=None, player=None, session_memory=None) -> str:
    params = parameters or {}
    action = params.get("action", "export").strip().lower()

    if action != "export":
        return "Unknown action. Use: export"

    messages = []
    if session_memory:
        messages = session_memory.get_all_messages() if hasattr(session_memory, "get_all_messages") else []

    if not messages:
        history = params.get("history", [])
        if history:
            messages = history

    return export(
        messages=messages,
        fmt=params.get("format", "md"),
        output_path=params.get("path", ""),
    )
