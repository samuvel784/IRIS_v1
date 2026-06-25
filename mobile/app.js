const CONFIG = {
  host: localStorage.getItem('jarvis_host') || 'localhost',
  port: localStorage.getItem('jarvis_port') || '8765',
  token: localStorage.getItem('jarvis_token') || '',
};
let ws = null;
let reconnectTimer = null;

function saveConfig() {
  localStorage.setItem('jarvis_host', CONFIG.host);
  localStorage.setItem('jarvis_port', CONFIG.port);
  localStorage.setItem('jarvis_token', CONFIG.token);
}

function setStatus(online) {
  const dot = document.getElementById('status-dot');
  dot.className = 'status-dot ' + (online ? 'online' : 'offline');
  document.getElementById('status-text').textContent = online ? 'Connected' : 'Disconnected';
}

function addChat(text, cls) {
  const log = document.getElementById('chat-log');
  const div = document.createElement('div');
  div.className = 'chat-msg ' + cls;
  div.textContent = text;
  log.appendChild(div);
  log.scrollTop = log.scrollHeight;
}

function addNotif(title, msg) {
  const div = document.createElement('div');
  div.className = 'notif-badge';
  div.innerHTML = `<strong>${title}</strong> ${msg} <span class="notif-time">${new Date().toLocaleTimeString()}</span>`;
  document.getElementById('notif-list').prepend(div);
}

function updateStats(data) {
  if (data.cpu !== undefined) {
    document.getElementById('cpu-val').textContent = data.cpu + '%';
    const fill = document.getElementById('cpu-fill');
    fill.style.width = data.cpu + '%';
    fill.className = 'stat-bar-fill ' + (data.cpu > 80 ? 'red' : data.cpu > 60 ? 'yellow' : 'green');
  }
  if (data.ram !== undefined) {
    document.getElementById('ram-val').textContent = data.ram + '%';
    const fill = document.getElementById('ram-fill');
    fill.style.width = data.ram + '%';
    fill.className = 'stat-bar-fill ' + (data.ram > 80 ? 'red' : data.ram > 60 ? 'yellow' : 'green');
  }
  if (data.active_window) document.getElementById('win-val').textContent = data.active_window;
  if (data.clipboard) document.getElementById('clip-val').textContent = data.clipboard;
  if (data.proactive) {
    const el = document.getElementById('proactive-val');
    if (el) el.textContent = data.proactive;
  }
}

function connect() {
  if (ws) { ws.close(); }
  const url = `ws://${CONFIG.host}:${CONFIG.port}`;
  setStatus(false);
  try {
    ws = new WebSocket(url);
  } catch (e) {
    addChat('Connection failed: ' + e.message, 'jarvis');
    scheduleReconnect();
    return;
  }
  ws.onopen = () => {
    setStatus(true);
    addChat('Connected to IRIS', 'jarvis');
    ws.send(JSON.stringify({type: 'auth', token: CONFIG.token}));
    ws.send(JSON.stringify({type: 'subscribe', channel: 'notifications'}));
    getState();
  };
  ws.onmessage = (e) => {
    try {
      const msg = JSON.parse(e.data);
      handleMessage(msg);
    } catch (_) {}
  };
  ws.onclose = () => {
    setStatus(false);
    addChat('Disconnected', 'jarvis');
    ws = null;
    scheduleReconnect();
  };
  ws.onerror = () => {};
}

function scheduleReconnect() {
  if (reconnectTimer) clearTimeout(reconnectTimer);
  reconnectTimer = setTimeout(connect, 5000);
}

function handleMessage(msg) {
  switch (msg.type) {
    case 'auth_ok':
      addChat('Authenticated', 'jarvis');
      break;
    case 'auth_error':
      addChat('Auth failed: ' + (msg.error || 'bad token'), 'jarvis');
      break;
    case 'pong':
      break;
    case 'state':
      updateStats(msg);
      break;
    case 'command_response':
      const r = msg.result;
      if (typeof r === 'string') addChat(r, 'jarvis');
      else addChat(JSON.stringify(r), 'jarvis');
      break;
    case 'notification':
      addNotif(msg.title || 'IRIS', msg.message || '');
      break;
    case 'subscribed':
      addChat('Subscribed to ' + msg.channel, 'jarvis');
      break;
    case 'notify_ack':
      break;
    default:
      addChat('Unknown: ' + JSON.stringify(msg), 'jarvis');
  }
}

function sendCommand(text) {
  if (!ws || ws.readyState !== WebSocket.OPEN) {
    addChat('Not connected', 'jarvis');
    return;
  }
  addChat(text, 'user');
  ws.send(JSON.stringify({type: 'command', payload: text}));
}

function getState() {
  if (ws && ws.readyState === WebSocket.OPEN) {
    ws.send(JSON.stringify({type: 'get_state'}));
  }
}

function sendNotify(title, msg) {
  if (ws && ws.readyState === WebSocket.OPEN) {
    ws.send(JSON.stringify({type: 'notify', title, message: msg, duration: 5}));
  }
}

document.addEventListener('DOMContentLoaded', () => {
  document.getElementById('host-input').value = CONFIG.host;
  document.getElementById('port-input').value = CONFIG.port;
  document.getElementById('token-input').value = CONFIG.token;

  document.getElementById('connect-btn').onclick = () => {
    CONFIG.host = document.getElementById('host-input').value.trim() || 'localhost';
    CONFIG.port = document.getElementById('port-input').value.trim() || '8765';
    CONFIG.token = document.getElementById('token-input').value.trim();
    saveConfig();
    connect();
  };

  document.getElementById('send-btn').onclick = () => {
    const inp = document.getElementById('msg-input');
    const txt = inp.value.trim();
    if (txt) { sendCommand(txt); inp.value = ''; }
  };
  document.getElementById('msg-input').onkeydown = (e) => {
    if (e.key === 'Enter') document.getElementById('send-btn').click();
  };

  document.getElementById('refresh-btn').onclick = getState;

  connect();
});
