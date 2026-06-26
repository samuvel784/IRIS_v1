import json
import hashlib
import base64
import threading
from pathlib import Path
from http.server import HTTPServer, SimpleHTTPRequestHandler
import urllib.parse

HERE = Path(__file__).parent
_ws_clients = []
_server = None
_iris_callback = None


def set_iris_handler(handler):
    global _iris_callback
    _iris_callback = handler


class _DashboardHandler(SimpleHTTPRequestHandler):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=str(HERE), **kwargs)

    def do_GET(self):
        parsed = urllib.parse.urlparse(self.path)
        if parsed.path == "/ws":
            self._upgrade_websocket()
            return
        elif parsed.path == "/api/sessions":
            try:
                from services.session_manager import list_days, load_day
                days_list = list_days()
                result = []
                for date_str, turn_count in days_list[:30]:
                    sessions = load_day(date_str)
                    result.append({
                        "date": date_str,
                        "turns": turn_count,
                        "session_count": len(sessions),
                        "sessions": [
                            {
                                "id": s["session_id"],
                                "start": s.get("start", ""),
                                "end": s.get("end", ""),
                                "turn_count": len(s.get("turns", [])),
                                "preview": (s.get("turns", []) or [{}])[-1].get("user", "")[:80] if s.get("turns") else "",
                            }
                            for s in sessions
                        ],
                    })
                self._send_json({"days": result})
            except Exception as e:
                self._send_json({"error": str(e)})
            return
        elif parsed.path == "/api/state":
            self._send_json(self._get_system_state())
            return
        elif parsed.path == "/api/stats":
            self._send_json(self._get_system_state())
            return
        super().do_GET()

    def do_POST(self):
        parsed = urllib.parse.urlparse(self.path)
        if parsed.path == "/api/command":
            length = int(self.headers.get("Content-Length", 0))
            body = self.rfile.read(length).decode() if length else "{}"
            try:
                data = json.loads(body)
                text = data.get("text", "")
                self._send_json({"status": "ok", "message": f"Received: {text}"})
            except Exception as e:
                self._send_json({"status": "error", "error": str(e)}, 400)
            return
        self.send_error(404)

    def _send_json(self, data: dict, code: int = 200):
        body = json.dumps(data).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _get_system_state(self) -> dict:
        state = {}
        try:
            import psutil
            state["cpu"] = psutil.cpu_percent(interval=0)
            mem = psutil.virtual_memory()
            state["ram"] = mem.percent
            state["ram_total"] = round(mem.total / (1024**3), 1)
            disk = psutil.disk_usage("/")
            state["disk"] = disk.percent
            state["disk_total"] = round(disk.total / (1024**3), 1)
            state["disk_free"] = round(disk.free / (1024**3), 1)
            state["boot_time"] = int(psutil.boot_time())
        except Exception:
            pass
        try:
            import platform
            state["hostname"] = platform.node()
            state["os"] = platform.system()
        except Exception:
            pass
        try:
            from services.watcher_service import get_active_window, get_latest_clipboard
            state["active_window"] = get_active_window()
            clip = get_latest_clipboard()
            state["clipboard"] = clip["text"][:200] if clip else ""
        except Exception:
            pass
        return state

    def _upgrade_websocket(self):
        key = self.headers.get("Sec-WebSocket-Key", "")
        accept = base64.b64encode(
            hashlib.sha1((key + "258EAFA5-E914-47DA-95CA-5AB5DC11B785").encode()).digest()
        ).decode()
        self.send_response(101)
        self.send_header("Upgrade", "websocket")
        self.send_header("Connection", "Upgrade")
        self.send_header("Sec-WebSocket-Accept", accept)
        self.end_headers()
        _ws_clients.append(self.wfile)
        self._ws_send(json.dumps({"type": "connected", "text": "Welcome to IRIS Dashboard"}))
        try:
            while True:
                raw = self.rfile.read(2)
                if len(raw) < 2:
                    break
                opcode = raw[0] & 0x0F
                if opcode == 8:
                    break
                if opcode == 9:
                    self._ws_send(b"", opcode=0xA)
                    continue
                length = raw[1] & 0x7F
                if length == 126:
                    length = int.from_bytes(self.rfile.read(2), "big")
                elif length == 127:
                    length = int.from_bytes(self.rfile.read(8), "big")
                mask = self.rfile.read(4) if (raw[1] & 0x80) else b""
                payload = self.rfile.read(length)
                if mask:
                    payload = bytes(b ^ mask[i % 4] for i, b in enumerate(payload))
                try:
                    msg = json.loads(payload.decode())
                    self._handle_ws_message(msg)
                except Exception:
                    pass
        except Exception:
            pass
        finally:
            if self.wfile in _ws_clients:
                _ws_clients.remove(self.wfile)

    def _handle_ws_message(self, msg: dict):
        msg_type = msg.get("type", "command")
        text = msg.get("text", "")

        if msg_type == "ping":
            self._ws_send(json.dumps({"type": "pong"}))
            return

        if text.startswith("/"):
            self._handle_command(text)
            return

        if _iris_callback and text:
            try:
                result = _iris_callback(text)
                self._ws_send(json.dumps({"type": "response", "text": result}))
            except Exception as e:
                self._ws_send(json.dumps({"type": "response", "text": f"Error: {e}"}))
            return

        self._ws_send(json.dumps({"type": "response", "text": f"Echo: {text}"}))

    def _handle_command(self, cmd: str):
        parts = cmd[1:].strip().split(None, 1)
        action = parts[0].lower() if parts else ""
        arg = parts[1] if len(parts) > 1 else ""
        results = []
        try:
            if action == "spotify" and arg:
                from actions.spotify_service import spotify_service
                sub = arg.split()[0]
                map_a = {"play": "play", "pause": "pause", "next": "next", "previous": "previous", "status": "status"}
                r = spotify_service({"action": map_a.get(sub, sub)})
                results.append(f"[Spotify] {r}")
            elif action == "calendar":
                from actions.calendar_service import calendar_service
                r = calendar_service({"action": "get_events"})
                results.append(f"[Calendar] {r}")
            elif action == "bluetooth":
                from actions.bluetooth_devices import bluetooth_devices
                r = bluetooth_devices({"action": arg or "list"})
                results.append(f"[Bluetooth] {r}")
            elif action == "system":
                s = self._get_system_state()
                results.append(f"CPU: {s.get('cpu', '?')}% | RAM: {s.get('ram', '?')}% | Disk: {s.get('disk', '?')}%")
            elif action == "status":
                results.append(f"IRIS Dashboard | {len(_ws_clients)} client(s) connected")
            else:
                results.append(f"Unknown command: {action}")
        except Exception as e:
            results.append(f"Error: {e}")
        if results:
            self._ws_send(json.dumps({"type": "response", "text": "\n".join(results)}))

    def _ws_send(self, data, opcode=0x1):
        try:
            if isinstance(data, str):
                payload = data.encode()
            else:
                payload = data
            frame = bytearray([0x80 | opcode])
            if len(payload) < 126:
                frame.append(len(payload))
            elif len(payload) < 65536:
                frame.extend([126, *len(payload).to_bytes(2, "big")])
            else:
                frame.extend([127, *len(payload).to_bytes(8, "big")])
            frame.extend(payload)
            self.wfile.write(bytes(frame))
            self.wfile.flush()
        except Exception:
            pass

    def log_message(self, *a):
        pass


def start(port: int = 8766):
    global _server
    if _server:
        return f"Dashboard already running on port {port}."
    _server = HTTPServer(("127.0.0.1", port), _DashboardHandler)
    t = threading.Thread(target=_server.serve_forever, daemon=True)
    t.start()
    return f"IRIS Dashboard: http://127.0.0.1:{port}"


def stop():
    global _server
    if _server:
        _server.shutdown()
        _server = None
        return "Dashboard stopped."
    return "Dashboard not running."
