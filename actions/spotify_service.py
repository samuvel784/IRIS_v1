import json
import time
import webbrowser
import threading
from http.server import HTTPServer, BaseHTTPRequestHandler
from urllib.parse import urlparse, parse_qs
import requests
from services.db import get_oauth_token, save_oauth_token

CLIENT_ID_KEY = "spotify_client_id"
CLIENT_SECRET_KEY = "spotify_client_secret"
SERVICE_NAME = "spotify"
SCOPES = "user-modify-playback-state user-read-playback-state user-read-currently-playing"
AUTH_URL = "https://accounts.spotify.com/authorize"
TOKEN_URL = "https://accounts.spotify.com/api/token"
API_BASE = "https://api.spotify.com/v1"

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
        msg = "Authorized! You may close this window." if _auth_code else "Authorization failed."
        self.wfile.write(f"<html><body><h2>{msg}</h2></body></html>".encode())
        _auth_event.set()

    def log_message(self, *a):
        pass


def _get_free_port():
    import socket
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def _is_configured():
    from services.db import get_config
    return bool(get_config(CLIENT_ID_KEY)) and bool(get_config(CLIENT_SECRET_KEY))


def configure(client_id: str, client_secret: str):
    from services.db import set_config
    set_config(CLIENT_ID_KEY, client_id)
    set_config(CLIENT_SECRET_KEY, client_secret)
    return ("Spotify API credentials saved. Make sure your app's redirect URI is "
            "set to http://127.0.0.1:8888 in the Spotify Developer Dashboard.")


def authorize() -> str:
    if not _is_configured():
        return ("Spotify not configured. Say 'save my Spotify client ID and secret' "
                "with credentials from https://developer.spotify.com/dashboard")
    from services.db import get_config
    client_id = get_config(CLIENT_ID_KEY)
    global _redirect_port, _auth_code, _auth_event
    _redirect_port = 8888
    _auth_code = None
    _auth_event = threading.Event()
    redirect_uri = f"http://127.0.0.1:{_redirect_port}"
    url = (f"{AUTH_URL}?client_id={client_id}&redirect_uri={redirect_uri}"
           f"&response_type=code&scope={SCOPES.replace(' ', '%20')}")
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
        }, headers={"Content-Type": "application/x-www-form-urlencoded"}, timeout=15)
        data = r.json()
        if "access_token" not in data:
            return f"Token exchange failed: {data.get('error', 'unknown')}"
        save_oauth_token(SERVICE_NAME, data["access_token"],
                         data.get("refresh_token", ""),
                         expiry=time.time() + data.get("expires_in", 3600))
        return "Spotify authorized successfully!"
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
        }, headers={"Content-Type": "application/x-www-form-urlencoded"}, timeout=15)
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


def _api(method: str, path: str, **kwargs) -> dict | None:
    token = _get_valid_token()
    if not token:
        return None
    headers = {"Authorization": f"Bearer {token}"}
    if "headers" in kwargs:
        headers.update(kwargs.pop("headers"))
    try:
        r = requests.request(method, f"{API_BASE}{path}", headers=headers,
                             timeout=15, **kwargs)
        if r.status_code == 401:
            if _refresh_token():
                return _api(method, path, **kwargs)
            return None
        if r.status_code in (200, 201, 204):
            return r.json() if r.text else {}
        return None
    except Exception:
        return None


def search_tracks(query: str, limit: int = 5) -> str:
    data = _api("GET", "/search", params={"q": query, "type": "track", "limit": min(limit, 20)})
    if data is None:
        return "Spotify not connected. Say 'authorize Spotify' first."
    tracks = data.get("tracks", {}).get("items", [])
    if not tracks:
        return f"No tracks found for '{query}'."
    lines = [f"Tracks matching '{query}':"]
    for t in tracks:
        artists = ", ".join(a["name"] for a in t.get("artists", []))
        lines.append(f"  {t['name']} — {artists}  ({t['album']['name']})")
    return "\n".join(lines)


def get_playback_state() -> str:
    data = _api("GET", "/me/player")
    if data is None:
        return "Spotify not connected or nothing is playing."
    if not data:
        return "Nothing is currently playing."
    item = data.get("item", {})
    artists = ", ".join(a["name"] for a in item.get("artists", []))
    progress = data.get("progress_ms", 0) // 1000
    duration = item.get("duration_ms", 0) // 1000
    is_playing = data.get("is_playing", False)
    status = "▶ Playing" if is_playing else "⏸ Paused"
    return (f"{status}: {item.get('name', '?')} — {artists} "
            f"({progress//60}:{progress%60:02d} / {duration//60}:{duration%60:02d})")


def play(uri: str = "") -> str:
    if uri:
        data = _api("PUT", "/me/player/play", json={"uris": [uri]})
    else:
        data = _api("PUT", "/me/player/play")
    if data is None:
        return "Could not play. Is Spotify open and active?"
    return "Playback resumed."


def pause() -> str:
    _api("PUT", "/me/player/pause")
    return "Playback paused."


def next_track() -> str:
    _api("POST", "/me/player/next")
    return "Skipped to next track."


def previous_track() -> str:
    _api("POST", "/me/player/previous")
    return "Went to previous track."


def spotify_service(parameters: dict, response=None, player=None, session_memory=None) -> str:
    params = parameters or {}
    action = params.get("action", "").strip().lower()
    if action == "authorize":
        return authorize()
    elif action == "configure":
        return configure(params.get("client_id", ""), params.get("client_secret", ""))
    elif action == "search":
        return search_tracks(params.get("query", ""), int(params.get("limit", 5)))
    elif action == "status" or action == "now_playing":
        return get_playback_state()
    elif action == "play":
        return play(params.get("uri", ""))
    elif action == "pause":
        return pause()
    elif action == "next":
        return next_track()
    elif action == "previous" or action == "prev":
        return previous_track()
    return "Unknown action. Use: play, pause, next, previous, search, status, authorize, configure"
