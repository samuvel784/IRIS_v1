import threading
import json
import asyncio
import time
import hashlib
import secrets
import os

_server_thread = None
_server_running = False
_port = 8765
_on_message = None
_auth_token = ""
_clients: dict[str, dict] = {}
_notify_subs: list = []
_notify_callback = None


def set_message_handler(handler):
    global _on_message
    _on_message = handler


def set_notify_callback(cb):
    global _notify_callback
    _notify_callback = cb


def broadcast(data: dict):
    to_remove = []
    for cid, c in _clients.items():
        if c.get("ws") and c.get("authenticated"):
            try:
                asyncio.run_coroutine_threadsafe(
                    c["ws"].send(json.dumps(data)), _get_loop()
                )
            except Exception:
                to_remove.append(cid)
    for cid in to_remove:
        _clients.pop(cid, None)


def _get_loop():
    try:
        return asyncio.get_running_loop()
    except RuntimeError:
        return asyncio.new_event_loop()


def _make_token(secret: str) -> str:
    return hashlib.sha256(secret.encode()).hexdigest()[:16]


def start(port: int = 8765, token: str = ""):
    global _server_thread, _server_running, _port, _auth_token
    if _server_running:
        return
    _port = port
    _auth_token = _make_token(token) if token else ""
    _server_running = True
    _server_thread = threading.Thread(
        target=_run_server, args=(port,), daemon=True, name="RemoteAPI"
    )
    _server_thread.start()


def stop():
    global _server_running
    _server_running = False


async def _handle_websocket(websocket):
    global _on_message, _notify_callback, _auth_token
    cid = secrets.token_hex(8)
    _clients[cid] = {"ws": websocket, "authenticated": False, "subs": []}
    try:
        async for message in websocket:
            try:
                data = json.loads(message)
            except json.JSONDecodeError:
                await websocket.send(json.dumps({"error": "invalid json"}))
                continue
            msg_type = data.get("type", "")

            if msg_type == "auth":
                if _auth_token and data.get("token") != _auth_token:
                    await websocket.send(json.dumps({"type": "auth_error", "error": "invalid token"}))
                else:
                    _clients[cid]["authenticated"] = True
                    await websocket.send(json.dumps({"type": "auth_ok"}))

            elif msg_type == "ping":
                await websocket.send(json.dumps({"type": "pong"}))

            elif msg_type == "get_state":
                state = {}
                try:
                    from services.watcher_service import get_active_window, get_latest_clipboard
                    state["active_window"] = get_active_window()
                    clip = get_latest_clipboard()
                    state["clipboard"] = clip["text"][:200] if clip else ""
                except Exception:
                    pass
                try:
                    import psutil
                    state["cpu"] = psutil.cpu_percent(interval=0)
                    state["ram"] = psutil.virtual_memory().percent
                except Exception:
                    pass
                try:
                    from services.proactive_engine import get_proactive_suggestion
                    state["proactive"] = get_proactive_suggestion()
                except Exception:
                    pass
                await websocket.send(json.dumps({"type": "state", **state}))

            elif msg_type == "command":
                if _on_message:
                    resp = _on_message({"command": data.get("payload", "")})
                else:
                    resp = {"error": "no handler"}
                await websocket.send(json.dumps({"type": "command_response", "result": resp}))

            elif msg_type == "subscribe":
                channel = data.get("channel", "")
                if channel == "notifications":
                    _clients[cid]["subs"].append("notifications")
                    await websocket.send(json.dumps({"type": "subscribed", "channel": "notifications"}))

            elif msg_type == "notify":
                if _notify_callback:
                    _notify_callback(data.get("title", ""), data.get("message", ""), data.get("duration", 5))
                await websocket.send(json.dumps({"type": "notify_ack"}))

    except Exception:
        pass
    finally:
        _clients.pop(cid, None)


async def _start_server(port):
    try:
        import websockets
        async with websockets.serve(_handle_websocket, "0.0.0.0", port):
            await asyncio.Future()
    except ImportError:
        pass
    except Exception as e:
        print(f"[RemoteAPI] Server error: {e}")


def _http_server(port):
    """Simple HTTP server to serve the mobile/ PWA."""
    try:
        import http.server
        import socketserver
        base = os.path.join(os.path.dirname(os.path.dirname(__file__)), "mobile")
        os.makedirs(base, exist_ok=True)

        class Handler(http.server.SimpleHTTPRequestHandler):
            def __init__(self, *a, **kw):
                super().__init__(*a, directory=base, **kw)

            def log_message(self, fmt, *args):
                pass

        with socketserver.TCPServer(("0.0.0.0", port + 1), Handler) as httpd:
            httpd.serve_forever()
    except Exception as e:
        print(f"[RemoteAPI] HTTP server error: {e}")


def _run_server(port):
    http_thread = threading.Thread(
        target=_http_server, args=(port,), daemon=True, name="HTTPServer"
    )
    http_thread.start()
    asyncio.run(_start_server(port))
