import json
import time
import webbrowser
from http.server import HTTPServer, BaseHTTPRequestHandler
from urllib.parse import urlparse, parse_qs
import threading
import requests
from services.db import get_oauth_token, save_oauth_token, delete_oauth_token

CLIENT_ID_KEY = "google_calendar_client_id"
CLIENT_SECRET_KEY = "google_calendar_client_secret"
SERVICE_NAME = "google_calendar"
SCOPES = "https://www.googleapis.com/auth/calendar.readonly https://www.googleapis.com/auth/calendar.events"
AUTH_URL = "https://accounts.google.com/o/oauth2/v2/auth"
TOKEN_URL = "https://oauth2.googleapis.com/token"
API_BASE = "https://www.googleapis.com/calendar/v3"

_redirect_port = 0
_auth_code = None
_auth_event = threading.Event()


class _RedirectHandler(BaseHTTPRequestHandler):
    def do_GET(self):
        global _auth_code
        qs = parse_qs(urlparse(self.path).query)
        _auth_code = qs.get("code", [None])[0]
        self.send_response(200)
        self.send_header("Content-Type", "text/html")
        self.end_headers()
        if _auth_code:
            self.wfile.write(b"<html><body><h2>Authorized! You may close this window.</h2></body></html>")
        else:
            self.wfile.write(b"<html><body><h2>Authorization failed.</h2></body></html>")
        _auth_event.set()

    def log_message(self, *a):
        pass


def _get_free_port():
    import socket
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def _is_configured() -> bool:
    from services.db import get_config
    return bool(get_config(CLIENT_ID_KEY)) and bool(get_config(CLIENT_SECRET_KEY))


def configure(client_id: str, client_secret: str):
    from services.db import set_config
    set_config(CLIENT_ID_KEY, client_id)
    set_config(CLIENT_SECRET_KEY, client_secret)
    return ("Google Calendar API credentials saved. Make sure your OAuth redirect URI is "
            "set to http://127.0.0.1:8080 in the Google Cloud Console.")


def authorize() -> str:
    if not _is_configured():
        return ("Calendar not configured. Say 'save my Google Calendar client ID and secret' "
                "with the credentials from https://console.cloud.google.com")
    from services.db import get_config
    client_id = get_config(CLIENT_ID_KEY)
    global _redirect_port, _auth_code, _auth_event
    _redirect_port = 8080
    _auth_code = None
    _auth_event = threading.Event()
    redirect_uri = f"http://127.0.0.1:{_redirect_port}"
    params = {
        "client_id": client_id,
        "redirect_uri": redirect_uri,
        "response_type": "code",
        "scope": SCOPES,
        "access_type": "offline",
        "prompt": "consent",
    }
    url = AUTH_URL + "?" + "&".join(f"{k}={v}" for k, v in params.items())
    server = HTTPServer(("127.0.0.1", _redirect_port), _RedirectHandler)
    t = threading.Thread(target=server.handle_request, daemon=True)
    t.start()
    webbrowser.open(url)
    _auth_event.wait(timeout=120)
    server.server_close()
    if not _auth_code:
        return "Authorization timed out or was cancelled."
    return _exchange_code(_auth_code)


def _exchange_code(code: str) -> str:
    from services.db import get_config
    client_id = get_config(CLIENT_ID_KEY)
    client_secret = get_config(CLIENT_SECRET_KEY)
    redirect_uri = f"http://127.0.0.1:{_redirect_port}"
    try:
        r = requests.post(TOKEN_URL, data={
            "code": code,
            "client_id": client_id,
            "client_secret": client_secret,
            "redirect_uri": redirect_uri,
            "grant_type": "authorization_code",
        }, timeout=15)
        data = r.json()
        if "access_token" not in data:
            return f"Token exchange failed: {data.get('error', 'unknown')}"
        save_oauth_token(SERVICE_NAME, data["access_token"],
                         data.get("refresh_token", ""),
                         expiry=time.time() + data.get("expires_in", 3600),
                         scope=data.get("scope", SCOPES))
        return "Google Calendar authorized successfully!"
    except Exception as e:
        return f"Token exchange error: {e}"


def _refresh_token() -> str | None:
    token = get_oauth_token(SERVICE_NAME)
    if not token or not token["refresh_token"]:
        return None
    from services.db import get_config
    client_id = get_config(CLIENT_ID_KEY)
    client_secret = get_config(CLIENT_SECRET_KEY)
    try:
        r = requests.post(TOKEN_URL, data={
            "refresh_token": token["refresh_token"],
            "client_id": client_id,
            "client_secret": client_secret,
            "grant_type": "refresh_token",
        }, timeout=15)
        data = r.json()
        if "access_token" not in data:
            return None
        save_oauth_token(SERVICE_NAME, data["access_token"],
                         token["refresh_token"],
                         expiry=time.time() + data.get("expires_in", 3600))
        return data["access_token"]
    except Exception:
        return None


def _get_valid_token() -> str | None:
    token = get_oauth_token(SERVICE_NAME)
    if not token:
        return None
    if time.time() < token["expiry"] - 60:
        return token["access_token"]
    return _refresh_token()


def _headers() -> dict | None:
    token = _get_valid_token()
    if not token:
        return None
    return {"Authorization": f"Bearer {token}"}


def get_events(max_results: int = 10) -> str:
    h = _headers()
    if not h:
        return "Calendar not authorized. Say 'authorize Google Calendar' first."
    try:
        r = requests.get(
            f"{API_BASE}/calendars/primary/events",
            headers=h,
            params={
                "maxResults": min(max_results, 50),
                "orderBy": "startTime",
                "singleEvents": "true",
                "timeMin": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
            },
            timeout=15,
        )
        if r.status_code == 401:
            if _refresh_token():
                return get_events(max_results)
            return "Session expired. Say 'authorize Google Calendar' again."
        data = r.json()
        items = data.get("items", [])
        if not items:
            return "No upcoming events found."
        lines = [f"Upcoming events ({len(items)}):"]
        for ev in items:
            start = ev.get("start", {}).get("dateTime", ev.get("start", {}).get("date", "?"))
            summary = ev.get("summary", "(no title)")
            lines.append(f"  {start[:16]}  {summary}")
        return "\n".join(lines)
    except Exception as e:
        return f"Calendar error: {e}"


def create_event(summary: str, start_time: str, end_time: str = "",
                 description: str = "") -> str:
    h = _headers()
    if not h:
        return "Calendar not authorized. Say 'authorize Google Calendar' first."
    if not end_time:
        from datetime import datetime, timedelta
        try:
            dt = datetime.fromisoformat(start_time)
            end_time = (dt + timedelta(hours=1)).isoformat()
        except Exception:
            end_time = start_time
    body = {
        "summary": summary,
        "start": {"dateTime": start_time, "timeZone": "UTC"},
        "end": {"dateTime": end_time, "timeZone": "UTC"},
    }
    if description:
        body["description"] = description
    try:
        r = requests.post(
            f"{API_BASE}/calendars/primary/events",
            headers=h, json=body, timeout=15,
        )
        if r.status_code == 401:
            if _refresh_token():
                return create_event(summary, start_time, end_time, description)
            return "Session expired. Say 'authorize Google Calendar' again."
        data = r.json()
        link = data.get("htmlLink", "")
        return f"Event created: {summary} at {start_time[:16]}. {link}"
    except Exception as e:
        return f"Calendar error: {e}"


def calendar_service(parameters: dict, response=None, player=None, session_memory=None) -> str:
    params = parameters or {}
    action = params.get("action", "").strip().lower()
    if action == "get_events":
        return get_events(int(params.get("max_results", 10)))
    elif action == "create_event":
        return create_event(
            params.get("summary", ""),
            params.get("start_time", ""),
            params.get("end_time", ""),
            params.get("description", ""),
        )
    elif action == "authorize":
        return authorize()
    elif action == "configure":
        return configure(params.get("client_id", ""), params.get("client_secret", ""))
    return "Unknown action. Use: get_events, create_event, authorize, configure"
