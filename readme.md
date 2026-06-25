# IRIS
### Interactive Reliable Intelligent Sidekick

A real-time voice AI assistant that can hear, see, understand, and control
your computer. Supports Windows, macOS, and Linux. Local execution with no
subscriptions.

---

## One-Click Setup (Windows)

**1. Install everything automatically**

Double-click `install.bat` — it creates a virtual environment, installs all
dependencies, and generates an API key template.

**2. Add your API keys**

Open `config\api_keys.json` and paste your keys:

```json
{
    "gemini_api_key": "your-gemini-key-here",
    "openrouter_api_key": "your-openrouter-key-here"
}
```

| Key | Where to get it |
|---|---|
| Gemini API | https://aistudio.google.com/apikey (free) |
| OpenRouter API | https://openrouter.ai/keys (free) |

**3. Launch IRIS**

Double-click `start.bat`. That's it — speak or type your commands.

---

## Quick Start (macOS / Linux)

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
playwright install chromium
cp config/api_keys.json.example config/api_keys.json
# Edit config/api_keys.json with your API keys
python main.py
```

---

## Capabilities

| Feature | Description |
|---|---|
| **Real-time Voice** | Ultra-low latency conversation in any language |
| **System Control** | Launch apps, manage files, execute commands |
| **Browser Automation** | Navigate, search, click, fill forms via Playwright |
| **Screen Vision** | Real-time screen and webcam analysis |
| **Autonomous Tasks** | Multi-step planning and execution |
| **Persistent Memory** | Remembers projects, preferences, and context |
| **Messaging** | Send WhatsApp, Telegram, Instagram, Discord DMs via voice |
| **Email** | Send and read emails (SMTP + IMAP) |
| **Phone Control** | Connect Android phone via ADB for SMS, calls, apps |
| **File Operations** | Create, edit, organize files and folders |
| **Game Management** | Install and update Steam / Epic games |
| **Hybrid Input** | Switch between voice and keyboard seamlessly |

---

## Requirements

| Requirement | Details |
|---|---|
| **OS** | Windows 10/11, macOS 13+, or Linux (x64) |
| **Python** | 3.11 or 3.12 |
| **RAM** | 8 GB minimum, 16 GB recommended |
| **Microphone** | Required for voice interaction |
| **Internet** | Required for AI model access |
| **API Keys** | Free Gemini API key + OpenRouter API key |

---

## Project Structure

```
IRIS/
├── actions/       # Tool implementations (messaging, browser, email, etc.)
├── agent/         # Planning, execution, error handling
├── config/        # API keys (encrypted at rest via Windows DPAPI)
├── core/          # System prompt
├── memory/        # Long-term memory (RAG + vector search)
├── mobile/        # Android companion web app
├── plugins/       # Plugin system
├── scripts/       # Development utilities
├── services/      # Core services (config, remote API, sandbox, etc.)
├── tools/         # Low-level tool modules (web, device)
├── main.py        # Entry point
├── ui.py          # PyQt6 desktop UI
├── install.bat    # One-click installer (Windows)
├── start.bat      # One-click launcher (Windows)
└── setup.py       # Python setup script
```

---

## Additional Scripts

| Script | Purpose |
|---|---|
| `install.bat` | Install all dependencies and create config template |
| `start.bat` | Launch IRIS |
| `cleanup_deps.bat` | Remove virtual environment and all installed packages |
| `clear_user_data.bat` | Clear memory, logs, and backup API keys |
| `setup.py` | Python-based install (cross-platform) |

---

## License

Personal and non-commercial use only.
Licensed under Creative Commons BY-NC 4.0.
