from . import web_tools
from . import input_simulator
from . import device_tools
from . import rollback
from .audit_logger import _audit
import json

# ── Web tools ──────────────────────────────────────────────

WEB_TOOLS = [
    {
        "name": "search_web",
        "description": "Search the web for information using DuckDuckGo. Returns titles, URLs, and snippets.",
        "parameters": {"type": "OBJECT", "properties": {"query": {"type": "STRING", "description": "Search query"}}, "required": ["query"]}
    },
    {
        "name": "read_url",
        "description": "Fetch and extract readable text content from any URL.",
        "parameters": {"type": "OBJECT", "properties": {"url": {"type": "STRING", "description": "URL to read"}}, "required": ["url"]}
    },
    {
        "name": "get_weather",
        "description": "Get current weather conditions for any city worldwide.",
        "parameters": {"type": "OBJECT", "properties": {"location": {"type": "STRING", "description": "City name"}}, "required": ["location"]}
    },
    {
        "name": "get_news",
        "description": "Get top news headlines. Optionally specify a category.",
        "parameters": {"type": "OBJECT", "properties": {"category": {"type": "STRING", "description": "Category: top, business, technology, sports, science, health (default: top)"}}, "required": []}
    },
    {
        "name": "get_current_time",
        "description": "Get the current time and date, optionally for a specific timezone.",
        "parameters": {"type": "OBJECT", "properties": {"timezone_name": {"type": "STRING", "description": "Optional timezone (e.g. Asia/Tokyo, US/Eastern)"}}, "required": []}
    },
    {
        "name": "generate_image",
        "description": "Generate an AI image from a text description using pollinations.ai.",
        "parameters": {"type": "OBJECT", "properties": {"prompt": {"type": "STRING", "description": "Image description"}}, "required": ["prompt"]}
    },
    {
        "name": "translate_text",
        "description": "Translate text to another language. Auto-detects source language.",
        "parameters": {"type": "OBJECT", "properties": {"text": {"type": "STRING", "description": "Text to translate"}, "target_language": {"type": "STRING", "description": "Target language code (es, fr, hi, ja, etc.)"}}, "required": ["text", "target_language"]}
    },
    {
        "name": "calculate",
        "description": "Perform a mathematical calculation safely.",
        "parameters": {"type": "OBJECT", "properties": {"expression": {"type": "STRING", "description": "Math expression (e.g. 2+2, 3*4, 10/2, 2^10)"}}, "required": ["expression"]}
    },
    {
        "name": "get_definition",
        "description": "Get the dictionary definition of a word.",
        "parameters": {"type": "OBJECT", "properties": {"word": {"type": "STRING", "description": "Word to look up"}}, "required": ["word"]}
    },
    {
        "name": "get_joke",
        "description": "Get a random joke.",
        "parameters": {"type": "OBJECT", "properties": {}}
    },
    {
        "name": "get_quote",
        "description": "Get a random inspirational quote.",
        "parameters": {"type": "OBJECT", "properties": {}}
    },
    {
        "name": "convert_units",
        "description": "Convert between units of measurement (temperature, weight, distance, volume).",
        "parameters": {"type": "OBJECT", "properties": {"value": {"type": "NUMBER", "description": "Numeric value to convert"}, "from_unit": {"type": "STRING", "description": "Source unit (celsius, fahrenheit, kg, lb, km, miles, meter, ft, liter, gallon)"}, "to_unit": {"type": "STRING", "description": "Target unit"}}, "required": ["value", "from_unit", "to_unit"]}
    },
    {
        "name": "encode_decode",
        "description": "Encode or decode text using base64, MD5, SHA256, or URL encoding.",
        "parameters": {"type": "OBJECT", "properties": {"text": {"type": "STRING", "description": "Text to process"}, "action": {"type": "STRING", "description": "base64_encode, base64_decode, md5, sha256, url_encode, url_decode"}}, "required": ["text", "action"]}
    },
    {
        "name": "generate_password",
        "description": "Generate a random secure password.",
        "parameters": {"type": "OBJECT", "properties": {"length": {"type": "INTEGER", "description": "Password length (8-64, default: 16)"}}, "required": []}
    },
    {
        "name": "shorten_url",
        "description": "Shorten a URL using TinyURL.",
        "parameters": {"type": "OBJECT", "properties": {"url": {"type": "STRING", "description": "URL to shorten"}}, "required": ["url"]}
    },
    {
        "name": "get_ip_info",
        "description": "Get information about your public IP address (location, ISP).",
        "parameters": {"type": "OBJECT", "properties": {}}
    },
    {
        "name": "get_crypto_price",
        "description": "Get the current price of a cryptocurrency.",
        "parameters": {"type": "OBJECT", "properties": {"coin": {"type": "STRING", "description": "Coin name (bitcoin, ethereum, solana, etc.)"}, "currency": {"type": "STRING", "description": "Currency (usd, eur, etc.)"}}, "required": []}
    },
    {
        "name": "get_exchange_rate",
        "description": "Get the current exchange rate between two currencies.",
        "parameters": {"type": "OBJECT", "properties": {"base": {"type": "STRING", "description": "Base currency code (USD, EUR, GBP, etc.)"}, "target": {"type": "STRING", "description": "Target currency code"}}, "required": []}
    },
    {
        "name": "search_youtube",
        "description": "Search for YouTube videos and return results.",
        "parameters": {"type": "OBJECT", "properties": {"query": {"type": "STRING", "description": "Search query"}}, "required": ["query"]}
    },
    {
        "name": "search_wikipedia",
        "description": "Search Wikipedia for a topic summary.",
        "parameters": {"type": "OBJECT", "properties": {"query": {"type": "STRING", "description": "Search topic"}}, "required": ["query"]}
    },
    {
        "name": "get_country_info",
        "description": "Get detailed information about a country.",
        "parameters": {"type": "OBJECT", "properties": {"country": {"type": "STRING", "description": "Country name"}}, "required": ["country"]}
    },
    {
        "name": "get_random_fact",
        "description": "Get a random interesting fact.",
        "parameters": {"type": "OBJECT", "properties": {}}
    },
    {
        "name": "get_quiz_question",
        "description": "Get a random trivia quiz question with multiple choice options.",
        "parameters": {"type": "OBJECT", "properties": {}}
    },
    {
        "name": "get_astronomy_picture",
        "description": "Get NASA's Astronomy Picture of the Day.",
        "parameters": {"type": "OBJECT", "properties": {}}
    },
    {
        "name": "get_dog_image",
        "description": "Get a random dog image URL.",
        "parameters": {"type": "OBJECT", "properties": {}}
    },
    {
        "name": "get_recipe",
        "description": "Get a random recipe with ingredients and instructions.",
        "parameters": {"type": "OBJECT", "properties": {}}
    },
    {
        "name": "get_stock_price",
        "description": "Get the current stock price for a ticker symbol.",
        "parameters": {"type": "OBJECT", "properties": {"symbol": {"type": "STRING", "description": "Stock ticker symbol (e.g. AAPL, MSFT, GOOGL)"}}, "required": ["symbol"]}
    },
    {
        "name": "get_github_trending",
        "description": "Get trending repositories on GitHub.",
        "parameters": {"type": "OBJECT", "properties": {"language": {"type": "STRING", "description": "Programming language filter (python, javascript, etc.)"}, "since": {"type": "STRING", "description": "Time range: daily, weekly, monthly"}}, "required": []}
    },
    {
        "name": "search_academic_papers",
        "description": "Search for academic papers on arXiv.",
        "parameters": {"type": "OBJECT", "properties": {"query": {"type": "STRING", "description": "Search topic"}}, "required": ["query"]}
    },
    {
        "name": "get_music_lyrics",
        "description": "Get lyrics for a song by artist and title.",
        "parameters": {"type": "OBJECT", "properties": {"artist": {"type": "STRING", "description": "Artist name"}, "title": {"type": "STRING", "description": "Song title"}}, "required": ["artist", "title"]}
    },
    {
        "name": "get_random_user",
        "description": "Get a random user profile with name, email, country, and picture.",
        "parameters": {"type": "OBJECT", "properties": {}}
    },
    {
        "name": "get_holidays",
        "description": "Get public holidays for a country by year.",
        "parameters": {"type": "OBJECT", "properties": {"country": {"type": "STRING", "description": "Country code (US, GB, IN, etc.)"}, "year": {"type": "INTEGER", "description": "Year (defaults to current)"}}, "required": []}
    },
    {
        "name": "search_movies",
        "description": "Search for movie information by title using OMDB. Returns title, year, rating, genre, plot, and IMDb rating.",
        "parameters": {"type": "OBJECT", "properties": {"title": {"type": "STRING", "description": "Movie title"}}, "required": ["title"]}
    },
]

WEB_HANDLERS = {
    "search_web": lambda a: web_tools.search_web(a.get("query", "")),
    "read_url": lambda a: web_tools.read_url(a.get("url", "")),
    "get_weather": lambda a: web_tools.get_weather(a.get("location", "")),
    "get_news": lambda a: web_tools.get_news(a.get("category", "top")),
    "get_current_time": lambda a: web_tools.get_current_time(a.get("timezone_name")),
    "generate_image": lambda a: web_tools.generate_image(a.get("prompt", "")),
    "translate_text": lambda a: web_tools.translate_text(a.get("text", ""), a.get("target_language", "es")),
    "calculate": lambda a: web_tools.calculate(a.get("expression", "")),
    "get_definition": lambda a: web_tools.get_definition(a.get("word", "")),
    "get_joke": lambda a: web_tools.get_joke(),
    "get_quote": lambda a: web_tools.get_quote(),
    "convert_units": lambda a: web_tools.convert_units(a.get("value", 0), a.get("from_unit", ""), a.get("to_unit", "")),
    "encode_decode": lambda a: web_tools.encode_decode(a.get("text", ""), a.get("action", "base64_encode")),
    "generate_password": lambda a: web_tools.generate_password(a.get("length", 16)),
    "shorten_url": lambda a: web_tools.shorten_url(a.get("url", "")),
    "get_ip_info": lambda a: web_tools.get_ip_info(),
    "get_crypto_price": lambda a: web_tools.get_crypto_price(a.get("coin", "bitcoin"), a.get("currency", "usd")),
    "get_exchange_rate": lambda a: web_tools.get_exchange_rate(a.get("base", "USD"), a.get("target", "EUR")),
    "search_youtube": lambda a: web_tools.search_youtube_api(a.get("query", "")),
    "search_wikipedia": lambda a: web_tools.search_wikipedia(a.get("query", "")),
    "get_country_info": lambda a: web_tools.get_country_info(a.get("country", "")),
    "get_random_fact": lambda a: web_tools.get_random_fact(),
    "get_quiz_question": lambda a: web_tools.get_quiz_question(),
    "get_astronomy_picture": lambda a: web_tools.get_astronomy_picture(),
    "get_dog_image": lambda a: web_tools.get_dog_image(),
    "get_recipe": lambda a: web_tools.get_recipe(),
    "get_stock_price": lambda a: web_tools.get_stock_price(a.get("symbol", "")),
    "get_github_trending": lambda a: web_tools.get_github_trending(a.get("language", ""), a.get("since", "daily")),
    "search_academic_papers": lambda a: web_tools.search_academic_papers(a.get("query", "")),
    "get_music_lyrics": lambda a: web_tools.get_music_lyrics(a.get("artist", ""), a.get("title", "")),
    "get_random_user": lambda a: web_tools.get_random_user(),
    "get_holidays": lambda a: web_tools.get_holidays(a.get("country", "US"), a.get("year")),
    "search_movies": lambda a: web_tools.search_movies(a.get("title", "")),
}

# ── Input simulation tools ─────────────────────────────────

INPUT_TOOLS = [
    {
        "name": "get_mouse_position",
        "description": "Get the current mouse cursor position (X, Y coordinates).",
        "parameters": {"type": "OBJECT", "properties": {}}
    },
    {
        "name": "move_mouse",
        "description": "Move the mouse cursor to a specific position on screen.",
        "parameters": {"type": "OBJECT", "properties": {"x": {"type": "INTEGER", "description": "Screen X coordinate"}, "y": {"type": "INTEGER", "description": "Screen Y coordinate"}}, "required": ["x", "y"]}
    },
    {
        "name": "click",
        "description": "Click at the current mouse position or at specified coordinates.",
        "parameters": {"type": "OBJECT", "properties": {"x": {"type": "INTEGER", "description": "Optional X coordinate"}, "y": {"type": "INTEGER", "description": "Optional Y coordinate"}}, "required": []}
    },
    {
        "name": "double_click",
        "description": "Double-click at the current mouse position or specified coordinates.",
        "parameters": {"type": "OBJECT", "properties": {"x": {"type": "INTEGER", "description": "Optional X coordinate"}, "y": {"type": "INTEGER", "description": "Optional Y coordinate"}}, "required": []}
    },
    {
        "name": "right_click",
        "description": "Right-click at the current mouse position or specified coordinates.",
        "parameters": {"type": "OBJECT", "properties": {"x": {"type": "INTEGER", "description": "Optional X coordinate"}, "y": {"type": "INTEGER", "description": "Optional Y coordinate"}}, "required": []}
    },
    {
        "name": "scroll",
        "description": "Scroll the mouse wheel. Positive = up, negative = down.",
        "parameters": {"type": "OBJECT", "properties": {"delta": {"type": "INTEGER", "description": "Scroll amount (positive=up, negative=down)"}}, "required": ["delta"]}
    },
    {
        "name": "press_key",
        "description": "Press and release a keyboard key. Supports letters, numbers, and named keys (enter, escape, tab, f1-f12, arrows).",
        "parameters": {"type": "OBJECT", "properties": {"key": {"type": "STRING", "description": "Key name (enter, escape, tab, up, down, left, right, a-z, 0-9, f1-f12)"}}, "required": ["key"]}
    },
    {
        "name": "drag",
        "description": "Drag the mouse from one position to another smoothly.",
        "parameters": {"type": "OBJECT", "properties": {"x1": {"type": "INTEGER", "description": "Start X coordinate"}, "y1": {"type": "INTEGER", "description": "Start Y coordinate"}, "x2": {"type": "INTEGER", "description": "End X coordinate"}, "y2": {"type": "INTEGER", "description": "End Y coordinate"}}, "required": ["x1", "y1", "x2", "y2"]}
    },
]

INPUT_HANDLERS = {
    "get_mouse_position": lambda a: input_simulator.get_mouse_position(),
    "move_mouse": lambda a: input_simulator.move_mouse(a.get("x", 0), a.get("y", 0)),
    "click": lambda a: input_simulator.click(a.get("x"), a.get("y")),
    "double_click": lambda a: input_simulator.double_click(a.get("x"), a.get("y")),
    "right_click": lambda a: input_simulator.right_click(a.get("x"), a.get("y")),
    "scroll": lambda a: input_simulator.scroll(a.get("delta", 0)),
    "press_key": lambda a: input_simulator.press_key(a.get("key", "")),
    "drag": lambda a: input_simulator.drag(a.get("x1", 0), a.get("y1", 0), a.get("x2", 0), a.get("y2", 0)),
}

# ── Device tools ───────────────────────────────────────────

DEVICE_TOOLS = [
    {
        "name": "get_process_list",
        "description": "List all running processes with PID, CPU usage, and memory usage.",
        "parameters": {"type": "OBJECT", "properties": {}}
    },
    {
        "name": "kill_process",
        "description": "Terminate a running process by its PID.",
        "parameters": {"type": "OBJECT", "properties": {"pid": {"type": "INTEGER", "description": "Process ID to kill"}}, "required": ["pid"]}
    },
    {
        "name": "get_battery_status",
        "description": "Get battery level (percentage), charging status, and estimated time remaining.",
        "parameters": {"type": "OBJECT", "properties": {}}
    },
    {
        "name": "find_files",
        "description": "Search for files by name anywhere on the computer.",
        "parameters": {"type": "OBJECT", "properties": {"name": {"type": "STRING", "description": "File name or partial name to search for"}, "path": {"type": "STRING", "description": "Directory to start search (defaults to home folder)"}}, "required": ["name"]}
    },
    {
        "name": "discover_applications",
        "description": "List all installed applications from the Start Menu.",
        "parameters": {"type": "OBJECT", "properties": {}}
    },
    {
        "name": "search_applications",
        "description": "Search for installed applications by name.",
        "parameters": {"type": "OBJECT", "properties": {"query": {"type": "STRING", "description": "Search query to match against application names"}}, "required": ["query"]}
    },
    {
        "name": "close_application",
        "description": "Close an application by its executable name (e.g. chrome.exe, notepad.exe).",
        "parameters": {"type": "OBJECT", "properties": {"name": {"type": "STRING", "description": "Application executable name (e.g. chrome.exe, code.exe, notepad.exe)"}}, "required": ["name"]}
    },
    {
        "name": "lock_screen",
        "description": "Lock the computer screen immediately.",
        "parameters": {"type": "OBJECT", "properties": {}}
    },
    {
        "name": "get_clipboard",
        "description": "Get the current text content from the clipboard.",
        "parameters": {"type": "OBJECT", "properties": {}}
    },
    {
        "name": "set_clipboard",
        "description": "Copy text to the clipboard.",
        "parameters": {"type": "OBJECT", "properties": {"text": {"type": "STRING", "description": "Text to copy to clipboard"}}, "required": ["text"]}
    },
    {
        "name": "get_active_window",
        "description": "Get information about the currently active window (title, position, size).",
        "parameters": {"type": "OBJECT", "properties": {}}
    },
    {
        "name": "open_file_location",
        "description": "Open File Explorer with a specific file or folder selected.",
        "parameters": {"type": "OBJECT", "properties": {"path": {"type": "STRING", "description": "Path to the file or folder to reveal in Explorer"}}, "required": ["path"]}
    },
]

DEVICE_HANDLERS = {
    "get_process_list": lambda a: device_tools.get_process_list(),
    "kill_process": lambda a: device_tools.kill_process(a.get("pid", 0)),
    "get_battery_status": lambda a: device_tools.get_battery_status(),
    "find_files": lambda a: device_tools.find_files(a.get("name", ""), a.get("path")),
    "discover_applications": lambda a: device_tools.discover_applications(),
    "search_applications": lambda a: device_tools.search_applications(a.get("query", "")),
    "close_application": lambda a: device_tools.close_application(a.get("name", "")),
    "lock_screen": lambda a: device_tools.lock_screen(),
    "get_clipboard": lambda a: device_tools.get_clipboard(),
    "set_clipboard": lambda a: device_tools.set_clipboard(a.get("text", "")),
    "get_active_window": lambda a: device_tools.get_active_window(),
    "open_file_location": lambda a: device_tools.open_file_location(a.get("path", "")),
}

# ── Snapshot/rollback tools ────────────────────────────────

SNAPSHOT_TOOLS = [
    {
        "name": "create_snapshot",
        "description": "Create a backup snapshot of a file or folder before modifying it. Safe way to make changes.",
        "parameters": {"type": "OBJECT", "properties": {"path": {"type": "STRING", "description": "Path to the file or folder to back up"}, "label": {"type": "STRING", "description": "Optional label for the snapshot"}}, "required": ["path"]}
    },
    {
        "name": "list_snapshots",
        "description": "List all available backup snapshots, optionally filtered by original path.",
        "parameters": {"type": "OBJECT", "properties": {"path": {"type": "STRING", "description": "Optional original path to filter by"}}, "required": []}
    },
    {
        "name": "restore_snapshot",
        "description": "Restore a file or folder from a previous backup snapshot.",
        "parameters": {"type": "OBJECT", "properties": {"snapshot_id": {"type": "STRING", "description": "Snapshot ID to restore"}}, "required": ["snapshot_id"]}
    },
    {
        "name": "delete_snapshot",
        "description": "Delete a backup snapshot to free space.",
        "parameters": {"type": "OBJECT", "properties": {"snapshot_id": {"type": "STRING", "description": "Snapshot ID to delete"}}, "required": ["snapshot_id"]}
    },
]

SNAPSHOT_HANDLERS = {
    "create_snapshot": lambda a: rollback.create_snapshot(a.get("path", ""), a.get("label")),
    "list_snapshots": lambda a: rollback.list_snapshots(a.get("path")),
    "restore_snapshot": lambda a: rollback.restore_snapshot(a.get("snapshot_id", "")),
    "delete_snapshot": lambda a: rollback.delete_snapshot(a.get("snapshot_id", "")),
}

# ── Audit logger tools ─────────────────────────────────────

AUDIT_TOOLS = [
    {
        "name": "get_audit_log",
        "description": "Retrieve recent audit log entries for debugging or review.",
        "parameters": {"type": "OBJECT", "properties": {"limit": {"type": "INTEGER", "description": "Number of recent entries to return (default: 20)"}}, "required": []}
    },
    {
        "name": "search_audit_log",
        "description": "Search audit logs by type (user_input, tool_call, tool_result, error).",
        "parameters": {"type": "OBJECT", "properties": {"type_filter": {"type": "STRING", "description": "Filter by type: user_input, tool_call, tool_result, error"}, "tool_name": {"type": "STRING", "description": "Filter by tool name"}}, "required": []}
    },
]

AUDIT_HANDLERS = {
    "get_audit_log": lambda a: {"entries": _audit.get_recent(a.get("limit", 20))},
    "search_audit_log": lambda a: {"entries": _audit.query(**{k: v for k, v in a.items() if v is not None})},
}

# ── Combined exports ──────────────────────────────────────

TOOL_DECLARATIONS = WEB_TOOLS + INPUT_TOOLS + DEVICE_TOOLS + SNAPSHOT_TOOLS + AUDIT_TOOLS

HANDLERS = {}
HANDLERS.update(WEB_HANDLERS)
HANDLERS.update(INPUT_HANDLERS)
HANDLERS.update(DEVICE_HANDLERS)
HANDLERS.update(SNAPSHOT_HANDLERS)
HANDLERS.update(AUDIT_HANDLERS)

def format_result(result) -> str:
    if isinstance(result, dict):
        if "error" in result:
            return f"Error: {result['error']}"
        return json.dumps(result, indent=2, default=str)
    return str(result)
